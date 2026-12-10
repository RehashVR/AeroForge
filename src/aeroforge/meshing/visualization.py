"""Mesh visualization for AeroForge Phase 3.

Generates PNG visualizations of the computational mesh using matplotlib,
including full domain, airfoil boundary, boundary-layer quadrilaterals,
outer triangular mesh, and near-wall detail views.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False

import gmsh

from aeroforge.meshing.boundary_layer import (
    classify_quads_by_wall_proximity,
)


def _get_element_coordinates(
    elem_tag: int,
) -> Optional[np.ndarray]:
    """Return (N, 2) array of x,y coordinates for an element's nodes."""
    try:
        node_tags, _ = gmsh.model.mesh.getElement(int(elem_tag))
        coords = []
        for nt in node_tags:
            x, y, _ = gmsh.model.mesh.getNode(int(nt))
            coords.append([x, y])
        return np.array(coords, dtype=float)
    except Exception:
        return None


def _get_all_node_coordinates() -> Dict[int, np.ndarray]:
    """Return mapping from node tag to (x, y) coordinate array."""
    node_tags, node_coords, _ = gmsh.model.mesh.getNodes()
    coords = node_coords.reshape(-1, 3)
    return {int(tag): coords[i, :2] for i, tag in enumerate(node_tags)}


def plot_mesh(
    airfoil_curve_tags: List[int],
    output_path: str = "mesh_domain.png",
    figsize: Tuple[float, float] = (10, 8),
    dpi: int = 150,
) -> str:
    """Generate a PNG visualization of the full computational mesh.

    Shows:
    - Full computational domain with all elements
    - Airfoil wall highlighted
    - Boundary-layer quadrilaterals distinguished from outer elements

    Parameters
    ----------
    airfoil_curve_tags : List[int]
        Gmsh curve tags representing the airfoil wall.
    output_path : str
        Output PNG file path.
    figsize : tuple
        Figure size in inches.
    dpi : int
        Image resolution in DPI.

    Returns
    -------
    str
        Absolute path to the saved PNG file.
    """
    if not HAS_MATPLOTLIB:
        raise RuntimeError(
            "matplotlib is required for visualization. "
            "Install it with: pip install aeroforge[plot]"
        )

    # Classify quads by wall proximity
    classification = classify_quads_by_wall_proximity(airfoil_curve_tags)
    bl_quads = set(classification.get("bl_quads", []))
    _outer_quads = set(classification.get("outer_quads", []))

    # Get all 2D elements
    elem_types, elem_tags, _ = gmsh.model.mesh.getElements(2)

    tri_polys: List[np.ndarray] = []
    bl_quad_polys: List[np.ndarray] = []
    outer_quad_polys: List[np.ndarray] = []

    for etype, tags in zip(elem_types, elem_tags):
        et = int(etype)
        for tag in tags:
            coords = _get_element_coordinates(int(tag))
            if coords is None or len(coords) < 3:
                continue
            if et == 2:  # Triangle
                tri_polys.append(coords)
            elif et == 3:  # Quadrilateral
                if int(tag) in bl_quads:
                    bl_quad_polys.append(coords)
                else:
                    outer_quad_polys.append(coords)

    # Get wall node coordinates for highlighting airfoil boundary
    wall_node_coords: List[np.ndarray] = []
    for curve_tag in airfoil_curve_tags:
        node_tags, _, _ = gmsh.model.mesh.getNodes(1, curve_tag, includeBoundary=True)
        node_coords = _get_all_node_coordinates()
        for nt in node_tags:
            if int(nt) in node_coords:
                wall_node_coords.append(node_coords[int(nt)])

    fig, ax = plt.subplots(figsize=figsize, dpi=dpi)

    # Plot outer triangles
    if tri_polys:
        tri_collection = PolyCollection(
            tri_polys, facecolors="lightblue", edgecolors="gray",
            linewidths=0.3, alpha=0.6, label="Outer triangles"
        )
        ax.add_collection(tri_collection)

    # Plot outer quads
    if outer_quad_polys:
        quad_collection = PolyCollection(
            outer_quad_polys, facecolors="lightgreen", edgecolors="gray",
            linewidths=0.3, alpha=0.6, label="Outer quads"
        )
        ax.add_collection(quad_collection)

    # Plot BL quads
    if bl_quad_polys:
        bl_collection = PolyCollection(
            bl_quad_polys, facecolors="orange", edgecolors="red",
            linewidths=0.5, alpha=0.8, label="BL quads"
        )
        ax.add_collection(bl_collection)

    # Plot airfoil wall
    if wall_node_coords:
        wall_array = np.array(wall_node_coords)
        ax.plot(
            wall_array[:, 0], wall_array[:, 1],
            "k-", linewidth=2, label="Airfoil wall"
        )

    ax.set_xlabel("X (m)")
    ax.set_ylabel("Y (m)")
    ax.set_title("Computational Mesh - Full Domain")
    ax.legend(loc="upper right", fontsize="small")
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)

    import os
    return os.path.abspath(output_path)


def plot_near_wall(
    airfoil_curve_tags: List[int],
    output_path: str = "mesh_near_wall.png",
    figsize: Tuple[float, float] = (10, 6),
    dpi: int = 150,
    wall_distance: float = 0.05,
) -> str:
    """Generate a detailed near-wall view of the boundary-layer mesh.

    Shows a zoomed-in view of the region near the airfoil wall,
    highlighting the boundary-layer quadrilateral rows.

    Parameters
    ----------
    airfoil_curve_tags : List[int]
        Gmsh curve tags representing the airfoil wall.
    output_path : str
        Output PNG file path.
    figsize : tuple
        Figure size in inches.
    dpi : int
        Image resolution in DPI.
    wall_distance : float
        Distance from the wall to include in the view (m).

    Returns
    -------
    str
        Absolute path to the saved PNG file.
    """
    if not HAS_MATPLOTLIB:
        raise RuntimeError(
            "matplotlib is required for visualization. "
            "Install it with: pip install aeroforge[plot]"
        )

    classification = classify_quads_by_wall_proximity(airfoil_curve_tags)
    bl_quads = set(classification.get("bl_quads", []))

    # Get wall node coordinates to determine plot bounds
    all_node_coords = _get_all_node_coordinates()
    wall_coords: List[np.ndarray] = []
    for curve_tag in airfoil_curve_tags:
        node_tags, _, _ = gmsh.model.mesh.getNodes(1, curve_tag, includeBoundary=True)
        for nt in node_tags:
            if int(nt) in all_node_coords:
                wall_coords.append(all_node_coords[int(nt)])

    if not wall_coords:
        raise RuntimeError("No wall nodes found for near-wall visualization")

    wall_array = np.array(wall_coords)
    x_min, x_max = wall_array[:, 0].min(), wall_array[:, 0].max()
    y_min, y_max = wall_array[:, 1].min(), wall_array[:, 1].max()

    # Expand bounds to include wall_distance region
    x_range = x_max - x_min
    y_range = y_max - y_min
    pad = max(wall_distance, x_range * 0.1, y_range * 0.1)

    # Get all 2D elements within bounds
    elem_types, elem_tags, _ = gmsh.model.mesh.getElements(2)

    bl_polys: List[np.ndarray] = []
    outer_polys: List[np.ndarray] = []

    for etype, tags in zip(elem_types, elem_tags):
        et = int(etype)
        for tag in tags:
            coords = _get_element_coordinates(int(tag))
            if coords is None or len(coords) < 3:
                continue
            centroid = coords.mean(axis=0)
            # Only plot elements near the wall
            if (x_min - pad <= centroid[0] <= x_max + pad and
                    y_min - pad <= centroid[1] <= y_max + pad):
                if et == 3 and int(tag) in bl_quads:
                    bl_polys.append(coords)
                elif et == 3:
                    outer_polys.append(coords)
                elif et == 2:
                    outer_polys.append(coords)

    fig, ax = plt.subplots(figsize=figsize, dpi=dpi)

    if outer_polys:
        outer_collection = PolyCollection(
            outer_polys, facecolors="lightblue", edgecolors="gray",
            linewidths=0.3, alpha=0.5, label="Outer elements"
        )
        ax.add_collection(outer_collection)

    if bl_polys:
        bl_collection = PolyCollection(
            bl_polys, facecolors="orange", edgecolors="red",
            linewidths=0.5, alpha=0.9, label="BL quads"
        )
        ax.add_collection(bl_collection)

    ax.plot(
        wall_array[:, 0], wall_array[:, 1],
        "k-", linewidth=2, label="Airfoil wall"
    )

    ax.set_xlabel("X (m)")
    ax.set_ylabel("Y (m)")
    ax.set_title("Near-Wall Boundary Layer Mesh")
    ax.legend(loc="upper right", fontsize="small")
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3)
    ax.set_xlim(x_min - pad, x_max + pad)
    ax.set_ylim(y_min - pad, y_max + pad)

    plt.tight_layout()
    plt.savefig(output_path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)

    import os
    return os.path.abspath(output_path)


def plot_refinement_regions(
    airfoil_x_upper: list,
    airfoil_y_upper: list,
    airfoil_x_lower: list,
    airfoil_y_lower: list,
    output_path: str = "mesh_refinement.png",
    figsize: Tuple[float, float] = (10, 6),
    dpi: int = 150,
) -> str:
    """Generate a visualization showing refinement regions (LE, TE, surface, wake).

    Parameters
    ----------
    airfoil_x_upper, airfoil_y_upper : list
        Upper surface airfoil coordinates.
    airfoil_x_lower, airfoil_y_lower : list
        Lower surface airfoil coordinates.
    output_path : str
        Output PNG file path.
    figsize : tuple
        Figure size in inches.
    dpi : int
        Image resolution in DPI.

    Returns
    -------
    str
        Absolute path to the saved PNG file.
    """
    if not HAS_MATPLOTLIB:
        raise RuntimeError(
            "matplotlib is required for visualization. "
            "Install it with: pip install aeroforge[plot]"
        )

    fig, ax = plt.subplots(figsize=figsize, dpi=dpi)

    # Plot airfoil outline
    x_all = airfoil_x_upper + airfoil_x_lower
    y_all = airfoil_y_upper + airfoil_y_lower
    ax.plot(x_all, y_all, "k-", linewidth=2, label="Airfoil surface")

    # Mark leading edge
    ax.plot(0.0, 0.0, "ro", markersize=8, label="Leading edge")
    # Mark trailing edge
    chord = max(x_all)
    ax.plot(chord, 0.0, "gs", markersize=8, label="Trailing edge")

    # Show refinement zones
    ax.axvspan(-0.05, 0.05, alpha=0.2, color="red", label="LE refinement zone")
    ax.axvspan(chord - 0.05, chord + 0.05, alpha=0.2, color="green", label="TE refinement zone")
    ax.axvspan(chord, chord + 1.0, alpha=0.1, color="orange", label="Wake refinement zone")

    ax.set_xlabel("X (m)")
    ax.set_ylabel("Y (m)")
    ax.set_title("Local Refinement Regions")
    ax.legend(loc="upper right", fontsize="small")
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)

    import os
    return os.path.abspath(output_path)


__all__ = [
    "plot_mesh",
    "plot_near_wall",
    "plot_refinement_regions",
]
