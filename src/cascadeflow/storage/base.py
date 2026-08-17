from __future__ import annotations

from abc import ABC, abstractmethod

from cascadeflow.domain.types import HistoryRow, PlannerDecision, SimulationResult


class ExperimentStore(ABC):
    @abstractmethod
    def init(self) -> None: ...

    @abstractmethod
    def reset_run(self, run_id: str) -> None: ...

    @abstractmethod
    def save_run(self, run_id: str, config: dict) -> None: ...

    @abstractmethod
    def save_simulation(self, run_id: str, iteration: int, result: SimulationResult, mismatch: float) -> None: ...

    @abstractmethod
    def load_simulations(self, run_id: str) -> list[SimulationResult]: ...

    @abstractmethod
    def save_decision(self, run_id: str, iteration: int, decision: PlannerDecision, reward: float | None = None) -> None: ...

    @abstractmethod
    def load_recent_rewards(self, run_id: str, n: int = 5) -> list[float]: ...

    @abstractmethod
    def save_history(self, run_id: str, row: HistoryRow) -> None: ...

    @abstractmethod
    def load_history(self, run_id: str) -> list[HistoryRow]: ...

    @abstractmethod
    def last_iteration(self, run_id: str) -> int: ...
