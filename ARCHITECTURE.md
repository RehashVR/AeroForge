# AeroForge System Architecture

## High-Level Modular Design

The AeroForge platform is organized into the following layered modules:

```
aeroforge/
├── core/                   # Core physics, units, configuration, reproducibility
├── geometry/               # Airfoil geometry engine (NACA 4-digit generator)
├── meshing/                # Gmsh mesh generation pipeline
├── cfd/                    # CFD backend abstraction
│   ├── su2/                # SU2 8.6.0 integration (primary)
│   └── fluent/             # ANSYS Fluent backend (optional)
├── physics/                # Reference quantities, boundary conditions
├── analysis/               # Post-processing, grid convergence, validation
├── optimization/           # Hicks–Henne parameterization, optimization engine
├── mcp/                    # MCP server for AI agent orchestration
└── utils/                  # Utilities, hashing, provenance
```

## Module Responsibilities

### 1. `core/`
- Physical constants and reference quantities
- Unit-aware dimensional analysis (pint-based)
- Configuration management
- Reproducibility tools (RunManifest, SHA256 hashing)

### 2. `geometry/`
- **NACA 4-digit airfoil generator** (cosine/uniform spacing, unit chord)
- Geometry import/export (SU2, CGNS, DAT formats)
- **Geometry validation**: chord preservation, thickness, camber, LE/TE quality, self-intersection
- No B-Rep or parameterization beyond NACA 4-digit

### 3. `meshing/`
- **Gmsh-based 2D mesh generation** around airfoils
- **Wall-resolved boundary layer inflation** (quadrilateral + hybrid triangular)
- Mesh quality metrics (angle, aspect ratio, skewness)
- **Mesh validation**: topology, boundary markers, BL statistics, wall distance

### 4. `cfd/su2/` **(Primary CFD Backend)**
- **SU2 8.6.0 Harrier** integration
- SU2B binary mesh export from Gmsh
- **INC_RANS solver** with k-ω SST turbulence (SUSTAINING variant)
- Solver configuration: CFL_ADAPT, MUSCL reconstruction, Venkatakrishnan limiter
- Case preparation, execution, monitoring
- Results extraction: CL, CD, CM, Cp, Cf, y+, residuals, force history

### 5. `cfd/fluent/` **(Optional CFD Backend)**
- ANSYS Fluent automation interface
- Mesh import and setup
- Boundary condition definition
- Solver control and execution
- Post-processing and result extraction

### 6. `physics/`
- **Reference quantities**: dynamic pressure, freestream vector, lift/drag directions
- **Boundary conditions**: farfield (Mach, α), wall (adiabatic no-slip)
- Single application of angle of attack via velocity vector rotation

### 7. `analysis/`
- **Surface post-processing**: Cp, Cf, y+ distributions
- **Grid convergence**: Richardson extrapolation, GCI (ASME V&V 20), observed order
- **Experimental validation**: NASA TMR Ladson/Gregory data with Re qualification
- Residual and force history parsing

### 8. `optimization/`
- **Hicks–Henne bump parameterization** (4 design variables default)
- **Geometric feasibility constraints**: LE radius, TE angle, thickness, no self-intersection
- **Lift constraint**: ±2% of baseline target
- **Modular optimization engine** with deterministic behavior
- Budget: 6 evaluations (Phase 6)

### 9. `mcp/`
- **MCP server** with stdio transport
- **14 engineering tools**: project status, geometry, mesh, CFD, optimization, reporting
- Security: restricted paths, no shell execution, CFD requires explicit authorization

### 10. `utils/`
- SHA256 hashing for provenance
- RunManifest for complete simulation records
- Logging and configuration utilities

## Data Flow

```
Airfoil Designation (e.g., "0012")
         ↓
NACA 4-digit Generator (geometry/)
         ↓
Geometry Validation (geometry/validation)
         ↓
Gmsh Mesh Generation (meshing/)
         ↓
Mesh Validation (meshing/validation)
         ↓
CFD Case Preparation (cfd/su2/)
         ↓
SU2 Execution (cfd/su2/runner) ──► CFD Results
         ↓
Post-Processing (analysis/postprocessing)
         ↓
Convergence Assessment (analysis/convergence)
         ↓
Experimental Comparison (analysis/experimental) ──► Validation Report
         ↓
Optimization Loop (optimization/) ──► Optimization Report
```

## Key API Design Principles

1. **SU2-first architecture**: Primary CFD backend is SU2 8.6.0; Fluent is optional
2. **Unit-aware**: All quantities carry units via pint; conversions automatic
3. **Reproducible**: Every step logs inputs, parameters, outputs with SHA256 hashes
4. **Modular**: Each component usable independently or in sequence
5. **Validated**: Geometry and mesh validation mandatory before CFD
6. **Conservative interpretation**: GCI-qualified results, Re-qualified experimental comparison

## Integration Points

- **SU2 8.6.0 Harrier** via SU2B binary mesh and `SU2_CFD` executable
- **Gmsh 4.15.2+** via Python package and `gmsh` executable
- **MCP SDK 2.3.0** for AI agent integration (stdio transport)
- **Python scientific stack**: numpy, pandas, pint, pytest
- **Standard data formats**: SU2 (.su2), CGNS (.cgns), DAT (.dat), JSON, CSV

## Configuration

### CFD Execution Policy (Locked)
- Solver: SU2 INC_RANS, k-ω SST (SUSTAINING)
- Numerics: CFL_ADAPT, MUSCL, Venkatakrishnan limiter
- Max iterations: 800
- Max runtime: 7200 seconds
- Max mesh elements: 500,000
- Concurrent CFD: 1
- **Disabled by default** — requires `--cfd-enabled` flag

### Reference Conditions (Fixed)
- Reference area: 1.0 m²
- Reference length: 1.0 m (chord)
- Moment reference: (0.25, 0, 0) — quarter-chord
- Angle of attack: Imposed once via velocity vector rotation
- Operating conditions: Fixed between baseline and candidates

## Verification & Validation Status

| Aspect | Status | Notes |
|--------|--------|-------|
| Geometry validation | ✅ Implemented | Chord, thickness, camber, LE/TE, curvature |
| Mesh validation | ✅ Implemented | Topology, quality, BL stats, wall distance |
| CFD convergence | ✅ Implemented | 4-order residual reduction, force stability |
| Grid convergence (CD) | ✅ GCI = 3.6% | Improvements < 3.6% not meaningful |
| Grid convergence (CL) | ⚠️ Inconclusive | Non-monotonic 3-grid study |
| Experimental comparison | ⚠️ Qualified | Re mismatch (2.05M vs 6M) |
| Optimization verification | ⏳ Pending | Phase 6 best: 0.31% < 3.6% GCI |

## Security Model

- File operations restricted to: `runs/`, `optimization_runs/`, `reports/`, `phase5_visualizations/`
- Path traversal prevention
- No arbitrary shell/Python execution exposed
- CFD execution requires explicit authorization
- SU2 executable path fixed and validated
- No external network access
- Credentials redacted from logs