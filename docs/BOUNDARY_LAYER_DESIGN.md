# Boundary Layer Design

## Overview

Boundary layer mesh generation creates quadrilateral elements adjacent to the
airfoil wall using Gmsh's BoundaryLayer mesh field with geometric progression
for layer heights.

## Gmsh BoundaryLayer Field

The BoundaryLayer field is configured with the following parameters:

| Parameter | Gmsh Field Name | Description |
|-----------|----------------|-------------|
| CurvesList | `CurvesList` | List of airfoil wall curve tags |
| Size | `Size` | First layer height (h1) in metres |
| Ratio | `Ratio` | Growth ratio (r) between successive layers |
| Thickness | `Thickness` | Total boundary layer thickness (H) in metres |
| Quads | `Quads` | 1 = generate quadrilaterals, 0 = triangles |

The field is applied via `gmsh.model.mesh.field.setAsBoundaryLayer()`.

## Geometric Progression

The boundary layer thickness H is related to the first layer height h1,
growth ratio r, and number of layers N by:

```
H = h1 * (r^N - 1) / (r - 1)      for r != 1
H = N * h1                         for r == 1
```

Solving for h1:

```
h1 = H * (r - 1) / (r^N - 1)      for r != 1
h1 = H / N                         for r == 1
```

Individual layer heights:

```
h_i = h1 * r^(i-1)   for i = 1, 2, ..., N
```

## Configuration

`BoundaryLayerConfiguration` extends `MeshConfiguration`:

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| boundary_layer_thickness | float | 0.01 | BL thickness as fraction of chord |
| boundary_layer_layers | int | 5 | Number of BL layers |
| boundary_layer_growth_rate | float | 1.2 | Growth factor (1.05–1.4) |

## Recombination for Quad Generation

To generate quadrilateral elements in the boundary-layer region only
(producing a genuine hybrid mesh), Blossom recombination is applied
selectively to the BL region surface:

```
gmsh.model.mesh.setRecombine(2, bl_surface_entity_tag)
```

**Important**: Applying `setRecombine` to the entire fluid surface results in
surface-wide recombination — all 2D fluid elements become quadrilaterals,
not just boundary-layer elements. The BoundaryLayer field alone (without
`setRecombine`) does not generate quadrilaterals.

The domain is split into two conformal surfaces:
- **BL region** (inner surface surrounding the airfoil): recombined → quadrilaterals
- **Outer region** (remainder of farfield): not recombined → triangles

The two surfaces share a conformal interface curve at the boundary-layer
thickness distance, ensuring matching nodes and edges with no hanging nodes.

## Wall-Adjacency Classification

Quadrilateral elements are classified by their adjacency to the airfoil wall:

- **BL quads**: Quads sharing at least one node with an airfoil wall curve
- **Outer quads**: Quads not touching the airfoil wall

The functions `classify_quads_by_wall_proximity()` and
`get_boundary_layer_rows()` provide this classification and identify
successive boundary-layer rows from the wall outward using BFS expansion.

## First-Cell-Centre Distance

The first-cell-centre distance d1 is measured from mesh connectivity:

1. Identify wall nodes on airfoil curves
2. Find 2D elements sharing nodes with wall nodes
3. Compute element centroids from node coordinates
4. Estimate local wall normal from adjacent wall curve segments
5. Project (centroid - nearest wall node) onto wall normal

This gives the wall-normal distance, not the nearest-node distance.

### y+ Relationship

```
y+ = rho * u_tau * d1 / mu

d1 = y+ * mu / (rho * u_tau)

u_tau = sqrt(tau_w / rho)   if wall shear stress is provided
```

## Limitations

- Surface-wide `setRecombine` converts all fluid elements to quads; there are no outer triangular elements in the current output
- True hybrid meshing (BL quads + outer triangles) requires splitting the fluid surface into sub-regions with separate recombination settings
- Wall normal estimation uses curve segment tangents; exact normals require surface curvature data
- Boundary layer thickness is specified as a fraction of chord, not based on local flow conditions (Reynolds number, pressure gradient)
