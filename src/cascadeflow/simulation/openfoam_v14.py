from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import numpy as np

from cascadeflow.domain.types import ChannelParams, FidelitySpec, SimulationResult


_HEADER = r'''/*--------------------------------*- C++ -*----------------------------------*\
| =========                 |                                                 |
| \\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
|  \\    /   O peration     | Version:  14                                    |
|   \\  /    A nd           | Website:  https://openfoam.org                   |
|    \\/     M anipulation  |                                                 |
\*---------------------------------------------------------------------------*/
'''


def _foam_file(cls: str, obj: str, location: str) -> str:
    return _HEADER + f'''FoamFile
{{
    format      ascii;
    class       {cls};
    location    "{location}";
    object      {obj};
}}
// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //
'''


class OpenFOAMV14ChannelBackend:
    """OpenFOAM Foundation v14 adapter for a small 2-D laminar channel case.

    The backend deliberately exposes the complete numerical loop:

    * parameterised ``blockMesh`` geometry,
    * pressure-driven incompressible laminar flow,
    * staged mesh/tolerance fidelity,
    * sampled velocity profile returned through the common SimulationResult API.

    Every call recreates its case directory.  This is important in an automated
    experiment campaign because stale OpenFOAM time directories or
    ``postProcessing`` data must never be mistaken for a new simulation result.
    """

    name = "openfoam_v14"

    def __init__(
        self,
        *,
        nu: float,
        length_m: float,
        sample_y: np.ndarray,
        cases_root: str | Path,
        sample_x_fraction: float = 0.75,
        thickness_m: float = 0.001,
        execute: bool = True,
    ):
        self.nu = float(nu)
        self.length_m = float(length_m)
        self.sample_y = np.asarray(sample_y, dtype=float)
        self.cases_root = Path(cases_root)
        self.sample_x_fraction = float(sample_x_fraction)
        self.thickness_m = float(thickness_m)
        self.execute = bool(execute)

        if self.nu <= 0:
            raise ValueError("nu must be positive")
        if self.length_m <= 0:
            raise ValueError("length_m must be positive")
        if not 0.0 < self.sample_x_fraction < 1.0:
            raise ValueError("sample_x_fraction must lie strictly between 0 and 1")
        if self.thickness_m <= 0:
            raise ValueError("thickness_m must be positive")
        if self.sample_y.ndim != 1 or len(self.sample_y) == 0:
            raise ValueError("sample_y must be a non-empty one-dimensional array")
        if np.any(self.sample_y < 0):
            raise ValueError("sample_y cannot contain negative coordinates")

    @staticmethod
    def available() -> bool:
        return shutil.which("foamRun") is not None and shutil.which("blockMesh") is not None

    @staticmethod
    def environment_details() -> dict[str, str | None]:
        """Small diagnostic used by the CLI and smoke scripts."""
        return {
            "blockMesh": shutil.which("blockMesh"),
            "checkMesh": shutil.which("checkMesh"),
            "foamRun": shutil.which("foamRun"),
            "foamPostProcess": shutil.which("foamPostProcess"),
        }

    def _case_name(self, params: ChannelParams, fidelity: FidelitySpec) -> str:
        # Integer encodings avoid path characters that are awkward on Windows-mounted volumes.
        h_um = int(round(params.height_m * 1e6))
        dp_nano = int(round(params.pressure_drop_kin * 1e9))
        return f"H{h_um}_dp{dp_nano}_{fidelity.name}"

    def prepare_case(self, params: ChannelParams, fidelity: FidelitySpec) -> Path:
        if params.height_m <= 0 or params.pressure_drop_kin <= 0:
            raise ValueError("channel height and pressure drop must be positive")
        if np.max(self.sample_y) >= params.height_m:
            raise ValueError("sample_y must be strictly inside the channel for every experiment")

        case = self.cases_root / self._case_name(params, fidelity)
        if case.exists():
            shutil.rmtree(case)
        for sub in ("0", "constant", "system"):
            (case / sub).mkdir(parents=True, exist_ok=True)

        L = self.length_m
        H = params.height_m
        T = self.thickness_m
        nx = max(int(fidelity.nx), 8)
        ny = max(int(fidelity.ny), 4)
        sample_x = self.sample_x_fraction * L
        z_mid = 0.5 * T
        dp = params.pressure_drop_kin
        tol = float(fidelity.residual_tolerance)

        (case / "system" / "blockMeshDict").write_text(
            _foam_file("dictionary", "blockMeshDict", "system") + f'''
scale 1;
vertices
(
    (0 0 0) ({L} 0 0) ({L} {H} 0) (0 {H} 0)
    (0 0 {T}) ({L} 0 {T}) ({L} {H} {T}) (0 {H} {T})
);
blocks
(
    hex (0 1 2 3 4 5 6 7) ({nx} {ny} 1) simpleGrading (1 1 1)
);
edges ();
boundary
(
    inlet
    {{
        type patch;
        faces ((0 4 7 3));
    }}
    outlet
    {{
        type patch;
        faces ((1 2 6 5));
    }}
    lowerWall
    {{
        type wall;
        faces ((0 1 5 4));
    }}
    upperWall
    {{
        type wall;
        faces ((3 7 6 2));
    }}
    frontAndBack
    {{
        type empty;
        faces ((0 3 2 1) (4 5 6 7));
    }}
);
mergePatchPairs ();
''',
            encoding="utf-8",
        )

        (case / "0" / "U").write_text(
            _foam_file("volVectorField", "U", "0") + '''
dimensions      [0 1 -1 0 0 0 0];
internalField   uniform (0 0 0);
boundaryField
{
    inlet        { type zeroGradient; }
    outlet       { type zeroGradient; }
    lowerWall    { type noSlip; }
    upperWall    { type noSlip; }
    frontAndBack { type empty; }
}
''',
            encoding="utf-8",
        )

        # p in incompressibleFluid is kinematic pressure [m^2/s^2].
        (case / "0" / "p").write_text(
            _foam_file("volScalarField", "p", "0") + f'''
dimensions      [0 2 -2 0 0 0 0];
internalField   uniform 0;
boundaryField
{{
    inlet        {{ type fixedValue; value uniform {dp}; }}
    outlet       {{ type fixedValue; value uniform 0; }}
    lowerWall    {{ type zeroGradient; }}
    upperWall    {{ type zeroGradient; }}
    frontAndBack {{ type empty; }}
}}
''',
            encoding="utf-8",
        )

        (case / "constant" / "physicalProperties").write_text(
            _foam_file("dictionary", "physicalProperties", "constant") + f'''
viscosityModel constant;
rho 1;
nu {self.nu};
''',
            encoding="utf-8",
        )
        (case / "constant" / "momentumTransport").write_text(
            _foam_file("dictionary", "momentumTransport", "constant") + '''
simulationType laminar;
''',
            encoding="utf-8",
        )

        # OpenFOAM v14 modular solver: `foamRun` loads incompressibleFluid.
        (case / "system" / "controlDict").write_text(
            _foam_file("dictionary", "controlDict", "system") + '''
solver          incompressibleFluid;
startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         1500;
deltaT          1;
writeControl    timeStep;
writeInterval   250;
purgeWrite      2;
writeFormat     ascii;
writePrecision  10;
writeCompression off;
timeFormat      general;
timePrecision   6;
runTimeModifiable true;
functions
{
    #includeFunc graphUniform
}
''',
            encoding="utf-8",
        )

        # Kept intentionally close to the Foundation v14 incompressibleFluid tutorials.
        (case / "system" / "fvSchemes").write_text(
            _foam_file("dictionary", "fvSchemes", "system") + '''
ddtSchemes
{
    default steadyState;
}
gradSchemes
{
    default Gauss linear;
}
divSchemes
{
    default none;
    div(phi,U) bounded Gauss linearUpwind grad(U);
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
}
laplacianSchemes
{
    default Gauss linear corrected;
}
interpolationSchemes
{
    default linear;
}
snGradSchemes
{
    default corrected;
}
''',
            encoding="utf-8",
        )

        (case / "system" / "fvSolution").write_text(
            _foam_file("dictionary", "fvSolution", "system") + f'''
solvers
{{
    p
    {{
        solver GAMG;
        tolerance {tol};
        relTol 0.05;
        smoother GaussSeidel;
    }}
    U
    {{
        solver smoothSolver;
        smoother GaussSeidel;
        nSweeps 2;
        tolerance {min(tol, 1e-7)};
        relTol 0.05;
    }}
}}
SIMPLE
{{
    nNonOrthogonalCorrectors 0;
    residualControl
    {{
        p {tol};
        U {tol};
    }}
}}
relaxationFactors
{{
    fields
    {{
        p 0.3;
    }}
    equations
    {{
        U 0.7;
    }}
}}
''',
            encoding="utf-8",
        )

        # A named dictionary lets both #includeFunc and an explicit postProcess
        # call use the same sampling definition.
        (case / "system" / "graphUniform").write_text(
            _foam_file("dictionary", "graphUniform", "system") + f'''
start           ({sample_x} 0 {z_mid});
end             ({sample_x} {H} {z_mid});
nPoints         {max(80, 3 * ny)};
fields          (U p);
axis            y;
#includeEtc "caseDicts/postProcessing/graphs/graphUniform.cfg"
''',
            encoding="utf-8",
        )
        return case

    def _run_command(self, command: list[str], case: Path, log_name: str) -> None:
        with open(case / log_name, "w", encoding="utf-8") as log:
            completed = subprocess.run(
                command,
                cwd=case,
                stdout=log,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
        if completed.returncode != 0:
            tail = ""
            try:
                lines = (case / log_name).read_text(encoding="utf-8", errors="ignore").splitlines()
                tail = "\n" + "\n".join(lines[-20:])
            except OSError:
                pass
            raise RuntimeError(
                f"OpenFOAM command failed ({completed.returncode}): {' '.join(command)}; "
                f"see {case / log_name}{tail}"
            )

    @staticmethod
    def _latest_profile_file(case: Path) -> Path:
        root = case / "postProcessing" / "graphUniform"
        candidates: list[Path] = []
        for pattern in ("*/line_U.xy", "*/*_U.xy", "*/*U*.xy", "*/*.xy"):
            candidates.extend(root.glob(pattern))
        # Deduplicate while preserving Path objects.
        files = list(dict.fromkeys(p for p in candidates if p.is_file()))
        if not files:
            raise FileNotFoundError(f"No sampled .xy velocity profile found under {root}")

        def time_key(path: Path) -> tuple[float, str]:
            try:
                time_value = float(path.parent.name)
            except ValueError:
                time_value = -1.0
            # Prefer a filename explicitly containing U for equal time.
            return time_value, "U" in path.name

        return max(files, key=time_key)

    @staticmethod
    def _parse_profile(path: Path) -> tuple[np.ndarray, np.ndarray]:
        rows: list[list[float]] = []
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.replace("(", " ").replace(")", " ").split()
            try:
                nums = [float(v) for v in parts]
            except ValueError:
                continue
            # graphUniform with axis y and field U normally yields
            # y Ux Uy Uz.  The first two numerical columns are sufficient.
            if len(nums) >= 2:
                rows.append(nums)
        if not rows:
            raise ValueError(f"Could not parse sampled profile: {path}")
        arr = np.asarray(rows, dtype=float)
        y = arr[:, 0]
        ux = arr[:, 1]
        order = np.argsort(y)
        y = y[order]
        ux = ux[order]
        if len(np.unique(y)) < 2:
            raise ValueError(f"Sample profile contains too few unique y coordinates: {path}")
        return y, ux

    def simulate(self, params: ChannelParams, fidelity: FidelitySpec) -> SimulationResult:
        case = self.prepare_case(params, fidelity)
        if not self.execute:
            raise RuntimeError("OpenFOAM backend is in prepare-only mode; set execute=true to run simulations")
        if not self.available():
            raise RuntimeError("OpenFOAM v14 commands foamRun/blockMesh were not found in PATH")

        self._run_command(["blockMesh"], case, "log.blockMesh")
        if shutil.which("checkMesh") is not None:
            self._run_command(["checkMesh"], case, "log.checkMesh")
        self._run_command(["foamRun"], case, "log.foamRun")

        # graphUniform is configured as a function object.  On installations
        # where no output was emitted during the steady run, explicitly invoke
        # postProcess at the latest time as a robust fallback.
        try:
            profile_file = self._latest_profile_file(case)
        except FileNotFoundError:
            if shutil.which("foamPostProcess") is None:
                raise
            self._run_command(
                ["foamPostProcess", "-solver", "incompressibleFluid", "-latestTime"],
                case,
                "log.foamPostProcess",
            )
            profile_file = self._latest_profile_file(case)

        y, ux = self._parse_profile(profile_file)
        if self.sample_y.min() < y.min() - 1e-12 or self.sample_y.max() > y.max() + 1e-12:
            raise RuntimeError(
                f"OpenFOAM sampled line [{y.min()}, {y.max()}] does not cover requested probes "
                f"[{self.sample_y.min()}, {self.sample_y.max()}]"
            )
        sampled = np.interp(self.sample_y, y, ux)
        return SimulationResult(
            params=params,
            fidelity=fidelity,
            sample_y=self.sample_y.copy(),
            velocity=sampled,
            backend=self.name,
            converged=True,
            case_path=str(case),
            metadata={
                "profile_file": str(profile_file),
                "nx": int(fidelity.nx),
                "ny": int(fidelity.ny),
                "sample_x_fraction": self.sample_x_fraction,
            },
        )
