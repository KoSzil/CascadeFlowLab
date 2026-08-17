from __future__ import annotations

import numpy as np

from cascadeflow.domain.types import ChannelParams


def poiseuille_profile(
    params: ChannelParams,
    y: np.ndarray,
    *,
    nu: float,
    length_m: float,
) -> np.ndarray:
    """Analytical fully-developed laminar plane-Poiseuille profile.

    This module is deliberately isolated from simulation and surrogate training.
    In the demo it is used only to create hidden target observations and to report
    final validation error.
    """
    y = np.asarray(y, dtype=float)
    h = float(params.height_m)
    if np.any(y < 0.0) or np.any(y > h):
        raise ValueError("reference points must satisfy 0 <= y <= channel height")
    g = float(params.pressure_drop_kin) / float(length_m)
    return (g / (2.0 * float(nu))) * y * (h - y)
