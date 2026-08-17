# CascadeFlowLab — Continue a Run and Change Configuration

This guide separates **continuing the existing experiment** from **starting a new experiment**.

## 1. Continue the existing `channel_demo`

Use:

```text
configs/demo_continue.yaml
```

This file keeps the same:

- `run_id`,
- physical problem,
- hidden target,
- fidelity definitions,
- simulator backend,
- surrogate/planner setup.

It changes only the continuation budget:

```yaml
campaign:
  initial_cases: 5
  max_iterations: 24
  grid_points_per_dimension: 9
  stop_relative_mismatch: 0.01
```

The original demo used:

```yaml
max_iterations: 12
stop_relative_mismatch: 0.03
```

Your current fine-fidelity mismatch is approximately:

```text
0.0130
```

Therefore the old configuration correctly stops:

```text
0.0130 <= 0.0300
```

The continuation configuration continues because:

```text
0.0130 > 0.0100
```

### Run the continuation

First make sure PostgreSQL is running:

```text
docker compose up -d db
```

Then run this as **one line**. It works in both Windows Command Prompt and PowerShell:

```text
docker compose --profile demo run --rm --no-deps demo cascadeflow run --config configs/demo_continue.yaml --resume
```

`--resume` loads the existing PostgreSQL population, planner history, and saved surrogate checkpoint for `channel_demo`.

---

## 2. `max_iterations` is an absolute cap

`max_iterations: 24` does **not** mean "run 24 more iterations".

If the previous run has already reached iteration 12, then the continuation may run:

```text
iteration 13 ... 24
```

That is at most 12 additional planner iterations.

The initial seed simulations are separate from this planner-iteration count.

---

## 3. Keep the same `run_id` for continuation

Continuation must keep:

```yaml
run_id: channel_demo
```

because the saved database rows and output/checkpoint state belong to that ID.

Do not change the run ID when using:

```text
--resume
```

A different run ID is a new independent experiment.

---

## 4. Do not change the physical problem while resuming

For a scientifically consistent continuation, keep these sections unchanged:

```yaml
problem:
target:
fidelities:
simulation:
```

In particular, do not change during a resumed run:

- viscosity,
- channel length,
- parameter search bounds,
- probe positions,
- hidden target,
- coarse/medium/fine definitions,
- simulation backend.

The existing simulation population was generated under those settings.

For continuation, the safe parameters to change are mainly:

```yaml
campaign:
  max_iterations: ...
  stop_relative_mismatch: ...
```

You may also experiment with planner sampling settings, but the physical experiment should stay fixed.

---

## 5. Continue beyond 1% if required

If the run later reaches, for example:

```text
fine mismatch = 0.0082
```

then `stop_relative_mismatch: 0.01` will stop it.

To request an even stricter continuation, increase the absolute iteration cap and reduce the tolerance, for example:

```yaml
campaign:
  initial_cases: 5
  max_iterations: 36
  grid_points_per_dimension: 9
  stop_relative_mismatch: 0.005
```

Then use the same command:

```text
docker compose --profile demo run --rm --no-deps demo cascadeflow run --config configs/demo_continue.yaml --resume
```

Do not tighten the tolerance indefinitely. At some point solver discretization error, surrogate uncertainty, and the finite candidate grid can dominate further improvement.

---

# Start a New Experiment

If you want to change the hidden target or physical search space, use a **new `run_id`** and start without `--resume`.

Example:

```yaml
run_id: channel_demo_02

target:
  mode: analytic_demo
  height_m: 0.0115
  pressure_drop_kin: 0.0065
```

Run:

```text
.\scripts\windows\run_demo.cmd
```

or directly:

```text
docker compose --profile demo run --rm --no-deps demo cascadeflow run --config configs/demo.yaml
```

---

# Main Configuration Parameters

## Physical search space

```yaml
problem:
  nu: 1.0e-5
  length_m: 0.20

  height_bounds_m:
    - 0.009
    - 0.015

  pressure_drop_bounds_kin:
    - 0.002
    - 0.008
```

These define the candidate domain for channel height and kinematic pressure drop.

Changing these bounds creates a different search problem, so use a new `run_id`.

## Hidden demo target

```yaml
target:
  mode: analytic_demo
  height_m: 0.0127
  pressure_drop_kin: 0.0058
```

Changing the target also creates a new experiment.

## Simulation fidelities

```yaml
fidelities:
  coarse:
    level: 0
    nx: 24
    ny: 6
    residual_tolerance: 1.0e-4
    relative_cost: 1.0

  medium:
    level: 1
    nx: 48
    ny: 14
    residual_tolerance: 1.0e-6
    relative_cost: 4.0

  fine:
    level: 2
    nx: 96
    ny: 32
    residual_tolerance: 1.0e-8
    relative_cost: 12.0
```

The intended progression is:

```text
coarse exploration
        ↓
surrogate narrows the useful region
        ↓
medium simulation
        ↓
uncertainty / mismatch assessment
        ↓
fine simulation when extra accuracy is justified
```

For a new OpenFOAM experiment, these mesh settings can be changed. For an existing resumed population, keep them fixed.

## Campaign controls

Original demo:

```yaml
campaign:
  initial_cases: 5
  max_iterations: 12
  grid_points_per_dimension: 9
  stop_relative_mismatch: 0.03
```

Continuation:

```yaml
campaign:
  initial_cases: 5
  max_iterations: 24
  grid_points_per_dimension: 9
  stop_relative_mismatch: 0.01
```

The two continuation controls are:

- `max_iterations`: absolute upper planner-iteration number.
- `stop_relative_mismatch`: fine-fidelity mismatch below which no further simulation is required.

---

# Quick Commands

## Continue the current demo

```text
docker compose up -d db
docker compose --profile demo run --rm --no-deps demo cascadeflow run --config configs/demo_continue.yaml --resume
```

## Start a fresh demo

Change `run_id`, then:

```text
.\scripts\windows\run_demo.cmd
```

## Run the OpenFOAM demo

```text
.\scripts\windows\run_openfoam_demo.cmd
```

The same continuation rule applies to an OpenFOAM run: preserve its run ID and physical configuration, increase the absolute iteration budget, tighten the stopping tolerance if justified, and run the CLI with `--resume`.
