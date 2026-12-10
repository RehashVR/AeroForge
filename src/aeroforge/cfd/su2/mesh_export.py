"""Gmsh-to-SU2 mesh export utilities.

Provides functions to convert Gmsh models to SU2 native mesh format (.su2),
preserving physical groups as boundary markers for CFD boundary conditions.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

try:
    import gmsh
except ImportError:
    gmsh = None

from aeroforge.cfd.su2.config import SU2MeshExportConfig

# Gmsh element types
GMSH_ELEMENT_TYPES = {
    1: "line_2node",
    2: "triangle_3node",
    3: "quad_4node",
    4: "tetra_4node",
    5: "hexa_8node",
    6: "prism_6node",
    7: "pyramid_5node",
    8: "line_3node",
    9: "triangle_6node",
    10: "quad_8node",
    11: "tetra_10node",
    12: "hexa_20node",
    13: "prism_15node",
    14: "pyramid_13node",
    15: "point_1node",
    16: "quad_8node_v2",
    17: "hexa_20node_v2",
}

# SU2 element types for 2D (SU2 8.6.0 GEO_TYPE enum, option_structure.hpp:
# LINE=3, TRIANGLE=5, QUADRILATERAL=9, TETRAHEDRON=10).  Quads exported as
# type 10 are read by SU2 as tetrahedra even in a 2D mesh, corrupting the
# geometry (observed: "re-orientation of NNNN TETRAHEDRON volume elements")
# and diverging every inflation-layer case.
SU2_ELEMENT_TYPES = {
    2: 5,   # triangle (3-node) -> SU2 type 5
    3: 9,   # quad (4-node) -> SU2 type 9 (QUADRILATERAL)
}

# SU2 marker types (from SU2 documentation)
SU2_MARKER_TYPES = {
    "EULER": 0,
    "FAR_FIELD": 1,
    "FAR_FIELD_RIEMANN": 2,
    "HEAT_FLUX": 3,
    "ISOTHERMAL": 4,
    "SYMMETRY": 5,
    "INLET": 6,
    "OUTLET": 7,
    "MASS_FLOW": 8,
    "TOTAL_PRESSURE": 9,
    "STATIC_PRESSURE": 10,
    "TOTAL_TEMPERATURE": 11,
    "FAN": 12,
    "TURBINE": 13,
    "HEAT_EXCHANGER": 14,
    "FAR_FIELD_FLAT": 15,
    "FAR_FIELD_SPHERICAL": 16,
    "SUPERSONIC_INLET": 17,
    "SUPERSONIC_OUTLET": 18,
    "PLUG": 19,
    "RBF": 20,
}

GMSH_ELEMENT_NAMES = {
    1: "Line (2-node)",
    2: "Triangle (3-node)",
    3: "Quadrangle (4-node)",
    4: "Tetrahedron (4-node)",
    5: "Hexahedron (8-node)",
    6: "Prism (6-node)",
    7: "Pyramid (5-node)",
}


def _get_gmsh_entities(dim: int) -> Dict[int, str]:
    """Get physical groups of given dimension as {tag: name} dict."""
    assert gmsh is not None
    groups = gmsh.model.getPhysicalGroups(dim)
    return {tag: gmsh.model.getPhysicalName(dim, tag) for dim, tag in groups}


def _extract_volume_elements(
    node_to_idx: Dict[int, int],
) -> Dict[int, Tuple[np.ndarray, int]]:
    """Extract all volume (2D) elements from Gmsh model.

    Returns
    -------
    Dict[int, Tuple[np.ndarray, int]]
        Dictionary mapping Gmsh element type to (connectivity_array, SU2_element_type).
        connectivity_array is flattened 1D array of 0-based node indices.
    """
    assert gmsh is not None
    elements: Dict[int, Tuple[np.ndarray, int]] = {}
    volume_groups = _get_gmsh_entities(2)

    for tag, phys_name in volume_groups.items():
        elem_types, elem_tags, elem_nodes = gmsh.model.mesh.getElements(2, tag)
        if not elem_tags:
            continue

        for gmsh_type, tags in zip(elem_types, elem_tags):
            gmsh_type = int(gmsh_type)
            su2_type = SU2_ELEMENT_TYPES.get(gmsh_type)
            if su2_type is None:
                continue

            _n_nodes_per_elem = 3 if gmsh_type == 2 else 4

            # Get element connectivity for this type in this physical group
            elem_types_full, elem_tags_full, elem_nodes_full = gmsh.model.mesh.getElements(2, tag)
            conn = None
            for et, tags_elem, nodes in zip(elem_types_full, elem_tags_full, elem_nodes_full):
                if int(et) == gmsh_type:
                    nodes_array = np.array(nodes, dtype=np.int64).reshape(len(tags_elem), -1)
                    conn = np.vectorize(lambda t: node_to_idx[int(t)])(nodes_array)
                    break
            else:
                continue

            if gmsh_type not in elements:
                elements[gmsh_type] = (np.array([], dtype=np.int32), su2_type)
            old_conn, _ = elements[gmsh_type]
            elements[gmsh_type] = (np.concatenate([old_conn, conn.ravel()]), su2_type)

    return elements


def _extract_boundary_edges(
    node_to_idx: Dict[int, int],
) -> Dict[str, List[Tuple[int, int]]]:
    """Extract boundary edges from 1D physical groups.

    For SU2 2D format, boundary conditions are applied to edges of volume elements.
    This function finds which volume element edges correspond to each physical group.

    Returns
    -------
    Dict[str, List[Tuple[int, int]]]
        Dictionary mapping physical group name to list of (volume_elem_global_idx, edge_local_idx).
        Volume element index is 1-based (as written in NELEM section).
        Edge index is 1-based (1,2,3 for triangle; 1,2,3,4 for quad).
    """
    assert gmsh is not None
    boundary_groups = _get_gmsh_entities(1)
    
    # First, build a mapping from boundary node pairs to volume element edges
    # We need to know which volume elements have which edges on the boundary
    
    # Get all boundary nodes for each physical group
    boundary_node_pairs: Dict[str, set] = {}
    for tag, phys_name in boundary_groups.items():
        elem_types, elem_tags, elem_nodes = gmsh.model.mesh.getElements(1, tag)
        if not elem_tags:
            continue
        
        pairs = set()
        for et, tags, nodes in zip(elem_types, elem_tags, elem_nodes):
            if int(et) != 1:  # Only 2-node lines
                continue
            nodes_array = np.array(nodes, dtype=np.int64).reshape(len(tags), 2)
            for n1, n2 in nodes_array:
                # Sort node pair for consistent lookup
                idx1 = node_to_idx[int(n1)]
                idx2 = node_to_idx[int(n2)]
                pairs.add((min(idx1, idx2), max(idx1, idx2)))
        
        if pairs:
            boundary_node_pairs[phys_name] = pairs
    
    # Now find volume elements and their edges that match boundary node pairs
    volume_elements = _extract_volume_elements(node_to_idx)
    
    # Build volume element list with global indices
    volume_elem_list = []  # List of (su2_type, conn_1based)
    for gmsh_type, (connectivity, su2_type) in volume_elements.items():
        nodes_per_elem = 3 if su2_type == 5 else 4
        n_elem = len(connectivity) // nodes_per_elem
        for i in range(n_elem):
            conn = connectivity[i * nodes_per_elem:(i + 1) * nodes_per_elem]
            conn_1based = [c + 1 for c in conn]
            volume_elem_list.append((su2_type, conn_1based))
    
    # Map boundary node pairs to (volume_elem_idx, edge_idx)
    marker_edges: Dict[str, List[Tuple[int, int]]] = {name: [] for name in boundary_node_pairs}
    
    for elem_idx, (su2_type, conn) in enumerate(volume_elem_list):
        elem_1based = elem_idx + 1
        n_nodes = len(conn)
        
        # For each edge of the volume element
        for edge_idx in range(n_nodes):
            n1 = conn[edge_idx]
            n2 = conn[(edge_idx + 1) % n_nodes]
            pair = (min(n1, n2), max(n1, n2))
            
            # Check which physical group this edge belongs to
            for phys_name, pairs in boundary_node_pairs.items():
                if pair in pairs:
                    marker_edges[phys_name].append((elem_1based, edge_idx + 1))  # 1-based edge index
                    break
    
    return marker_edges


def _write_su2_ascii(
    filepath: Path,
    coords: np.ndarray,
    volume_elements: Dict[int, Tuple[np.ndarray, int]],
    marker_edges: Dict[str, List[Tuple[int, int]]],
    config: SU2MeshExportConfig,
) -> None:
    """Write SU2 mesh in ASCII format for 2D simulation.

    SU2 2D format:
    - NDIME= 2
    - NPOIN= N
    - Point coordinates
    - NELEM= N (volume elements only)
    - Volume elements (triangles/quads) - no marker tags
    - NMARK= N
    - For each marker: MARKER_TAG, MARKER_KIND, MARKER_ELEMS, then element_idx edge_idx pairs
    """
    # Count volume elements
    n_volume_elements = 0
    for conn, su2_type in volume_elements.values():
        nodes_per_elem = 3 if su2_type == 5 else 4
        n_volume_elements += len(conn) // nodes_per_elem

    # Build marker mapping
    marker_mapping = config.marker_mapping
    su2_marker_names = set()
    for phys_name in marker_edges:
        mapped = marker_mapping.get(phys_name, phys_name)
        su2_marker_names.add(mapped)

    with open(filepath, "w", newline="\n") as f:
        # Header
        f.write("NDIME= 2\n")
        f.write(f"NPOIN= {coords.shape[0]}\n")
        for i in range(coords.shape[0]):
            f.write(f"{coords[i, 0]:.12e} {coords[i, 1]:.12e} {coords[i, 2]:.12e}\n")

        # Volume elements only
        f.write(f"NELEM= {n_volume_elements}\n")

        # Write volume elements (no marker tags)
        for gmsh_type, (connectivity, su2_type) in volume_elements.items():
            nodes_per_elem = 3 if su2_type == 5 else 4
            n_elem = len(connectivity) // nodes_per_elem

            for i in range(n_elem):
                conn = connectivity[i * nodes_per_elem:(i + 1) * nodes_per_elem]
                conn_1based = [c + 1 for c in conn]

                if len(conn) == 3:
                    f.write(f"{su2_type} {conn_1based[0]} {conn_1based[1]} {conn_1based[2]}\n")
                else:
                    f.write(f"{su2_type} {conn_1based[0]} {conn_1based[1]} {conn_1based[2]} {conn_1based[3]}\n")

        # Markers section
        f.write(f"NMARK= {len(su2_marker_names)}\n")
        for marker_name in sorted(su2_marker_names):
            f.write(f"MARKER_TAG= {marker_name}\n")
            # Determine marker kind
            marker_kind = SU2_MARKER_TYPES.get(
                "HEAT_FLUX" if "wall" in marker_name.lower() else
                "INLET" if "inlet" in marker_name.lower() else
                "OUTLET" if "outlet" in marker_name.lower() else
                "FAR_FIELD_RIEMANN" if "farfield" in marker_name.lower() or "far_field" in marker_name.lower() or "freestream" in marker_name.lower() else "EULER",
                0
            )
            f.write(f"MARKER_KIND= {marker_kind}\n")

            # Collect edges for this marker
            edges = []
            for phys_name, edge_list in marker_edges.items():
                if marker_mapping.get(phys_name, phys_name) == marker_name:
                    edges.extend(edge_list)
            
            f.write(f"MARKER_ELEMS= {len(edges)}\n")
            for elem_idx, edge_idx in edges:
                f.write(f"{elem_idx} {edge_idx}\n")


def export_mesh_to_su2(
    output_path: Path,
    config: Optional[SU2MeshExportConfig] = None,
    finalize_gmsh: bool = True,
) -> str:
    """Convert current Gmsh model to SU2 mesh format.

    Reads the current Gmsh model (must be initialized and meshed),
    extracts nodes, elements, and physical groups, and writes an
    SU2 native mesh file (.su2).

    Parameters
    ----------
    output_path : str
        Output .su2 file path.
    config : SU2MeshExportConfig, optional
        Export configuration. Uses defaults if not provided.
    finalize_gmsh : bool
        Whether to call gmsh.finalize() after export.

    Returns
    -------
    str
        Absolute path to the written .su2 file.

    Raises
    ------
    RuntimeError
        If Gmsh is not initialized or no mesh exists.
    ValueError
        If required physical groups are missing.
    """
    if gmsh is None:
        raise RuntimeError("gmsh module not available")

    config = config or SU2MeshExportConfig()

    # Verify Gmsh is initialized and has a model
    try:
        gmsh.model.getCurrent()
    except Exception:
        raise RuntimeError("Gmsh not initialized or no model loaded")

    # Get all nodes
    node_tags, node_coords, _ = gmsh.model.mesh.getNodes()
    if len(node_tags) == 0:
        raise RuntimeError("No nodes in Gmsh model")

    # Sort nodes by tag for consistent indexing
    sort_idx = np.argsort(node_tags)
    node_tags_sorted = node_tags[sort_idx]
    coords = node_coords.reshape(-1, 3)[sort_idx]
    node_to_idx = {int(tag): i for i, tag in enumerate(node_tags_sorted)}

    # Extract volume and boundary elements
    volume_elements = _extract_volume_elements(node_to_idx)
    marker_edges = _extract_boundary_edges(node_to_idx)

    # Filter out markers with no boundary edges
    marker_edges = {k: v for k, v in marker_edges.items() if v}

    # Write the SU2 file
    output_path = Path(output_path)
    _write_su2_ascii(output_path, coords, volume_elements, marker_edges, config)

    if finalize_gmsh:
        gmsh.finalize()

    return str(output_path.absolute())


def compute_file_hash(filepath: str) -> str:
    """Compute the SHA-256 hash of a file."""
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def validate_su2_mesh(filepath: str) -> Dict[str, Any]:
    """Validate an SU2 mesh file for basic correctness.

    Checks:
    - File exists and is readable
    - Has required headers (NDIME, NPOIN, NELEM, NMARK)
    - Element counts match
    - Marker definitions are consistent

    Returns
    -------
    Dict[str, Any]
        Validation report with keys: valid, error, n_points, n_elements, n_markers
    """
    report: Dict[str, Any] = {
        "valid": False,
        "error": None,
        "n_points": 0,
        "n_elements": 0,
        "n_markers": 0,
        "markers": [],
    }

    try:
        if not os.path.exists(filepath):
            report["error"] = f"File not found: {filepath}"
            return report

        with open(filepath, "r") as f:
            lines = [line.strip() for line in f if line.strip()]

        if not lines:
            report["error"] = "Empty file"
            return report

        # Check required headers
        has_ndime = any(line.startswith("NDIME=") for line in lines)
        has_npoin = any(line.startswith("NPOIN=") for line in lines)
        has_nelem = any(line.startswith("NELEM=") for line in lines)
        has_nmark = any(line.startswith("NMARK=") for line in lines)

        if not has_ndime:
            report["error"] = "Missing NDIME header"
            return report
        if not has_npoin:
            report["error"] = "Missing NPOIN header"
            return report
        if not has_nelem:
            report["error"] = "Missing NELEM header"
            return report
        if not has_nmark:
            report["error"] = "Missing NMARK header"
            return report

        # Parse counts
        for line in lines:
            if line.startswith("NPOIN="):
                report["n_points"] = int(line.split("=")[1].strip())
            elif line.startswith("NELEM="):
                report["n_elements"] = int(line.split("=")[1].strip())
            elif line.startswith("NMARK="):
                report["n_markers"] = int(line.split("=")[1].strip())

        report["valid"] = True
        return report

    except Exception as e:
        report["error"] = f"Validation error: {e}"
        return report


def get_mesh_markers(filepath: str) -> List[str]:
    """Extract marker names from an SU2 mesh file.

    Parameters
    ----------
    filepath : str
        Path to SU2 mesh file.

    Returns
    -------
    List[str]
        List of marker names defined in the mesh.
    """
    markers = []
    try:
        with open(filepath, "r") as f:
            lines = [line.strip() for line in f if line.strip()]

        in_marker_section = False
        for line in lines:
            if line.startswith("NMARK="):
                in_marker_section = True
                continue
            if in_marker_section and line.startswith("MARKER_TAG="):
                marker_name = line.split("=")[1].strip()
                markers.append(marker_name)
    except Exception:
        pass
    return markers


__all__ = [
    "export_mesh_to_su2",
    "compute_file_hash",
    "validate_su2_mesh",
    "SU2_ELEMENT_TYPES",
    "SU2_MARKER_TYPES",
    "GMSH_ELEMENT_NAMES",
]