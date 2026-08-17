"""Run one real OpenFOAM case and compare it with the hidden analytical reference.

This is intentionally separate from the campaign.  Its job is to fail fast if the
container can install OpenFOAM but the generated v14 case itself is invalid.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np

from cascadeflow.config import load_config
from cascadeflow.domain.types import ChannelParams, FidelitySpec
from cascadeflow.planning.candidates import profile_mismatch
from cascadeflow.reference.poiseuille import poiseuille_profile
from cascadeflow.simulation.openfoam_v14 import OpenFOAMV14ChannelBackend


def fidelity_from(cfg: dict, name: str) -> FidelitySpec:
    f = cfg["fidelities"][name]
    return FidelitySpec(
        name=name,
        level=int(f["level"]),
        nx=int(f["nx"]),
        ny=int(f["ny"]),
        residual_tolerance=float(f["residual_tolerance"]),
        relative_cost=float(f["relative_cost"]),
    )


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    cfg = load_config(root / "configs" / "openfoam_v14.yaml")
    problem = cfg["problem"]
    target = cfg["target"]
    sim = cfg["simulation"]

    sample_y = np.asarray(problem["sample_y_m"], dtype=float)
    params = ChannelParams(
        height_m=float(target["height_m"]),
        pressure_drop_kin=float(target["pressure_drop_kin"]),
    )
    # Medium fidelity is still small, but checks that the staged mesh actually
    # produces a physically useful velocity profile rather than merely parsing.
    fidelity = fidelity_from(cfg, "medium")

    cases_root = root / "outputs" / "openfoam_smoke"
    if cases_root.exists():
        shutil.rmtree(cases_root)

    backend = OpenFOAMV14ChannelBackend(
        nu=float(problem["nu"]),
        length_m=float(problem["length_m"]),
        sample_y=sample_y,
        cases_root=cases_root,
        sample_x_fraction=float(sim.get("sample_x_fraction", 0.75)),
        thickness_m=float(sim.get("thickness_m", 0.001)),
        execute=True,
    )
    print("OpenFOAM commands:", backend.environment_details())
    result = backend.simulate(params, fidelity)

    reference = poiseuille_profile(
        params,
        sample_y,
        nu=float(problem["nu"]),
        length_m=float(problem["length_m"]),
    )
    mismatch = profile_mismatch(reference, result.velocity)
    print("OpenFOAM smoke case:", result.case_path)
    print("sample y [m]:", sample_y.tolist())
    print("reference Ux:", np.round(reference, 8).tolist())
    print("OpenFOAM Ux:", np.round(result.velocity, 8).tolist())
    print(f"relative profile mismatch: {mismatch:.6f}")

    # Loose enough for a smoke test, strict enough to catch wrong BCs, wrong
    # field parsing, stale postProcessing data, or a non-physical solution.
    if not np.all(np.isfinite(result.velocity)):
        raise SystemExit("FAIL: OpenFOAM returned non-finite velocity values")
    if np.max(result.velocity) <= 0:
        raise SystemExit("FAIL: OpenFOAM returned no positive streamwise flow")
    if mismatch >= 0.20:
        raise SystemExit(
            f"FAIL: OpenFOAM/reference mismatch {mismatch:.4f} >= 0.20. "
            "Inspect outputs/openfoam_smoke/*/log.*"
        )
    print("PASS: OpenFOAM v14 numerical smoke test")


if __name__ == "__main__":
    main()
