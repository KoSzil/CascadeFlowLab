# CascadeFlowLab — Developer installation (Windows)

Use this path when you want to edit/debug the Python package locally while keeping infrastructure reproducible in Docker.

## Architecture of the developer environment

```text
Windows host
├── .venv/                         local Python development environment
├── source/tests/notebooks         edited directly
└── Docker Desktop
    ├── PostgreSQL 16              persistent experiment database
    └── OpenFOAM 14 container      real CFD runtime
```

The setup **never activates** `.venv`, so it does not depend on `Activate.ps1` and does not require changing PowerShell execution policy.

## 0. Prerequisites

Install and start:

1. **Python >3.11** with the Windows `py` launcher,
2. **Docker Desktop** with Docker Compose v2.

Verify in PowerShell:

```powershell
py --version
docker version
docker compose version
```

`docker version` must show a working Docker server/engine, not only the client.

## 1. Enter the repository

```powershell
cd E:\U\R\OpenFOAM\CascadeFlowLab
```

## 2. One-command developer setup

```powershell
.\INSTALL_DEVELOPER.cmd
```

The launcher avoids the local PowerShell script-policy problem. The setup performs:

1. creation of `.venv`,
2. installation of `requirements-dev.txt`,
3. editable installation of CascadeFlowLab,
4. Jupyter kernel registration,
5. PostgreSQL Docker startup + health check,
6. tiny LLM load,
7. runtime doctor + tests + integration smoke,
8. OpenFOAM Docker image build + real CFD smoke test.

For a completely fresh Python environment:

```powershell
.\scripts\windows\setup_developer.cmd -RecreateVenv
```

To intentionally skip the large OpenFOAM image during a Python-only development iteration:

```powershell
.\scripts\windows\setup_developer.cmd -SkipOpenFOAM
```

## 3. Never activate the environment

Use the interpreter explicitly:

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m cascadeflow.cli run --config configs/demo_fd.yaml
```

This is deliberate. Do **not** run:

```text
.\.venv\Scripts\Activate.ps1
```

## 4. Local PostgreSQL-backed run

The Docker database is mapped to the host. In a fresh PowerShell session set:

```powershell
$env:CASCADEFLOW_DATABASE_URL = "postgresql://cascadeflow:cascadeflow@localhost:5432/cascadeflow"
```

Then:

```powershell
.\.venv\Scripts\python.exe -m cascadeflow.cli doctor `
  --config configs/demo_postgres_llm.yaml --database --llm

.\.venv\Scripts\python.exe -m cascadeflow.cli run `
  --config configs/demo_postgres_llm.yaml
```

## 5. Jupyter for local development

```powershell
.\.venv\Scripts\python.exe -m jupyter lab
```

Select the registered kernel:

```text
Python (CascadeFlowLab dev)
```

The notebooks themselves do not create environments.

## 6. OpenFOAM development/runtime

OpenFOAM remains containerized so Windows development does not depend on a native OpenFOAM/WSL setup.

Build and test it:

```powershell
.\scripts\windows\run_openfoam_demo.cmd
```

The generated OpenFOAM cases are mounted back into the repository under `outputs/`, so they can be inspected from Windows after the container exits.

## 7. Code-quality loop

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check src tests scripts
.\.venv\Scripts\python.exe -m compileall -q src
```

## 8. Database save/resume/export

Resume:

```powershell
.\.venv\Scripts\python.exe -m cascadeflow.cli run `
  --config configs/demo_postgres_llm.yaml --resume
```

Export:

```powershell
.\.venv\Scripts\python.exe -m cascadeflow.cli export-population `
  --config configs/demo_postgres_llm.yaml `
  --run-id channel_postgres_llm `
  --output outputs/exported_population.json
```

## 9. Stop Docker services

```powershell
.\scripts\windows\stop_services.cmd
```
