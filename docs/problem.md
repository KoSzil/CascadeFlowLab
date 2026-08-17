# Problem choice

## Why plane-Poiseuille calibration

The project needs to be small enough to understand in one sitting but still show the simulation/AI workflow clearly. Plane-Poiseuille flow gives:

- a real fluid PDE setting,
- a two-parameter inverse/calibration problem,
- a closed-form reference for independent validation,
- an OpenFOAM case that can be generated from a few numbers,
- an obvious simulation-fidelity axis (mesh + convergence tolerance),
- a clean path to a harder geometry later.

The two searched variables are channel height and kinematic pressure drop. Probe locations are fixed in physical coordinates, rather than normalized by height; this avoids collapsing the observations to a single `Δp * H²` scale factor.

The synthetic analytical target is a testing convenience. The controller never receives the hidden parameter values. It receives only the target probe profile, exactly as it would receive measured sensor data in a calibration task.
