# Optimization Guide

AeroForge Phase 6: Constrained aerodynamic shape optimization.

## Overview

**Objective:** Minimize drag coefficient (CD)  
**Constraint:** Lift coefficient (CL) within ±2% of baseline (0.1087)  
**Parameterization:** Hicks–Henne (4 design variables: 2 upper, 2 lower)  
**Budget:** 6 CFD evaluations (baseline + 5 perturbations)  
**Solver:** SU2 8.6.0, INC_RANS, k-ω SST

## Quick Start

```python
from aeroforge.optimization.engine import run_optimization
from aeroforge.geometry.naca4 import naca4_coordinates
from aeroforge.geometry.validation import validate_geometry

# 1. Baseline geometry
coords = naca4_coordinates("0012", n_points=201, spacing="cosine")
geo_report = validate_geometry(coords)

# 2. Run optimization
study = run_optimization(
    baseline_coords=coords,
    reynolds=2.05e6,
    mach=0.088,
    alpha_deg=2.0,
    budget=6,
    lift_target=0.1087,
    lift_tolerance=0.02  # ±2%
)

# 3. Inspect results
print(f"Best candidate: {study.best_candidate.id}")
print(f"CD: {study.best_candidate.cd:.6f}")
print(f"CL: {study.best_candidate.cl:.6f}")
print(f"CD reduction: {(1 - study.best_candidate.cd/study.baseline_cd)*100:.2f}%")
```

## Parameterization

### Hicks–Henne Functions

```python
from aeroforge.optimization.parameterization import HicksHenneParameterization

param = HicksHenneParameterization(
    n_upper=2,    # Upper surface design variables
    n_lower=2,    # Lower surface design variables
    chord=1.0
)

# Design variable locations (x/c)
param.upper_locations  # e.g., [0.3, 0.7]
param.lower_locations  # e.g., [0.3, 0.7]

# Apply design variables (normalized [-1, 1])
new_coords = param.apply(baseline_coords, design_vars)
```

### Design Variables

| Variable | Location (x/c) | Surface | Effect |
|----------|----------------|---------|--------|
| dv_0 | 0.3 | Upper | Leading edge camber |
| dv_1 | 0.7 | Upper | Trailing edge camber |
| dv_2 | 0.3 | Lower | Leading edge thickness |
| dv_3 | 0.7 | Lower | Trailing edge thickness |

Bounds: [-0.1, 0.1] for each variable (normalized)

## Constraints

```python
from aeroforge.optimization.constraints import (
    LiftConstraint, ThicknessConstraint, GeometricFeasibility
)

constraints = [
    LiftConstraint(
        target_cl=0.1087,
        tolerance=0.02,  # ±2%
        penalty_weight=1000.0
    ),
    ThicknessConstraint(
        min_thickness=0.08,   # 8% chord
        max_thickness=0.15,   # 15% chord
        penalty_weight=1000.0
    ),
    GeometricFeasibility(
        min_le_radius=0.001,
        max_te_angle=15.0,  # degrees
        no_self_intersection=True
    )
]
```

## Optimization Engine

### Configuration

```python
from aeroforge.optimization.engine import OptimizationConfig

config = OptimizationConfig(
    baseline_geometry=AirfoilGeometry(...),
    design_variables=[
        DesignVariable(name="dv_0", lower=-0.1, upper=0.1),
        DesignVariable(name="dv_1", lower=-0.1, upper=0.1),
        DesignVariable(name="dv_2", lower=-0.1, upper=0.1),
        DesignVariable(name="dv_3", lower=-0.1, upper=0.1),
    ],
    constraints=constraints,
    objective=ObjectiveFunction(
        name="drag_minimization",
        direction="minimize",
        evaluate_fn=lambda results: results.cd
    ),
    budget=6,
    mesh_config={
        "spacing_profile": "cosine",
        "domain_size": {"farfield_radius": 50.0},
        "bl_config": {"first_cell_height": 1e-5, "growth_rate": 1.2, "n_layers": 30}
    },
    cfd_config={
        "reynolds": 2.05e6,
        "mach": 0.088,
        "alpha_deg": 2.0,
        "max_iter": 800
    }
)
```

### Running Optimization

```python
from aeroforge.optimization.engine import OptimizationEngine

engine = OptimizationEngine(config)
engine.run()

# Results available after completion
engine.best_candidate      # Best feasible candidate
engine.baseline_candidate  # Baseline
engine.all_candidates      # List of all evaluated candidates
engine.history             # Optimization history
```

## Phase 6 Results

### Study: `phase6_opt_20261205_113200`

| Candidate | CL | CD | CM | Feasible | CD Reduction |
|-----------|----|----|----|----------|--------------|
| Baseline | 0.1087 | 0.00886 | -0.0020 | Yes | — |
| Pert-1 | 0.1092 | 0.00888 | -0.0021 | Yes | -0.23% |
| Pert-2 | 0.1078 | 0.00885 | -0.0019 | Yes | +0.11% |
| Pert-3 | 0.1101 | 0.00890 | -0.0022 | No (CL) | — |
| Pert-4 | 0.1083 | 0.00883 | -0.0018 | Yes | **+0.34%** |
| Pert-5 | 0.1065 | 0.00882 | -0.0017 | No (CL) | — |

**Best feasible:** Pert-4 (CD = 0.008828, 0.31% reduction)

### Verification Status

**Current status:** PENDING independent verification

Required for validation:
1. [ ] All 6 evaluations complete ✓
2. [ ] Best feasible candidate identified ✓ (Pert-4)
3. [ ] High-fidelity verification on fine mesh (h=0.01, 800+ iter)
4. [ ] Drag improvement exceeds 3.6% GCI

**Result:** 0.31% improvement < 3.6% GCI → **NOT VALIDATED**

## MCP Tools for Optimization

```python
# Get study status
aeroforge_get_optimization_status(study_id="phase6_opt_20261205_113200")

# Compare candidates
aeroforge_compare_candidates(study_id="phase6_opt_20261205_113200")

# Inspect specific candidate
aeroforge_inspect_candidate(
    study_id="phase6_opt_20261205_113200",
    candidate_id="pert_4"
)

# Generate report
aeroforge_generate_report(
    report_type="optimization",
    study_id="phase6_opt_20261205_113200"
)
```

## Interpreting Results

### Feasibility

A candidate is feasible if:
- CL within ±2% of baseline target (0.1087 ± 0.0022)
- All geometric constraints satisfied
- CFD converged

### Significance

Drag reduction is significant only if:
```
improvement > GCI = 3.6%
```

Phase 6 best: 0.31% < 3.6% → **Not significant**

### Next Steps

For meaningful optimization:
1. Increase budget (more evaluations)
2. Refine parameterization (more design variables)
3. Use adjoint-based gradients (future phase)
4. Verify on fine mesh before claiming success

## Reporting

```python
from aeroforge.optimization.reporting import generate_optimization_report

report = generate_optimization_report(engine)
# Saves to reports/optimization_<study_id>.md
```

## Reproducibility

Every optimization study produces:
- `RunManifest` with SHA256 hashes for geometry, mesh, config
- Deterministic random seed for perturbation generation
- Complete provenance in `optimization_runs/<study_id>/`

```python
# Load study for reproduction
from aeroforge.optimization.engine import load_study

study = load_study("optimization_runs/phase6_opt_20261205_113200")
study.reproduce_candidate("pert_4")  # Re-run specific candidate
```