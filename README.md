# AeroForge v1.0.2

**AeroForge** is a reproducible, AI-agent-integrated aerodynamic design, CFD automation, analysis, and optimization platform for 2D external aerodynamic analysis of airfoils.

## Overview

AeroForge automates the complete aerodynamic engineering workflow:

1. **Airfoil geometry generation** — NACA 4-digit parametric generator with cosine/uniform spacing
2. **Geometry validation** — chord preservation, thickness, camber, leading/trailing-edge checks
3. **Computational meshing** — Gmsh-based wall-resolved boundary layer (quadrilateral + hybrid triangular)
4. **CFD simulation** — SU2 8.6.0 incompressible RANS with k-omega SST turbulence (SUSTAINING)
5. **Aerodynamic post-processing** — Cp, Cf, y+ distributions, residual and force history
6. **Grid-convergence assessment** — Richardson extrapolation, GCI, observed order
7. **Experimental validation** — NASA TMR Ladson/Gregory data comparison (qualified by Reynolds number)
8. **Constrained shape optimization** — Hicks–Henne parameterization, drag minimization with lift constraints
9. **AI-agent integration** — MCP server with 14 tools for OpenCode and other MCP clients

## Architecture

```
AeroForge/
├── src/aeroforge/
│   ├── core/           # Units, constants, validation, reproducibility (RunManifest)
│   ├── geometry/       # Airfoil geometry engine (NACA 4-digit generator)
│   ├── meshing/        # Gmsh mesh generation pipeline
│   ├── cfd/            # CFD backend abstraction
│   ├── cfd/su2/        # SU2 8.6.0 integration (SU2B mesh, solver execution)
│   ├── cfd/fluent/     # Optional ANSYS Fluent backend
│   ├── analysis/       # Surface extraction, history parsing, convergence, GCI
│   ├── optimization/   # Hicks–Henne parameterization, geometric constraints, optimization engine
│   ├── mcp/            # MCP server for AI agent orchestration
│   └── core/reproducibility.py
├── tests/              # Regression test suite
├── runs/               # CFD case directories (isolated)
├── optimization_runs/  # Optimization study directories
├── phase5_visualizations/
├── reports/
└── .opencode/mcp.json  # MCP client configuration
```

## Main Capabilities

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

## Installation Summary

```bash
# 1. Create and activate a Python 3.12 virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
.venv\Scripts\activate     # Windows

# 2. Install AeroForge package
pip install -e .

# 3. Install Gmsh 4.15.2+ (gmsh Python package + executable)
# 4. Install SU2 8.6.0 (Harrier) executable

# 5. Verify installation
python -c "from aeroforge.geometry.naca4 import naca4_coordinates; print('OK')"
python -m pytest
```

See `INSTALLATION.md` for detailed platform-specific instructions.

## Quick Start

See `QUICKSTART.md` for a step-by-step example from airfoil generation to engineering report.

## MCP Integration

AeroForge includes a local MCP server exposing 14 engineering tools through STDIO transport. Configure OpenCode or another MCP client using `.opencode/mcp.json`.

See `MCP_GUIDE.md` for complete documentation.

## Documentation

- `ARCHITECTURE.md` — Module architecture and responsibilities
- `INSTALLATION.md` — Platform-specific installation guide
- `QUICKSTART.md` — End-to-end tutorial
- `MCP_GUIDE.md` — MCP server setup and tool reference
- `VALIDATION.md` — Phase 5 validation results and limitations
- `OPTIMIZATION.md` — Phase 6 optimization campaign
- `CHANGELOG.md` — Release history
- `AGENTS.md` — AI agent engineering policy

## Requirements

- Python 3.12
- numpy, pandas, pint, pytest
- Gmsh 4.15.2+ (Python package + executable)
- SU2 8.6.0 Harrier (executable)
- MCP SDK 2.3.0 (for MCP server)

## License

See LICENSE file.

## Release Status

v1.0.2 — See `AEROFORGE_V1_0_2_RELEASE_REPORT.md` for release candidate status.
