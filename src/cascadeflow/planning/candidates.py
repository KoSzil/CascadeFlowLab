from __future__ import annotations

import numpy as np

from cascadeflow.domain.space import ParameterSpace
from cascadeflow.domain.types import Candidate, ChannelParams, FidelitySpec, SimulationResult
from cascadeflow.surrogate.ensemble import SurrogateEnsemble


def profile_mismatch(target: np.ndarray, predicted: np.ndarray, eps: float = 1e-12) -> float:
    target = np.asarray(target, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    scale = max(float(np.linalg.norm(target)), eps)
    return float(np.linalg.norm(target - predicted) / scale)


def score_population(
    population: list[ChannelParams],
    *,
    surrogate: SurrogateEnsemble,
    fine_fidelity: FidelitySpec,
    target_profile: np.ndarray,
    space: ParameterSpace,
    known: list[ChannelParams],
) -> list[Candidate]:
    scored: list[Candidate] = []
    for i, params in enumerate(population):
        pred, unc = surrogate.predict(params, fine_fidelity)
        scored.append(
            Candidate(
                code=f"C{i:03d}",
                params=params,
                predicted_mismatch=profile_mismatch(target_profile, pred),
                uncertainty=float(unc),
                novelty=space.novelty(params, known),
            )
        )
    return scored


def top_candidates(scored: list[Candidate], n: int = 8) -> list[Candidate]:
    if not scored:
        return []
    unc = np.asarray([c.uncertainty for c in scored], dtype=float)
    nov = np.asarray([c.novelty for c in scored], dtype=float)
    mm = np.asarray([c.predicted_mismatch for c in scored], dtype=float)
    u_scale = np.ptp(unc) or 1.0
    n_scale = np.ptp(nov) or 1.0
    m_scale = np.ptp(mm) or 1.0
    utility = -((mm - mm.min()) / m_scale) + 0.45 * ((unc - unc.min()) / u_scale) + 0.20 * ((nov - nov.min()) / n_scale)
    order = np.argsort(-utility)
    return [scored[int(i)] for i in order[: int(n)]]


def closest_result(params: ChannelParams, results: list[SimulationResult], space: ParameterSpace) -> SimulationResult | None:
    if not results:
        return None
    x = space.normalize(params)
    return min(results, key=lambda r: float(np.linalg.norm(x - space.normalize(r.params))))
