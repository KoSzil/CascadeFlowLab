from __future__ import annotations

import numpy as np

from cascadeflow.domain.space import ParameterSpace
from cascadeflow.domain.types import Candidate, FidelitySpec, PlannerOption, SimulationResult


class OptionBuilder:
    """Compress the candidate population into a few safe experiment actions.

    Evolution here means progressive information/fidelity growth, not genetic
    mutation/crossover. The LLM can select *what kind of experiment is useful*,
    including explicit early fidelity escalation, but numerical code owns all
    continuous values and validity constraints.
    """

    def __init__(self, space: ParameterSpace, fidelities: dict[str, FidelitySpec]):
        self.space = space
        self.fidelities = fidelities

    def _already_has(
        self,
        candidate: Candidate,
        fidelity_name: str,
        results: list[SimulationResult],
        tol: float = 0.03,
    ) -> bool:
        x = self.space.normalize(candidate.params)
        for result in results:
            if result.fidelity.name != fidelity_name:
                continue
            if np.linalg.norm(x - self.space.normalize(result.params)) <= tol:
                return True
        return False

    def _has_lower_fidelity(
        self,
        candidate: Candidate,
        target_level: int,
        results: list[SimulationResult],
        tol: float = 0.03,
    ) -> bool:
        x = self.space.normalize(candidate.params)
        return any(
            result.fidelity.level < target_level
            and np.linalg.norm(x - self.space.normalize(result.params)) <= tol
            for result in results
        )

    def build(
        self,
        *,
        stage: str,
        candidates: list[Candidate],
        all_scored: list[Candidate],
        results: list[SimulationResult],
        best_observed_mismatch: float,
        best_fine_mismatch: float,
        stop_tolerance: float,
    ) -> list[PlannerOption]:
        if not candidates:
            raise ValueError("need at least one candidate")

        best = min(candidates, key=lambda c: c.predicted_mismatch)
        near_best = sorted(candidates, key=lambda c: c.predicted_mismatch)[: max(2, len(candidates) // 2)]
        uncertain = max(near_best, key=lambda c: c.uncertainty)
        novel = max(all_scored, key=lambda c: c.novelty)

        stage_name = {"explore": "coarse", "focus": "medium", "validate": "fine"}[stage]
        stage_fidelity = self.fidelities[stage_name]
        options: list[PlannerOption] = []

        options.append(PlannerOption(
            "A",
            "simulate",
            best.params,
            stage_fidelity,
            utility=1.0 / (best.predicted_mismatch + 0.02) + 0.5 * best.uncertainty,
            reason=f"exploit the current best surrogate match at normal {stage_fidelity.name} stage fidelity",
        ))
        options.append(PlannerOption(
            "B",
            "simulate",
            uncertain.params,
            stage_fidelity,
            utility=1.0 / (uncertain.predicted_mismatch + 0.04) + 2.0 * uncertain.uncertainty,
            reason=f"resolve uncertainty near a promising solution at {stage_fidelity.name} fidelity",
        ))
        options.append(PlannerOption(
            "C",
            "simulate",
            novel.params,
            self.fidelities["coarse"],
            utility=0.7 + novel.novelty,
            reason="preserve global coverage with one cheap coarse simulation",
        ))

        # D is the explicit "we need a more accurate CFD run" action.  During
        # explore it can request medium early; during focus it can request fine
        # early.  This is a fidelity decision, not an evolutionary operator.
        refinement_name = {"explore": "medium", "focus": "fine", "validate": "fine"}[stage]
        refinement_fidelity = self.fidelities[refinement_name]
        refinable = [
            candidate
            for candidate in candidates
            if self._has_lower_fidelity(candidate, refinement_fidelity.level, results)
            and not self._already_has(candidate, refinement_name, results)
        ]
        if refinable:
            ref = min(refinable, key=lambda c: c.predicted_mismatch)
            options.append(PlannerOption(
                "D",
                "simulate",
                ref.params,
                refinement_fidelity,
                utility=1.10 / (ref.predicted_mismatch + 0.03) + 0.8 * ref.uncertainty,
                reason=(
                    f"flag this promising location for a more accurate {refinement_name} OpenFOAM/simulator run "
                    "before spending that fidelity everywhere"
                ),
            ))

        if best_fine_mismatch <= stop_tolerance:
            options.append(PlannerOption(
                "STOP",
                "stop",
                None,
                None,
                utility=100.0,
                reason="a fine simulation already matches the target within the requested tolerance",
            ))

        unique: list[PlannerOption] = []
        seen: set[tuple] = set()
        for option in options:
            key = (
                option.action,
                None if option.params is None else option.params.key(),
                None if option.fidelity is None else option.fidelity.name,
            )
            if key not in seen:
                seen.add(key)
                unique.append(option)
        return unique
