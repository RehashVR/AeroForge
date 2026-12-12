# AeroForge

[![PyPI version](https://img.shields.io/pypi/v/aeroforge)](https://pypi.org/project/aeroforge/)
[![Python >=3.12](https://img.shields.io/badge/python-%3E%3D3.12-blue)](https://pypi.org/project/aeroforge/)
[![GitHub release](https://img.shields.io/github/v/release/RehashVR/AeroForge)](https://github.com/RehashVR/AeroForge/releases)
[![License](https://img.shields.io/github/license/RehashVR/AeroForge)](LICENSE)

**A reproducible Python toolkit for 2D external airfoil aerodynamics, CFD automation, engineering analysis, and AI-agent integration.**

AeroForge brings together the major stages of an airfoil CFD workflow, from parametric geometry generation and computational meshing to fluid-flow simulation, aerodynamic post-processing, numerical verification, and constrained shape optimization.

### What makes AeroForge useful?

- **Airfoil engineering:** Generate and validate NACA 4-digit airfoil geometries.
- **Computational meshing:** Create wall-resolved boundary-layer and hybrid meshes using Gmsh.
- **CFD simulation:** Support SU2 8.6.0 RANS workflows and an optional ANSYS Fluent backend.
- **Aerodynamic analysis:** Examine lift, drag, pitching moment, pressure coefficient, skin-friction coefficient, and y+ distributions.
- **Numerical verification:** Assess grid convergence, numerical uncertainty, and experimental comparisons.
- **Shape optimization:** Investigate constrained airfoil geometry modifications using Hicks–Henne parameterization.
- **AI-agent integration:** Access 14 engineering tools through an MCP server using STDIO transport.

### Scope

AeroForge focuses on **2D external aerodynamic analysis of airfoils**. It is not a full aircraft-design platform. CFD results must still be assessed for mesh quality, convergence, numerical uncertainty, and applicable experimental validation.

### Documentation

[Quick Start](QUICKSTART.md) · [Installation](INSTALLATION.md) · [MCP Guide](MCP_GUIDE.md) · [Validation](VALIDATION.md) · [Optimization](OPTIMIZATION.md)
