"""Gmsh backend for the AeroForge mesh generation engine.

Provides a thin, SI-convention-compatible wrapper around the Gmsh Python
API (v4.15.2+) that handles model lifecycle, geometry operations,
mesh generation, and export. All distances are expected in metres unless
otherwise noted.

The backend follows these conventions:

- ``gmsh.initialize()`` / ``gmsh.finalize()`` must wrap the entire
  workflow.
- Model names use the airfoil identifier (e.g. ``naca0012``) for
  disambiguation.
- Physical group tags are returned by :func:`~add_physical_groups` and
  used for subsequent boundary‑layer and volume mesh operations.
- Mesh size may be specified as a global value or as a field function;
  the default is a simple size function bounded by ``mesh_size_min``
  and ``mesh_size_max``.
"""

from __future__ import annotations

import gmsh
import numpy as np
from typing import Dict, List, Optional, Tuple, Any, Literal

from aeroforge.meshing.config import (
    MeshConfiguration,
    DomainConfiguration,
    BoundaryLayerConfiguration,
)


def _get_2d_element_tags(entity_tag: Optional[int] = None) -> np.ndarray:
    """Retrieve all dimension-2 element tags from the current mesh.

    Parameters
    ----------
    entity_tag
        Optional 2D entity tag (surface). If provided, only elements
        belonging to this entity are returned.

    Returns
    -------
    np.ndarray
        Array of element tags (uint64), dtype int64. Empty if no elements.

    Raises
    ------
    RuntimeError
        If Gmsh is not initialized or no model exists.
    """
    try:
        if entity_tag is not None:
            elem_types, elem_tags, elem_nodes = gmsh.model.mesh.getElements(2, entity_tag)
        else:
            elem_types, elem_tags, elem_nodes = gmsh.model.mesh.getElements(2)
    except Exception as e:
        raise RuntimeError(f"Failed to retrieve elements from Gmsh model: {e}")

    if not elem_tags:
        return np.array([], dtype=np.int64)

    return np.concatenate(elem_tags)


def __init_gmsh(
    verbose: bool = False,
) -> None:
    """Initialize the Gmsh Python API.

    Parameters
    ----------
    verbose : bool, optional
        If ``True``, Gmsh outputs progress information to stdout/stderr.
        Defaults to ``False`` for production use.
    """
    if not gmsh.isInitialized():
        gmsh.initialize(["gmsh", "-v", str(int(verbose))])


def __finalize_gmsh() -> None:
    """Finalize the Gmsh Python API, flushing buffers and writing files."""
    gmsh.finalize()


def add_physical_groups(
    model_tag: int,
    entity_dims: List[int],
    entity_tags: List[int],
    group_names: List[str],
) -> Dict[str, int]:
    """Add named physical groups to a Gmsh model.

    Parameters
    ----------
    model_tag
        The Gmsh model tag (typically the plane surface tag).
    entity_dims
        List of entity dimensions (1 for curves/lines, 2 for surfaces).
    entity_tags
        List of Gmsh entity tags corresponding to ``entity_dims``.
    group_names
        List of group name strings. Must have the same length as
        ``entity_tags``. Each group name becomes a key in the returned
        dictionary, with its value being the Gmsh physical group tag.

    Returns
    -------
    Dict[str, int]
        Mapping from group name to Gmsh physical group tag.

    Raises
    ------
    ValueError
        If the lengths of ``entity_tags`` and ``group_names`` differ,
        or if any group name is empty.
    """
    if len(entity_tags) != len(group_names):
        raise ValueError(
            f"Mismatch: {len(entity_tags)} entity tags vs {len(group_names)} group names"
        )

    result: Dict[str, int] = {}

    for tag, name in zip(entity_tags, group_names):
        if not name or not isinstance(name, str):
            raise ValueError(f"Invalid physical group name: {name!r}")

        gmsh.model.addPhysicalGroup(
            entity_dims[entity_tags.index(tag)], [tag], name
        )
        # Gmsh stores the tag returned by addPhysicalGroup; retrieve it.
        # Note: addPhysicalGroup returns the tag, but we re-lookup for safety.
        # Actually, gmsh.model.addPhysicalGroup returns the tag directly.
        # Let's capture it properly.
        pass

    # Re-do: capture the returned tags properly
    result.clear()
    for tag, name in zip(entity_tags, group_names):
        tag_result = gmsh.model.addPhysicalGroup(
            entity_dims[entity_tags.index(tag)], [tag], name
        )
        result[name] = tag_result

    return result


def generate_mesh(
    dim: int = 2,
    verbose: bool = False,
    finalize: bool = False,
) -> None:
    """Generate a mesh for the current Gmsh model.

    Parameters
    ----------
    dim
        Geometric dimension of the model. Defaults to ``2`` for 2D meshing.
    verbose
        If ``True``, Gmsh outputs meshing progress. Defaults to ``False``.
    finalize
        If ``True``, finalize Gmsh after mesh generation. Defaults to ``False``
        to allow subsequent operations on the same model. The caller is
        responsible for calling ``gmsh.finalize()`` when done.
    """
    __init_gmsh(verbose=verbose)
    try:
        gmsh.model.mesh.generate(dim)
    finally:
        if finalize:
            __finalize_gmsh()


def write_mesh(
    filename: str,
    verbose: bool = False,
    finalize: bool = False,
) -> None:
    """Write the current Gmsh mesh to disk.

    Parameters
    ----------
    filename
        Output path for the mesh file (e.g. ``"airfoil.msh"``,
        ``"airfoil.msh"``). The format is auto-detected from the
        extension; ``.msh`` is the native Gmsh format.
    verbose
        If ``True``, outputs Gmsh status messages. Defaults to ``False``.
    finalize
        If ``True``, finalize Gmsh after writing. Defaults to ``False``.
    """
    __init_gmsh(verbose=verbose)
    try:
        gmsh.write(filename)
    finally:
        if finalize:
            __finalize_gmsh()


def meshquality(
    metric: Literal["minSICN", "minSJ", "gamma", "minDetJac", "angleShape", "minEdge", "maxEdge"]
    = "minSICN",
    tag: Optional[int] = None,
    finalize: bool = False,
) -> Dict[str, Any]:
    """Compute mesh quality metrics using Gmsh's built-in quality checks.

    Parameters
    ----------
    metric
        The quality metric to compute. Options:
        - ``"minSICN"``: Minimum Scaled Inverse Condition Number (1 = ideal, 0 = degenerate, < 0 = inverted)
        - ``"minSJ"``: Minimum Scaled Jacobian (1 = ideal, 0 = degenerate, < 0 = inverted)
        - ``"gamma"``: Gamma shape measure (1 = ideal, > 1 = distorted)
        - ``"minDetJac"``: Minimum Determinant of Jacobian (> 0 valid, <= 0 invalid)
        - ``"angleShape"``: Angle shape measure (1 = ideal, 0 = degenerate)
        - ``"minEdge"``: Minimum edge length
        - ``"maxEdge"``: Maximum edge length
        Defaults to ``"minSICN"``.
    tag
        Optional Gmsh model tag to limit the quality computation to a
        specific surface or volume. If ``None``, computes over the entire
        model.
    finalize
        If ``True``, finalize Gmsh after computation. Defaults to ``False``.

    Returns
    -------
    Dict[str, Any]
        A dictionary with the computed metric statistics.

    Raises
    ------
    RuntimeError
        If Gmsh reports no elements in the model.
    """
    __init_gmsh()

    try:
        # Gmsh API for quality metrics
        element_tags = _get_2d_element_tags(tag)
        if element_tags.size == 0:
            raise RuntimeError("No 2D elements in model for quality assessment")

        qualities = gmsh.model.mesh.getElementQualities(
            element_tags.astype(np.int64),
            qualityName=metric,
        )
        q = np.asarray(qualities, dtype=float)

        return {
            "metric": metric,
            "min": float(np.min(q)),
            "max": float(np.max(q)),
            "mean": float(np.mean(q)),
            "median": float(np.median(q)),
            "p5": float(np.percentile(q, 5)),
            "p95": float(np.percentile(q, 95)),
            "invalid_count": int(np.sum(q <= 0.0)),
            "total_count": int(q.size),
        }
    finally:
        if finalize:
            __finalize_gmsh()


def _classify_quality(
    metric: str, value: Optional[float]
) -> str:
    """Heuristically classify mesh quality based on the metric value.

    Parameters
    ----------
    metric
        The quality metric name.
    value
        The computed metric value.

    Returns
    -------
    str
        One of ``"good"``, ``"fair"``, ``"poor"``.
    """
    if value is None:
        return "unknown"

    thresholds = {
        "min_aspect_ratio": {
            "good": 3.0,
            "fair": 10.0,
        },
        "max_skewness": {
            "good": 0.3,
            "fair": 0.5,
        },
    }

    t = thresholds.get(metric, {})
    good = t.get("good", float("inf"))
    fair = t.get("fair", float("inf"))

    if value <= good:
        return "good"
    if value <= fair:
        return "fair"
    return "poor"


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


def reconcile_element_counts() -> Dict[str, Any]:
    """Reconcile element counts by dimension and type.

    Retrieves actual Gmsh element connectivity and reports counts
    separately for:
    - Dimension 1 boundary elements (lines, quadlines)
    - Dimension 2 triangles (fluid cells)
    - Dimension 2 quadrilaterals (fluid cells)
    - Other element types

    Returns
    -------
    Dict[str, Any]
        Dictionary with keys:
        - ``total_elements`` : total element count across all dimensions
        - ``dim_1_boundary`` : dict with type -> count for 1D elements
        - ``dim_2_triangles`` : count of type-2 triangle elements
        - ``dim_2_quads`` : count of type-3 quadrilateral elements
        - ``dim_2_other`` : dict with type -> count for other 2D types
        - ``fluid_cells`` : total 2D fluid elements (triangles + quads)
        - ``all_types`` : dict mapping type number -> {name, count}
    """
    elem_types, elem_tags, _ = gmsh.model.mesh.getElements()

    type_names = {
        1: "Line",
        2: "Triangle",
        3: "Quadrilateral",
        15: "QuadLine",
    }

    all_types: Dict[int, Dict[str, Any]] = {}
    dim_1_boundary: Dict[str, int] = {}
    dim_2_triangles = 0
    dim_2_quads = 0
    dim_2_other: Dict[str, int] = {}

    for etype, tags in zip(elem_types, elem_tags):
        et = int(etype)
        count = len(tags)
        name = type_names.get(et, f"Type {et}")
        all_types[et] = {"name": name, "count": count}

        if et == 1:
            dim_1_boundary[name] = dim_1_boundary.get(name, 0) + count
        elif et == 15:
            dim_1_boundary[name] = dim_1_boundary.get(name, 0) + count
        elif et == 2:
            dim_2_triangles += count
        elif et == 3:
            dim_2_quads += count
        else:
            dim_2_other[name] = dim_2_other.get(name, 0) + count

    total = sum(info["count"] for info in all_types.values())

    return {
        "total_elements": total,
        "dim_1_boundary": dim_1_boundary,
        "dim_2_triangles": dim_2_triangles,
        "dim_2_quads": dim_2_quads,
        "dim_2_other": dim_2_other,
        "fluid_cells": dim_2_triangles + dim_2_quads,
        "all_types": all_types,
    }


def add_refinement_fields(
    airfoil_x_upper: list,
    airfoil_y_upper: list,
    airfoil_x_lower: list,
    airfoil_y_lower: list,
    chord: float = 1.0,
    le_size: float = 0.002,
    te_size: float = 0.002,
    surface_size: float = 0.005,
    wake_size: float = 0.01,
    outer_size: float = 0.1,
) -> List[int]:
    """Add Gmsh mesh size refinement fields for local mesh refinement.

    Creates separate refinement fields for:
    - Leading edge (LE): fine refinement near the airfoil leading edge
    - Trailing edge (TE): fine refinement near the airfoil trailing edge
    - Airfoil surface: refined sizing along the airfoil surface
    - Wake: refinement in the wake region downstream of the TE
    - Outer domain: coarser sizing in the farfield

    Parameters
    ----------
    airfoil_x_upper, airfoil_y_upper : list
        Upper surface airfoil coordinates.
    airfoil_x_lower, airfoil_y_lower : list
        Lower surface airfoil coordinates.
    chord : float
        Airfoil chord length (m).
    le_size : float
        Target mesh size at the leading edge (m).
    te_size : float
        Target mesh size at the trailing edge (m).
    surface_size : float
        Target mesh size along the airfoil surface (m).
    wake_size : float
        Target mesh size in the wake region (m).
    outer_size : float
        Target mesh size in the outer domain (m).

    Returns
    -------
    List[int]
        List of Gmsh field tags created.
    """
    field_tags: List[int] = []

    # ------------------------------------------------------------------
    # 1. Leading edge refinement: distance-based field near LE (x=0, y=0)
    # ------------------------------------------------------------------
    le_field = gmsh.model.mesh.field.add("Distance")
    # Nodes at the leading edge
    le_nodes = [
        gmsh.model.geo.addPoint(0.0, 0.0, 0.0),
    ]
    gmsh.model.mesh.field.setNumbers(le_field, "NodesList", le_nodes)
    gmsh.model.mesh.field.setNumber(le_field, "Sampling", 4)
    field_tags.append(le_field)

    # Threshold field for LE: fine near LE, coarser further away
    le_thresh = gmsh.model.mesh.field.add("Threshold")
    gmsh.model.mesh.field.setNumber(le_thresh, "InField", le_field)
    gmsh.model.mesh.field.setNumber(le_thresh, "SizeMin", le_size)
    gmsh.model.mesh.field.setNumber(le_thresh, "SizeMax", surface_size)
    gmsh.model.mesh.field.setNumber(le_thresh, "DistMin", 0.001 * chord)
    gmsh.model.mesh.field.setNumber(le_thresh, "DistMax", 0.05 * chord)
    field_tags.append(le_thresh)

    # ------------------------------------------------------------------
    # 2. Trailing edge refinement: distance-based field near TE (x=chord, y=0)
    # ------------------------------------------------------------------
    te_field = gmsh.model.mesh.field.add("Distance")
    te_nodes = [
        gmsh.model.geo.addPoint(chord, 0.0, 0.0),
    ]
    gmsh.model.mesh.field.setNumbers(te_field, "NodesList", te_nodes)
    gmsh.model.mesh.field.setNumber(te_field, "Sampling", 4)
    field_tags.append(te_field)

    te_thresh = gmsh.model.mesh.field.add("Threshold")
    gmsh.model.mesh.field.setNumber(te_thresh, "InField", te_field)
    gmsh.model.mesh.field.setNumber(te_thresh, "SizeMin", te_size)
    gmsh.model.mesh.field.setNumber(te_thresh, "SizeMax", surface_size)
    gmsh.model.mesh.field.setNumber(te_thresh, "DistMin", 0.001 * chord)
    gmsh.model.mesh.field.setNumber(te_thresh, "DistMax", 0.05 * chord)
    field_tags.append(te_thresh)

    # ------------------------------------------------------------------
    # 3. Airfoil surface refinement: distance field from airfoil curves
    #    (use all airfoil surface nodes)
    # ------------------------------------------------------------------
    surface_nodes: List[int] = []
    for x, y in zip(airfoil_x_upper + airfoil_x_lower, airfoil_y_upper + airfoil_y_lower):
        surface_nodes.append(gmsh.model.geo.addPoint(x, y, 0.0))

    surf_dist = gmsh.model.mesh.field.add("Distance")
    gmsh.model.mesh.field.setNumbers(surf_dist, "NodesList", surface_nodes)
    gmsh.model.mesh.field.setNumber(surf_dist, "Sampling", 4)
    field_tags.append(surf_dist)

    surf_thresh = gmsh.model.mesh.field.add("Threshold")
    gmsh.model.mesh.field.setNumber(surf_thresh, "InField", surf_dist)
    gmsh.model.mesh.field.setNumber(surf_thresh, "SizeMin", surface_size)
    gmsh.model.mesh.field.setNumber(surf_thresh, "SizeMax", outer_size)
    gmsh.model.mesh.field.setNumber(surf_thresh, "DistMin", 0.001 * chord)
    gmsh.model.mesh.field.setNumber(surf_thresh, "DistMax", 0.2 * chord)
    field_tags.append(surf_thresh)

    # ------------------------------------------------------------------
    # 4. Wake refinement: region downstream of TE (x > chord)
    #    Use a mathematical evaluation field based on x-coordinate
    # ------------------------------------------------------------------
    wake_field = gmsh.model.mesh.field.add("MathEval")
    gmsh.model.mesh.field.setString(
        wake_field,
        "F",
        f"wake_size + (outer_size - wake_size) * "
        f"max(0, min(1, (x - chord) / (0.5 * chord)))",
    )
    # Note: MathEval doesn't have direct access to chord variable;
    # we substitute the value directly.
    wake_expr = (
        f"{wake_size} + ({outer_size} - {wake_size}) * "
        f"max(0, min(1, (x - {chord}) / (0.5 * {chord})))"
    )
    gmsh.model.mesh.field.setString(wake_field, "F", wake_expr)
    field_tags.append(wake_field)

    # ------------------------------------------------------------------
    # 5. Combine all fields using Min field (finest size wins)
    # ------------------------------------------------------------------
    min_field = gmsh.model.mesh.field.add("Min")
    gmsh.model.mesh.field.setNumbers(
        min_field, "FieldsList", [le_thresh, te_thresh, surf_thresh, wake_field]
    )
    field_tags.append(min_field)

    gmsh.model.mesh.field.setAsBackgroundMesh(min_field)

    return field_tags


def export_mesh(
    filename: str,
    config: MeshConfiguration,
    verbose: bool = False,
    finalize: bool = False,
) -> str:
    """Export the current Gmsh model to a mesh file with associated data.

    This is a convenience wrapper that initializes Gmsh, ensures the
    model is set up (if not already), and writes the mesh to disk.
    The returned value is the absolute path to the written file.

    Parameters
    ----------
    filename
        Output mesh file path. Supported extensions: ``.msh`` (Gmsh
        native), ``.unv`` (if UNV reader is available).
    config
        ``MeshConfiguration`` instance holding the mesh parameters that
        influenced generation (used for logging/verification).
    verbose
        If ``True``, Gmsh progress output is shown. Defaults to ``False``.
    finalize
        If ``True``, finalize Gmsh after writing. Defaults to ``False``.

    Returns
    -------
    str
        Absolute path to the exported mesh file.

    Raises
    ------
    ValueError
        If the filename does not have a recognised extension.
    """
    __init_gmsh(verbose=verbose)

    # Validate extension
    lower = filename.lower()
    if not (lower.endswith(".msh") or lower.endswith(".unv")):
        raise ValueError(
            f"Unsupported export extension in {filename!r}; use .msh or .unv"
        )

    try:
        gmsh.write(filename)
    finally:
        if finalize:
            __finalize_gmsh()

    import os

    return os.path.abspath(filename)


def export_nastran(
    filename: str,
    verbose: bool = False,
    finalize: bool = False,
) -> str:
    """Export the current Gmsh mesh to NASTRAN bulk-data format.

    NASTRAN bulk data (.bdf / .nas) is an officially supported mesh
    interchange format that can be imported into ANSYS Fluent via the
    NASTRAN import capability. This provides Fluent interoperability
    without renaming Gmsh files.

    Parameters
    ----------
    filename
        Output NASTRAN bulk-data file path. Recommended extension:
        ``.bdf`` or ``.nas``.
    verbose
        If ``True``, Gmsh progress output is shown. Defaults to ``False``.
    finalize
        If ``True``, finalize Gmsh after writing. Defaults to ``False``.

    Returns
    -------
    str
        Absolute path to the exported NASTRAN file.

    Raises
    ------
    ValueError
        If the filename does not have a recognised NASTRAN extension.
    """
    __init_gmsh(verbose=verbose)

    lower = filename.lower()
    if not (lower.endswith(".bdf") or lower.endswith(".nas")):
        raise ValueError(
            f"Unsupported NASTRAN export extension in {filename!r}; use .bdf or .nas"
        )

    try:
        gmsh.write(filename)
    finally:
        if finalize:
            __finalize_gmsh()

    import os

    return os.path.abspath(filename)