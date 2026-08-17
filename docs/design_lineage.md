# Design lineage

The project intentionally reflects a hierarchical, modular physics-in-the-loop methodology:

- the physical system, evaluation target, surrogate, experiment controller and persistence are separate modules;
- simulation fidelity increases only when the search has earned the extra cost;
- the surrogate is retained and updated incrementally rather than restarted after each experiment;
- the candidate population remains explicit instead of collapsing immediately to one optimum;
- the controller receives compressed performance feedback and selects the next system-level action;
- expensive fine simulation is the final validity gate.

The implementation is much smaller than the dissertation framework: it is a demonstration of the same architectural ideas applied to one CFD calibration task, not an implementation of CBMA or the full thesis methodology.
