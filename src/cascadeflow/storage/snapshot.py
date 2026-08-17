from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from cascadeflow.domain.types import ChannelParams, FidelitySpec, SimulationResult


def save_population(results: list[SimulationResult], path: str | Path) -> None:
    """Portable JSON backup of the current simulated solution population."""
    rows = []
    for r in results:
        rows.append({
            "params": r.params.to_dict(),
            "fidelity": r.fidelity.to_dict(),
            "backend": r.backend,
            "sample_y": r.sample_y.tolist(),
            "velocity": r.velocity.tolist(),
            "converged": r.converged,
            "case_path": r.case_path,
            "metadata": r.metadata or {},
        })
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, indent=2), encoding="utf-8")


def load_population(path: str | Path) -> list[SimulationResult]:
    """Load a portable population snapshot without requiring PostgreSQL."""
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    out: list[SimulationResult] = []
    for row in rows:
        p = row["params"]
        f = row["fidelity"]
        out.append(SimulationResult(
            params=ChannelParams(float(p["height_m"]), float(p["pressure_drop_kin"])),
            fidelity=FidelitySpec(
                str(f["name"]), int(f["level"]), int(f["nx"]), int(f["ny"]),
                float(f["residual_tolerance"]), float(f["relative_cost"]),
            ),
            sample_y=np.asarray(row["sample_y"], dtype=float),
            velocity=np.asarray(row["velocity"], dtype=float),
            backend=str(row["backend"]),
            converged=bool(row.get("converged", True)),
            case_path=str(row.get("case_path", "")),
            metadata=dict(row.get("metadata") or {}),
        ))
    return out
