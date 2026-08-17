from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import torch

from cascadeflow.config import save_config
from cascadeflow.domain.space import ParameterSpace
from cascadeflow.domain.types import ChannelParams, FidelitySpec, HistoryRow, SimulationResult
from cascadeflow.evaluation.plots import plot_history, plot_profiles, plot_search_population
from cascadeflow.feedback.reward import improvement_reward
from cascadeflow.orchestration.staging import StageController, StageMetrics
from cascadeflow.planning.candidates import profile_mismatch, score_population, top_candidates
from cascadeflow.planning.options import OptionBuilder
from cascadeflow.planning.planner import UtilityPlanner
from cascadeflow.planning.tiny_llm import TinySampledLLMPlanner
from cascadeflow.reference.poiseuille import poiseuille_profile
from cascadeflow.simulation.fd_channel import FiniteDifferenceChannelBackend
from cascadeflow.simulation.openfoam_v14 import OpenFOAMV14ChannelBackend
from cascadeflow.storage.factory import make_store
from cascadeflow.storage.snapshot import load_population, save_population
from cascadeflow.surrogate.ensemble import SurrogateEnsemble


class CampaignRunner:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.seed = int(cfg.get("seed", 0))
        np.random.seed(self.seed)
        torch.manual_seed(self.seed)
        self.rng = np.random.default_rng(self.seed)

        self.run_id = str(cfg.get("run_id", cfg.get("run_name", "channel_demo")))
        self.run_dir = Path(cfg.get("output_dir", "outputs")) / self.run_id
        self.run_dir.mkdir(parents=True, exist_ok=True)
        save_config(cfg, self.run_dir / "config_resolved.yaml")

        p = cfg["problem"]
        self.nu = float(p["nu"])
        self.length_m = float(p["length_m"])
        self.sample_y = np.asarray(p["sample_y_m"], dtype=float)
        self.space = ParameterSpace(tuple(p["height_bounds_m"]), tuple(p["pressure_drop_bounds_kin"]))
        if np.max(self.sample_y) >= self.space.height_bounds[0]:
            raise ValueError("all sample_y_m values must be below the minimum candidate height")

        self.fidelities = self._load_fidelities(cfg["fidelities"])
        self.fine = self.fidelities["fine"]
        self.backend = self._make_backend(cfg["simulation"])
        self.store = make_store(cfg.get("storage", {"mode": "memory"}))
        self.store.init()

        target = cfg["target"]
        if target.get("mode", "analytic_demo") != "analytic_demo":
            raise ValueError("this compact project currently supports target.mode=analytic_demo")
        self.target_params = ChannelParams(float(target["height_m"]), float(target["pressure_drop_kin"]))
        if not (
            self.space.height_bounds[0] <= self.target_params.height_m <= self.space.height_bounds[1]
            and self.space.pressure_bounds[0] <= self.target_params.pressure_drop_kin <= self.space.pressure_bounds[1]
        ):
            raise ValueError("analytic demo target must lie inside the configured parameter search space")
        if np.max(self.sample_y) >= self.target_params.height_m:
            raise ValueError("all sample probes must lie inside the hidden target channel")
        self.target_profile = poiseuille_profile(
            self.target_params,
            self.sample_y,
            nu=self.nu,
            length_m=self.length_m,
        )

        s = cfg["surrogate"]
        device = "cuda" if bool(s.get("use_cuda", True)) and torch.cuda.is_available() else "cpu"
        hidden = tuple(int(v) for v in s.get("hidden", [48, 48]))
        self.surrogate = SurrogateEnsemble(
            space=self.space,
            output_dim=len(self.sample_y),
            max_fidelity_level=max(f.level for f in self.fidelities.values()),
            velocity_scale=float(s.get("velocity_scale", 0.1)),
            members=int(s.get("members", 3)),
            hidden=hidden,
            device=device,
            seed=self.seed,
        )
        self.checkpoint = self.run_dir / "surrogate.pt"
        self.history: list[HistoryRow] = []
        self.planner = self._make_planner(cfg["planner"])
        self.option_builder = OptionBuilder(self.space, self.fidelities)
        self.stage_controller = StageController(cfg["staging"])

    @staticmethod
    def _load_fidelities(cfg: dict) -> dict[str, FidelitySpec]:
        out: dict[str, FidelitySpec] = {}
        for name in ("coarse", "medium", "fine"):
            row = cfg[name]
            out[name] = FidelitySpec(
                name=name,
                level=int(row["level"]),
                nx=int(row["nx"]),
                ny=int(row["ny"]),
                residual_tolerance=float(row["residual_tolerance"]),
                relative_cost=float(row["relative_cost"]),
            )
        levels = [f.level for f in out.values()]
        if levels != sorted(levels) or len(set(levels)) != 3:
            raise ValueError("coarse/medium/fine fidelity levels must be distinct and increasing")
        if any(f.relative_cost <= 0 for f in out.values()):
            raise ValueError("all fidelity relative_cost values must be positive")
        return out

    def _make_backend(self, cfg: dict):
        mode = str(cfg.get("backend", "fd"))
        if mode == "openfoam_v14":
            return OpenFOAMV14ChannelBackend(
                nu=self.nu,
                length_m=self.length_m,
                sample_y=self.sample_y,
                cases_root=cfg.get("cases_root", self.run_dir / "openfoam_cases"),
                sample_x_fraction=float(cfg.get("sample_x_fraction", 0.75)),
                thickness_m=float(cfg.get("thickness_m", 0.001)),
                execute=bool(cfg.get("execute", True)),
            )
        if mode == "fd":
            return FiniteDifferenceChannelBackend(nu=self.nu, length_m=self.length_m, sample_y=self.sample_y)
        raise ValueError(f"unknown simulation backend: {mode}")

    def _make_planner(self, cfg: dict):
        mode = str(cfg.get("mode", "heuristic"))
        if mode == "llm":
            return TinySampledLLMPlanner(
                model_name=cfg.get("model_name", "HuggingFaceTB/SmolLM2-135M-Instruct"),
                samples=int(cfg.get("samples", 3)),
                temperature=float(cfg.get("temperature", 0.35)),
                top_p=float(cfg.get("top_p", 0.9)),
                max_new_tokens=int(cfg.get("max_new_tokens", 12)),
                require_model=bool(cfg.get("require_model", False)),
            )
        if mode in {"heuristic", "utility"}:
            return UtilityPlanner()
        raise ValueError(f"unknown planner mode: {mode}")

    def _observed_mismatches(self, results: list[SimulationResult]) -> list[float]:
        return [profile_mismatch(self.target_profile, r.velocity) for r in results]

    def _best_observed(self, results: list[SimulationResult]) -> float:
        vals = self._observed_mismatches(results)
        return float(min(vals)) if vals else float("inf")

    def _best_fine(self, results: list[SimulationResult]) -> float:
        vals = [profile_mismatch(self.target_profile, r.velocity) for r in results if r.fidelity.name == "fine"]
        return float(min(vals)) if vals else float("inf")

    def _fit(self, results: list[SimulationResult], initial: bool = False) -> float:
        s = self.cfg["surrogate"]
        stats = self.surrogate.fit(
            results,
            epochs=int(s["initial_epochs"] if initial else s["update_epochs"]),
            lr=float(s["learning_rate"]),
            fidelity_weights={k: float(v) for k, v in s.get("fidelity_weights", {}).items()},
        )
        self.surrogate.save(self.checkpoint)
        return stats.loss

    def _seed_points(self) -> list[ChannelParams]:
        h0, h1 = self.space.height_bounds
        p0, p1 = self.space.pressure_bounds
        hm = 0.5 * (h0 + h1)
        pm = 0.5 * (p0 + p1)
        return [
            ChannelParams(h0, p0),
            ChannelParams(h0, p1),
            ChannelParams(h1, p0),
            ChannelParams(h1, p1),
            ChannelParams(hm, pm),
        ]

    def _ensure_initial_population(self, results: list[SimulationResult]) -> list[SimulationResult]:
        if results:
            return results
        coarse = self.fidelities["coarse"]
        n_initial = int(self.cfg["campaign"].get("initial_cases", 5))
        if not 1 <= n_initial <= len(self._seed_points()):
            raise ValueError(f"initial_cases must be between 1 and {len(self._seed_points())}")
        for params in self._seed_points()[:n_initial]:
            result = self.backend.simulate(params, coarse)
            mismatch = profile_mismatch(self.target_profile, result.velocity)
            self.store.save_simulation(self.run_id, 0, result, mismatch)
            results.append(result)
        return results

    def _population(self, stage: str, best_params: ChannelParams | None) -> list[ChannelParams]:
        ccfg = self.cfg["campaign"]
        n = int(ccfg.get("grid_points_per_dimension", 9))
        if stage == "explore" or best_params is None:
            bounds = None
        else:
            fraction = float(
                self.cfg["staging"]["focus_fraction"]
                if stage == "focus"
                else self.cfg["staging"]["validate_fraction"]
            )
            bounds = self.space.focused_bounds(best_params, fraction)
        return self.space.grid(n, n, bounds=bounds)

    @staticmethod
    def _best_predicted_candidate(scored):
        return min(scored, key=lambda c: c.predicted_mismatch)

    def _has_exact(self, results: list[SimulationResult], params: ChannelParams, fidelity_name: str) -> bool:
        return any(r.params.key() == params.key() and r.fidelity.name == fidelity_name for r in results)

    def _write_history(self) -> None:
        path = self.run_dir / "history.csv"
        if not self.history:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(self.history[0].__dict__.keys()))
            writer.writeheader()
            for row in self.history:
                writer.writerow(row.__dict__)

    def _save_decision_json(self, iteration: int, decision, options, summary: dict) -> None:
        pdir = self.run_dir / "planner"
        pdir.mkdir(exist_ok=True)
        payload = {
            "iteration": iteration,
            "summary": summary,
            "selected": decision.selected_code,
            "rationale": decision.rationale,
            "used_fallback": decision.used_fallback,
            "raw_samples": decision.raw_samples,
            "options": [o.compact() for o in options],
        }
        (pdir / f"decision_{iteration:03d}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _visualize(self, results: list[SimulationResult], best_params: ChannelParams) -> None:
        plot_search_population(self.run_dir, results, target_params=self.target_params)
        plot_profiles(self.run_dir, self.sample_y, self.target_profile, self.surrogate, best_params, self.fine, results)
        plot_history(self.run_dir)

    def _global_score(self, results: list[SimulationResult]):
        n = int(self.cfg["campaign"].get("grid_points_per_dimension", 9))
        population = self.space.grid(n, n)
        return score_population(
            population,
            surrogate=self.surrogate,
            fine_fidelity=self.fine,
            target_profile=self.target_profile,
            space=self.space,
            known=[r.params for r in results],
        )

    def _choose_stage(self, results: list[SimulationResult], global_scored) -> tuple[str, str, StageMetrics]:
        best = self._best_predicted_candidate(global_scored)
        metrics = StageMetrics(
            simulation_calls=len(results),
            coarse_calls=sum(r.fidelity.name == "coarse" for r in results),
            medium_calls=sum(r.fidelity.name == "medium" for r in results),
            fine_calls=sum(r.fidelity.name == "fine" for r in results),
            best_predicted_mismatch=float(best.predicted_mismatch),
            best_observed_mismatch=self._best_observed(results),
            mean_uncertainty=float(np.mean([c.uncertainty for c in global_scored])),
        )
        stage, reason = self.stage_controller.choose(metrics)
        return stage, reason, metrics

    def _load_resume_population(self) -> list[SimulationResult]:
        results = self.store.load_simulations(self.run_id)
        if results:
            return results
        snapshot = self.run_dir / "population.json"
        if snapshot.exists():
            results = load_population(snapshot)
            for result in results:
                mismatch = profile_mismatch(self.target_profile, result.velocity)
                self.store.save_simulation(self.run_id, 0, result, mismatch)
        return results

    def run(self, *, resume: bool = False) -> Path:
        if not resume:
            self.store.reset_run(self.run_id)
        self.store.save_run(self.run_id, self.cfg)

        results = self._load_resume_population() if resume else []
        results = self._ensure_initial_population(results)

        if resume and self.checkpoint.exists():
            self.surrogate.load(self.checkpoint)
            self._fit(results, initial=False)
        else:
            self._fit(results, initial=True)

        self.history = self.store.load_history(self.run_id) if resume else []
        self._write_history()

        max_iterations = int(self.cfg["campaign"]["max_iterations"])
        stop_tolerance = float(self.cfg["campaign"]["stop_relative_mismatch"])
        start_iteration = self.store.last_iteration(self.run_id) + 1 if resume else 1
        best_params: ChannelParams | None = None

        # A completed fine validation is an idempotent terminal state.  A user
        # can safely issue --resume after a successful run without spending a
        # new LLM decision or CFD simulation.
        if resume and self._best_fine(results) <= stop_tolerance:
            global_scored = self._global_score(results)
            best_params = self._best_predicted_candidate(global_scored).params
            save_population(results, self.run_dir / "population.json")
            self._visualize(results, best_params)
            print(
                f"Resume: fine-fidelity mismatch already satisfies tolerance "
                f"({self._best_fine(results):.4f} <= {stop_tolerance:.4f}); no new simulation required."
            )
            return self.run_dir

        for iteration in range(start_iteration, max_iterations + 1):
            global_scored = self._global_score(results)
            global_best = self._best_predicted_candidate(global_scored)
            stage, stage_reason, stage_metrics = self._choose_stage(results, global_scored)

            population = self._population(stage, global_best.params)
            scored = score_population(
                population,
                surrogate=self.surrogate,
                fine_fidelity=self.fine,
                target_profile=self.target_profile,
                space=self.space,
                known=[r.params for r in results],
            )
            best_pred = self._best_predicted_candidate(scored)
            best_params = best_pred.params
            shortlist = top_candidates(scored, n=int(self.cfg["planner"].get("candidate_shortlist", 8)))
            observed_before = self._best_observed(results)
            fine_best = self._best_fine(results)
            mean_unc = float(np.mean([c.uncertainty for c in scored]))

            options = self.option_builder.build(
                stage=stage,
                candidates=shortlist,
                all_scored=scored,
                results=results,
                best_observed_mismatch=observed_before,
                best_fine_mismatch=fine_best,
                stop_tolerance=stop_tolerance,
            )
            summary = {
                "stage": stage,
                "stage_reason": stage_reason,
                "simulation_calls": len(results),
                "fidelity_counts": {
                    "coarse": stage_metrics.coarse_calls,
                    "medium": stage_metrics.medium_calls,
                    "fine": stage_metrics.fine_calls,
                },
                "best_predicted_mismatch": round(best_pred.predicted_mismatch, 6),
                "best_observed_mismatch": None if observed_before == float("inf") else round(observed_before, 6),
                "best_fine_mismatch": None if fine_best == float("inf") else round(fine_best, 6),
                "mean_uncertainty": round(mean_unc, 6),
                "recent_rewards": [round(v, 6) for v in self.store.load_recent_rewards(self.run_id, 4)],
            }
            decision = self.planner.choose(options, summary)

            if decision.option.action == "stop":
                self._save_decision_json(iteration, decision, options, summary)
                self.store.save_decision(self.run_id, iteration, decision, reward=0.0)
                print(f"iter={iteration:02d} stage={stage:<8} choice=STOP ({stage_reason})")
                break

            assert decision.option.params is not None and decision.option.fidelity is not None
            params = decision.option.params
            fidelity = decision.option.fidelity

            if self._has_exact(results, params, fidelity.name):
                alternatives = [
                    option
                    for option in options
                    if option.action == "simulate"
                    and option.params is not None
                    and option.fidelity is not None
                    and not self._has_exact(results, option.params, option.fidelity.name)
                ]
                if not alternatives:
                    print("No non-duplicate safe experiment remains; ending campaign.")
                    break
                chosen = max(alternatives, key=lambda option: option.utility)
                decision.option = chosen
                decision.selected_code = chosen.code
                decision.rationale += "; duplicate prevented by safety layer"
                params, fidelity = chosen.params, chosen.fidelity
                assert params is not None and fidelity is not None

            self._save_decision_json(iteration, decision, options, summary)
            result = self.backend.simulate(params, fidelity)
            mismatch = profile_mismatch(self.target_profile, result.velocity)
            self.store.save_simulation(self.run_id, iteration, result, mismatch)
            results.append(result)
            self._fit(results, initial=False)

            observed_after = self._best_observed(results)
            reward = improvement_reward(observed_before, observed_after, fidelity.relative_cost)
            self.store.save_decision(self.run_id, iteration, decision, reward=reward)

            rescored = score_population(
                self._population(stage, best_params),
                surrogate=self.surrogate,
                fine_fidelity=self.fine,
                target_profile=self.target_profile,
                space=self.space,
                known=[r.params for r in results],
            )
            best_after = self._best_predicted_candidate(rescored)
            best_params = best_after.params
            mean_unc_after = float(np.mean([c.uncertainty for c in rescored]))
            history_row = HistoryRow(
                iteration=iteration,
                stage=stage,
                simulation_calls=len(results),
                best_predicted_mismatch=float(best_after.predicted_mismatch),
                best_observed_mismatch=float(observed_after),
                mean_uncertainty=mean_unc_after,
                selected_option=decision.selected_code,
                selected_fidelity=fidelity.name,
                reward=float(reward),
            )
            self.history = [row for row in self.history if row.iteration != iteration]
            self.history.append(history_row)
            self.history.sort(key=lambda row: row.iteration)
            self.store.save_history(self.run_id, history_row)
            self._write_history()
            save_population(results, self.run_dir / "population.json")
            self._visualize(results, best_params)

            print(
                f"iter={iteration:02d} stage={stage:<8} calls={len(results):02d} "
                f"choice={decision.selected_code}/{fidelity.name:<6} "
                f"pred={best_after.predicted_mismatch:.4f} obs={observed_after:.4f} "
                f"unc={mean_unc_after:.5f} reward={reward:.5f}"
            )

        save_population(results, self.run_dir / "population.json")
        if best_params is None:
            global_scored = self._global_score(results)
            best_params = self._best_predicted_candidate(global_scored).params
        self._visualize(results, best_params)
        return self.run_dir
