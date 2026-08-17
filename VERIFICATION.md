# Verification status

## Executed in the build environment

The following checks were executed on the final v0.3 source tree:

- Python test suite: **13 passed**.
- `compileall` for `src/`, `scripts/` and `tests/`.
- Python syntax parsing of every code cell in both notebooks.
- YAML parsing/static service checks for all configs and `docker-compose.yml`.
- Full deterministic staged campaign using the finite-difference simulator.

The full deterministic campaign demonstrated:

```text
explore → focus → validate → STOP
```

with 13 simulator calls, including medium and fine fidelity, and a best observed relative target mismatch below 0.03.

## Runtime checks built into the project

The final Windows setup scripts do more than install packages:

- `INSTALL_DEMO.cmd` checks Docker, waits for PostgreSQL health, builds the demo image, loads the tiny LLM, checks the database/LLM, and runs an FD + surrogate + LLM + PostgreSQL integration smoke campaign.
- `run_openfoam_demo.cmd` builds the OpenFOAM image, checks database/LLM/OpenFOAM commands, runs one real OpenFOAM CFD case, compares its sampled profile with the isolated analytical validation reference, and only then runs the staged OpenFOAM campaign.
- `INSTALL_DEVELOPER.cmd` creates a local `.venv` without activation, runs the test suite and integration smoke, and by default also builds/tests the OpenFOAM Docker runtime.

## Environment limitation of this artifact build

The environment used to assemble this ZIP does not provide a Docker daemon or PowerShell runtime. Therefore the Docker images and Windows `.ps1/.cmd` launchers could not be executed here. They are deliberately designed to fail fast on the target Windows machine if Docker, PostgreSQL, the tiny LLM, or OpenFOAM is not actually ready.

This distinction is important: the Python/FD path is execution-verified here; Docker/PostgreSQL/OpenFOAM have target-runtime self-tests included in the project rather than being claimed as executed in an environment where those runtimes are absent.
