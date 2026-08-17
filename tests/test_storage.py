import numpy as np

from cascadeflow.domain.types import ChannelParams, FidelitySpec, SimulationResult, PlannerOption, PlannerDecision
from cascadeflow.storage.memory import MemoryStore
from cascadeflow.storage.snapshot import save_population, load_population


def test_memory_store_save_load_population_and_reward():
    store = MemoryStore()
    store.init()
    store.save_run("x", {"a": 1})
    f = FidelitySpec("coarse", 0, 10, 5, 1e-4, 1.0)
    r = SimulationResult(ChannelParams(0.01, 0.004), f, np.array([0.001]), np.array([0.02]), "fd")
    store.save_simulation("x", 0, r, 0.5)
    assert len(store.load_simulations("x")) == 1
    o = PlannerOption("A", "simulate", r.params, f, 1.0, "test")
    d = PlannerDecision("A", o, "test", [], True)
    store.save_decision("x", 1, d, reward=0.25)
    assert store.load_recent_rewards("x") == [0.25]
    store.reset_run("x")
    assert store.load_simulations("x") == []


def test_portable_population_roundtrip(tmp_path):
    f = FidelitySpec("fine", 2, 20, 10, 1e-8, 9.0)
    r = SimulationResult(ChannelParams(0.012, 0.005), f, np.array([0.001, 0.002]), np.array([0.01, 0.02]), "fd")
    path = tmp_path / "population.json"
    save_population([r], path)
    loaded = load_population(path)
    assert len(loaded) == 1
    assert loaded[0].params == r.params
    assert np.allclose(loaded[0].velocity, r.velocity)



def test_memory_store_history_and_resume_iteration():
    from cascadeflow.domain.types import HistoryRow

    store = MemoryStore()
    store.init()
    store.save_run("r", {})
    row = HistoryRow(1, "explore", 6, 0.2, 0.3, 0.1, "A", "coarse", 0.05)
    store.save_history("r", row)
    assert store.load_history("r") == [row]

    f = FidelitySpec("coarse", 0, 10, 5, 1e-4, 1.0)
    o = PlannerOption("A", "simulate", ChannelParams(0.01, 0.004), f, 1.0, "test")
    d = PlannerDecision("A", o, "test", [], False)
    store.save_decision("r", 3, d, reward=0.1)
    assert store.last_iteration("r") == 3
