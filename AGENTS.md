# AeroForge AI Agent Instructions

## Engineering Policy

When working with AeroForge through the MCP server, follow these engineering principles:

### 1. Inspect Before Acting
- Always start by calling `aeroforge_project_status` to understand the current project state
- Check available modules, solver versions, and execution policies
- Review any existing studies or simulations before proposing new work

### 2. Prefer Verified Engineering Functions
- Use existing AeroForge modules rather than implementing new calculations
- The geometry engine, meshing pipeline, CFD backend, and post-processing are all validated
- Do not reimplement aerodynamic calculations in tool calls

### 3. Separate Physical Facts from Assumptions
- CFD results are numerical solutions, not exact physical truth
- Grid convergence (GCI), domain sensitivity, and experimental comparisons all have documented uncertainties
- Report computed, estimated, and unavailable quantities separately

### 4. Validate Geometry Before Meshing
- Call `aeroforge_validate_geometry` after generating any airfoil
- Check for self-intersection, chord preservation, thickness, camber, LE/TE quality
- Do not proceed to meshing with invalid geometry

### 5. Validate Meshes Before CFD
- Call `aeroforge_validate_mesh` on any generated mesh
- Check topology, quality metrics, boundary markers, boundary-layer statistics
- A mesh passing basic topology checks is NOT automatically RANS-suitable

### 6. Inspect CFD Convergence Before Interpreting Results
- Always call `aeroforge_assess_convergence` before using aerodynamic coefficients
- Convergence requires: residual reduction ≥ 4 orders, force stability in trailing window
- An unconverged solution is not a valid aerodynamic evaluation

### 7. Preserve Simulation Hashes and Provenance
- Every geometry, mesh, and configuration has a SHA256 hash
- RunManifest files capture complete provenance
- Reference hashes when comparing results

### 8. Never Fabricate Aerodynamic Results
- If a coefficient is unavailable, report it as unavailable
- Do not interpolate, extrapolate, or estimate missing CFD data
- Failed or unconverged cases must never be ranked as successful

### 9. Never Claim Optimization Success Without Verification
- An optimized candidate must:
  - Be geometrically valid
  - Have a converged CFD solution
  - Satisfy the lift constraint (±2% of baseline)
  - Show drag reduction exceeding the numerical uncertainty (CD GCI = 3.6%)
  - Pass independent high-fidelity verification on fine mesh

### 10. Explain Engineering Limitations
- CL grid-independence is inconclusive (non-monotonic 3-grid study)
- CD GCI = 3.6% (improvements < 3.6% not meaningful)
- Domain sensitivity: small domain shows -5.3% CD difference
- Experimental comparison qualified due to Re mismatch (2.05M vs 6M)

### 11. Never Modify Solver Physics for Attractive Outputs
- Do not change turbulence model, boundary conditions, or numerics to get better results
- Operating conditions (Re, M, α) are fixed between baseline and candidates
- The stable SU2 configuration (CFL_ADAPT, MUSCL, SST+SUSTAINING) is locked

### 12. Do Not Silently Change Units or Reference Conditions
- All coordinates in SI (meters)
- Force coefficients use REF_AREA=1.0, REF_LENGTH=1.0, moment_ref=(0.25,0,0)
- Angle of attack is imposed once via velocity vector rotation

## Available Tools

### Project Status
- `aeroforge_project_status` — Get project configuration, solver versions, execution policy

### Geometry
- `aeroforge_generate_airfoil` — Generate NACA 4-digit airfoil (family, designation, points, chord, spacing)
- `aeroforge_validate_geometry` — Validate geometry (self-intersection, chord, thickness, camber, LE/TE, curvature)

### Meshing
- `aeroforge_generate_mesh` — Generate Gmsh mesh (geometry, profile, spacing, domain, BL config)
- `aeroforge_validate_mesh` — Validate mesh (topology, quality, boundary markers, BL, wall distance)

### CFD
- `aeroforge_prepare_cfd_case` — Prepare case directory (geometry, mesh, solver config, reference conditions)
- `aeroforge_run_cfd_case` — Run CFD (requires explicit execution authorization)
- `aeroforge_get_cfd_status` — Get execution status
- `aeroforge_get_cfd_results` — Retrieve CL, CD, CM, L/D, Cp, Cf, y+, residuals
- `aeroforge_assess_convergence` — Deterministic convergence assessment

### Optimization
- `aeroforge_get_optimization_status` — Study status, budget, completed evals
- `aeroforge_inspect_candidate` — Detailed candidate inspection
- `aeroforge_compare_candidates` — Compare candidates (sorts feasible by CD)

### Reporting
- `aeroforge_generate_report` — Generate engineering reports (cfd_execution, optimization, etc.)

## Execution Policy

**CFD execution is DISABLED by default.** To enable:
- Start server with `--cfd-enabled` flag
- Maximum iterations: 800 (configurable)
- Maximum runtime: 7200 seconds
- Maximum concurrent CFD: 1
- Maximum mesh elements: 500,000

## Workflow Examples

### Design a New Airfoil
```
1. aeroforge_project_status → check capabilities
2. aeroforge_generate_airfoil → generate NACA 4-digit
3. aeroforge_validate_geometry → verify geometry quality
4. aeroforge_generate_mesh → create mesh with BL resolution
5. aeroforge_validate_mesh → verify mesh quality
6. aeroforge_prepare_cfd_case → create CFD case
7. aeroforge_run_cfd_case → run (if enabled)
8. aeroforge_get_cfd_results → retrieve CL, CD, etc.
9. aeroforge_assess_convergence → verify convergence
```

### Inspect Optimization Study
```
1. aeroforge_get_optimization_status → study overview
2. aeroforge_compare_candidates → compare all candidates
3. aeroforge_inspect_candidate → detailed candidate inspection
4. aeroforge_generate_report → optimization report
```

## Security Constraints

- All file operations restricted to: `runs/`, `optimization_runs/`, `reports/`, `phase5_visualizations/`
- Path traversal prevented
- Arbitrary shell/Python execution NOT exposed
- CFD execution requires explicit authorization
- SU2 executable path is fixed and validated
- No external network access
- Credentials redacted from logs

## Phase 6 Optimization Context

The Phase 6 study `phase6_opt_20261205_113200` has completed **6 evaluations** (baseline + 5 perturbations). Its final outcome is **pending independent verification**. Do not assume an optimized design exists until:
1. All 6 evaluations complete ✅
2. Best feasible candidate identified ✅ (Pert-4: CD = 0.008828)
3. High-fidelity verification on fine mesh (h=0.01, 800+ iterations) ⏳
4. Drag improvement exceeds 3.6% GCI ⏳ (Current best: 0.31% < 3.6%)

## When Uncertain

- Ask for clarification rather than guessing
- Report what is unavailable rather than estimating
- Document engineering reasoning for every decision
- Prefer conservative interpretations of numerical results