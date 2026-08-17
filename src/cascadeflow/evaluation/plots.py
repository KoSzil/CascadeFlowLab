from __future__ import annotations

import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from cascadeflow.domain.space import ParameterSpace
from cascadeflow.domain.types import ChannelParams, FidelitySpec, SimulationResult
from cascadeflow.surrogate.ensemble import SurrogateEnsemble


def _read_history(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def plot_search_population(run_dir: Path, results: list[SimulationResult], target_params: ChannelParams | None = None) -> None:
    if not results:
        return
    run_dir.mkdir(parents=True, exist_ok=True)
    markers = {"coarse": "o", "medium": "s", "fine": "^"}
    plt.figure()
    for fidelity in ("coarse", "medium", "fine"):
        subset = [r for r in results if r.fidelity.name == fidelity]
        if subset:
            plt.scatter(
                [r.params.height_m * 1000.0 for r in subset],
                [r.params.pressure_drop_kin for r in subset],
                marker=markers[fidelity],
                label=fidelity,
            )
    if target_params is not None:
        plt.scatter([target_params.height_m * 1000.0], [target_params.pressure_drop_kin], marker="*", s=140, label="hidden reference")
    plt.xlabel("channel height H [mm]")
    plt.ylabel("kinematic pressure drop")
    plt.title("Simulated parameter population")
    plt.legend()
    plt.tight_layout()
    plt.savefig(run_dir / "search_population.png", dpi=150)
    plt.close()


def plot_profiles(
    run_dir: Path,
    sample_y: np.ndarray,
    target_profile: np.ndarray,
    surrogate: SurrogateEnsemble,
    best_params: ChannelParams,
    fine_fidelity: FidelitySpec,
    results: list[SimulationResult],
) -> None:
    pred, _ = surrogate.predict(best_params, fine_fidelity)
    plt.figure()
    plt.plot(target_profile, sample_y * 1000.0, marker="o", label="target observations")
    plt.plot(pred, sample_y * 1000.0, marker="x", label="surrogate @ fine fidelity")
    if results:
        closest = min(results, key=lambda r: np.linalg.norm(r.params.vector() - best_params.vector()))
        plt.plot(closest.velocity, closest.sample_y * 1000.0, marker=".", label=f"nearest {closest.fidelity.name} simulation")
    plt.xlabel("streamwise velocity Ux [m/s]")
    plt.ylabel("probe y [mm]")
    plt.title("Target vs surrogate vs simulated profile")
    plt.legend()
    plt.tight_layout()
    plt.savefig(run_dir / "profile_comparison.png", dpi=150)
    plt.close()


def plot_history(run_dir: Path) -> None:
    rows = _read_history(run_dir / "history.csv")
    if not rows:
        return
    calls = [int(float(r["simulation_calls"])) for r in rows]
    pred = [float(r["best_predicted_mismatch"]) for r in rows]
    obs = [float(r["best_observed_mismatch"]) for r in rows]
    plt.figure()
    plt.plot(calls, pred, marker="o", label="best surrogate mismatch")
    plt.plot(calls, obs, marker="s", label="best simulated mismatch")
    plt.yscale("log")
    plt.xlabel("simulation calls")
    plt.ylabel("relative target mismatch")
    plt.title("Closed-loop convergence")
    plt.legend()
    plt.tight_layout()
    plt.savefig(run_dir / "convergence.png", dpi=150)
    plt.close()

    rewards = [float(r["reward"]) for r in rows]
    plt.figure()
    plt.bar(range(len(rewards)), rewards)
    plt.xlabel("decision iteration")
    plt.ylabel("mismatch improvement / relative simulation cost")
    plt.title("Reinforcement-like feedback")
    plt.tight_layout()
    plt.savefig(run_dir / "decision_reward.png", dpi=150)
    plt.close()
