# Solver Convergence

## Overview

Convergence assessment in AeroForge Phase 4 is based on more than residual
reduction alone. A converged run requires all of:

1. Residuals below tolerance (continuity, x-momentum, y-momentum,
   turbulence if applicable)
2. Lift and drag coefficient stability over a configurable iteration window
3. Mass conservation (inlet/outlet imbalance below tolerance)
4. Absence of non-finite (NaN/Inf) values

## Convergence Check

`check_convergence()` (`cfd/fluent/monitors.py`) assesses convergence using:

| Parameter | Default | Description |
|-----------|---------|-------------|
| tolerance | 1e-4 | Residual convergence tolerance |
| force_stability_window | 50 | Iterations for force stability |
| force_stability_tol | 0.01 | Relative force tolerance |

## Run States

A CFD case progresses through these states:

```
CREATED → MESH_IMPORTED → MESH_VALIDATED → CONFIGURED → INITIALIZED → RUNNING
                                              ↓
                                    CONVERGED ← NOT_CONVERGED ← FAILED
                                              ↓
                                         COMPLETED
```

A failed or unconverged simulation is never reported as successful. If the
solution does not converge, the case/data checkpoint is preserved and a
NOT_CONVERGED report is produced.

## Solver Controls (Initial Baseline)

| Setting | Value |
|---------|-------|
| Solver | Pressure-based |
| Formulation | Steady |
| Dimensionality | 2D |
| Coupling | SIMPLE |
| Gradient | Least-squares cell-based |
| Pressure | Second-order |
| Momentum | Second-order upwind |
| Turbulence | Second-order upwind |
| Max iterations | 500 |
| Residual tolerance | 1e-4 |

## Honest Convergence

Convergence standards are never lowered to force a passing result. Residual
reduction alone is insufficient; force coefficients must stabilize and mass
must be conserved.
