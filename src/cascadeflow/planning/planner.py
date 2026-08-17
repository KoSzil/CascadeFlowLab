from __future__ import annotations

from abc import ABC, abstractmethod

from cascadeflow.domain.types import PlannerDecision, PlannerOption


class Planner(ABC):
    @abstractmethod
    def choose(self, options: list[PlannerOption], summary: dict) -> PlannerDecision:
        raise NotImplementedError


class UtilityPlanner(Planner):
    def choose(self, options: list[PlannerOption], summary: dict) -> PlannerDecision:
        selected = max(options, key=lambda o: o.utility)
        return PlannerDecision(
            selected_code=selected.code,
            option=selected,
            rationale="deterministic fallback selected the highest-utility safe option",
            raw_samples=[],
            used_fallback=True,
        )
