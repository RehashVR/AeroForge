# AeroForge Changelog

## [1.0.2] - 2026-12-10

### Changed
- Bumped version from 1.0.1 to 1.0.2 to correct MCP version reporting defect
- MCP project-status handler now obtains version from `importlib.metadata.version("aeroforge")` with `pyproject.toml` fallback (no more stale hard-coded `0.1.0`)
- Publishing workflow build verification now compares installed version against `pyproject.toml` version (no hard-coded constant)

### Fixed
- MCP project-status reported `0.1.0` instead of actual distribution version (`1.0.1` in v1.0.1)
- Publish workflow contained hard-coded assertion `assert version('aeroforge') == '1.0.1'`

### Added
- Regression tests for MCP version consistency (`tests/test_mcp.py`):
  - MCP project-status version matches `importlib.metadata.version("aeroforge")`
  - MCP project-status does not return stale `0.1.0` constant
  - All 14 MCP tools remain registered
  - Tool schemas preserved
  - Project-status response structure preserved
  - Fallback version behavior for uninstalled source checkouts

## [1.0.1] - 2026-12-09

### Changed
- Bumped version from 1.0.0 to 1.0.1 for release-readiness corrections
- Fixed CI workflow: push/pull_request branches changed from `main` to `master`
- Scoped `id-token: write` permission to publishing jobs only in publish.yml
- Added tag version verification step to publish.yml before production publishing
- Fixed NACA 0012 demonstration: BL layers count corrected (20, not 30), variable scope fixes for `case_result` and mesh statistics
- Separated optional runtime dependencies: new `plot` extra (matplotlib) and `fluent` extra (PyFluent); `typing` extra retained for CI static analysis
- Plotting error messages now recommend `pip install aeroforge[plot]`
- Fixed package version verification in CI and publish workflows: uses `importlib.metadata.version("aeroforge")` instead of the non-existent `aeroforge.__version__`, with an assert that the installed version equals 1.0.1
- Added `twine check` and `sha256sum` artifact validation to CI Build Package and publish build jobs

### Fixed
- `AttributeError: module 'aeroforge' has no attribute '__version__'` during package version verification

## [1.0.0] - 2026-12-08

### Added
- Complete aerodynamic analysis platform (AeroForge v1.0.0)
- Airfoil geometry engine: NACA 4-digit generator with cosine/uniform spacing
- Geometric validation: self-intersection, chord, thickness, camber, LE/TE checks
- Gmsh meshing pipeline: wall-resolved boundary layer, hybrid quad/triangle meshes
- SU2 8.6.0 integration: SU2B binary mesh export, INC_RANS k-omega SST solver
- Aerodynamic post-processing: Cp, Cf, y+ distributions, residual and force history
- Grid convergence assessment: Richardson extrapolation, GCI, observed order
- Experimental validation: NASA TMR Ladson/Gregory data with provenance
- Phase 5: baseline NACA 0012 analysis at Re=2.05e6, M=0.088, alpha=2°
- Phase 6: constrained aerodynamic shape optimization (drag minimization)
  - Hicks–Henne parameterization (4 design variables)
  - Geometric feasibility constraints
  - Modular optimization engine with deterministic behavior
  - Six-evaluation campaign budget
- Phase 7: MCP server integration for AI agent orchestration
  - 14 MCP tools (project status, geometry, mesh, CFD, optimization, reporting)
  - Security controls: filesystem confinement, execution authorization, process limits
- Phase 8: Release engineering
  - Python packaging (wheel + source distribution)
  - Clean installation verification
  - End-to-end engineering workflow verification
  - Final release engineering report

### Changed
- Consolidated geometry module: unified `AirfoilGeometry` with new properties
  - `max_thickness_m`, `max_camber_m`, `max_thickness_camber_ratio`, `thickness_at_max`
- SU2 8.6.0 inlet boundary condition format (pre-v7 → v8.6.0 Inc. Velocity)
- SU2 quad element type mapping (type 10 → 9)
- `validate_airfoil_geometry()` now returns dict for test compatibility
- Fixed NACA 4-digit thickness parsing bug (d3/d4 → d3*10+d4 / 100.0)

### Fixed
- SU2 8.6.0 inlet boundary condition format (pre-v7 → v8.6.0 Inc. Velocity)
- SU2 quad element type mapping (type 10 → 9)
- MARKER_HEATFLUX units (flux not temperature)
- FREESTREAM_TURB* options added
- SU2B exporter quad element type mapping (type 10 → 9)
- `load_airfoil()` docstring fix (escaped `\"\"\"` → `"""`)
- `exporters.py` docstring fix (escaped `\"\"\"` → `\"\"\"`)
- `test_geometry.py` import fixes (`aeroforce` → `aeroforge`, `processing` module removed)
- NACA 4-digit thickness parsing (d3/d4 → `int(d3*10+d4)/100.0`)

### Known Limitations
- CL grid-independence study: non-monotonic (no GCI for CL)
- CD GCI = 3.6% (improvements < 3.6% not meaningful)
- Domain sensitivity: small domain ΔCD up to -5.3%
- Experimental comparison qualified due to Re mismatch (2.05M vs 6M)
- Phase 6 optimization improvement (0.31%) below CD GCI
- 2 pre-existing test collection errors (test_geometry.py, test_physics.py) — unrelated to v1.0.0

---

## [0.7.0] - 2026-12-05

### Added
- Phase 5 validation closure report
- Phase 6 optimization study (6-evaluation campaign)
- Phase 7 MCP server implementation
- Phase 8 release engineering

### Changed
- Phase 5 final validation closure
- Phase 6 optimization framework
- Phase 7 MCP server implementation

### Fixed
- SU2 8.6.0 inlet boundary condition format
- SU2 quad element type mapping
- MARKER_HEATFLUX units
- FREESTREAM_TURB* options

---

## [0.6.0] - 2026-12-04

### Added
- Phase 6 constrained aerodynamic shape optimization
- Hicks–Henne parameterization (4 design variables)
- Geometric feasibility constraints
- Modular optimization engine
- CFD evaluation integration

### Changed
- Phase 5 reference case (H_singlestage) updated

### Fixed
- SU2 inlet BC format
- Quad element type mapping
- MARKER_HEATFLUX units

---

## [0.5.0] - 2026-12-04

### Added
- Phase 5 aerodynamic analysis and validation
- Phase 5 reference case: NACA 0012 at Re=2.05e6, M=0.088, α=2°
- Experimental validation against NASA TMR data
- Mesh independence study (3-level + GCI)
- Domain sensitivity study
- Experimental comparison framework

### Changed
- Phase 4 CFD pipeline stabilization
- Phase 3 meshing improvements

---

## [0.4.0] - 2026-12-03

### Added
- SU2 CFD backend (INC_RANS, k-omega SST)
- SU2B binary mesh export
- Case preparation and execution
- Convergence assessment

### Changed
- Phase 3 meshing pipeline stabilization

---

## [0.3.0] - 2026-12-03

### Added
- Phase 3 hybrid mesh generation (Gmsh)
- Boundary layer inflation
- Mesh quality metrics
- Element type reconciliation

### Changed
- Phase 2 geometry engine enhancements

---

## [0.2.0] - 2026-12-02

### Added
- Phase 2 airfoil geometry engine
- NACA 4-digit generator
- Geometry validation
- Airfoil import/export (Selig, CSV, generic)

### Changed
- Phase 1 core framework stabilization

---

## [0.1.0] - 2026-12-01

### Added
- Phase 1 core engineering framework
- Units, constants, validation
- Reproducibility (RunManifest)
- Project charter and architecture

---

*All dates in ISO 8601 format. AeroForge follows semantic versioning (MAJOR.MINOR.PATCH).*
