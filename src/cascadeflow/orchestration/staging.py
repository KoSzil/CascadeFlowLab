from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StageMetrics:
    simulation_calls: int
    coarse_calls: int
    medium_calls: int
    fine_calls: int
    best_predicted_mismatch: float
    best_observed_mismatch: float
    mean_uncertainty: float


class StageController:
    """Evidence-aware coarse -> medium -> fine progression.

    Minimum call counts prevent premature escalation; performance/uncertainty
    thresholds allow escalation when the surrogate has learned enough; force
    call counts prevent a bad surrogate from trapping the campaign forever.
    """

    def __init__(self, cfg: dict):
        self.cfg = cfg

    def choose(self, metrics: StageMetrics) -> tuple[str, str]:
        c = self.cfg

        min_explore = int(c.get("min_explore_calls", 6))
        force_focus = int(c.get("force_focus_calls", 8))
        focus_mismatch = float(c.get("focus_trigger_mismatch", 0.25))

        min_focus = int(c.get("min_focus_calls", 3))
        force_validate = int(c.get("force_validate_calls", 12))
        validate_mismatch = float(c.get("validate_trigger_mismatch", 0.08))
        validate_uncertainty = float(c.get("validate_trigger_uncertainty", 0.02))

        if metrics.simulation_calls < min_explore:
            return "explore", f"collect at least {min_explore} coarse/broad observations"

        focus_ready = (
            metrics.best_predicted_mismatch <= focus_mismatch
            or metrics.best_observed_mismatch <= focus_mismatch
            or metrics.simulation_calls >= force_focus
        )
        if not focus_ready:
            return "explore", "surrogate/observed mismatch is still too large for focused spending"

        if metrics.medium_calls < min_focus and metrics.simulation_calls < force_validate:
            return "focus", f"collect at least {min_focus} medium-fidelity observations before routine fine validation"

        validate_ready = (
            metrics.best_predicted_mismatch <= validate_mismatch
            and metrics.mean_uncertainty <= validate_uncertainty
        ) or metrics.simulation_calls >= force_validate

        if validate_ready:
            return "validate", "surrogate is sufficiently focused/confident, or the force-validation budget was reached"

        return "focus", "continue medium-fidelity identification until mismatch/uncertainty justify fine validation"
