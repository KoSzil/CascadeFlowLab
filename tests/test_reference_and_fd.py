import numpy as np

from cascadeflow.domain.types import ChannelParams, FidelitySpec
from cascadeflow.reference.poiseuille import poiseuille_profile
from cascadeflow.simulation.fd_channel import FiniteDifferenceChannelBackend


def fidelity(name, level, ny):
    return FidelitySpec(name, level, nx=10, ny=ny, residual_tolerance=1e-6, relative_cost=1.0)


def test_reference_boundaries_and_positive_profile():
    p = ChannelParams(0.012, 0.005)
    y = np.array([0.0, 0.003, 0.006, 0.012])
    u = poiseuille_profile(p, y, nu=1e-5, length_m=0.2)
    assert abs(u[0]) < 1e-14
    assert abs(u[-1]) < 1e-14
    assert u[2] > u[1] > 0


def test_fd_fidelity_approaches_reference():
    p = ChannelParams(0.0127, 0.0058)
    y = np.array([0.001, 0.0025, 0.004, 0.0065, 0.008])
    backend = FiniteDifferenceChannelBackend(nu=1e-5, length_m=0.2, sample_y=y)
    exact = poiseuille_profile(p, y, nu=1e-5, length_m=0.2)
    coarse = backend.simulate(p, fidelity("coarse", 0, 5)).velocity
    fine = backend.simulate(p, fidelity("fine", 2, 40)).velocity
    e0 = np.linalg.norm(coarse - exact)
    e1 = np.linalg.norm(fine - exact)
    assert e1 < e0
