import numpy as np

from cascadeflow.domain.types import ChannelParams, FidelitySpec
from cascadeflow.simulation.openfoam_v14 import OpenFOAMV14ChannelBackend


def test_openfoam_v14_case_generation(tmp_path):
    backend = OpenFOAMV14ChannelBackend(
        nu=1e-5,
        length_m=0.2,
        sample_y=np.array([0.001, 0.004, 0.008]),
        cases_root=tmp_path,
        execute=False,
    )
    f = FidelitySpec("coarse", 0, 24, 6, 1e-4, 1.0)
    p = ChannelParams(0.012, 0.005)
    case = backend.prepare_case(p, f)
    control = (case / "system" / "controlDict").read_text()
    mesh = (case / "system" / "blockMeshDict").read_text()
    pressure = (case / "0" / "p").read_text()
    assert "solver          incompressibleFluid;" in control
    assert "(24 6 1)" in mesh
    assert "faces ((0 4 7 3));" in mesh  # inlet outward normal
    assert "faces ((1 2 6 5));" in mesh  # outlet outward normal
    assert "value uniform 0.005" in pressure
    assert (case / "system" / "graphUniform").exists()



def test_openfoam_case_recreation_removes_stale_outputs(tmp_path):
    backend = OpenFOAMV14ChannelBackend(
        nu=1e-5,
        length_m=0.2,
        sample_y=np.array([0.001, 0.004, 0.008]),
        cases_root=tmp_path,
        execute=False,
    )
    f = FidelitySpec("coarse", 0, 24, 6, 1e-4, 1.0)
    p = ChannelParams(0.012, 0.005)
    case = backend.prepare_case(p, f)
    stale = case / "postProcessing" / "graphUniform" / "999" / "line_U.xy"
    stale.parent.mkdir(parents=True)
    stale.write_text("0 999 0 0\n")
    backend.prepare_case(p, f)
    assert not stale.exists()
