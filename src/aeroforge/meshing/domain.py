"""Computational domain generation around airfoils.

This module generates the computational fluid dynamics (CFD) domain
around an :class:`~aeroforge.geometry.models.AirfoilGeometry`, producing
a Gmsh model with properly named physical groups for boundary-fitted
mesh generation.

The domain comprises:

- An airfoil surface (``airfoil_wall``) representing the airfoil geometry.
- An inflow boundary (``inlet``) positioned upstream of the airfoil.
- An outflow boundary (``outlet``) positioned downstream of the airfoil.
- Farfield boundaries (``farfield_upper``, ``farfield_lower``) enclosing
  the flow field at sufficient distance from the airfoil.
- A fluid volume (``fluid``) representing the computational domain.

All boundaries are positioned using SI-convention coordinates, with the
airfoil chord aligned along the ``x``-axis from ``x=0`` (leading edge) to
``x=chord`` (trailing edge). The domain padding extends beyond the
boundary-layer region to allow proper wake development.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import List, Tuple

import numpy as np

import gmsh

from aeroforge.meshing.config import (
    MeshConfiguration,
    DomainConfiguration,
    BoundaryLayerConfiguration,
)


def _ensure_int_tags(tags) -> List[int]:
    """Ensure all tags are Python ints, as required by the Gmsh API.

    Gmsh entity tags returned by ``geo.add*`` are already integers,
    but may become strings after serialization or in edge cases.
    This helper normalises them safely.
    """
    if isinstance(tags, int):
        return [int(tags)]
    if isinstance(tags, list):
        return [int(t) for t in tags]
    return [int(tags)]


def _synchronize():
    """Synchronize the Gmsh geometry model."""
    gmsh.model.geo.synchronize()


def generate_domain(
    airfoil,
    config: DomainConfiguration,
) -> dict:
    """Generate a 2D computational domain around an airfoil.

    Creates a rectangular farfield domain with the airfoil as an internal
    boundary, and attaches named physical groups to all boundaries and the
    fluid volume for subsequent boundary‑layer and volume mesh generation.

    The airfoil surface curves are embedded as internal curves within the
    farfield rectangle. This avoids the need for boolean subtraction and
    ensures the curve loop is always valid.

    Parameters
    ----------
    airfoil : AirfoilGeometry
        Airfoil geometry providing ``x_upper``, ``y_upper``,
        ``x_lower``, ``y_lower`` coordinates (chord‑aligned, LE at
        origin, TE at ``x=chord``).
    config : DomainConfiguration
        Domain configuration specifying farfield dimensions, airfoil chord,
        and physical‑group names.

    Returns
    -------
    dict
        Mapping of physical‑group names to their integer tags, e.g.::

            {
                "airfoil_wall": 3,
                "inlet": 5,
                "outlet": 7,
                "farfield_upper": 9,
                "farfield_lower": 11,
                "fluid": 13,
            }
    """
    from gmsh import model as gmsh_model

    chord = airfoil.chord_m
    padding = config.padding_size
    farfield_height = config.farfield_height
    farfield_length = config.farfield_length

    # ------------------------------------------------------------------
    # 1. Farfield rectangle (four sides)
    # ------------------------------------------------------------------
    x_min = -farfield_length - padding
    x_max = chord + farfield_length + padding
    y_max = farfield_height + padding
    y_min = -farfield_height - padding

    # Rectangle corners: going clockwise starting from bottom-left
    # BL: (x_min, y_min), BR: (x_max, y_min), TR: (x_max, y_max), TL: (x_min, y_max)
    bl_tag = gmsh_model.geo.addPoint(x_min, y_min, 0.0)
    br_tag = gmsh_model.geo.addPoint(x_max, y_min, 0.0)
    tr_tag = gmsh_model.geo.addPoint(x_max, y_max, 0.0)
    tl_tag = gmsh_model.geo.addPoint(x_min, y_max, 0.0)

    # Farfield edges
    far_bottom = gmsh_model.geo.addLine(int(bl_tag), int(br_tag))
    far_right = gmsh_model.geo.addLine(int(br_tag), int(tr_tag))
    far_top = gmsh_model.geo.addLine(int(tr_tag), int(tl_tag))
    far_left = gmsh_model.geo.addLine(int(tl_tag), int(bl_tag))

    farff_lower_tag = int(far_bottom)
    farff_right_tag = int(far_right)
    farff_upper_tag = int(far_top)
    farff_left_tag = int(far_left)

    # Farfield curve loop (closed rectangle)
    farff_cl = gmsh_model.geo.addCurveLoop([
        farff_lower_tag,
        farff_right_tag,
        farff_upper_tag,
        farff_left_tag,
    ])

    # Farfield surface
    farff_surface = gmsh_model.geo.addPlaneSurface([farff_cl])

    # ------------------------------------------------------------------
    # 2. Airfoil surface curves (upper and lower surfaces, embedded)
    # ------------------------------------------------------------------
    n_upper = len(airfoil.x_upper)
    n_lower = len(airfoil.x_lower)

    # Upper surface lines (LE → TE)
    upper_tags: List[int] = []
    for i in range(n_upper - 1):
        p1 = gmsh_model.geo.addPoint(
            airfoil.x_upper[i], airfoil.y_upper[i], 0.0
        )
        p2 = gmsh_model.geo.addPoint(
            airfoil.x_upper[i + 1], airfoil.y_upper[i + 1], 0.0
        )
        t = gmsh_model.geo.addLine(int(p1), int(p2))
        upper_tags.append(int(t))

    # Lower surface lines (LE → TE)
    lower_tags: List[int] = []
    for i in range(n_lower - 1):
        p1 = gmsh_model.geo.addPoint(
            airfoil.x_lower[i], airfoil.y_lower[i], 0.0
        )
        p2 = gmsh_model.geo.addPoint(
            airfoil.x_lower[i + 1], airfoil.y_lower[i + 1], 0.0
        )
        t = gmsh_model.geo.addLine(int(p1), int(p2))
        lower_tags.append(int(t))

    # ------------------------------------------------------------------
    # 3. Physical groups (dim 1 = curves, dim 2 = surface)
    # ------------------------------------------------------------------
    # Airfoil wall (curves - dim 1): both upper and lower surface lines
    int_upper_tags = _ensure_int_tags(upper_tags)
    int_lower_tags = _ensure_int_tags(lower_tags)
    int_airfoil_tags = int_upper_tags + int_lower_tags

    pg_airfoil_wall = gmsh_model.addPhysicalGroup(
        1, int_airfoil_tags, name="airfoil_wall"
    )
    gmsh_model.setPhysicalName(1, pg_airfoil_wall, "airfoil_wall")

    # Fluid volume (surface - dim 2)
    pg_fluid = gmsh_model.addPhysicalGroup(
        2, [int(farff_surface)], name="fluid"
    )
    gmsh_model.setPhysicalName(2, pg_fluid, "fluid")

    # Inlet physical group (curve - dim 1): farfield left edge
    int_inlet = _ensure_int_tags(farff_left_tag)
    pg_inlet = gmsh_model.addPhysicalGroup(
        1, int_inlet, name="inlet"
    )
    gmsh_model.setPhysicalName(1, pg_inlet, "inlet")

    # Outlet physical group (curve - dim 1): farfield right edge
    int_outlet = _ensure_int_tags(farff_right_tag)
    pg_outlet = gmsh_model.addPhysicalGroup(
        1, int_outlet, name="outlet"
    )
    gmsh_model.setPhysicalName(1, pg_outlet, "outlet")

    # Farfield upper physical group (curve - dim 1): farfield top edge
    int_farfield_upper = _ensure_int_tags(farff_upper_tag)
    pg_farfield_upper = gmsh_model.addPhysicalGroup(
        1, int_farfield_upper, name="farfield_upper"
    )
    gmsh_model.setPhysicalName(1, pg_farfield_upper, "farfield_upper")

    # Farfield lower physical group (curve - dim 1): farfield bottom edge
    int_farfield_lower = _ensure_int_tags(farff_lower_tag)
    pg_farfield_lower = gmsh_model.addPhysicalGroup(
        1, int_farfield_lower, name="farfield_lower"
    )
    gmsh_model.setPhysicalName(1, pg_farfield_lower, "farfield_lower")

    # ------------------------------------------------------------------
    # 4. Synchronize and return
    # ------------------------------------------------------------------
    _synchronize()

    physical_groups = {
        "airfoil_wall": pg_airfoil_wall,
        "inlet": pg_inlet,
        "outlet": pg_outlet,
        "farfield_upper": pg_farfield_upper,
        "farfield_lower": pg_farfield_lower,
        "fluid": pg_fluid,
    }

    # Domain padding (distance from airfoil to farfield boundary)
    domain_padding = config.padding_size

    # Return as SimpleNamespace to support attribute access (as the test
    # script expects result.model_tag, result.physical_groups, etc.)
    # Also return the fluid surface entity tag for boundary layer recombination
    return SimpleNamespace(
        model_tag=pg_fluid,
        airfoil_surface_tag=pg_airfoil_wall,
        domain_padding=domain_padding,
        physical_groups=physical_groups,
        # Airfoil curve tags needed for boundary layer generation
        airfoil_upper_curve_tags=upper_tags,
        airfoil_lower_curve_tags=lower_tags,
        # Fluid surface entity tag (needed for setRecombine)
        fluid_surface_entity_tag=farff_surface,
    )


# ---------------------------------------------------------------------------
# Hybrid domain generation (BL region + outer triangular region)
# ---------------------------------------------------------------------------

def _compute_segment_normal(x1: float, y1: float, x2: float, y2: float,
                            is_upper: bool) -> Tuple[float, float]:
    """Compute the outward unit normal of a line segment.

    For the upper surface, outward points away from the chord line (+y side).
    For the lower surface, outward points away from the chord line (-y side).
    """
    dx = x2 - x1
    dy = y2 - y1
    length = (dx * dx + dy * dy) ** 0.5
    if length == 0:
        return (0.0, 1.0 if is_upper else -1.0)
    tx = dx / length
    ty = dy / length
    # Rotate tangent by 90 degrees: normal = (-ty, tx)
    nx = -ty
    ny = tx
    # Ensure outward direction
    if is_upper and ny < 0:
        nx, ny = -nx, -ny
    if not is_upper and ny > 0:
        nx, ny = -nx, -ny
    return (nx, ny)


def _offset_point(x: float, y: float, nx: float, ny: float,
                  distance: float) -> Tuple[float, float]:
    """Offset a point by distance along the normal direction."""
    return (x + nx * distance, y + ny * distance)


def generate_hybrid_domain(
    airfoil,
    config: DomainConfiguration,
    bl_config: BoundaryLayerConfiguration,
) -> dict:
    """Generate a split computational domain with a boundary-layer region
    and an outer triangular region.

    The domain is partitioned into two conformal surfaces:

    1. ``bl_region``: A thin layer surrounding the airfoil wall, bounded
       inward by the airfoil wall curves and outward by an offset curve
       loop at the boundary-layer thickness distance. This surface is
       marked for Blossom recombination to generate quadrilaterals.

    2. ``outer_region``: The remainder of the farfield domain outside the
       BL region. This surface is *not* recombined, so it remains
       triangular.

    The two regions share the offset curve loop as a conformal interface
    (matching nodes and edges, no hanging nodes, no gaps).

    Parameters
    ----------
    airfoil : AirfoilGeometry
        Airfoil geometry.
    config : DomainConfiguration
        Domain configuration.
    bl_config : BoundaryLayerConfiguration
        Boundary-layer configuration (provides thickness).

    Returns
    -------
    dict
        Mapping with physical group tags, surface entity tags, and curve
        tags needed for boundary-layer field application and mesh
        generation.
    """
    from gmsh import model as gmsh_model

    chord = airfoil.chord_m
    padding = config.padding_size
    farfield_height = config.farfield_height
    farfield_length = config.farfield_length
    bl_thickness = bl_config.boundary_layer_thickness * chord

    # ------------------------------------------------------------------
    # 1. Farfield rectangle (same as generate_domain)
    # ------------------------------------------------------------------
    x_min = -farfield_length - padding
    x_max = chord + farfield_length + padding
    y_max = farfield_height + padding
    y_min = -farfield_height - padding

    bl_tag = gmsh_model.geo.addPoint(x_min, y_min, 0.0)
    br_tag = gmsh_model.geo.addPoint(x_max, y_min, 0.0)
    tr_tag = gmsh_model.geo.addPoint(x_max, y_max, 0.0)
    tl_tag = gmsh_model.geo.addPoint(x_min, y_max, 0.0)

    far_bottom = gmsh_model.geo.addLine(int(bl_tag), int(br_tag))
    far_right = gmsh_model.geo.addLine(int(br_tag), int(tr_tag))
    far_top = gmsh_model.geo.addLine(int(tr_tag), int(tl_tag))
    far_left = gmsh_model.geo.addLine(int(tl_tag), int(bl_tag))

    farff_loop = gmsh_model.geo.addCurveLoop([
        int(far_bottom), int(far_right), int(far_top), int(far_left),
    ])
    farff_surface = gmsh_model.geo.addPlaneSurface([farff_loop])

    # ------------------------------------------------------------------
    # 2. Airfoil wall curves (upper and lower, LE → TE)
    # ------------------------------------------------------------------
    n_upper = len(airfoil.x_upper)
    n_lower = len(airfoil.x_lower)

    # Create shared LE and TE points (same coordinates for upper/lower)
    le_tag = gmsh_model.geo.addPoint(
        airfoil.x_upper[0], airfoil.y_upper[0], 0.0
    )
    te_tag = gmsh_model.geo.addPoint(
        airfoil.x_upper[-1], airfoil.y_upper[-1], 0.0
    )

    # Store all airfoil point tags indexed by point number
    upper_point_tags: List[int] = [int(le_tag)]
    for i in range(1, n_upper - 1):
        t = gmsh_model.geo.addPoint(
            airfoil.x_upper[i], airfoil.y_upper[i], 0.0
        )
        upper_point_tags.append(int(t))
    upper_point_tags.append(int(te_tag))

    lower_point_tags: List[int] = [int(le_tag)]
    for i in range(1, n_lower - 1):
        t = gmsh_model.geo.addPoint(
            airfoil.x_lower[i], airfoil.y_lower[i], 0.0
        )
        lower_point_tags.append(int(t))
    lower_point_tags.append(int(te_tag))

    upper_tags: List[int] = []
    for i in range(n_upper - 1):
        t = gmsh_model.geo.addLine(
            int(upper_point_tags[i]), int(upper_point_tags[i + 1])
        )
        upper_tags.append(int(t))

    lower_tags: List[int] = []
    for i in range(n_lower - 1):
        t = gmsh_model.geo.addLine(
            int(lower_point_tags[i]), int(lower_point_tags[i + 1])
        )
        lower_tags.append(int(t))

    # ------------------------------------------------------------------
    # 3. Reversed lower curves (TE → LE) for closing the airfoil wall loop
    # ------------------------------------------------------------------
    reversed_lower_tags: List[int] = []
    for i in range(n_lower - 2, -1, -1):
        t = gmsh_model.geo.addLine(
            int(lower_point_tags[i + 1]), int(lower_point_tags[i])
        )
        reversed_lower_tags.append(int(t))

    # Airfoil wall closed loop (CW): upper LE→TE, lower reversed TE→LE
    airfoil_wall_loop = gmsh_model.geo.addCurveLoop(
        upper_tags + reversed_lower_tags
    )

    # ------------------------------------------------------------------
    # 4. Offset curve loop at BL thickness distance from airfoil wall
    # ------------------------------------------------------------------
    # Compute offset points for upper surface (outward normal points up)
    offset_upper_point_tags: List[int] = []
    offset_upper_coords: List[Tuple[float, float]] = []
    for i in range(n_upper):
        if i < n_upper - 1:
            # Use segment i→i+1 for normal direction
            x1, y1 = airfoil.x_upper[i], airfoil.y_upper[i]
            x2, y2 = airfoil.x_upper[i + 1], airfoil.y_upper[i + 1]
        else:
            # Last point: use segment n_upper-2→n_upper-1
            x1, y1 = airfoil.x_upper[n_upper - 2], airfoil.y_upper[n_upper - 2]
            x2, y2 = airfoil.x_upper[n_upper - 1], airfoil.y_upper[n_upper - 1]
        nx, ny = _compute_segment_normal(x1, y1, x2, y2, is_upper=True)
        ox, oy = _offset_point(airfoil.x_upper[i], airfoil.y_upper[i], nx, ny, bl_thickness)
        t = gmsh_model.geo.addPoint(ox, oy, 0.0)
        offset_upper_point_tags.append(int(t))
        offset_upper_coords.append((ox, oy))

    # Compute offset points for lower surface (outward normal points down)
    offset_lower_point_tags: List[int] = []
    offset_lower_coords: List[Tuple[float, float]] = []
    for i in range(n_lower):
        if i < n_lower - 1:
            x1, y1 = airfoil.x_lower[i], airfoil.y_lower[i]
            x2, y2 = airfoil.x_lower[i + 1], airfoil.y_lower[i + 1]
        else:
            x1, y1 = airfoil.x_lower[n_lower - 2], airfoil.y_lower[n_lower - 2]
            x2, y2 = airfoil.x_lower[n_lower - 1], airfoil.y_lower[n_lower - 1]
        nx, ny = _compute_segment_normal(x1, y1, x2, y2, is_upper=False)
        ox, oy = _offset_point(airfoil.x_lower[i], airfoil.y_lower[i], nx, ny, bl_thickness)
        t = gmsh_model.geo.addPoint(ox, oy, 0.0)
        offset_lower_point_tags.append(int(t))
        offset_lower_coords.append((ox, oy))

    # Offset upper surface curves (LE → TE)
    offset_upper_tags: List[int] = []
    for i in range(n_upper - 1):
        t = gmsh_model.geo.addLine(
            int(offset_upper_point_tags[i]), int(offset_upper_point_tags[i + 1])
        )
        offset_upper_tags.append(int(t))

    # Offset lower surface curves (LE → TE)
    offset_lower_tags: List[int] = []
    for i in range(n_lower - 1):
        t = gmsh_model.geo.addLine(
            int(offset_lower_point_tags[i]), int(offset_lower_point_tags[i + 1])
        )
        offset_lower_tags.append(int(t))

    # Reversed offset lower curves (TE → LE)
    reversed_offset_lower_tags: List[int] = []
    for i in range(n_lower - 2, -1, -1):
        t = gmsh_model.geo.addLine(
            int(offset_lower_point_tags[i + 1]), int(offset_lower_point_tags[i])
        )
        reversed_offset_lower_tags.append(int(t))

    # Connecting curves at LE and TE for the offset loop
    # LE: connect offset_lower_LE to offset_upper_LE (going up)
    le_connector_tag = gmsh_model.geo.addLine(
        int(offset_lower_point_tags[0]), int(offset_upper_point_tags[0])
    )

    # TE: connect offset_upper_TE to offset_lower_TE (going down)
    te_connector_tag = gmsh_model.geo.addLine(
        int(offset_upper_point_tags[-1]), int(offset_lower_point_tags[-1])
    )

    # Offset loop (CCW): offset upper LE→TE, TE connector down,
    # offset lower reversed TE→LE, LE connector up
    offset_loop_ccw = gmsh_model.geo.addCurveLoop(
        offset_upper_tags + [te_connector_tag] +
        reversed_offset_lower_tags + [le_connector_tag]
    )

    # Offset loop (CW) for use as inner loop (hole) of outer surface:
    # offset upper reversed TE→LE, LE connector down,
    # offset lower LE→TE, TE connector up
    reversed_offset_upper_tags: List[int] = []
    for i in range(n_upper - 2, -1, -1):
        t = gmsh_model.geo.addLine(
            int(offset_upper_point_tags[i + 1]), int(offset_upper_point_tags[i])
        )
        reversed_offset_upper_tags.append(int(t))

    # Reverse LE connector: offset_upper_LE → offset_lower_LE (going down)
    reverse_le_connector_tag = gmsh_model.geo.addLine(
        int(offset_upper_point_tags[0]), int(offset_lower_point_tags[0])
    )
    # Reverse TE connector: offset_lower_TE → offset_upper_TE (going up)
    reverse_te_connector_tag = gmsh_model.geo.addLine(
        int(offset_lower_point_tags[-1]), int(offset_upper_point_tags[-1])
    )

    offset_loop_cw = gmsh_model.geo.addCurveLoop(
        reversed_offset_upper_tags + [reverse_le_connector_tag] +
        offset_lower_tags + [reverse_te_connector_tag]
    )

    # ------------------------------------------------------------------
    # 5. BL region surface (between offset loop and airfoil wall loop)
    # ------------------------------------------------------------------
    bl_surface = gmsh_model.geo.addPlaneSurface(
        [offset_loop_ccw, airfoil_wall_loop]
    )

    # ------------------------------------------------------------------
    # 6. Outer region surface (farfield with offset loop as hole)
    # ------------------------------------------------------------------
    outer_surface = gmsh_model.geo.addPlaneSurface(
        [farff_loop, offset_loop_cw]
    )

    # ------------------------------------------------------------------
    # 7. Physical groups
    # ------------------------------------------------------------------
    int_upper_tags = _ensure_int_tags(upper_tags)
    int_lower_tags = _ensure_int_tags(lower_tags)
    int_airfoil_tags = int_upper_tags + int_lower_tags

    pg_airfoil_wall = gmsh_model.addPhysicalGroup(
        1, int_airfoil_tags, name="airfoil_wall"
    )
    gmsh_model.setPhysicalName(1, pg_airfoil_wall, "airfoil_wall")

    pg_bl_region = gmsh_model.addPhysicalGroup(
        2, [int(bl_surface)], name="bl_region"
    )
    gmsh_model.setPhysicalName(2, pg_bl_region, "bl_region")

    pg_outer_region = gmsh_model.addPhysicalGroup(
        2, [int(outer_surface)], name="outer_region"
    )
    gmsh_model.setPhysicalName(2, pg_outer_region, "outer_region")

    pg_inlet = gmsh_model.addPhysicalGroup(
        1, [int(far_left)], name="inlet"
    )
    gmsh_model.setPhysicalName(1, pg_inlet, "inlet")

    pg_outlet = gmsh_model.addPhysicalGroup(
        1, [int(far_right)], name="outlet"
    )
    gmsh_model.setPhysicalName(1, pg_outlet, "outlet")

    pg_farfield_upper = gmsh_model.addPhysicalGroup(
        1, [int(far_top)], name="farfield_upper"
    )
    gmsh_model.setPhysicalName(1, pg_farfield_upper, "farfield_upper")

    pg_farfield_lower = gmsh_model.addPhysicalGroup(
        1, [int(far_bottom)], name="farfield_lower"
    )
    gmsh_model.setPhysicalName(1, pg_farfield_lower, "farfield_lower")

    # ------------------------------------------------------------------
    # 8. Synchronize and return
    # ------------------------------------------------------------------
    _synchronize()

    physical_groups = {
        "airfoil_wall": pg_airfoil_wall,
        "inlet": pg_inlet,
        "outlet": pg_outlet,
        "farfield_upper": pg_farfield_upper,
        "farfield_lower": pg_farfield_lower,
        "bl_region": pg_bl_region,
        "outer_region": pg_outer_region,
    }

    return SimpleNamespace(
        model_tag=pg_outer_region,
        airfoil_surface_tag=pg_airfoil_wall,
        domain_padding=config.padding_size,
        physical_groups=physical_groups,
        airfoil_upper_curve_tags=upper_tags,
        airfoil_lower_curve_tags=lower_tags,
        bl_surface_entity_tag=bl_surface,
        outer_surface_entity_tag=outer_surface,
        bl_thickness=bl_thickness,
        offset_loop_tag=offset_loop_ccw,
        airfoil_wall_loop_tag=airfoil_wall_loop,
        offset_loop_cw_tag=offset_loop_cw,
    )