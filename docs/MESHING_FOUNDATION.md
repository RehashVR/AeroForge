# Meshing Foundation

## Overview

The AeroForge Phase 3 Computational Mesh Generation Engine produces 2D hybrid
meshes (triangles and quadrilaterals) around airfoil geometries for external
aerodynamic CFD analysis. The engine is built on Gmsh 4.15.2 and follows
SI-based internal conventions (all distances in metres).

## Architecture

The meshing engine consists of the following modules under
`src/aeroforge/meshing/`:

| Module | Responsibility |
|--------|---------------|
| `config.py` | Pydantic configuration models: `MeshConfiguration`, `DomainConfiguration`, `BoundaryLayerConfiguration` |
| `domain.py` | Computational domain generation around airfoils with named physical groups |
| `boundary_layer.py` | Gmsh BoundaryLayer field, geometric progression, y+/first-cell-centre calculators, wall-adjacency classification |
| `backend_gmsh.py` | Gmsh backend: mesh generation, export, refinement fields, element count reconciliation |
| `quality.py` | Gmsh-native mesh quality assessment, per-element-type statistics |
| `report.py` | Engineering report generation, RunManifest for reproducibility |
| `visualization.py` | PNG visualization of mesh, boundary layer, refinement regions |

## Design Conventions

### Units

All internal values use SI units:
- Length: metres (m)
- Angle: degrees (deg) for configuration, radians internally where needed
- Density: kg/m³
- Dynamic viscosity: Pa·s
- Pressure: Pa
- Velocity: m/s

### Coordinate System

The airfoil chord is aligned along the x-axis:
- Leading edge (LE) at x = 0, y = 0
- Trailing edge (TE) at x = chord, y = 0
- Upper surface: y > 0
- Lower surface: y < 0

## Physical Groups

Six named physical groups are created during domain generation:

| Group | Dimension | Entity | Purpose |
|-------|-----------|--------|---------|
| `airfoil_wall` | 1 | Airfoil surface curves (upper + lower) | No-slip wall boundary |
| `inlet` | 1 | Farfield left edge | Inflow boundary |
| `outlet` | 1 | Farfield right edge | Outflow boundary |
| `farfield_upper` | 1 | Farfield top edge | Farfield boundary |
| `farfield_lower` | 1 | Farfield bottom edge | Farfield boundary |
| `fluid` | 2 | Farfield surface | Fluid domain |

## Mesh Generation Workflow

1. **Domain generation**: Create farfield rectangle with embedded airfoil surface curves, then split the fluid domain into a boundary-layer region (inner surface surrounding the airfoil) and an outer region (remainder of farfield). The two regions share a conformal interface curve at the boundary-layer thickness distance.
2. **Physical groups**: Attach named physical groups to all boundaries (airfoil_wall, inlet, outlet, farfield_upper, farfield_lower) and fluid sub-regions (bl_region, outer_region).
3. **Boundary layer field**: Apply Gmsh BoundaryLayer field with Quads=1 to airfoil curves.
4. **Recombination**: Enable Blossom recombination via `setRecombine(2, bl_surface_entity_tag)` on the BL region surface only. This produces a genuine hybrid mesh: quadrilaterals in the BL region, triangles in the outer region.
5. **Mesh generation**: Gmsh frontal-Delaunay 2D meshing.
6. **Export**: Write to Gmsh .msh format or NASTRAN bulk-data (.bdf/.nas).

## Limitations

- The BoundaryLayer field with Quads=1 requires `setRecombine` on a surface to generate quadrilaterals. Applying `setRecombine` to the entire fluid surface produces surface-wide recombination (all quads, no triangles). Use `bl_surface_entity_tag` for selective recombination on the BL region only.
- True hybrid meshing (BL quads adjacent to wall + outer triangles) is implemented by splitting the fluid domain into two conformal surfaces sharing an interface curve at the BL thickness distance.
- First-cell-centre distance measurement uses wall-normal approximation from element centroids; exact wall-normal computation requires surface curvature data.
- Visualization requires matplotlib (optional dependency).
