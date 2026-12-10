# AeroForge v1.0.1 Release Report

**Date:** 2026-12-10  
**Project:** AeroForge  
**Release:** v1.0.1  
**Status:** RELEASE CANDIDATE — TestPyPI validation pending  
**Verified commit:** `1b3743f00ecb47c1349a995cfa909d33387e118b`  
**Verified CI run:** `48473928284` — https://github.com/RehashVR/AeroForge/actions/runs/48473928284  

> The historical v1.0.0 report (`AEROFORGE_V1_FINAL_RELEASE_REPORT.md`) is unchanged.

---

## 1. Release Overview

AeroForge v1.0.1 is a release-readiness stabilization of the v1.0.0 platform. No engineering algorithms, aerodynamic equations, CFD assumptions, SU2 configurations, mesh algorithms, or optimization methods were changed. The release focuses on:

- Correct optional dependency packaging (separated `plot` and `fluent` extras)
- Correct package version verification via `importlib.metadata`
- Publishing workflow artifact validation (`twine check`, `sha256sum`)
- Release documentation (this report, updated CHANGELOG, updated PYPI_PUBLISHING.md)

Version `1.0.1` is declared in `pyproject.toml`. The existing `v1.0.0` tag and GitHub Release are preserved and unmodified. No `v1.0.1` tag has been created yet. No publication to TestPyPI or production PyPI has occurred yet.

---

## 2. Package Version and Verified Git Commit

| Item | Value |
|------|-------|
| Package version | 1.0.1 |
| Python requirement | >=3.12 |
| Verified Git commit | `1b3743f00ecb47c1349a995cfa909d33387e118b` |
| Branch | master |
| Existing tag | v1.0.0 (preserved) |
| New tag | v1.0.1 (not yet created) |
| Build system | setuptools >= 68.0, wheel |
| Console entry point | aeroforge-mcp |
| External executables | SU2 8.6.0 Harrier, Gmsh 4.15.2+ |
| License | MIT |

Version metadata is consistent across `pyproject.toml`, README.md, CHANGELOG.md, and the installed distribution metadata (verified via `importlib.metadata.version("aeroforge") == "1.0.1"`).

---

## 3. Main Engineering Capabilities

| Capability | Description |
|------------|-------------|
| Airfoil generation | NACA 4-digit, cosine clustering, unit chord |
| Geometry validation | Chord, thickness, camber, LE/TE, self-intersection |
| Mesh generation | Wall-resolved BL inflation, hybrid quad/triangle |
| Mesh validation | Topology, quality, boundary markers |
| SU2 CFD | INC_RANS, k-omega SST, SU2B binary mesh |
| Post-processing | CL/CD/CM, Cp, Cf, y+, residual history |
| Grid convergence | Richardson extrapolation, GCI, observed order |
| Shape optimization | Hicks–Henne bump parameterization, CL constraint |
| MCP integration | 14 tools for AI agent workflow orchestration |

---

## 4. Changes Since v1.0.0

### Packaging & Release Engineering
- Separated optional runtime dependencies: new `plot` extra (matplotlib) and `fluent` extra (PyFluent); `typing` extra retained for CI static analysis. Matplotlib and PyFluent remain non-mandatory.
- Plotting error messages now recommend `pip install aeroforge[plot]`.
- Fluent installation documented as `pip install aeroforge[fluent]`.
- Fixed package version verification in CI and publish workflows: uses `importlib.metadata.version("aeroforge")` with an assert that installed version equals `1.0.1` (fixes `AttributeError: module 'aeroforge' has no attribute '__version__'`).
- Added `twine check` and `sha256sum` artifact validation to the CI Build Package job and the publish build job.

### CI / Workflow
- `pip install -e .[dev,typing]` in the lint job so `ty` can statically resolve matplotlib/PyFluent imports.
- Publishing workflow (`publish.yml`) retains `workflow_dispatch` → TestPyPI and `release` → production PyPI, with OIDC Trusted Publishing and scoped `id-token: write`.

### Testing
- Added `tests/test_optional_dependencies.py` with regression tests that exercise the unavailable-dependency path via monkeypatching (all public plotting functions raise informative `RuntimeError` without matplotlib; modules import cleanly; Fluent session importable without PyFluent).

No aerodynamic equations, CFD physical assumptions, SU2 configuration, mesh algorithms, or optimization objectives were modified.

---

## 5. Software Architecture Summary

```
src/aeroforge/
├── core/                  # Units, constants, validation, RunManifest reproducibility
├── geometry/              # NACA 4-digit generator, validation, import/export
├── meshing/               # Gmsh pipeline, boundary layer, quality metrics
├── cfd/
│   ├── fluent/            # Optional ANSYS Fluent backend (lazy PyFluent import)
│   └── su2/               # SU2 8.6.0 integration (SU2B export, config, runner)
├── analysis/              # Surface extraction, history parsing, convergence, GCI
├── optimization/          # Hicks–Henne parameterization, constraints, optimizer
└── mcp/                   # MCP server (14 tools), security controls
```

No circular imports. No dead configuration paths. Engineering calculations remain deterministic and independent of the AI/MCP layer. SU2 executable binaries are NOT included in the Python wheel.

---

## 6. Dependencies and Optional Extras

### Runtime dependencies (mandatory)
- `numpy>=1.26`
- `pandas>=2.0`
- `pint>=0.21`
- `gmsh>=4.15`
- `mcp>=2.3`

### Optional extras (NOT mandatory)
| Extra | Contents | Purpose |
|-------|----------|---------|
| `plot` | `matplotlib>=3.5` | Engineering plots (Cp, Cf, y+, convergence, polar) |
| `fluent` | `ansys-fluent-core>=0.40` | Optional ANSYS Fluent backend |
| `typing` | `matplotlib>=3.5`, `ansys-fluent-core>=0.40` | CI static type checking (ty) only |

### Development
- `dev`: `pytest>=7.0`, `pytest-cov>=4.0`, `ruff>=0.8`, `ty>=1.0`

Modules that import matplotlib or PyFluent degrade gracefully (try/except with `HAS_MATPLOTLIB` / lazy import flags) when the optional package is absent.

---

## 7. CI Results

All jobs ran against commit `1b3743f` on `master` (CI run `48473928284`):

| Job | Result |
|-----|--------|
| Ruff (Lint & Type Check) | Pass — 0 findings |
| ty (Type Check, Windows) | Pass — 0 diagnostics |
| ty (Type Check, Linux platform) | Pass — 0 diagnostics |
| Python 3.12 tests | Pass — 215 passed, 2 skipped, 0 failed |
| Python 3.13 tests | Pass — 215 passed, 2 skipped, 0 failed |
| Windows tests | Pass — 215 passed, 2 skipped, 0 failed |
| Documentation check | Pass — all required docs present |
| Build Package | Pass — wheel + sdist built |
| Wheel installation | Pass |
| Package version verification | Pass — `importlib.metadata.version("aeroforge") == "1.0.1"` |
| Twine check | Pass — all artifacts valid |
| sha256sum | Pass — artifact hashes recorded |

---

## 8. Test Results

### Local test results (this environment)
**Complete test suite: 216 passed, 1 skipped, 0 failed.**

| Test File | Status |
|-----------|--------|
| test_analysis.py | Passed |
| test_cfd_backend_mock.py | Passed |
| test_cfd_config.py | Passed |
| test_cfd_e2e_fluent.py | Skipped |
| test_core.py | Passed |
| test_geometry.py | Passed |
| test_marker_validation.py | Passed |
| test_optimization.py | Passed |
| test_optional_dependencies.py | Passed |
| test_phase3_hybrid.py | Passed |
| test_physics.py | Passed |
| test_su2_config_format.py | Passed |

**Local skipped test:** `test_cfd_e2e_fluent.py::test_end_to_end_fluent_cfd` — Reason: Mesh file not found (`C:\AeroForge\tests\..\naca0012_hybrid.bdf`). Pre-existing environmental issue; CFD tests requiring SU2 are disabled via `AEROFORGE_SKIP_CFD=1` in CI.

### GitHub Actions test results (CI run `48473928284`, commit `1b3743f`)
Each platform (Python 3.12, Python 3.13, Windows) reports:

**215 passed, 2 skipped, 0 failed.**

**GitHub Actions skipped tests:**

1. `test_cfd_e2e_fluent.py::test_end_to_end_fluent_cfd` — Reason: Requires the external ANSYS Fluent environment (license, executable, server) which is not available in CI. CFD tests requiring Fluent/SU2 are disabled via `AEROFORGE_SKIP_CFD=1`.

2. A plotting test in `test_optional_dependencies.py` — Reason: Requires optional Matplotlib which is not installed in the CI test matrix (matplotlib is only installed in the lint/type-check job via `.[dev,typing]`, not in the test jobs via `.[dev]`). The test verifies graceful degradation when Matplotlib is absent.

No tests were weakened or removed.

---

## 9. Build and Installation Verification

### Local build (commit `1b3743f`, this environment)
`python -m build` produced both wheel and source distribution. Local artifact SHA256 hashes:

| Artifact | SHA256 | Source |
|----------|--------|--------|
| `aeroforge-1.0.1-py3-none-any.whl` | `95C908DFFAFDF8B1B3F05E93D36F18BB28606C01D0BA0BAF69266B63DC27EB9D` | Local build (commit `1b3743f`) |
| `aeroforge-1.0.1.tar.gz` | `614ACF416170EEA63878B853FE671B9A800A4EBDDD9A6A57C6C8A682748F1613` | Local build (commit `1b3743f`) |

### CI build artifacts (CI run `48473928284`, commit `1b3743f`)
The CI Build Package job produced wheel and source distribution artifacts. CI artifact hashes have been recorded via `sha256sum` in the CI workflow but have **not** been independently downloaded and compared to the local build hashes above. Therefore, no claim is made that the CI artifacts are byte-identical to the local build artifacts.

**Local verification:**
- `python -m twine check dist/*` passes for all local artifacts. ✅
- Wheel installs into a clean Python 3.12 virtual environment. ✅
- `import aeroforge` succeeds in clean environment. ✅
- `importlib.metadata.version("aeroforge")` returns `1.0.1`. ✅
- Optional dependency behavior: modules import without matplotlib/PyFluent; plotting functions raise informative `RuntimeError` without matplotlib. ✅

`pip check` reports no broken requirements for the aeroforge package itself (warnings shown are from unrelated pre-existing environment packages: agent-interop-lab, twine).

---

## 10. Known Engineering Limitations

- CL grid-independence study: non-monotonic (no GCI for CL).
- CD GCI = 3.6% (improvements < 3.6% not meaningful).
- Domain sensitivity: small domain ΔCD up to -5.3%.
- Experimental comparison qualified due to Re mismatch (2.05M vs 6M).
- Phase 6 optimization improvement (0.31%) below CD GCI.
- SU2 executable not included in the Python wheel; must be installed separately.
- Gmsh executable not included; must be installed separately.

---

## 11. Security and MCP Integration Status

- MCP server exposes 14 engineering tools through STDIO transport.
- Security controls: filesystem confinement (runs/, optimization_runs/, reports/, phase5_visualizations/), execution authorization, process limits.
- No API tokens stored in GitHub.
- OIDC Trusted Publishing used for PyPI/TestPyPI (short-lived tokens, 20 min).
- `id-token: write` scoped to publishing jobs only.
- Each publish requires manual approval via GitHub Environments (`testpypi`, `pypi`).

---

## 12. Release Artifact Names and SHA256 Hashes

### Local build artifacts (commit `1b3743f`, this environment)

| Artifact | SHA256 | Source |
|----------|--------|--------|
| `aeroforge-1.0.1-py3-none-any.whl` | `95C908DFFAFDF8B1B3F05E93D36F18BB28606C01D0BA0BAF69266B63DC27EB9D` | Local build |
| `aeroforge-1.0.1.tar.gz` | `614ACF416170EEA63878B853FE671B9A800A4EBDDD9A6A57C6C8A682748F1613` | Local build |

### CI build artifacts (CI run `48473928284`, commit `1b3743f`)

CI artifact SHA256 hashes were recorded by `sha256sum` in the CI Build Package job but have **not** been independently downloaded from the GitHub Actions artifact store and compared against the local build hashes above. No claim is made that CI artifacts are byte-identical to local build artifacts without that comparison.

---

## 13. Publication Status

| Item | Status |
|------|--------|
| PyPI project `aeroforge` | Not yet verified |
| TestPyPI project `aeroforge` | Not yet verified |
| PyPI Trusted Publisher | Not yet configured (manual step) |
| TestPyPI Trusted Publisher | Not yet configured (manual step) |
| GitHub Environment `testpypi` | Not yet verified (manual step) |
| GitHub Environment `pypi` | Not yet verified (manual step) |
| Publish to TestPyPI | Pending (manual `workflow_dispatch` after Trusted Publisher verified) |
| Publish to production PyPI | Pending (via GitHub Release after TestPyPI validation) |
| Tag `v1.0.1` | Not created (per release constraints) |
| Production GitHub Release | Not created |

**Do not publish to production PyPI.** Stop after TestPyPI validation. Do not tag `v1.0.1` yet.
