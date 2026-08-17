from __future__ import annotations

from copy import deepcopy

from cascadeflow.domain.types import HistoryRow, PlannerDecision, SimulationResult
from cascadeflow.storage.base import ExperimentStore


class MemoryStore(ExperimentStore):
    def __init__(self):
        self.runs: dict[str, dict] = {}
        self.simulations: dict[str, list[tuple[int, SimulationResult, float]]] = {}
        self.decisions: dict[str, list[dict]] = {}
        self.history: dict[str, list[HistoryRow]] = {}

    def init(self) -> None:
        return

    def reset_run(self, run_id: str) -> None:
        self.runs.pop(run_id, None)
        self.simulations.pop(run_id, None)
        self.decisions.pop(run_id, None)
        self.history.pop(run_id, None)

    def save_run(self, run_id: str, config: dict) -> None:
        self.runs[run_id] = deepcopy(config)

    def save_simulation(self, run_id: str, iteration: int, result: SimulationResult, mismatch: float) -> None:
        rows = self.simulations.setdefault(run_id, [])
        key = (result.params.key(), result.fidelity.name)
        for _, existing, _ in rows:
            if (existing.params.key(), existing.fidelity.name) == key:
                return
        rows.append((int(iteration), deepcopy(result), float(mismatch)))

    def load_simulations(self, run_id: str) -> list[SimulationResult]:
        return [deepcopy(r) for _, r, _ in self.simulations.get(run_id, [])]

    def save_decision(self, run_id: str, iteration: int, decision: PlannerDecision, reward: float | None = None) -> None:
        rows = self.decisions.setdefault(run_id, [])
        payload = {"iteration": int(iteration), "decision": deepcopy(decision), "reward": reward}
        for i, row in enumerate(rows):
            if row["iteration"] == int(iteration):
                rows[i] = payload
                return
        rows.append(payload)
        rows.sort(key=lambda row: row["iteration"])

    def load_recent_rewards(self, run_id: str, n: int = 5) -> list[float]:
        vals = [d["reward"] for d in self.decisions.get(run_id, []) if d["reward"] is not None]
        return [float(v) for v in vals[-int(n):]]

    def save_history(self, run_id: str, row: HistoryRow) -> None:
        rows = self.history.setdefault(run_id, [])
        for i, existing in enumerate(rows):
            if existing.iteration == row.iteration:
                rows[i] = deepcopy(row)
                break
        else:
            rows.append(deepcopy(row))
        rows.sort(key=lambda item: item.iteration)

    def load_history(self, run_id: str) -> list[HistoryRow]:
        return deepcopy(self.history.get(run_id, []))

    def last_iteration(self, run_id: str) -> int:
        values = [d["iteration"] for d in self.decisions.get(run_id, [])]
        return max(values, default=0)
