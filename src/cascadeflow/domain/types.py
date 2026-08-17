from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any

import numpy as np


@dataclass(frozen=True)
class ChannelParams:
    """Two physical parameters intentionally kept small and interpretable."""

    height_m: float
    pressure_drop_kin: float

    def vector(self) -> np.ndarray:
        return np.asarray([self.height_m, self.pressure_drop_kin], dtype=np.float64)

    def key(self) -> str:
        return f"H={self.height_m:.9f}|dp={self.pressure_drop_kin:.9f}"

    def to_dict(self) -> dict[str, float]:
        return asdict(self)


@dataclass(frozen=True)
class FidelitySpec:
    name: str
    level: int
    nx: int
    ny: int
    residual_tolerance: float
    relative_cost: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SimulationResult:
    params: ChannelParams
    fidelity: FidelitySpec
    sample_y: np.ndarray
    velocity: np.ndarray
    backend: str
    converged: bool = True
    case_path: str = ""
    metadata: dict[str, Any] | None = None


@dataclass(frozen=True)
class Candidate:
    code: str
    params: ChannelParams
    predicted_mismatch: float
    uncertainty: float
    novelty: float


@dataclass(frozen=True)
class PlannerOption:
    code: str
    action: str  # simulate | stop
    params: ChannelParams | None
    fidelity: FidelitySpec | None
    utility: float
    reason: str

    def compact(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "action": self.action,
            "params": None if self.params is None else self.params.to_dict(),
            "fidelity": None if self.fidelity is None else self.fidelity.name,
            "utility": round(float(self.utility), 6),
            "reason": self.reason,
        }


@dataclass
class PlannerDecision:
    selected_code: str
    option: PlannerOption
    rationale: str
    raw_samples: list[str]
    used_fallback: bool


@dataclass
class HistoryRow:
    iteration: int
    stage: str
    simulation_calls: int
    best_predicted_mismatch: float
    best_observed_mismatch: float
    mean_uncertainty: float
    selected_option: str
    selected_fidelity: str
    reward: float
