# CFD Results

## Overview

`extract_results()` (`cfd/fluent/results.py`) extracts aerodynamic quantities
from a converged Fluent session:

- Lift force, drag force, pitching moment
- Lift coefficient (Cl), drag coefficient (Cd), moment coefficient (Cm)
- Surface pressure and pressure-coefficient distribution
- Residual history, force-monitor history
- Iteration count, runtime

## Coefficient Calculation

Coefficients use dynamic pressure q = ½·ρ·V² and reference area Aref = chord ×
unit span:

- Cl = Lift / (q · Aref)
- Cd = Drag / (q · Aref)
- Cm = Moment / (q · Aref · chord)

## Force/Drag Directions

For inlet velocity components Ux = V∞·cos(α), Uy = V∞·sin(α):

- Drag direction = (cos α, sin α)
- Lift direction = (-sin α, cos α)

Sign conventions are documented and applied consistently.

## Pressure Coefficient

Pressure coefficient is exported as CSV with normalized chordwise coordinates
(x/c vs Cp) using the airfoil wall zone.

## Output Files

| File | Description |
|------|-------------|
| `<run>.cas.h5` | Fluent case file |
| `<run>.dat.h5` | Fluent data file |
| `residual_history.csv` | Residual convergence history |
| `force_history.csv` | Lift/drag coefficient history |
| `pressure_coefficient.csv` | Surface pressure distribution |
| `cfd_report_<run>.md` | Engineering report |
| `manifest.json` | RunManifest reproducibility record |

## Limitation

Results extracted at Phase 4 represent an integration and initial aerodynamic
demonstration, not a validated aerodynamic prediction. Experimental validation
belongs to a future milestone.
