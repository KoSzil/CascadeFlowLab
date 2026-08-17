# Staged architecture

The campaign evolves through three information/fidelity stages. Stage changes are **not evolutionary operators**; they change how simulation budget is spent.

## Explore

- full parameter bounds,
- primarily coarse simulation,
- broad candidate population,
- surrogate acts as a cheap triage/interpolation model,
- option `D` may request an isolated medium-fidelity confirmation early when a promising coarse point exists.

## Focus

- bounds contract around the current surrogate best,
- medium simulation becomes routine,
- uncertainty near promising candidates matters more,
- coarse observations are retained in the multi-fidelity training set,
- option `D` may request an isolated fine confirmation early.

## Validate

- parameter region is narrow,
- fine simulation becomes the normal authority,
- `STOP` is impossible until a fine simulation itself meets the target tolerance.

## Evidence-aware stage controller

The controller uses:

- total simulation calls,
- calls at each fidelity,
- best surrogate mismatch,
- best observed simulator mismatch,
- mean surrogate uncertainty,
- minimum evidence requirements,
- force-escalation budgets.

This avoids two failure modes: escalating to expensive CFD before the surrogate has useful information, and remaining at cheap fidelity forever when the surrogate is inaccurate.

## LLM boundary

The LLM does not generate geometry or solver commands. It sees compressed campaign state plus a finite safe action set and chooses `A/B/C/D/STOP`. Numerical code owns bounds, duplicate prevention, fidelity definitions, simulation execution and the stop gate.
