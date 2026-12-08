# Domain Generation

## Overview

Domain generation creates a 2D computational domain around an airfoil geometry.
The domain is a rectangular farfield with the airfoil surface embedded as
internal curves, avoiding boolean subtraction operations.

## Geometry Construction

### Farfield Rectangle

The farfield domain is a rectangle defined by:

- x_min = -farfield_length - padding
- x_max = chord + farfield_length + padding
- y_min = -farfield_height - padding
- y_max = farfield_height + padding

The four corners are connected by lines forming a closed curve loop, and a
plane surface is created from this loop.

### Airfoil Surface

The airfoil surface is represented as two polylines:
- **Upper surface**: Leading edge (x=0) to trailing edge (x=chord), y >= 0
- **Lower surface**: Leading edge (x=0) to trailing edge (x=chord), y <= 0

Each segment between consecutive airfoil points becomes a separate Gmsh line
(curve). These curves are embedded within the farfield surface as internal
boundaries.

## Physical Groups

Six physical groups are created:

| Group | Dimension | Entities | Default Tag |
|-------|-----------|----------|-------------|
| airfoil_wall | 1 | All upper + lower surface curves | Auto-assigned |
| inlet | 1 | Farfield left edge (x = x_min) | Auto-assigned |
| outlet | 1 | Farfield right edge (x = x_max) | Auto-assigned |
| farfield_upper | 1 | Farfield top edge (y = y_max) | Auto-assigned |
| farfield_lower | 1 | Farfield bottom edge (y = y_min) | Auto-assigned |
| fluid | 2 | Farfield plane surface | Auto-assigned |

## Configuration

`DomainConfiguration` extends `MeshConfiguration` and adds:

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| padding_type | Literal["uniform", "padding"] | "uniform" | Type of domain padding |
| padding_size | float | 5.0 m | Distance from airfoil to farfield boundary |

Inherited from `MeshConfiguration`:

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| chord | float | 1.0 m | Airfoil chord length |
| farfield_height | float | 10.0 m | Farfield height above airfoil |
| farfield_length | float | 20.0 m | Farfield length upstream/downstream |
| boundary_layer_thickness | float | 0.01 | BL thickness as fraction of chord |
| boundary_layer_layers | int | 5 | Number of BL layers |
| boundary_layer_growth_rate | float | 1.2 | BL growth factor |

## Validation

- `farfield_height` must be at least twice the boundary-layer thickness
- `farfield_length` must be positive
- `boundary_layer_growth_rate` must be between 1.05 and 1.4

## Return Value

`generate_domain()` returns a namespace with:

| Attribute | Type | Description |
|-----------|------|-------------|
| model_tag | int | Fluid surface physical group tag |
| airfoil_surface_tag | int | Airfoil wall physical group tag |
| domain_padding | float | Configured padding size |
| physical_groups | dict | Mapping of group name to Gmsh tag |
| airfoil_upper_curve_tags | list[int] | Gmsh curve tags for upper surface |
| airfoil_lower_curve_tags | list[int] | Gmsh curve tags for lower surface |
| fluid_surface_entity_tag | int | Gmsh entity tag of fluid surface (for setRecombine) |

## Limitations

- The airfoil is embedded as internal curves within the farfield surface; this avoids boolean operations but means the airfoil surface is not a separate Gmsh entity
- Each airfoil segment between coordinate points is a separate curve, which can result in a large number of curves (e.g., 398 curves for 200 points per surface)
- Domain dimensions are configurable but not tied to specific aerodynamic requirements (Reynolds number, Mach number, etc.)
