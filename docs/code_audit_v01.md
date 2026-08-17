# Project audit and corrective redesign

The first prototype demonstrated the basic idea but mixed installation concerns and did not test enough of the real runtime. v0.3 restructures the project around explicit, independently verifiable components.

## Scientific/algorithmic corrections

1. Pipeline evolution means staged information/fidelity growth, **not mutation/crossover operators**.
2. The LLM cannot invent continuous CFD parameters. It chooses from a small validated option set.
3. `D` has an explicit semantic meaning: a promising point needs a more accurate simulation before the whole stage is escalated.
4. Stage transitions use mismatch, uncertainty and fidelity-specific evidence, with force budgets as a safety mechanism.
5. The analytical Poiseuille solution is validation-only and never surrogate training data.
6. The surrogate is warm-started as the simulation population grows and includes fidelity as an input.
7. `STOP` remains gated by an actual fine-fidelity simulation.

## Runtime/infrastructure corrections

1. Windows demo installation is Docker-first; it no longer requires a Python environment before a notebook can run.
2. Demo and developer installation are documented separately.
3. `.cmd` launchers invoke internal PowerShell scripts with process-local execution-policy bypass, avoiding `Activate.ps1` problems.
4. Developer setup never activates `.venv`; it calls `.venv\\Scripts\\python.exe` explicitly.
5. Docker Compose provides PostgreSQL health checks and persistent database/model-cache volumes.
6. A fast Docker integration config exercises FD simulation + surrogate + LLM + PostgreSQL together.
7. OpenFOAM is isolated in its own Ubuntu 24.04/v14 image.
8. A real OpenFOAM smoke script runs CFD and compares the sampled result with the isolated analytical reference before the full OpenFOAM campaign.
9. OpenFOAM case directories are recreated per experiment so stale time/post-processing files cannot masquerade as fresh results.
10. PostgreSQL stores campaign history as well as simulations and planner decisions; resume continues from the last saved planner iteration.

## Verification boundary

The Python/finite-difference side is covered by automated tests and a complete local campaign. Docker/OpenFOAM are additionally checked by scripts designed to execute on the target Docker runtime; a machine without a Docker daemon cannot build or execute those images.
