from __future__ import annotations

import numpy as np

from cascadeflow.domain.types import ChannelParams


class ParameterSpace:
    def __init__(self, height_bounds: tuple[float, float], pressure_bounds: tuple[float, float]):
        self.height_bounds = tuple(map(float, height_bounds))
        self.pressure_bounds = tuple(map(float, pressure_bounds))
        if self.height_bounds[0] >= self.height_bounds[1]:
            raise ValueError("height bounds must be increasing")
        if self.pressure_bounds[0] >= self.pressure_bounds[1]:
            raise ValueError("pressure bounds must be increasing")

    def clip(self, p: ChannelParams) -> ChannelParams:
        return ChannelParams(
            float(np.clip(p.height_m, *self.height_bounds)),
            float(np.clip(p.pressure_drop_kin, *self.pressure_bounds)),
        )

    def normalize(self, p: ChannelParams) -> np.ndarray:
        lo = np.asarray([self.height_bounds[0], self.pressure_bounds[0]])
        hi = np.asarray([self.height_bounds[1], self.pressure_bounds[1]])
        return (p.vector() - lo) / (hi - lo)

    def novelty(self, p: ChannelParams, known: list[ChannelParams]) -> float:
        if not known:
            return 1.0
        x = self.normalize(p)
        return float(min(np.linalg.norm(x - self.normalize(q)) for q in known) / np.sqrt(2.0))

    def grid(self, n_height: int, n_pressure: int, bounds: tuple[tuple[float, float], tuple[float, float]] | None = None) -> list[ChannelParams]:
        hb, pb = bounds if bounds is not None else (self.height_bounds, self.pressure_bounds)
        hs = np.linspace(hb[0], hb[1], int(n_height))
        ps = np.linspace(pb[0], pb[1], int(n_pressure))
        return [ChannelParams(float(h), float(dp)) for h in hs for dp in ps]

    def focused_bounds(self, center: ChannelParams, fraction: float) -> tuple[tuple[float, float], tuple[float, float]]:
        fraction = float(np.clip(fraction, 0.02, 1.0))
        hspan = (self.height_bounds[1] - self.height_bounds[0]) * fraction
        pspan = (self.pressure_bounds[1] - self.pressure_bounds[0]) * fraction
        hb = (
            max(self.height_bounds[0], center.height_m - hspan),
            min(self.height_bounds[1], center.height_m + hspan),
        )
        pb = (
            max(self.pressure_bounds[0], center.pressure_drop_kin - pspan),
            min(self.pressure_bounds[1], center.pressure_drop_kin + pspan),
        )
        return hb, pb
