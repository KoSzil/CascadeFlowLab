# PostgreSQL persistence

The Docker service uses PostgreSQL 16 and creates the schema automatically on first connection.

## `runs`

Stores the resolved campaign configuration keyed by `run_id`.

## `simulations`

One row per unique `(run_id, parameter pair, fidelity)`:

- iteration,
- `H`, `Δp_kin`,
- fidelity level,
- `nx`, `ny`, residual tolerance and relative cost,
- backend/convergence,
- sampled `y` and velocity arrays as JSONB,
- target mismatch,
- OpenFOAM case path,
- backend metadata.

This table is the persistent surrogate training population.

## `planner_decisions`

One row per campaign iteration:

- selected option,
- complete selected safe option payload,
- rationale,
- raw tiny-LLM samples,
- fallback status,
- improvement-per-cost reward.

## `campaign_history`

Stores the time series used for convergence plots and resume:

- stage,
- simulation count,
- best surrogate mismatch,
- best observed mismatch,
- mean uncertainty,
- selected option/fidelity,
- reward.

## Resume

`--resume` loads the simulation population and campaign history from PostgreSQL, restores/updates the surrogate, and continues after the last stored planner iteration.

A portable `population.json` snapshot is also written after every new simulation. The CLI can export a PostgreSQL population explicitly with `cascadeflow export-population`.
