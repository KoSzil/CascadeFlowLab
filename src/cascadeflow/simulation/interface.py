from __future__ import annotations

from typing import Protocol

from cascadeflow.domain.types import ChannelParams, FidelitySpec, SimulationResult


class SimulationBackend(Protocol):
    name: str

    def simulate(self, params: ChannelParams, fidelity: FidelitySpec) -> SimulationResult:
        ...
