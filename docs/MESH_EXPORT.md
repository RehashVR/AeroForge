# Mesh Export

## Overview

Mesh export writes the generated Gmsh mesh to disk in formats suitable for
CFD solvers. Two export formats are supported:

1. **Gmsh .msh** — Native Gmsh format
2. **NASTRAN bulk-data (.bdf / .nas)** — Officially supported interchange format for ANSYS Fluent

## Gmsh .msh Export

The native Gmsh format preserves all mesh data including element types,
node coordinates, physical groups, and element tags.

```python
from aeroforge.meshing.backend_gmsh import write_mesh, export_mesh

# Simple write
write_mesh("naca0012.msh")

# Export with configuration tracking
export_mesh("naca0012.msh", config)
```

**Important**: Gmsh .msh and ANSYS Fluent .msh are different formats. Renaming
a Gmsh .msh file to .msh for Fluent does not make it Fluent-compatible.

## NASTRAN Bulk-Data Export for Fluent Interoperability

NASTRAN bulk data is an officially supported mesh interchange format that can
be imported into ANSYS Fluent via Fluent's NASTRAN import capability.

```python
from aeroforge.meshing.backend_gmsh import export_nastran

export_nastran("naca0012.bdf")
```

The NASTRAN export preserves:
- 2D element connectivity (triangles and quadrilaterals)
- Node coordinates
- Physical group information (as NASTRAN component/groups where supported)

## Fluent Interoperability Status

| Aspect | Status |
|--------|--------|
| Gmsh .msh → Fluent | Not directly compatible (different formats) |
| NASTRAN .bdf → Fluent | Supported via Fluent NASTRAN import |
| 2D mesh recognition | Verified in NASTRAN export |
| Fluid-cell count | Preserved in export |
| Airfoil wall zone | Preserved as physical group |
| Inlet/outlet zones | Preserved as physical groups |
| Far-field zones | Preserved as physical groups |
| Actual Fluent import | Not verified (no Fluent installation available) |

## Configuration

`MeshConfiguration` controls export-relevant parameters:

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| chord | float | 1.0 m | Airfoil chord length |
| mesh_size_min | float | 0.001 m | Minimum mesh size |
| mesh_size_max | float | 0.5 m | Maximum mesh size |
| mesh_size_field | Literal["uniform", "graded", "geometric"] | "graded" | Mesh size distribution |

## Limitations

- NASTRAN export via Gmsh has not been verified with an actual ANSYS Fluent 2026 R1 installation
- No CFD calculations are performed as part of mesh export
- Physical group names may not map directly to Fluent boundary zone types without manual configuration in Fluent
