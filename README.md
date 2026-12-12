# AeroForge

[![PyPI version](https://img.shields.io/pypi/v/aeroforge)](https://pypi.org/project/aeroforge/)
[![Python >=3.12](https://img.shields.io/badge/python-%3E%3D3.12-blue)](https://pypi.org/project/aeroforge/)
[![GitHub release](https://img.shields.io/github/v/release/RehashVR/AeroForge)](https://github.com/RehashVR/AeroForge/releases)
[![License](https://img.shields.io/github/license/RehashVR/AeroForge)](LICENSE)

**A reproducible Python toolkit for 2D external airfoil aerodynamics, CFD automation, engineering analysis, and AI-agent integration.**

AeroForge brings together the main stages of an airfoil CFD workflow, from parametric geometry generation and computational meshing to fluid-flow simulation, aerodynamic post-processing, numerical verification, and constrained shape optimization.

It is designed to make repeatable engineering workflows easier to set up and orchestrate while leaving numerical simulation and engineering calculations to dedicated tools.

## What makes AeroForge useful?

- **Airfoil engineering:** Generate and validate NACA 4-digit airfoil geometries.
- **Computational meshing:** Create wall-resolved boundary-layer and hybrid meshes using Gmsh.
- **CFD simulation:** Support SU2 8.6.0 RANS workflows and an optional ANSYS Fluent backend.
- **Aerodynamic analysis:** Examine lift, drag, pitching moment, pressure coefficient, skin-friction coefficient, and y+ distributions.
- **Numerical verification:** Assess grid convergence, numerical uncertainty, and qualified experimental comparisons.
- **Shape optimization:** Investigate constrained airfoil geometry modifications using Hicks–Henne parameterization.
- **AI-agent integration:** Access 14 engineering tools through an MCP server using STDIO transport.

> **Scope:** AeroForge focuses on 2D external aerodynamic analysis of airfoils. It is not a full aircraft-design platform. CFD results still require engineering assessment of mesh quality, convergence, numerical uncertainty, and applicable experimental evidence.

## Workflow overview

AeroForge supports the following airfoil-analysis workflow:

1. **Airfoil geometry generation** — NACA 4-digit parametric generator with cosine or uniform spacing.
2. **Geometry validation** — Checks chord, thickness, camber, leading and trailing edges, and geometric validity.
3. **Computational meshing** — Gmsh-based wall-resolved boundary-layer meshing using quadrilateral and hybrid triangular elements.
4. **CFD simulation** — SU2 8.6.0 incompressible RANS with k-omega SST turbulence; an optional ANSYS Fluent backend is also provided.
5. **Aerodynamic post-processing** — Lift, drag, pitching moment, Cp, Cf, y+, residual and force-history analysis.
6. **Grid-convergence assessment** — Richardson extrapolation, Grid Convergence Index (GCI), and observed order of accuracy.
7. **Experimental comparison** — Comparison with NASA TMR Ladson/Gregory reference data, with Reynolds-number qualifications.
8. **Constrained shape optimization** — Hicks–Henne parameterization with geometric and lift constraints.
9. **AI-agent integration** — MCP server exposing 14 engineering tools to compatible clients such as OpenCode.

## Main capabilities

| Capability | Description |
|---|---|
| Airfoil generation | NACA 4-digit profiles with cosine or uniform spacing |
| Geometry validation | Chord, thickness, camber, leading/trailing edge, curvature, and self-intersection checks |
| Mesh generation | Gmsh-based wall-resolved boundary-layer inflation and hybrid quad/triangle meshing |
| Mesh validation | Topology, mesh quality, boundary markers, boundary-layer statistics, and wall-distance checks |
| SU2 CFD | INC_RANS, k-omega SST, SU2B mesh export, case preparation and execution |
| Optional Fluent backend | ANSYS Fluent integration through PyFluent |
| Post-processing | CL, CD, CM, Cp, Cf, y+, residual and force-history analysis |
| Grid convergence | Richardson extrapolation, GCI, and observed-order assessment |
| Shape optimization | Hicks–Henne parameterization, geometric feasibility and lift constraints |
| MCP integration | 14 tools for AI-agent workflow orchestration |

## Architecture

The codebase is organized into modular engineering components:

```text
AeroForge/
├── src/aeroforge/
│   ├── core/           # Units, constants, validation, reproducibility
│   ├── geometry/       # NACA 4-digit airfoil generation and validation
│   ├── meshing/        # Gmsh mesh generation and mesh-quality checks
│   ├── cfd/            # CFD backend abstraction
│   │   ├── su2/        # SU2 integration and solver execution
│   │   └── fluent/     # Optional ANSYS Fluent backend
│   ├── physics/        # Reference quantities and boundary conditions
│   ├── analysis/       # Post-processing, convergence and validation
│   ├── optimization/  # Hicks–Henne parameterization and optimization
│   ├── mcp/            # MCP server and AI-agent orchestration
│   └── utils/          # Utilities, hashing, and provenance
├── tests/              # Regression and integration tests
├── runs/               # Isolated CFD case directories
├── optimization_runs/  # Optimization study directories
├── reports/            # Engineering reports
└── .opencode/          # OpenCode MCP configuration
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for module responsibilities, data flow, configuration, and security constraints.

## Installation

### System requirements

- Python 3.12 or higher.
- Gmsh 4.15.2 or higher for mesh generation (Python package and executable).
- SU2 8.6.0 Harrier executable for SU2 CFD simulations.
- ANSYS Fluent installation and a valid license only when using the optional Fluent backend.

### Install the published package

Create and activate a virtual environment:

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux/macOS
source .venv/bin/activate
```

Install AeroForge v1.0.2 from production PyPI:

```bash
python -m pip install --upgrade pip
python -m pip install aeroforge==1.0.2
```

The package installs its mandatory Python dependencies, including NumPy, pandas, Pint, Gmsh, and the MCP SDK. The SU2 executable must be installed separately and made available on PATH for SU2 CFD execution. The Gmsh executable must also be available for mesh-generation workflows.

For platform-specific external-dependency instructions, see [INSTALLATION.md](INSTALLATION.md).

### Optional integrations

Install the plotting extra when plotting functionality is needed:

```bash
python -m pip install "aeroforge[plot]"
```

Install the optional ANSYS Fluent integration when a compatible Fluent installation and license are available:

```bash
python -m pip install "aeroforge[fluent]"
```

### Development installation

To work from a local clone and run the development test suite:

```bash
git clone https://github.com/RehashVR/AeroForge.git
cd AeroForge

python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux/macOS
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m pytest
```

## Quick start

The following example generates and validates a NACA 0012 airfoil:

```python
from aeroforge.geometry.naca4 import naca4_coordinates
from aeroforge.geometry.validation import validate_geometry

# Generate a NACA 0012 airfoil with cosine spacing.
coordinates = naca4_coordinates(
    "0012",
    n_points=201,
    spacing="cosine",
)

# Validate the generated geometry.
report = validate_geometry(coordinates)

print(f"Geometry valid: {report.is_valid}")
print(f"Chord: {report.chord:.6f} m")
print(f"Maximum thickness: {report.max_thickness:.6f}")
```

For the full workflow, including mesh generation, SU2 case preparation, CFD execution, and result extraction, see [QUICKSTART.md](QUICKSTART.md). Check the guide's prerequisites before running solver-dependent examples.

## MCP integration

AeroForge includes a local MCP server that exposes 14 engineering tools over STDIO transport. Compatible MCP clients can use these tools to interact with AeroForge's geometry, meshing, CFD, analysis, optimization, and reporting capabilities.

Start the server with:

```bash
aeroforge-mcp
```

See [MCP_GUIDE.md](MCP_GUIDE.md) for client configuration and the complete tool reference.

**Execution safety:** CFD execution is disabled by default and requires explicit authorization. The MCP server applies execution limits and filesystem restrictions; consult the MCP guide before enabling CFD execution.

## Verification and engineering limitations

AeroForge includes software tests and engineering assessment capabilities, but passing software tests does not by itself establish the physical accuracy of every CFD result.

The documented NACA 0012 validation study records the following qualifications:

- The lift-coefficient grid study is non-monotonic, so grid independence for CL remains inconclusive.
- The reported fine-grid drag-coefficient GCI is approximately 3.6%; smaller drag changes should not be treated as demonstrated improvements on that basis alone.
- The CFD and experimental comparison uses different Reynolds numbers (approximately 2.05 million and 6 million, respectively), so the comparison is qualified.
- The Phase 6 optimization campaign's reported 0.31% drag reduction is below the 3.6% drag GCI and is therefore not validated as a meaningful improvement.

Read [VALIDATION.md](VALIDATION.md) and [OPTIMIZATION.md](OPTIMIZATION.md) before interpreting engineering results.

## Documentation

| Document | Description |
|---|---|
| [QUICKSTART.md](QUICKSTART.md) | Step-by-step airfoil analysis workflow |
| [INSTALLATION.md](INSTALLATION.md) | System requirements and platform-specific installation |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Module architecture and responsibilities |
| [MCP_GUIDE.md](MCP_GUIDE.md) | MCP server setup, tools, and execution policy |
| [VALIDATION.md](VALIDATION.md) | Grid convergence, experimental comparison, and uncertainty |
| [OPTIMIZATION.md](OPTIMIZATION.md) | Constrained airfoil shape optimization |
| [CHANGELOG.md](CHANGELOG.md) | Release history |
| [AGENTS.md](AGENTS.md) | AI-agent engineering policy |
| [AEROFORGE_V1_0_2_RELEASE_REPORT.md](AEROFORGE_V1_0_2_RELEASE_REPORT.md) | v1.0.2 release evidence and verification record |

## Requirements

### Mandatory Python dependencies

| Dependency | Minimum version | Purpose |
|---|---:|---|
| Python | 3.12 | Runtime |
| NumPy | 1.26 | Numerical arrays |
| pandas | 2.0 | Data handling |
| Pint | 0.21 | Unit-aware quantities |
| Gmsh Python package | 4.15 | Mesh-generation interface |
| MCP SDK | 2.3 | MCP server |

### External and optional components

| Component | Requirement | Purpose |
|---|---|---|
| Gmsh executable | 4.15.2+ | Mesh generation |
| SU2 | 8.6.0 Harrier | SU2 CFD execution |
| Matplotlib | Optional `plot` extra | Engineering plots |
| ANSYS Fluent / PyFluent | Optional `fluent` extra and licensed Fluent installation | Fluent CFD backend |
| pytest and development tools | Optional `dev` extra | Development and testing |

## Release status

**AeroForge v1.0.2 is released.**

- Production package: [PyPI — aeroforge 1.0.2](https://pypi.org/project/aeroforge/1.0.2/)
- Installation: `python -m pip install aeroforge==1.0.2`
- GitHub release: [AeroForge v1.0.2](https://github.com/RehashVR/AeroForge/releases/tag/v1.0.2)
- License: MIT

The [v1.0.2 release report](AEROFORGE_V1_0_2_RELEASE_REPORT.md) records publication, clean-environment installation checks, package verification, and CI results.

## License

AeroForge is released under the [MIT License](LICENSE).
