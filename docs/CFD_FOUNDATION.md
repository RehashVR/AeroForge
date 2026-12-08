# CFD Foundation

## Overview

The AeroForge Phase 4 CFD integration layer connects the Phase 3 mesh generation
engine to ANSYS Fluent 2026 R1 for 2D external aerodynamic analysis of airfoils.
It automates the complete initial CFD workflow: mesh import, material
configuration, physical-model setup, boundary-condition assignment, solver
configuration, initialization, execution, convergence monitoring, and results
extraction.

## Architecture

The CFD package lives under `src/aeroforge/cfd/`:

| Module | Responsibility |
|--------|----------------|
| `config.py` | `CFDConfiguration`, `CFDCase` — full case configuration |
| `models.py` | `CFDResult`, `RunState` — results and run-state lifecycle |
| `exceptions.py` | CFD-specific exception types |
| `backend.py` | Abstract `CFDBackend` interface |
| `fluent/session.py` | `FluentSessionManager` — Fluent session lifecycle |
| `fluent/mesh_import.py` | Mesh import and validation |
| `fluent/materials.py` | Fluid-material property configuration |
| `fluent/physics_models.py` | Solver and turbulence-model configuration |
| `fluent/boundary_conditions.py` | Boundary-condition assignment |
| `fluent/solver_setup.py` | Numerical solver controls |
| `fluent/execution.py` | Initialization, iteration, case/data saving |
| `fluent/monitors.py` | Residual and force convergence monitoring |
| `fluent/results.py` | Aerodynamic quantity extraction |
| `fluent/reporting.py` | CFD engineering reports and RunManifest |

## Design Principles

- **Fluent isolation**: All Fluent/PyFluent calls are confined to the `cfd.fluent`
  subpackage. Geometry and meshing modules never import Fluent APIs.
- **Explicit units**: Pint is used throughout for unit handling (integrated via
  `aeroforge.core.units`).
- **Explicit boundary mapping**: AeroForge physical groups are mapped to Fluent
  boundary zones with fuzzy name matching, since NASTRAN import may not preserve
  zone names exactly.
- **Honest convergence**: Convergence requires residual reduction, force
  stability, and mass conservation — never just residual reduction alone.
- **Session safety**: Every Fluent session launched by the manager is terminated
  on close; sessions owned by other applications are never touched.

## Backend Interface

`CFDBackend` (in `backend.py`) defines the abstract interface all CFD solvers
must implement: session lifecycle, mesh import/validation, material/physics/BC
configuration, solver setup, initialization, iteration, results extraction,
case/data saving, and health checks.

## Limitations

- PyFluent's `launch_fluent` subprocess spawning can fail in sandboxed
  environments where child-process creation is restricted. The session manager
  falls back to launching Fluent directly via subprocess and connecting through
  the server-info file.
- Fluent's Python/gRPC server may not accept connections in some sandboxed
  environments (connection refused). In that case, live Fluent integration is
  not possible and tests are skipped.
- ANSYS Student license limits parallel execution to 4 processors.
- No CFD validation against experimental data is claimed at this stage.
