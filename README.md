# CascadeFlowLab v0.3

A small, explicit **AI-accelerated CFD experiment-design project** demonstrating the engineering loop: staged physics simulation, surrogate learning, automated experiment selection, LLM orchestration, PostgreSQL persistence, validation, and a real OpenFOAM backend.

The project is intentionally small enough to understand end-to-end.

## Start here on Windows

There are **two separate installation paths**.

### A. Demo installation — recommended first

Prerequisite: **Docker Desktop must already be installed, started, and healthy**.

```powershell
docker version
docker compose version
.\INSTALL_DEMO.cmd
```

No local Python/venv activation is used. See **[DEMO_INSTALLATION.md](DEMO_INSTALLATION.md)**.

Then:

```powershell
.\scripts\windows\run_demo.cmd
.\scripts\windows\start_notebook.cmd
```

For the real OpenFOAM solver:

```powershell
.\scripts\windows\run_openfoam_demo.cmd
```

### B. Developer installation

Uses a local `.venv` for editing/testing but Docker for PostgreSQL and OpenFOAM:

```powershell
.\INSTALL_DEVELOPER.cmd
```

The setup never runs `Activate.ps1`; it calls `.venv\Scripts\python.exe` directly. See **[DEVELOPER_INSTALLATION.md](DEVELOPER_INSTALLATION.md)**.

---

## The physical task

Identify two unknown parameters of steady laminar pressure-driven channel flow from sparse velocity measurements:

1. channel height `H`,
2. kinematic pressure drop `Δp_kin`.

For the demonstrator, the hidden real system is plane Poiseuille flow:

\[
u(y)=\frac{\Delta p_{kin}}{2\nu L}y(H-y).
\]

The analytical solution is isolated under `reference/`. It creates the synthetic target and validates the final result. **It is never used as surrogate training data.**

A real application would replace the analytical target with measured probe data.

## Why the surrogate is meaningful

The project does not pretend the surrogate is authoritative everywhere.

```text
far from target                                      near target
─────────────────────────────────────────────────────────────────>
broad / cheap                  focused              authoritative
coarse simulation   →       medium simulation   →   fine simulation
       │                        │                        │
       └──────── growing multi-fidelity surrogate ─────┘
```

The surrogate cheaply screens many `(H, Δp_kin)` candidates. Numerical simulation remains the source of training data and increasingly high-fidelity simulation becomes the authority near the result.

Here **evolution means staged growth of information, model state, search focus, and simulation fidelity**. It does not mean genetic mutation/crossover operators.

## What the tiny LLM does

The LLM is an experiment controller, **not a fluid solver**.

Numerical code creates valid, bounded options and the 135M model chooses only one code:

- `A` — current best candidate at the normal stage fidelity,
- `B` — reduce uncertainty near a promising candidate,
- `C` — preserve cheap global coverage,
- `D` — explicitly flag a promising point for a **more accurate simulation**,
- `STOP` — only offered after a fine simulation satisfies the target tolerance.

The controller receives recent improvement-per-cost feedback. This is a small reinforcement-like control signal; the project does not claim that the LLM itself is trained online with reinforcement learning.

## Closed-loop architecture

```text
Target velocity probes
        │
        ▼
Candidate population in (H, Δp_kin)
        │
        ▼
Multi-fidelity PyTorch surrogate
  prediction + uncertainty
        │
        ▼
Safe experiment options A/B/C/D/STOP
        │
        ▼
Tiny sampled LLM / deterministic controller
        │
        ▼
Stage-aware numerical simulation
  coarse → medium → fine
        │
        ├──────────────► PostgreSQL
        │                  simulations
        │                  mesh/fidelity
        │                  profiles
        │                  decisions
        │                  raw LLM samples
        │                  rewards/history
        ▼
Warm-start surrogate update
        │
        └──────────────────► next decision
```

## Simulation backends

### Fast finite-difference backend

`simulation/fd_channel.py` solves the same channel problem numerically and makes the complete architecture easy to test in seconds/minutes.

### OpenFOAM Foundation v14 backend

`simulation/openfoam_v14.py` generates a complete parameterized case per experiment:

- `blockMesh` geometry,
- `foamRun` + `incompressibleFluid`,
- laminar transport,
- kinematic pressure boundary conditions,
- stage-dependent mesh resolution and residual tolerance,
- `graphUniform` velocity sampling,
- clean case recreation to prevent stale outputs.

The Windows demo runs this in a dedicated Ubuntu/OpenFOAM Docker image.

## PostgreSQL persistence

The database stores:

- run configuration,
- `(H, Δp_kin)`,
- simulation iteration,
- fidelity level and mesh dimensions,
- convergence tolerance and relative cost,
- backend and OpenFOAM case path,
- sampled velocity profile,
- target mismatch,
- planner choice/rationale,
- raw LLM samples,
- fallback status,
- improvement-per-cost reward,
- campaign history.

Resume:

```powershell
docker compose --profile demo run --rm --no-deps demo `
  cascadeflow run --config configs/demo.yaml --resume
```

Portable JSON snapshots are also written to each output directory.

## Stage controller

Stage progression is evidence-aware rather than only iteration-count-based. It uses:

- number of simulations by fidelity,
- best surrogate mismatch,
- best observed simulation mismatch,
- mean surrogate uncertainty,
- minimum evidence requirements,
- force-escalation budgets.

This allows early escalation when evidence is strong while preventing the loop from remaining indefinitely at low fidelity.

## Repository structure

```text
CascadeFlowLab/
├── INSTALL_DEMO.cmd
├── INSTALL_DEVELOPER.cmd
├── DEMO_INSTALLATION.md
├── DEVELOPER_INSTALLATION.md
├── docker-compose.yml
├── docker/
│   ├── demo/               # Python/PyTorch/LLM/Jupyter image
│   └── openfoam14/         # Ubuntu 24.04 + OpenFOAM v14 image
├── configs/
│   ├── demo.yaml           # FD + LLM + PostgreSQL full demo
│   ├── demo_smoke.yaml     # fast all-feature Docker integration check
│   ├── demo_fd.yaml        # local deterministic/reference development
│   ├── demo_fd_llm.yaml
│   ├── demo_postgres_llm.yaml
│   ├── openfoam_v14.yaml   # real CFD + LLM + PostgreSQL
│   └── smoke.yaml          # minimal deterministic CI smoke
├── notebooks/
│   ├── 1_demo_environment_check.ipynb
│   └── 2_demo_parameters_and_visualizations.ipynb
├── scripts/
│   ├── preload_llm.py
│   ├── openfoam_smoke.py
│   └── windows/
├── src/cascadeflow/
│   ├── domain/
│   ├── reference/
│   ├── simulation/
│   ├── surrogate/
│   ├── planning/
│   ├── feedback/
│   ├── storage/
│   ├── evaluation/
│   └── orchestration/
└── tests/
```

## Notebooks

The notebooks are **not bootstrap installers**. That was the wrong architecture because Jupyter cannot create the environment required to run itself.

The demo path first runs:

```powershell
.\INSTALL_DEMO.cmd
.\scripts\windows\start_notebook.cmd
```

Then use:

1. `1_demo_environment_check.ipynb` — verifies imports, PostgreSQL and the tiny LLM inside the prepared Docker runtime.
2. `2_demo_parameters_and_visualizations.ipynb` — explains physical/search/fidelity parameters, runs a separate PostgreSQL/LLM campaign, and visualizes the simulated population, convergence, reward and decisions.

## Runtime self-checks

Fast Docker stack:

```powershell
.\INSTALL_DEMO.cmd
```

Local tests after developer install:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

OpenFOAM numerical smoke test:

```powershell
.\scripts\windows\run_openfoam_demo.cmd
```

The OpenFOAM script does not accept “commands exist” as sufficient: it runs a real CFD case and checks its sampled profile against the isolated analytical validation reference before starting the campaign.

## Outputs

```text
outputs/<run_id>/
├── config_resolved.yaml
├── surrogate.pt
├── population.json
├── history.csv
├── planner/
│   └── decision_XXX.json
├── search_population.png
├── profile_comparison.png
├── convergence.png
└── decision_reward.png
```

For OpenFOAM runs, parameterized case folders and solver logs are also retained beneath the run's OpenFOAM case directory.

## Scope

This is a compact research/portfolio demonstrator rather than a production CFD product. The simplification is intentional: every responsibility—physics reference, numerical simulation, surrogate, staged fidelity, LLM experiment control, database state, save/resume, validation, and visualization—is visible and replaceable through a small interface.
