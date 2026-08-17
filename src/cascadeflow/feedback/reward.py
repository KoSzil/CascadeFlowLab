from __future__ import annotations


def improvement_reward(previous_best: float, new_best: float, relative_cost: float) -> float:
    """Reinforcement-like scalar feedback; no policy network is trained online."""
    if not (previous_best < float("inf")):
        return 0.0
    improvement = max(0.0, float(previous_best) - float(new_best))
    return improvement / max(float(relative_cost), 1e-8)
