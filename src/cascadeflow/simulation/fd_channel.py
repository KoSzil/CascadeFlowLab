from __future__ import annotations

import numpy as np

from cascadeflow.domain.types import ChannelParams, FidelitySpec, SimulationResult


class FiniteDifferenceChannelBackend:
    """Very small numerical stand-in for OpenFOAM.

    Solves the steady cross-channel momentum balance on a grid:

        nu * d2u/dy2 = -Delta(p_kin)/L
        u(0) = u(H) = 0

    It intentionally does NOT call the analytical reference function. Coarse,
    medium and fine fidelities differ by grid resolution, so the same campaign
    logic can be tested without an OpenFOAM installation.
    """

    name = "finite_difference_channel"

    def __init__(self, *, nu: float, length_m: float, sample_y: np.ndarray):
        self.nu = float(nu)
        self.length_m = float(length_m)
        self.sample_y = np.asarray(sample_y, dtype=float)

    def simulate(self, params: ChannelParams, fidelity: FidelitySpec) -> SimulationResult:
        h = float(params.height_m)
        if np.max(self.sample_y) >= h:
            raise ValueError("sample_y must remain strictly inside every candidate channel height")
        n = max(int(fidelity.ny), 4)
        y = np.linspace(0.0, h, n + 1)
        dy = h / n
        rhs_value = -float(params.pressure_drop_kin) / (self.nu * self.length_m)

        m = n - 1
        A = np.zeros((m, m), dtype=float)
        b = np.full(m, rhs_value * dy**2, dtype=float)
        np.fill_diagonal(A, -2.0)
        idx = np.arange(m - 1)
        A[idx, idx + 1] = 1.0
        A[idx + 1, idx] = 1.0
        interior = np.linalg.solve(A, b)
        u = np.concatenate([[0.0], interior, [0.0]])
        sampled = np.interp(self.sample_y, y, u)
        return SimulationResult(
            params=params,
            fidelity=fidelity,
            sample_y=self.sample_y.copy(),
            velocity=sampled,
            backend=self.name,
            converged=True,
            metadata={"grid_points_y": int(n + 1), "dy": float(dy)},
        )
