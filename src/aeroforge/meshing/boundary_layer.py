"""Boundary layer mesh generation using Gmsh's BoundaryLayer field.

This module provides functions to create and configure boundary layer
meshes around airfoil geometries using Gmsh's built-in BoundaryLayer
mesh field. The boundary layer consists of quadrilateral elements
adjacent to the airfoil wall, transitioning smoothly to the outer
triangular mesh.

References
----------
- Gmsh 4.15+ BoundaryLayer field documentation
- "Boundary Layer Mesh Generation" by Mavriplis (2003)
"""

from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

import gmsh
import numpy as np

from aeroforge.meshing.config import (
    MeshConfiguration,
    BoundaryLayerConfiguration,
)
from aeroforge.core.units import Q, ureg


def geometric_progression_total_thickness(
    first_layer_height: float,
    growth_ratio: float,
    num_layers: int,
) -> float:
    """Compute total boundary layer thickness from geometric progression.

    The thickness of N layers with first layer height h1 and growth ratio r is:

    H = h1 * (r^N - 1) / (r - 1)    for r != 1
    H = N * h1                       for r == 1

    Parameters
    ----------
    first_layer_height : float
        Height of the first layer (m).
    growth_ratio : float
        Geometric growth factor between successive layers (r >= 1).
    num_layers : int
        Number of layers (N >= 1).

    Returns
    -------
    float
        Total boundary layer thickness (m).
    """
    if abs(growth_ratio - 1.0) < 1e-12:
        return num_layers * first_layer_height
    return first_layer_height * (growth_ratio ** num_layers - 1) / (growth_ratio - 1)


def geometric_progression_layer_heights(
    first_layer_height: float,
    growth_ratio: float,
    num_layers: int,
) -> List[float]:
    """Compute individual layer heights for a geometric progression.

    Parameters
    ----------
    first_layer_height : float
        Height of the first layer (m).
    growth_ratio : float
        Geometric growth factor between successive layers.
    num_layers : int
        Number of layers.

    Returns
    -------
    List[float]
        List of layer heights from wall to outer edge.
    """
    heights = []
    h = first_layer_height
    for _ in range(num_layers):
        heights.append(h)
        h *= growth_ratio
    return heights


def compute_first_cell_centre_distance(
    target_y_plus: float,
    dynamic_viscosity: float,
    density: float,
    friction_velocity: float = None,
    wall_shear_stress: float = None,
) -> float:
    """Compute required first cell centre distance for target y+.

    y+ = rho * u_tau * d1 / mu

    Therefore: d1 = y+ * mu / (rho * u_tau)

    If wall shear stress (tau_w) is provided:
        u_tau = sqrt(tau_w / rho)

    Parameters
    ----------
    target_y_plus : float
        Target dimensionless wall distance y+.
    dynamic_viscosity : float
        Dynamic viscosity mu (Pa·s).
    density : float
        Density rho (kg/m³).
    friction_velocity : float, optional
        Friction velocity u_tau (m/s). If not provided, wall_shear_stress must be given.
    wall_shear_stress : float, optional
        Wall shear stress tau_w (Pa). Used to compute u_tau if friction_velocity not given.

    Returns
    -------
    float
        Required first cell centre distance d1 (m).

    Raises
    ------
    ValueError
        If neither friction_velocity nor wall_shear_stress is provided.
    """
    if friction_velocity is None:
        if wall_shear_stress is None:
            raise ValueError("Either friction_velocity or wall_shear_stress must be provided")
        friction_velocity = (wall_shear_stress / density) ** 0.5

    if friction_velocity <= 0:
        raise ValueError("Friction velocity must be positive")

    d1 = target_y_plus * dynamic_viscosity / (density * friction_velocity)
    return d1


def compute_achieved_y_plus(
    measured_first_cell_centre_distance: float,
    dynamic_viscosity: float,
    density: float,
    friction_velocity: float = None,
    wall_shear_stress: float = None,
) -> float:
    """Compute achieved y+ from actual mesh geometry.

    y+ = rho * u_tau * d1 / mu

    Parameters
    ----------
    measured_first_cell_centre_distance : float
        Actual wall-to-first-cell-centre distance from mesh (m).
    dynamic_viscosity : float
        Dynamic viscosity mu (Pa·s).
    density : float
        Density rho (kg/m³).
    friction_velocity : float, optional
        Friction velocity u_tau (m/s).
    wall_shear_stress : float, optional
        Wall shear stress tau_w (Pa).

    Returns
    -------
    float
        Achieved y+ value.
    """
    if friction_velocity is None:
        if wall_shear_stress is None:
            raise ValueError("Either friction_velocity or wall_shear_stress must be provided")
        friction_velocity = (wall_shear_stress / density) ** 0.5

    y_plus = density * friction_velocity * measured_first_cell_centre_distance / dynamic_viscosity
    return y_plus


def add_boundary_layer_field(
    airfoil_curve_tags: List[int],
    config: BoundaryLayerConfiguration,
    chord: float = 1.0,
    fluid_surface_entity_tag: Optional[int] = None,
    bl_surface_entity_tag: Optional[int] = None,
) -> int:
    """Add a Gmsh BoundaryLayer mesh field for the airfoil wall.

    Creates a boundary layer field that generates quadrilateral elements
    adjacent to the specified curves with geometric progression.

    Parameters
    ----------
    airfoil_curve_tags : List[int]
        Gmsh curve tags representing the airfoil wall (both upper and lower).
    config : BoundaryLayerConfiguration
        Boundary layer configuration parameters.
    chord : float
        Airfoil chord length (m). Used to scale boundary layer parameters
        that are specified as fractions of chord.
    fluid_surface_entity_tag : int, optional
        Gmsh entity tag of the fluid surface (dimension 2). If provided,
        enables Blossom recombination on this entire surface to generate
        quadrilaterals. Using this converts ALL fluid elements to quads
        (surface-wide recombination), not just boundary-layer elements.
    bl_surface_entity_tag : int, optional
        Gmsh entity tag of the boundary-layer region surface (dimension 2).
        If provided, enables Blossom recombination only on this surface,
        producing a genuine hybrid mesh: quadrilaterals in the BL region
        and triangles in the outer region. This is the recommended
        parameter for hybrid meshing.

    Returns
    -------
    int
        The Gmsh field tag for the created BoundaryLayer field.

    Notes
    -----
    The BoundaryLayer field in Gmsh 4.15+ uses these parameters:
    - CurvesList: List of curve tags to apply boundary layer to
    - Size: First layer size (h1)
    - Ratio: Growth ratio (r)
    - Thickness: Total boundary layer thickness (H)
    - Quads: 1 to generate quadrilaterals, 0 for triangles

    To actually generate quadrilaterals, a surface must be marked for
    recombination via gmsh.model.mesh.setRecombine(2, surface_tag).
    Use ``bl_surface_entity_tag`` for a genuine hybrid mesh (BL quads +
    outer triangles). Use ``fluid_surface_entity_tag`` only when
    surface-wide recombination is intended (all quads, no triangles).
    """
    # Compute actual dimensions from chord-fraction config
    total_thickness = config.boundary_layer_thickness * chord
    growth_ratio = config.boundary_layer_growth_rate
    num_layers = config.boundary_layer_layers

    # Compute first layer size from total thickness, growth ratio, and num layers
    # H = h1 * (r^N - 1) / (r - 1)  =>  h1 = H * (r - 1) / (r^N - 1)
    if abs(growth_ratio - 1.0) < 1e-12:
        first_layer_size = total_thickness / num_layers
    else:
        first_layer_size = total_thickness * (growth_ratio - 1) / (growth_ratio ** num_layers - 1)

    # Create the BoundaryLayer field
    bl_field = gmsh.model.mesh.field.add("BoundaryLayer")

    # Set the curves to apply boundary layer to
    gmsh.model.mesh.field.setNumbers(bl_field, "CurvesList", airfoil_curve_tags)

    # Set boundary layer parameters
    gmsh.model.mesh.field.setNumber(bl_field, "Size", first_layer_size)
    gmsh.model.mesh.field.setNumber(bl_field, "Ratio", growth_ratio)
    gmsh.model.mesh.field.setNumber(bl_field, "Thickness", total_thickness)
    gmsh.model.mesh.field.setNumber(bl_field, "Quads", 1)  # Generate quadrilaterals

    # Apply as boundary layer field
    gmsh.model.mesh.field.setAsBoundaryLayer(bl_field)

    # Enable Blossom recombination on the BL region surface for hybrid mesh
    if bl_surface_entity_tag is not None:
        gmsh.model.mesh.setRecombine(2, bl_surface_entity_tag)
    # Fallback: surface-wide recombination on the entire fluid surface
    elif fluid_surface_entity_tag is not None:
        gmsh.model.mesh.setRecombine(2, fluid_surface_entity_tag)

    return bl_field


def _get_node_coords(nt: int) -> Tuple[float, float]:
    """Return (x, y) coordinates for a node tag."""
    result = gmsh.model.mesh.getNode(int(nt))
    coords = result[0]  # numpy array of shape (3,) = (x, y, z)
    return (float(coords[0]), float(coords[1]))


def _get_wall_node_set(
    airfoil_curve_tags: List[int],
) -> Set[int]:
    """Get the set of all node tags lying on the airfoil wall curves.

    Uses ``includeBoundary=True`` because airfoil wall segments are often
    short enough that Gmsh places no interior mesh nodes on them; the only
    nodes are the segment endpoints (boundary nodes).
    """
    wall_nodes: Set[int] = set()
    for curve_tag in airfoil_curve_tags:
        node_tags, _, _ = gmsh.model.mesh.getNodes(
            1, curve_tag, includeBoundary=True
        )
        wall_nodes.update(int(n) for n in node_tags)
    return wall_nodes


def _get_element_node_tags(elem_tag: int) -> List[int]:
    """Return the node tags of a single element."""
    result = gmsh.model.mesh.getElement(int(elem_tag))
    node_tags = result[1]
    return [int(n) for n in node_tags]


def _get_node_coordinates(node_tags: List[int]) -> np.ndarray:
    """Return (N, 2) array of x,y coordinates for the given node tags."""
    coords = []
    for nt in node_tags:
        x, y = _get_node_coords(nt)
        coords.append((x, y))
    return np.array(coords, dtype=float)


def _element_centroid(node_tags: List[int]) -> np.ndarray:
    """Compute the geometric centroid of an element from its node coordinates."""
    coords = _get_node_coordinates(node_tags)
    return coords.mean(axis=0)


def get_wall_adjacent_elements(
    airfoil_curve_tags: List[int],
    element_type: Optional[int] = None,
) -> Dict[int, List[int]]:
    """Identify 2D elements adjacent to the airfoil wall.

    Parameters
    ----------
    airfoil_curve_tags : List[int]
        Gmsh curve tags representing the airfoil wall.
    element_type : int, optional
        Gmsh element type filter (2=triangle, 3=quadrilateral).
        If None, all 2D element types are considered.

    Returns
    -------
    Dict[int, List[int]]
        Mapping from element tag to list of shared wall node tags, for
        every 2D element that shares at least one node with the wall.
    """
    wall_nodes = _get_wall_node_set(airfoil_curve_tags)
    if not wall_nodes:
        return {}

    elem_types, elem_tags, _ = gmsh.model.mesh.getElements(2)
    adjacent: Dict[int, List[int]] = {}

    for etype, tags in zip(elem_types, elem_tags):
        et = int(etype)
        if element_type is not None and et != element_type:
            continue
        for tag in tags:
            node_tags = _get_element_node_tags(int(tag))
            shared = [n for n in node_tags if n in wall_nodes]
            if shared:
                adjacent[int(tag)] = shared

    return adjacent


def classify_quads_by_wall_proximity(
    airfoil_curve_tags: List[int],
) -> Dict[str, List[int]]:
    """Classify quadrilateral elements by their adjacency to the airfoil wall.

    Quads that share at least one node with a wall curve are classified
    as boundary-layer (BL) quads. All other quads are classified as
    outer-region quads.

    Parameters
    ----------
    airfoil_curve_tags : List[int]
        Gmsh curve tags representing the airfoil wall.

    Returns
    -------
    Dict[str, List[int]]
        Dictionary with keys ``"bl_quads"`` and ``"outer_quads"``, each
        mapping to a list of quadrilateral element tags.
    """
    wall_adj = get_wall_adjacent_elements(airfoil_curve_tags, element_type=3)
    bl_quads = sorted(wall_adj.keys())

    elem_types, elem_tags, _ = gmsh.model.mesh.getElements(2)
    all_quads: List[int] = []
    for etype, tags in zip(elem_types, elem_tags):
        if int(etype) == 3:
            all_quads.extend(int(t) for t in tags)

    bl_set = set(bl_quads)
    outer_quads = sorted(q for q in all_quads if q not in bl_set)

    return {
        "bl_quads": bl_quads,
        "outer_quads": outer_quads,
    }


def measure_first_cell_centre_distance(
    airfoil_curve_tags: List[int],
) -> Dict[str, float]:
    """Measure the actual first cell centre distance from mesh connectivity.

    Identifies airfoil wall segments and their adjacent fluid elements,
    computes element centroids and local wall normals, and reports
    wall-normal distances from the wall to adjacent cell centres.

    Parameters
    ----------
    airfoil_curve_tags : List[int]
        Gmsh curve tags representing the airfoil wall.

    Returns
    -------
    Dict[str, float]
        Dictionary with:
        - ``min`` : minimum wall-normal distance (m)
        - ``max`` : maximum wall-normal distance (m)
        - ``mean`` : mean wall-normal distance (m)
        - ``count`` : number of wall-adjacent fluid elements measured
        - ``first_layer_thickness`` : distance from wall to outermost
          centroid of the first layer of elements (m)

    Notes
    -----
    The wall-normal direction is approximated by the average normal of
    the wall curve segments adjacent to each element. The distance is
    computed as the projection of (centroid - nearest_wall_node) onto
    the local wall normal.

    This does not substitute nearest-node distance for wall-normal
    cell-centre distance.
    """
    wall_nodes = _get_wall_node_set(airfoil_curve_tags)
    if not wall_nodes:
        return {
            "min": float("nan"),
            "max": float("nan"),
            "mean": float("nan"),
            "count": 0,
            "first_layer_thickness": float("nan"),
        }

    # Wall node coordinates
    wall_coords: Dict[int, np.ndarray] = {}
    for nt in wall_nodes:
        x, y = _get_node_coords(nt)
        wall_coords[nt] = np.array([x, y], dtype=float)

    # Get all 2D elements adjacent to wall
    adjacent = get_wall_adjacent_elements(airfoil_curve_tags)
    if not adjacent:
        return {
            "min": float("nan"),
            "max": float("nan"),
            "mean": float("nan"),
            "count": 0,
            "first_layer_thickness": float("nan"),
        }

    # For each wall-adjacent element, compute wall-normal distance
    distances: List[float] = []
    centroids: List[np.ndarray] = []

    for elem_tag, shared_nodes in adjacent.items():
        node_tags = _get_element_node_tags(elem_tag)
        centroid = _element_centroid(node_tags)
        centroids.append(centroid)

        # Local wall normal: average of normals of wall segments
        # adjacent to the shared wall nodes. Approximate by using the
        # vector from the nearest wall node to the centroid, projected
        # onto a normal direction estimated from wall geometry.
        # We compute the wall normal as the normalized average of
        # (wall_node_next - wall_node_prev) rotated by 90 degrees.
        normal_sum = np.array([0.0, 0.0])
        normal_count = 0

        # Find wall curve segments adjacent to this element
        for curve_tag in airfoil_curve_tags:
            try:
                cnodes, _, _ = gmsh.model.mesh.getNodes(1, curve_tag, includeBoundary=True)
                cnodes = [int(n) for n in cnodes]
            except Exception:
                continue
            # Check if any shared node is on this curve
            shared_on_curve = [n for n in shared_nodes if n in cnodes]
            if not shared_on_curve:
                continue
            for sn in shared_on_curve:
                idx = cnodes.index(sn)
                # Get neighbors on the curve
                prev_idx = (idx - 1) % len(cnodes)
                next_idx = (idx + 1) % len(cnodes)
                p_prev = wall_coords[cnodes[prev_idx]]
                p_next = wall_coords[cnodes[next_idx]]
                # Tangent
                tangent = p_next - p_prev
                t_norm = np.linalg.norm(tangent)
                if t_norm > 0:
                    tangent = tangent / t_norm
                    # Normal (rotate 90 deg CCW)
                    normal = np.array([-tangent[1], tangent[0]])
                    normal_sum += normal
                    normal_count += 1

        if normal_count > 0:
            wall_normal = normal_sum / normal_count
            wall_normal = wall_normal / np.linalg.norm(wall_normal)
        else:
            wall_normal = np.array([0.0, 1.0])  # fallback

        # Distance from nearest wall node to centroid, projected onto normal
        nearest_wall_node = min(shared_nodes, key=lambda n: np.linalg.norm(centroid - wall_coords[n]))
        nearest_point = wall_coords[nearest_wall_node]
        wall_to_centroid = centroid - nearest_point
        signed_distance = float(np.dot(wall_to_centroid, wall_normal))
        distance = abs(signed_distance)

        distances.append(distance)

    distances_arr = np.array(distances, dtype=float)
    centroids_arr = np.array(centroids, dtype=float)

    # First-layer thickness: max distance among wall-adjacent elements
    # (distance from wall to the outermost centroid of the first layer)
    first_layer_thickness = float(np.max(distances_arr)) if distances_arr.size > 0 else float("nan")

    return {
        "min": float(np.min(distances_arr)) if distances_arr.size > 0 else float("nan"),
        "max": float(np.max(distances_arr)) if distances_arr.size > 0 else float("nan"),
        "mean": float(np.mean(distances_arr)) if distances_arr.size > 0 else float("nan"),
        "count": int(distances_arr.size),
        "first_layer_thickness": first_layer_thickness,
    }


def get_boundary_layer_rows(
    airfoil_curve_tags: List[int],
    num_layers: int = 5,
) -> List[Dict[str, object]]:
    """Identify successive boundary-layer rows from the wall outward.

    Uses BFS-like expansion from wall-adjacent elements to identify
    layers of elements moving away from the airfoil wall.

    Parameters
    ----------
    airfoil_curve_tags : List[int]
        Gmsh curve tags representing the airfoil wall.
    num_layers : int
        Number of layers to identify (default: 5).

    Returns
    -------
    List[Dict[str, object]]
        List of layer dictionaries, each with:
        - ``layer`` : layer index (1 = adjacent to wall)
        - ``element_tags`` : list of element tags in this layer
        - ``element_count`` : number of elements
        - ``mean_distance_from_wall`` : mean wall-normal distance (m)
    """
    wall_nodes = _get_wall_node_set(airfoil_curve_tags)
    if not wall_nodes:
        return []

    # Get all 2D elements with their node connectivity
    elem_types, elem_tags, _ = gmsh.model.mesh.getElements(2)
    all_elements: Dict[int, List[int]] = {}
    for etype, tags in zip(elem_types, elem_tags):
        for tag in tags:
            all_elements[int(tag)] = _get_element_node_tags(int(tag))

    # Find wall-adjacent elements (layer 1)
    layer_1_tags: List[int] = []
    layer_1_nodes: Set[int] = set()
    for elem_tag, node_tags in all_elements.items():
        shared = [n for n in node_tags if n in wall_nodes]
        if shared:
            layer_1_tags.append(elem_tag)
            layer_1_nodes.update(node_tags)

    if not layer_1_tags:
        return []

    layers: List[Dict[str, object]] = []
    visited: Set[int] = set(layer_1_tags)
    current_layer_tags = layer_1_tags
    current_layer_nodes = layer_1_nodes

    wall_coords: Dict[int, np.ndarray] = {}
    for nt in wall_nodes:
        x, y = _get_node_coords(nt)
        wall_coords[nt] = np.array([x, y], dtype=float)

    for layer_idx in range(1, num_layers + 1):
        if layer_idx == 1:
            layer_tags = layer_1_tags
            layer_nodes = layer_1_nodes
        else:
            # Expand: find unvisited elements sharing nodes with current layer
            next_tags: List[int] = []
            next_nodes: Set[int] = set()
            for elem_tag, node_tags in all_elements.items():
                if elem_tag in visited:
                    continue
                shared = [n for n in node_tags if n in current_layer_nodes]
                if shared:
                    next_tags.append(elem_tag)
                    next_nodes.update(node_tags)
                    visited.add(elem_tag)
            layer_tags = next_tags
            layer_nodes = next_nodes
            if not layer_tags:
                break

        # Compute mean distance from wall for this layer
        distances: List[float] = []
        for elem_tag in layer_tags:
            centroid = _element_centroid(all_elements[int(elem_tag)])
            # Distance to nearest wall node
            min_dist = min(
                np.linalg.norm(centroid - wall_coords[wn]) for wn in wall_nodes
            )
            distances.append(min_dist)

        distances_arr = np.array(distances, dtype=float) if distances else np.array([0.0])
        layers.append({
            "layer": layer_idx,
            "element_tags": sorted(layer_tags),
            "element_count": len(layer_tags),
            "mean_distance_from_wall": float(np.mean(distances_arr)) if distances_arr.size > 0 else 0.0,
            "min_distance_from_wall": float(np.min(distances_arr)) if distances_arr.size > 0 else 0.0,
            "max_distance_from_wall": float(np.max(distances_arr)) if distances_arr.size > 0 else 0.0,
        })

        current_layer_tags = layer_tags
        current_layer_nodes = layer_nodes

    return layers


__all__ = [
    "geometric_progression_total_thickness",
    "geometric_progression_layer_heights",
    "compute_first_cell_centre_distance",
    "compute_achieved_y_plus",
    "add_boundary_layer_field",
    "measure_first_cell_centre_distance",
    "get_wall_adjacent_elements",
    "classify_quads_by_wall_proximity",
    "get_boundary_layer_rows",
]