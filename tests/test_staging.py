from cascadeflow.orchestration.staging import StageController, StageMetrics


def metrics(**updates):
    base = dict(
        simulation_calls=5,
        coarse_calls=5,
        medium_calls=0,
        fine_calls=0,
        best_predicted_mismatch=0.5,
        best_observed_mismatch=0.5,
        mean_uncertainty=0.1,
    )
    base.update(updates)
    return StageMetrics(**base)


def test_stage_controller_uses_evidence_and_force_budgets():
    c = StageController({
        "min_explore_calls": 5,
        "force_focus_calls": 8,
        "focus_trigger_mismatch": 0.25,
        "min_focus_calls": 2,
        "force_validate_calls": 11,
        "validate_trigger_mismatch": 0.08,
        "validate_trigger_uncertainty": 0.02,
    })
    assert c.choose(metrics(simulation_calls=4))[0] == "explore"
    assert c.choose(metrics(simulation_calls=5, best_predicted_mismatch=0.2))[0] == "focus"
    # Once medium evidence exists, low mismatch + low uncertainty can trigger validation early.
    assert c.choose(metrics(
        simulation_calls=8,
        medium_calls=2,
        best_predicted_mismatch=0.05,
        best_observed_mismatch=0.06,
        mean_uncertainty=0.01,
    ))[0] == "validate"
    # Force budget eventually escalates even if the surrogate remains poor.
    assert c.choose(metrics(
        simulation_calls=11,
        medium_calls=2,
        best_predicted_mismatch=0.4,
        best_observed_mismatch=0.4,
        mean_uncertainty=0.2,
    ))[0] == "validate"
