# CascadeFlowLab — Demo installation (Windows, Docker-first)

This is the **recommended first installation**. It avoids the Windows Python/PowerShell activation problem entirely.

## What this path installs/runs

Docker provides the complete demo environment:

- PostgreSQL 16 database,
- Python 3.11,
- PyTorch surrogate,
- `HuggingFaceTB/SmolLM2-135M-Instruct`,
- JupyterLab,
- the finite-difference fluid simulator used for the fast end-to-end demo.

A second Docker image provides **OpenFOAM Foundation v14** for the real CFD backend.

You do **not** need a local Python installation, a virtual environment, `Activate.ps1`, WSL, or a native OpenFOAM installation for the demo path.

## 0. Required before running the project

Install **Docker Desktop for Windows**, start it, and wait until the Docker engine is running.

Then open PowerShell and verify:

```powershell
docker version
docker compose version
```

Both commands must complete successfully. If `docker version` cannot contact the server/engine, start Docker Desktop before continuing.

## 1. Enter the project directory

Example:

```powershell
cd E:\U\R\OpenFOAM\CascadeFlowLab
```

Confirm that these files exist:

```powershell
Get-Item .\docker-compose.yml
Get-Item .\INSTALL_DEMO.cmd
```

## 2. Build and verify the complete fast demo stack

Run:

```powershell
.\INSTALL_DEMO.cmd
```

The `.cmd` launcher deliberately invokes the internal PowerShell script with process-level `ExecutionPolicy Bypass`. It does **not** modify your Windows execution policy.

The installer performs these checks in order:

1. Docker CLI + Docker engine + Compose,
2. PostgreSQL container startup and health check,
3. demo image build,
4. tiny LLM download/load,
5. PostgreSQL + LLM runtime doctor,
6. fast integration campaign using **FD simulator + surrogate + LLM + PostgreSQL**.

The setup is successful only after all six steps pass.

## 3. Run the full fast demo

```powershell
.\scripts\windows\run_demo.cmd
```

This executes `configs/demo.yaml` and produces:

```text
outputs/channel_demo/
├── config_resolved.yaml
├── population.json
├── history.csv
├── surrogate.pt
├── planner/
├── search_population.png
├── profile_comparison.png
├── convergence.png
└── decision_reward.png
```

The population and planner history are also stored in PostgreSQL.

## 4. Start the notebook environment

```powershell
.\scripts\windows\start_notebook.cmd
```

Then open:

```text
http://localhost:8888/lab/tree/notebooks/1_demo_environment_check.ipynb
```

and then:

```text
http://localhost:8888/lab/tree/notebooks/2_demo_parameters_and_visualizations.ipynb
```

Jupyter runs **inside the same Docker environment** as the demo. There is no local venv/kernel bootstrap step.

## 5. Run the real OpenFOAM v14 path

The first build is larger because it installs OpenFOAM in a separate Ubuntu image.

```powershell
.\scripts\windows\run_openfoam_demo.cmd
```

Before the campaign starts, the script requires all of these to pass inside the container:

1. PostgreSQL connectivity,
2. tiny LLM load,
3. `blockMesh` and `foamRun` availability,
4. a real OpenFOAM channel smoke simulation,
5. comparison of that CFD profile with the isolated analytical validation reference.

Only then does it start the staged OpenFOAM campaign in `configs/openfoam_v14.yaml`.

## 6. Stop services

```powershell
.\scripts\windows\stop_services.cmd
```

PostgreSQL data and the Hugging Face model cache are Docker named volumes and therefore survive ordinary container restarts.

## Useful direct Docker commands

Check container state:

```powershell
docker compose ps
```

Database logs:

```powershell
docker compose logs db
```

Demo runtime doctor:

```powershell
docker compose --profile demo run --rm --no-deps demo `
  cascadeflow doctor --config configs/demo.yaml --database --llm
```

Resume the saved PostgreSQL campaign:

```powershell
docker compose --profile demo run --rm --no-deps demo `
  cascadeflow run --config configs/demo.yaml --resume
```

Export the database population to JSON:

```powershell
docker compose --profile demo run --rm --no-deps demo `
  cascadeflow export-population `
  --config configs/demo.yaml `
  --run-id channel_demo `
  --output outputs/channel_demo/exported_population.json
```

## If port 5432 or 8888 is already used

Create a `.env` file in the project root, for example:

```text
CASCADEFLOW_DB_PORT=55432
CASCADEFLOW_JUPYTER_PORT=8890
```

The Docker containers still communicate internally on PostgreSQL port 5432; only the host-facing ports change.
