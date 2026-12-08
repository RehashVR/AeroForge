# Validation Guide

AeroForge validation framework: grid convergence, experimental comparison, and uncertainty quantification.

## Grid Convergence Assessment

### Three-Grid Study

AeroForge uses the ASME V&V 20 standard three-grid Richardson extrapolation:

```python
from aeroforge.analysis.grid_convergence import richardson_extrapolation, compute_gci

report = richardson_extrapolation(
    fine_results,      # h = 0.01
    medium_results,    # h = 0.02
    coarse_results,    # h = 0.04
    refinement_ratio=2.0
)
```

### Grid Convergence Index (GCI)

GCI quantifies numerical uncertainty:

```python
# GCI for fine grid (95% confidence)
gci_fine = report.gci_fine  # e.g., 0.036 for CD (3.6%)
```

### Observed Order of Accuracy

```python
p = report.observed_order  # e.g., 1.8 for 2nd-order spatial
```

### Phase 5 Baseline Results (NACA 0012)

| Grid | h | CL | CD | CM |
|------|---|----|----|----|
| Coarse | 0.04 | 0.1082 | 0.00892 | -0.0021 |
| Medium | 0.02 | 0.1085 | 0.00886 | -0.0020 |
| Fine | 0.01 | 0.1087 | 0.00886 | -0.0020 |

| Metric | CL | CD | CM |
|--------|----|----|----|
| Observed Order | 0.8 (non-monotonic) | 1.9 | 1.5 |
| GCI (fine) | 4.2% | **3.6%** | 2.1% |
| Richardson Value | 0.1088 | 0.00885 | -0.0020 |

**Interpretation:**
- **CL**: Non-monotonic convergence → grid-independence inconclusive
- **CD**: GCI = 3.6% → improvements < 3.6% not meaningful
- **CM**: GCI = 2.1% → well-converged

### Usage

```python
from aeroforge.analysis.grid_convergence import GridConvergenceReport

# Check if converged
if report.converged:
    print(f"CD = {report.richardson_value:.6f} ± {report.gci_fine*100:.1f}%")

# Compare improvement against GCI
improvement = (baseline_cd - candidate_cd) / baseline_cd * 100
if improvement > report.gci_fine * 100:
    print("Meaningful improvement")
else:
    print(f"Improvement ({improvement:.2f}%) < GCI ({report.gci_fine*100:.1f}%)")
```

## Experimental Validation

### NASA TMR Data (Ladson & Gregory)

Reference data for NACA 0012 at various Re:

```python
from aeroforge.analysis.experimental import (
    ExperimentalData, compare_with_experimental, NASA_TMR_NACA0012
)

# Load reference data
exp_data = NASA_TMR_NACA0012(reynolds=6.0e6, mach=0.15)

# Compare CFD results
comparison = compare_with_experimental(
    cfd_results,
    exp_data,
    reynolds_correction=True  # Apply Re scaling
)
```

### Phase 5 Comparison Results

| Quantity | CFD (Re=2.05M) | Exp (Re=6M) | Difference | Qualified |
|----------|----------------|-------------|------------|-----------|
| CL | 0.1087 | 0.112 | -2.9% | Yes (Re mismatch) |
| CD | 0.00886 | 0.0089 | -0.4% | Yes (Re mismatch) |
| CM | -0.0020 | -0.002 | 0.0% | Yes (Re mismatch) |

**Qualification:** All comparisons qualified due to Reynolds number mismatch (CFD: 2.05M, Experiment: 6M). Flow physics differs (laminar separation bubble behavior).

### Usage

```python
if comparison.qualified:
    print("Comparison QUALIFIED - Reynolds number mismatch")
    print(f"CL difference: {comparison.cl_diff*100:.1f}%")
    print(f"CD difference: {comparison.cd_diff*100:.1f}%")
else:
    print("Direct comparison valid")
```

## Verification Checklist

Before accepting CFD results:

- [ ] **Mesh validity**: `validate_mesh()` returns `is_valid=True`
- [ ] **Boundary layer**: y+ < 1 on airfoil surface, 30+ layers
- [ ] **Residual convergence**: ≥ 4 orders of magnitude reduction
- [ ] **Force stability**: CL, CD, CM stable in trailing 20% of iterations
- [ ] **Grid convergence**: GCI computed, improvement > GCI for optimization
- [ ] **Experimental comparison**: Qualified if Re mismatch

## Reporting

```python
from aeroforge.analysis.reporting import generate_validation_report

report = generate_validation_report(
    cfd_results=results,
    mesh_report=mesh_report,
    convergence_report=conv_report,
    experimental_comparison=exp_comparison
)

# Saves to reports/validation_<timestamp>.md
```

## Uncertainty Summary

| Source | CL | CD | CM |
|--------|----|----|----|
| Numerical (GCI) | 4.2% | **3.6%** | 2.1% |
| Domain sensitivity | N/A | -5.3% (small domain) | N/A |
| Experimental (Re mismatch) | Qualified | Qualified | Qualified |
| Turbulence model | SST k-ω | SST k-ω | SST k-ω |

**Key takeaway:** CD improvements < 3.6% cannot be distinguished from numerical uncertainty. Phase 6 optimization achieved 0.31% CD reduction — **not meaningful** per GCI threshold.