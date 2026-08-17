from cascadeflow.domain.space import ParameterSpace
from cascadeflow.domain.types import Candidate, ChannelParams, FidelitySpec, SimulationResult
from cascadeflow.planning.options import OptionBuilder
import numpy as np


def fidelities():
    return {
        "coarse": FidelitySpec("coarse", 0, 20, 6, 1e-4, 1.0),
        "medium": FidelitySpec("medium", 1, 40, 12, 1e-6, 4.0),
        "fine": FidelitySpec("fine", 2, 80, 24, 1e-8, 12.0),
    }


def test_stage_controls_fidelity_and_stop_requires_fine_match():
    space = ParameterSpace((0.009, 0.015), (0.002, 0.008))
    b = OptionBuilder(space, fidelities())
    c1 = Candidate("C1", ChannelParams(0.012, 0.005), 0.1, 0.02, 0.2)
    c2 = Candidate("C2", ChannelParams(0.014, 0.007), 0.2, 0.04, 0.8)
    opts = b.build(stage="explore", candidates=[c1, c2], all_scored=[c1, c2], results=[], best_observed_mismatch=0.1, best_fine_mismatch=float("inf"), stop_tolerance=0.03)
    assert all(o.fidelity is None or o.fidelity.name == "coarse" for o in opts)
    assert "STOP" not in {o.code for o in opts}

    fine = fidelities()["fine"]
    result = SimulationResult(c1.params, fine, np.array([0.001]), np.array([0.02]), "fd")
    opts2 = b.build(stage="validate", candidates=[c1, c2], all_scored=[c1, c2], results=[result], best_observed_mismatch=0.02, best_fine_mismatch=0.02, stop_tolerance=0.03)
    assert "STOP" in {o.code for o in opts2}



def test_option_d_means_fidelity_escalation_not_mutation():
    space = ParameterSpace((0.009, 0.015), (0.002, 0.008))
    fs = fidelities()
    b = OptionBuilder(space, fs)
    candidate = Candidate("C1", ChannelParams(0.012, 0.005), 0.06, 0.01, 0.2)
    coarse_result = SimulationResult(
        candidate.params,
        fs["coarse"],
        np.array([0.001]),
        np.array([0.02]),
        "fd",
    )
    opts = b.build(
        stage="explore",
        candidates=[candidate],
        all_scored=[candidate],
        results=[coarse_result],
        best_observed_mismatch=0.08,
        best_fine_mismatch=float("inf"),
        stop_tolerance=0.03,
    )
    d = next(o for o in opts if o.code == "D")
    assert d.params == candidate.params
    assert d.fidelity.name == "medium"
    assert "more accurate" in d.reason
