# AeroForge v1.0.2 Release Report

**Date:** 2026-12-10  
**Project:** AeroForge  
**Release:** v1.0.2  
**Status:** RELEASE CANDIDATE — TestPyPI validation pending  
**Verified commit:** `ba45767d0e11e81a7822cd6f239367085d940c29`  
**Verified CI run:** `48547254689` — https://github.com/RehashVR/AeroForge/actions/runs/48547254689

> The historical v1.0.0 report (`AEROFORGE_V1_FINAL_RELEASE_REPORT.md`) and v1.0.1 report (`AEROFORGE_V1_0_1_RELEASE_REPORT.md`) are unchanged.

---

## 1. Release Overview

AeroForge v1.0.2 is a corrective release addressing a defect discovered in v1.0.1: the MCP project-status handler reported a stale hard-coded version `0.1.0` instead of the actual installed distribution version. Additionally, the publishing workflow contained a hard-coded version assertion for `1.0.1`.

**v1.0.1 history (recorded for traceability):**
- v1.0.1 was successfully uploaded to TestPyPI on 2026-12-10.
- Clean Python 3.12 virtual environment installation of the TestPyPI wheel passed all checks:
  - Mandatory dependencies installed.
  - `pip check` returned no broken requirements.
  - Major AeroForge modules imported successfully.
  - NACA 0012 geometry generation passed.
  - Geometry validation passed.
  - CSV and Selig exports passed.
  - All 14 MCP tools registered.
- **Defect discovered:** MCP project-status handler reported version `0.1.0` while distribution metadata reported `1.0.1`.

**v1.0.2 corrections:**
- MCP project-status handler now obtains version from authoritative distribution metadata via `importlib.metadata.version("aeroforge")`.
- Fallback to reading `pyproject.toml` when running from an uninstalled source checkout (honest "unknown" if neither available).
- Publishing workflow (`.github/workflows/publish.yml`) now compares installed version against `pyproject.toml` version instead of a hard-coded assertion.
- Project version updated to `1.0.2` in `pyproject.toml`.
- Regression tests added covering MCP version consistency and tool registration.

No engineering algorithms, aerodynamic equations, CFD assumptions, SU2 configurations, mesh algorithms, or optimization methods were changed.

Version `1.0.2` is declared in `pyproject.toml`. The existing `v1.0.0` tag and GitHub Release are preserved and unmodified. No `v1.0.2` tag has been created. No publication to TestPyPI or production PyPI has occurred.

---

## 2. Package Version and Verified Git Commit

| Item | Value |
|------|-------|
| Package version | 1.0.2 |
| Python requirement | >=3.12 |
| Verified Git commit | `ba45767d0e11e81a7822cd6f239367085d940c29` |
| Branch | master |
| Existing tag | v1.0.0 (preserved) |
| New tag | v1.0.2 (not yet created) |
| Build system | setuptools >= 68.0, wheel |
| Console entry point | aeroforge-mcp |
| External executables | SU2 8.6.0 Harrier, Gmsh 4.15.2+ |
| License | MIT |

Version metadata is consistent across `pyproject.toml`, README.md, CHANGELOG.md, and the installed distribution metadata (verified via `importlib.metadata.version("aeroforge") == "1.0.2"`).

---

## 3. Changes Since v1.0.1

| File | Change |
|------|--------|
| `src/aeroforge/mcp/server.py` | Fixed MCP project-status version reporting: uses `importlib.metadata.version("aeroforge")` with `pyproject.toml` fallback; added `_get_version_from_pyproject()` helper |
| `pyproject.toml` | Version bumped from 1.0.1 to 1.0.2 |
| `.github/workflows/publish.yml` | Build verification step now compares installed version against `pyproject.toml` version (no hard-coded constant) |
| `tests/test_mcp.py` | New regression test file: MCP version consistency, 14-tool registration, project-status structure, fallback behavior |

---

## 4. Main Engineering Capabilities

| Capability | Description |
|------------|-------------|
| Airfoil generation | NACA 4-digit, cosine clustering, unit chord |
| Geometry validation | Self-intersection, chord, thickness, camber, LE/TE, curvature |
| Mesh generation | Gmsh hybrid (structured BL + unstructured farfield), RANS profiles |
| Mesh validation | Topology, quality (minSICN), boundary markers, BL statistics, wall distance |
| CFD (SU2) | Steady/unsteady RANS SST, case preparation, execution, convergence assessment |
| CFD (Fluent) | Optional PyFluent backend (session, mesh, physics, solver, execution) |
| Post-processing | Surface extraction (Cp, Cf, y+), history parsing, convergence assessment |
| Grid convergence | 3-grid GCI, Richardson extrapolation, order of accuracy |
| Domain sensitivity | Small vs. large farfield comparison |
| Experimental comparison | Ladson NACA 0012 data at Re=6M, interpolation at matched α |
| Optimization | Hicks-Henne parameterization, geometric constraints, candidate management |
| MCP server | 14 tools exposing all capabilities via structured protocol |

---

## 5. Software Architecture Summary

| Layer | Modules |
|-------|---------|
| Core | `constants`, `units`, `validation`, `exceptions`, `reproducibility` |
| Geometry | `naca4`, `models`, `validation`, `importers`, `exporters` |
| Meshing | `backend_gmsh`, `domain`, `boundary_layer`, `rans_profile`, `config`, `quality`, `report`, `visualization` |
| CFD (SU2) | `config`, `case_run`, `backend`, `export_s2b`, `mesh_export` |
| CFD (Fluent) | `session`, `mesh_import`, `boundary_conditions`, `materials`, `physics_models`, `solver_setup`, `execution`, `monitors`, `reporting`, `results`, `exceptions` |
| Analysis | `forces`, `surface`, `history`, `convergence`, `metrics`, `experimental`, `grid_convergence`, `plots` |
| Optimization | `parameterization`, `constraints`, `evaluation`, `optimizer` |
| MCP | `server` (14 tools, stdio transport) |

---

## 6. Dependencies and Optional Extras

### Mandatory (always installed)
| Package | Minimum Version | Purpose |
|---------|----------------|---------|
| numpy | 1.26 | Numerical arrays |
| pandas | 2.0 | DataFrames for CFD history/results |
| pint | 0.21 | Unit-aware quantities |
| gmsh | 4.15 | Mesh generation |
| mcp | 2.3 | Model Context Protocol server |

### Optional extras (install with `pip install aeroforge[extra]`)
| Extra | Packages | Purpose |
|-------|----------|---------|
| `plot` | matplotlib>=3.5 | Engineering plots (Cp, Cf, y+, convergence, polars) |
| `fluent` | ansys-fluent-core>=0.40 | ANSYS Fluent CFD backend |
| `typing` | matplotlib, ansys-fluent-core | CI static type checking (ty) |
| `dev` | pytest, pytest-cov, ruff, ty | Development and testing |
| `docs` | (none) | Reserved for documentation build |

Matplotlib and PyFluent remain **non-mandatory** — not in `[project.dependencies]`. Modules that import them degrade gracefully with informative `RuntimeError` when the functionality is used without the optional dependency installed.

---

## 7. CI Results (GitHub Actions Run `48547254689`, commit `ba45767`)

All jobs passed:

| Job | Result |
|-----|--------|
| Lint & Type Check (ruff + ty) | Pass — 0 findings |
| Test Suite (Python 3.12) | Pass — 225 passed, 2 skipped |
| Test Suite (Python 3.13) | Pass — 225 passed, 2 skipped |
| Test Suite (Windows) | Pass — 225 passed, 2 skipped |
| Documentation Check | Pass — all required docs present |
| Build Package | Pass — wheel + sdist built, Twine verified, sha256sum recorded |

**CI Skipped tests (per platform):**

1. `test_cfd_e2e_fluent.py::test_end_to_end_fluent_cfd` — Reason: External ANSYS Fluent environment unavailable (license/executable not present in CI). CFD tests requiring Fluent/SU2 are disabled via `AEROFORGE_SKIP_CFD=1`.

2. `test_optional_dependencies.py::TestMatplotlibOptionalImport::test_plot_function_available_when_matplotlib_installed` — Reason: Optional Matplotlib dependency not installed in CI test matrix (matplotlib only available in lint/type-check job via `.[dev,typing]`, not in test jobs via `.[dev]`). This test verifies the positive path when matplotlib IS available.

**Build verification (CI):**
- pyproject.toml version: 1.0.2
- Installed wheel version: 1.0.2
- Wheel passed Twine verification ✅
- Source distribution passed Twine verification ✅
- Version match assertion passed ✅

No tests were weakened or removed.

---

## 8. Test Results

### CI test results (GitHub Actions Run `48547254689`, commit `ba45767`)

Each platform (Python 3.12, Python 3.13, Windows) reports:

**225 passed, 2 skipped, 0 failed.**

| Test File | Status (per platform) |
|-----------|----------------------|
| test_analysis.py | Passed |
| test_cfd_backend_mock.py | Passed |
| test_cfd_config.py | Passed |
| test_cfd_e2e_fluent.py | Skipped (Fluent env unavailable) |
| test_core.py | Passed |
| test_geometry.py | Passed |
| test_marker_validation.py | Passed |
| test_mcp.py | Passed |
| test_optimization.py | Passed |
| test_optional_dependencies.py | Passed (1 test skipped — matplotlib unavailable) |
| test_phase3_hybrid.py | Passed |
| test_physics.py | Passed |
| test_su2_config_format.py | Passed |

### Local test results (development environment)
**Complete test suite: 226 passed, 1 skipped, 0 failed.**

| Test File | Status |
|-----------|--------|
| test_analysis.py | Passed |
| test_cfd_backend_mock.py | Passed |
| test_cfd_config.py | Passed |
| test_cfd_e2e_fluent.py | Skipped |
| test_core.py | Passed |
| test_geometry.py | Passed |
| test_marker_validation.py | Passed |
| test_mcp.py | Passed (new) |
| test_optimization.py | Passed |
| test_optional_dependencies.py | Passed |
| test_phase3_hybrid.py | Passed |
| test_physics.py | Passed |
| test_su2_config_format.py | Passed |

**Local skipped test:** `test_cfd_e2e_fluent.py::test_end_to_end_fluent_cfd` — Reason: Mesh file not found (`C:\AeroForge\tests\..\naca0012_hybrid.bdf`). Pre-existing environmental issue; CFD tests requiring SU2 are disabled via `AEROFORGE_SKIP_CFD=1` in CI.

### Clean-environment installation test results (outside repository)
Fresh Python 3.12 virtual environment, installing the built wheel `aeroforge-1.0.2-py3-none-any.whl`:

| Check | Result |
|-------|--------|
| Mandatory dependencies installed | Pass |
| `pip check` | Pass — no broken requirements |
| Major module imports | Pass |
| NACA 0012 geometry generation | Pass — 100 points, chord 1.0 m |
| Geometry validation | Pass — `is_valid: True` |
| CSV export | Pass |
| Selig `.dat` export | Pass |
| MCP project-status version | Pass — reports `1.0.2` |
| MCP tool registration | Pass — 14 tools registered |

---

## 9. Build and Installation Verification

### Local build artifacts (commit `c2cab8b`, development environment)
`python -m build` produced both wheel and source distribution. Local artifact SHA256 hashes:

| Artifact | SHA256 | Source |
|----------|--------|--------|
| `aeroforge-1.0.2-py3-none-any.whl` | `6f643d145290b8635f51a5d77783a0985f93819d4c64f7b74c9930c106e08485` | Local build |
| `aeroforge-1.0.2.tar.gz` | `170dfee3ada35e92e38d905e9aba5d62b37fe630bf6e9eaabac6de8773e0c668` | Local build |

### CI build artifacts (GitHub Actions Run `48547254689`, commit `ba45767`)
The CI Build Package job produced wheel and source distribution artifacts. CI artifact SHA256 hashes recorded via `sha256sum` in the workflow:

| Artifact | SHA256 | Source |
|----------|--------|--------|
| `aeroforge-1.0.2-py3-none-any.whl` | `1fe7d7f4d2c811d749de351f9edaa14a19f8790c5f407cb8e18a70f7a5623dd5` | CI build |
| `aeroforge-1.0.2.tar.gz` | `735851bfd4d76236fb4d5397e7b5f96f67cc9819ce8a4b115351984ca0412ecd` | CI build |

CI artifact hashes have **not** been independently downloaded from the GitHub Actions artifact store and compared against the local build hashes above. No claim is made that CI artifacts are byte-identical to local build artifacts without that comparison.

### Verification
- `python -m twine check dist/*` passes for all local artifacts. ✅
- Wheel installs into a clean Python 3.12 virtual environment. ✅
- `import aeroforge` succeeds in clean environment. ✅
- `importlib.metadata.version("aeroforge")` returns `1.0.2`. ✅
- Optional dependency behavior: modules import without matplotlib/PyFluent; plotting functions raise informative `RuntimeError` without matplotlib. ✅
- MCP project-status reports `1.0.2` (not `0.1.0` or `1.0.1`). ✅
- All 14 MCP tools registered. ✅

`pip check` reports no broken requirements for the aeroforge package itself.

---

## 10. Known Engineering Limitations

Unchanged from v1.0.0/v1.0.1:

- Phase 6 optimization study outcome pending independent verification
- CL grid-independence inconclusive (non-monotonic)
- CD GCI = 3.6%
- Domain sensitivity: small domain ΔCD ≈ -5.3%
- Experimental comparison qualified (Re mismatch: 2.05M vs 6M)

---

## 11. Security and MCP Integration Status

- MCP server: STDIO transport, local-only, no network exposure
- Filesystem confinement: `runs/`, `optimization_runs/`, `reports/`, `phase5_visualizations/`
- CFD execution: disabled by default, requires explicit authorization
- Process limits: max 1 concurrent CFD, 800 iterations, 7200 seconds, 500k mesh elements
- SU2 executable path fixed and validated
- No API tokens stored in GitHub
- OIDC Trusted Publishing used for PyPI/TestPyPI (short-lived tokens, 20 min)
- `id-token: write` scoped to publishing jobs only
- Each publish requires manual approval via GitHub Environments (`testpypi`, `pypi`)

---

## 12. Release Artifact Names and SHA256 Hashes

### Local build artifacts (commit `c2cab8b`, development environment)

| Artifact | SHA256 | Source |
|----------|--------|--------|
| `aeroforge-1.0.2-py3-none-any.whl` | `6f643d145290b8635f51a5d77783a0985f93819d4c64f7b74c9930c106e08485` | Local build |
| `aeroforge-1.0.2.tar.gz` | `170dfee3ada35e92e38d905e9aba5d62b37fe630bf6e9eaabac6de8773e0c668` | Local build |

### CI build artifacts (GitHub Actions Run `48547254689`, commit `ba45767`)

| Artifact | SHA256 | Source |
|----------|--------|--------|
| `aeroforge-1.0.2-py3-none-any.whl` | `1fe7d7f4d2c811d749de351f9edaa14a19f8790c5f407cb8e18a70f7a5623dd5` | CI build |
| `aeroforge-1.0.2.tar.gz` | `735851bfd4d76236fb4d5397e7b5f96f67cc9819ce8a4b115351984ca0412ecd` | CI build |

CI artifact hashes have **not** been independently downloaded from the GitHub Actions artifact store and compared against the local build hashes above. No claim is made that CI artifacts are byte-identical to local build artifacts without that comparison.

---

## 13. Publication Status

| Item | Status |
|------|--------|
| PyPI project `aeroforge` | Not yet verified available (v1.0.1 on TestPyPI) |
| TestPyPI publication (v1.0.1) | **Completed** — 2026-12-10 |
| TestPyPI publication (v1.0.2) | Pending — not yet triggered |
| Production PyPI publication | Not occurred |
| GitHub Release v1.0.2 | Not created |
| Git tag v1.0.2 | Not created |
| Git tag v1.0.0 | Preserved |

---

## 14. Remaining Prerequisites for TestPyPI Publication (v1.0.2)

1. Trigger `workflow_dispatch` on `publish.yml` → TestPyPI publish job
2. Verify TestPyPI install works: `pip install -i https://test.pypi.org/simple/ aeroforge==1.0.2`
3. Verify MCP project-status reports `1.0.2` from TestPyPI installation

## 15. Remaining Prerequisites for Production PyPI

1. Complete TestPyPI verification
2. Create GitHub Release v1.0.2 (creates tag `v1.0.2`)
3. Verify tag-to-pyproject version match (enforced by `verify-tag-version` job)
4. Approve production PyPI deployment via GitHub Environment `pypi`

---

## 16. Release Constraints Honored

- Version `1.0.2` ✅
- `v1.0.0` tag preserved ✅
- No `v1.0.2` tag created ✅
- No PyPI/TestPyPI publication for v1.0.2 ✅
- No history rewrite or force-push ✅
- No aerodynamic/CFD/SU2/mesh/optimization changes ✅
- No unrelated features ✅

---

## 17. Corrections from v1.0.1 Defect

| Defect | Root Cause | Fix |
|--------|------------|-----|
| MCP project-status reported `0.1.0` | Hard-coded constant in `_handle_aeroforge_project_status` | Dynamic lookup via `importlib.metadata.version("aeroforge")` with `pyproject.toml` fallback |
| Publish workflow asserted `1.0.1` | Hard-coded version in build verification step | Compare installed version against `pyproject.toml` version |
| No regression test for MCP version | Missing test coverage | Added `tests/test_mcp.py` with 10 test cases |

---

**STOPPED after v1.0.2 release candidate preparation.** Do not tag or publish to TestPyPI/production PyPI without explicit authorization.
