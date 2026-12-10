# AeroForge v1.0.2 Release Report

**Date:** 2026-12-10  
**Project:** AeroForge  
**Release:** v1.0.2  
**Status:** RELEASED — Production PyPI published and verified  
**Release tag:** `v1.0.2`  
**Tag target commit:** `7f9c3d24bfa36303fbe9f944cf639890bd97fa0c`  
**GitHub Release:** https://github.com/RehashVR/AeroForge/releases/tag/v1.0.2  
**Production PyPI:** https://pypi.org/project/aeroforge/1.0.2/  
**Final documentation commit:** `7f9c3d2` (this report update)  
**Final pre-release CI run:** `48549635698` — https://github.com/RehashVR/AeroForge/actions/runs/48549635698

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

Version `1.0.2` is declared in `pyproject.toml`. The existing `v1.0.0` tag and GitHub Release are preserved and unmodified. Release tag `v1.0.2` created at commit `7f9c3d24bfa36303fbe9f944cf639890bd97fa0c`. GitHub Release published. TestPyPI publication completed (workflow run `48553057698`). Production PyPI publication completed (workflow run `48557936621`). Both installations verified in fresh environments.

---

## 2. Package Version and Verified Git Commit

| Item | Value |
|------|-------|
| Package version | 1.0.2 |
| Python requirement | >=3.12 |
| Verified Git commit (final documentation) | `7f9c3d24bfa36303fbe9f944cf639890bd97fa0c` |
| Release tag target commit | `7f9c3d24bfa36303fbe9f944cf639890bd97fa0c` |
| Branch | master |
| Existing tag | v1.0.0 (preserved) |
| Release tag | v1.0.2 (created) |
| GitHub Release | https://github.com/RehashVR/AeroForge/releases/tag/v1.0.2 |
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

## 7. CI Results

### Final Pre-Release CI (GitHub Actions Run `48549635698`, commit `7f9c3d2`)

All six jobs passed:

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

### CI Run 17 Artifacts (GitHub Actions Run `48549635698`)

| Artifact | SHA256 |
|----------|--------|
| `aeroforge-1.0.2-py3-none-any.whl` | `79aa7df577bf27bf74aa5435bfff921c1d87aea8ae729529700c0779a328d4c7` |
| `aeroforge-1.0.2.tar.gz` | `bd7aa8e3f10108063bed6b586ad4fe091334f7ddf644984bd062bf9d77810783` |

No tests were weakened or removed.

---

## 8. Test Results

### CI test results (GitHub Actions Run `48549635698`, commit `7f9c3d2`)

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

**CI Skipped tests (per platform):**

1. `test_cfd_e2e_fluent.py::test_end_to_end_fluent_cfd` — Reason: External ANSYS Fluent environment unavailable (license/executable not present in CI). CFD tests requiring Fluent/SU2 are disabled via `AEROFORGE_SKIP_CFD=1`.

2. `test_optional_dependencies.py::TestMatplotlibOptionalImport::test_plot_function_available_when_matplotlib_installed` — Reason: Optional Matplotlib dependency not installed in CI test matrix (matplotlib only available in lint/type-check job via `.[dev,typing]`, not in test jobs via `.[dev]`). This test verifies the positive path when matplotlib IS available.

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

### CI Run 17 artifacts (GitHub Actions Run `48549635698`, commit `7f9c3d2`)
Final pre-release CI build artifacts:

| Artifact | SHA256 |
|----------|--------|
| `aeroforge-1.0.2-py3-none-any.whl` | `79aa7df577bf27bf74aa5435bfff921c1d87aea8ae729529700c0779a328d4c7` |
| `aeroforge-1.0.2.tar.gz` | `bd7aa8e3f10108063bed6b586ad4fe091334f7ddf644984bd062bf9d77810783` |

### TestPyPI publication artifacts (Workflow run `48553057698`)
Artifacts uploaded to TestPyPI:

| Artifact | SHA256 |
|----------|--------|
| `aeroforge-1.0.2-py3-none-any.whl` | `a8d9d8f44e74be5a46188729970a0091819def2510e932e8f76c6e65a39cefae` |
| `aeroforge-1.0.2.tar.gz` | `97a41eda08d33107eecaeb65c1ac14f1235be5f099b58d746993cbd4c9af18ad` |

Both uploads received HTTP 200. Digital attestations generated.

### Production PyPI publication artifacts (Workflow run `48557936621`)
Artifacts uploaded to production PyPI:

| Artifact | SHA256 |
|----------|--------|
| `aeroforge-1.0.2-py3-none-any.whl` | `b9409d880dd19d0f28b1d41c8426c3cf42865acfece844a6232b0d5ad87a6d6f` |
| `aeroforge-1.0.2.tar.gz` | `770f25041bc7a2aa96f3c601ffde1ffefa0831c3a4d89f84768344239304a641` |

Both uploads received HTTP 200. Digital attestations generated. TestPyPI job skipped as expected for a release event.

**Note:** Separate workflow builds are not claimed to be byte-identical. Each build environment produces its own artifacts; hashes are recorded for traceability.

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
| PyPI project `aeroforge` | **Available** — v1.0.2 on production PyPI |
| TestPyPI publication (v1.0.1) | **Completed** — 2026-12-10 |
| TestPyPI publication (v1.0.2) | **Completed** — workflow run `48553057698` |
| Production PyPI publication (v1.0.2) | **Completed** — workflow run `48557936621` |
| GitHub Release v1.0.2 | **Created** — https://github.com/RehashVR/AeroForge/releases/tag/v1.0.2 |
| Git tag v1.0.2 | **Created** — `v1.0.2` at commit `7f9c3d24bfa36303fbe9f944cf639890bd97fa0c` |
| Git tag v1.0.0 | Preserved |

### Publication Workflow Runs

| Stage | Workflow Run | URL | Status |
|-------|--------------|-----|--------|
| TestPyPI publication | `48553057698` | https://github.com/RehashVR/AeroForge/actions/runs/48553057698 | Success — both artifacts HTTP 200, attestations generated |
| Production PyPI publication | `48557936621` | https://github.com/RehashVR/AeroForge/actions/runs/48557936621 | Success — build, tag-version verification, publish to PyPI all passed; TestPyPI job skipped as expected |

---

## 14. Final Release Acceptance

All release criteria satisfied:

1. **TestPyPI publication completed** — workflow run `48553057698` succeeded; both wheel and source distribution uploaded (HTTP 200); digital attestations generated.

2. **TestPyPI installation verified** — Fresh Python 3.12 virtual environment on Windows:
   - `pip install -i https://test.pypi.org/simple/ aeroforge==1.0.2` succeeded
   - `pip check`: no broken requirements
   - Distribution metadata: 1.0.2
   - All major modules imported successfully
   - NACA 0012 generated (100 points per surface, 1.0 m chord)
   - Geometry validation passed
   - CSV and Selig exports passed
   - MCP project-status reported 1.0.2
   - 14 MCP tool definitions registered

3. **Production PyPI publication completed** — workflow run `48557936621` succeeded; build, tag-version verification, and publish to PyPI all passed; TestPyPI job skipped as expected for release event.

4. **Production PyPI installation verified** — Fresh Python 3.12 virtual environment on Windows:
   - `pip install aeroforge==1.0.2` from production PyPI succeeded
   - `pip check`: no broken requirements
   - Distribution metadata: 1.0.2
   - All major modules imported successfully
   - NACA 0012 generated with 100 points per surface and 1.0 m chord
   - Maximum thickness ratio: 0.12001261981837219
   - Geometry validation passed
   - CSV export passed
   - Selig export passed
   - MCP project-status reported 1.0.2
   - 14 MCP tool definitions registered
   - Final production smoke-test script completed successfully

5. **Release gates satisfied**:
   - Version 1.0.2 declared in `pyproject.toml` ✅
   - Tag `v1.0.2` created at commit `7f9c3d24bfa36303fbe9f944cf639890bd97fa0c` ✅
   - GitHub Release published ✅
   - Tag-to-pyproject version match verified by `verify-tag-version` job ✅
   - Production PyPI deployment approved via GitHub Environment `pypi` ✅
   - OIDC Trusted Publishing with short-lived tokens ✅
   - Digital attestations generated for all uploads ✅

---

## 16. Release Constraints Honored

- Version `1.0.2` ✅
- `v1.0.0` tag preserved ✅
- Release tag `v1.0.2` created as part of release process ✅
- TestPyPI and production PyPI publication completed ✅
- No history rewrite or force-push ✅
- No aerodynamic/CFD/SU2/mesh/optimization changes ✅
- No unrelated features ✅
- Historical v1.0.0 and v1.0.1 reports preserved ✅

---

## 17. Corrections from v1.0.1 Defect

| Defect | Root Cause | Fix |
|--------|------------|-----|
| MCP project-status reported `0.1.0` | Hard-coded constant in `_handle_aeroforge_project_status` | Dynamic lookup via `importlib.metadata.version("aeroforge")` with `pyproject.toml` fallback |
| Publish workflow asserted `1.0.1` | Hard-coded version in build verification step | Compare installed version against `pyproject.toml` version |
| No regression test for MCP version | Missing test coverage | Added `tests/test_mcp.py` with 10 test cases |

---

## 18. Release Completion Statement

**AeroForge v1.0.2 has been officially released.**

- Release tag: `v1.0.2` (commit `7f9c3d24bfa36303fbe9f944cf639890bd97fa0c`)
- GitHub Release: https://github.com/RehashVR/AeroForge/releases/tag/v1.0.2
- TestPyPI: https://test.pypi.org/project/aeroforge/1.0.2/
- Production PyPI: https://pypi.org/project/aeroforge/1.0.2/
- Final documentation commit: `7f9c3d2`

All release criteria have been met. The package is available for installation via `pip install aeroforge==1.0.2` from production PyPI.
