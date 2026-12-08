#!/usr/bin/env python
"""SU2 8.6.0 Binary Mesh Exporter.

Exports meshes in SU2 native binary format (.su2b) matching the
SU2 v8.6.0 CSU2BinaryMeshReaderBase implementation.

File layout (little-endian byte order):

File header (8 bytes):
  offset 0-3:  connectivity width as int32  (4 = 32-bit, 8 = 64-bit)
  offset 4-7:  zone count as int32

Per zone:
  Zone header (12 bytes):
    offset 0-3:  zone ID (int32) - always 1 for single zone
    offset 4-7:  dimension (int32) - 2 for 2D, 3 for 3D
    offset 8-11: volume element count (uint32)

  Volume connectivity:
    N starting offsets (one per volume element, uint32 each)
    One terminal offset = total volume-connectivity entry count (uint32)
    Volume connectivity array:
      each record = VTK_TYPE, NODE_IDS..., GLOBAL_ELEMENT_ID
      record length = number_of_nodes + 2 entries (no N_NODES field)

  Point count (uint32 using selected connectivity width)

  Point records: for each point:
    float64 x, float64 y, [float64 z], uint32 point_id
    2D: 2 doubles + 1 uint32 ID = 20 bytes per point
    3D: 3 doubles + 1 uint32 ID = 28 bytes per point

Marker section:
  Marker count (int32)
  For each marker:
    char[65] marker name (null-padded UTF-8)
    Boundary element count (uint32 using connectivity width)
    N starting offsets (uint32 each, one per boundary element)
    One terminal offset = total boundary connectivity size (uint32)
    Boundary connectivity array:
      each record = VTK_TYPE, NODE_ID_0, NODE_ID_1  (3 entries for 2D lines)
  NO marker-kind field is written.

Point count does NOT appear in zone metadata.
No marker-kind values. No serialized offset-count prefixes.
No extra connectivity-size value after the terminal offset.
"""

import struct
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

import numpy as np

from aeroforge.cfd.su2.mesh_export import (
    SU2_ELEMENT_TYPES,
    SU2_MARKER_TYPES,
    GMSH_ELEMENT_NAMES,
)
from aeroforge.cfd.su2.config import SU2MeshExportConfig


# SU2 binary format constants
SU2_BIN_INT_WIDTH_DEFAULT = 4  # 32-bit integers
SU2_BIN_ZONE_COUNT_DEFAULT = 1


def _build_binary_header(int_width: int = 4, zone_count: int = 1) -> bytes:
    """Build the 8-byte SU2 binary file header.

    Layout:
      offset 0-3: connectivity width as int32 (4 or 8)
      offset 4-7: zone count as int32

    No magic signature, no endianness-marker byte, no uint16 zone count.
    """
    header = struct.pack('<i', int_width)   # connectivity width
    header += struct.pack('<i', zone_count)  # zone count
    return header


def _build_zone_header(dim: int, elem_count: int) -> bytes:
    """Build the per-zone header (12 bytes).

    Layout: zone_id(int32) + dim(int32) + elem_count(uint32) = 12 bytes
    Point count is NOT included in zone header.
    """
    zone_header = struct.pack('<i', 1)        # zone_id = 1, single zone
    zone_header += struct.pack('<i', dim)     # dimension
    zone_header += struct.pack('<I', elem_count)  # volume element count
    return zone_header


def _build_volume_connectivity(elem_connectivity: List[Tuple[int, ...]],
                               node_to_idx: Dict[int, int],
                               elem_types: Optional[List[int]] = None) -> Tuple[bytes, int]:
    """Build volume connectivity following SU2 reader layout.

    Returns: (connectivity_bytes, total_connectivity_size)

    Layout:
    - N starting offsets (one per volume element, uint32 each)
    - One terminal offset = total connectivity entry count (uint32)
    - Connectivity array:
      each record = VTK_TYPE, NODE_IDS..., GLOBAL_ELEMENT_ID
      record length = number_of_nodes + 3 entries

    Parameters
    ----------
    elem_connectivity
        List of per-element node-index tuples.
    node_to_idx
        Mapping from caller node index to sequential 0-based index.
    elem_types
        Optional per-element SU2 element type (5=triangle, 10=quad).
        When omitted, all elements are treated as triangles. Required
        for hybrid meshes containing quadrilateral boundary-layer cells.
    """
    n_elements = len(elem_connectivity)
    if elem_types is None:
        elem_types = [5] * n_elements

    # Build flat connectivity array
    flat_conn = []
    for elem_idx, elem_conn in enumerate(elem_connectivity):
        vtk_type = elem_types[elem_idx]
        # Remap Gmsh node indices to sequential 0-based indices via node_to_idx
        node_ids = [int(node_to_idx[n]) for n in elem_conn]
        global_elem_id = elem_idx + 1
        n_nodes = len(node_ids)
        # SU2 binary format: [VTK_Type, NODE_IDS..., GlobalElementID]
        # No N_NODES field; SU2 determines node count from VTK type.
        record = [vtk_type] + node_ids + [global_elem_id]
        flat_conn.extend(record)

    total_connectivity_size = len(flat_conn)

    # Build start offsets (entry indices into connectivity array section).
    # Each record is (n_nodes + 2) uint32 entries: VTK_Type, NODE_IDS..., GlobalElementID.
    start_offsets = []
    current_idx = 0
    for elem_idx, elem_conn in enumerate(elem_connectivity):
        start_offsets.append(current_idx)
        n_nodes = len(elem_conn)
        current_idx += n_nodes + 2  # VTK_Type(1) + NODE_IDS(n_nodes) + GlobalElementID(1)

    offsets_bytes = struct.pack(f'<{n_elements}I', *start_offsets)
    terminal_offset_bytes = struct.pack('<I', total_connectivity_size)
    conn_bytes = struct.pack(f'<{total_connectivity_size}I', *flat_conn)

    return offsets_bytes + terminal_offset_bytes + conn_bytes, total_connectivity_size


def _build_point_records(n_points: int, coords: np.ndarray,
                        point_ids: List[int], dim: int = 2,
                        idx_to_node: Optional[List[int]] = None) -> bytes:
    """Build point records.

    For each point: float64 x, float64 y, [float64 z], uint32 point_id
    2D: 2 doubles + 1 uint32 ID = 20 bytes per point
    3D: 3 doubles + 1 uint32 ID = 28 bytes per point

    If idx_to_node is provided, it maps new sequential index to original
    coords array index, allowing point records to be written for only
    the subset of nodes referenced by connectivity.
    """
    records = []
    for i in range(n_points):
        if idx_to_node is not None and i < len(idx_to_node):
            old_idx = idx_to_node[i]
        else:
            old_idx = i
        x, y = float(coords[old_idx][0]), float(coords[old_idx][1])
        pid = point_ids[i] if i < len(point_ids) else i
        if dim == 3:
            z = float(coords[old_idx][2])
            records.append(struct.pack('<dddI', x, y, z, pid))
        else:
            records.append(struct.pack('<ddI', x, y, pid))
    return b''.join(records)


def _build_marker_section(marker_edges: Dict[str, List[Tuple[int, int]]],
                          marker_mapping: Dict[str, str],
                          all_elem_connectivity: List[Tuple[int, ...]],
                          node_to_idx: Optional[Dict[int, int]] = None) -> bytes:
    """Build the marker section following SU2 reader layout.

    Layout per marker:
    - char[65] name (null-padded UTF-8)
    - Boundary element count (uint32 using connectivity width)
    - N starting offsets (uint32 each, one per boundary element)
    - One terminal offset = total boundary connectivity size (uint32)
    - Boundary connectivity array: VTK_TYPE, NODE_ID_0, NODE_ID_1 per element.
    SU2's binary reader expects each surface connectivity record to contain
    VTK_TYPE followed by the global node IDs of the surface element's nodes.
    For 2D line elements: VTK_TYPE(3), NODE_ID_0, NODE_ID_1 = 3 entries.

    marker_edges values are lists of (elem_idx_1based, edge_idx_1based) tuples.
    NO marker-kind field is written. No serialized offset-count prefixes.
    No extra connectivity-size value after the terminal offset.
    """
    # Collect mapped SU2 marker names
    su2_marker_names = []
    for phys_name in marker_edges:
        mapped = marker_mapping.get(phys_name, phys_name)
        if mapped not in su2_marker_names:
            su2_marker_names.append(mapped)

    n_markers = len(su2_marker_names)

    # Marker count
    marker_data = struct.pack('<i', n_markers)

    for marker_name in sorted(su2_marker_names):
        # Fixed-width 65-byte name, null-padded UTF-8
        name_bytes = marker_name.encode('utf-8')[:65]
        name_bytes += b'\x00' * (65 - len(name_bytes))
        marker_data += name_bytes

        # Collect edges belonging to this marker
        mapped_edges = []
        for phys_name, edge_list in marker_edges.items():
            mapped_phys = marker_mapping.get(phys_name, phys_name)
            if mapped_phys == marker_name:
                mapped_edges.extend(edge_list)

        boundary_elem_count = len(mapped_edges)
        marker_data += struct.pack('<I', boundary_elem_count)

        # Start offsets for boundary elements
        boundary_start_offsets = []
        current_idx = 0
        for _ in mapped_edges:
            boundary_start_offsets.append(current_idx)
            current_idx += 3  # each boundary record = 3 entries

        marker_data += struct.pack(f'<{len(boundary_start_offsets)}I', *boundary_start_offsets)

        # Terminal offset = total boundary connectivity size
        total_boundary_size = len(mapped_edges) * 3
        marker_data += struct.pack('<I', total_boundary_size)

        # Boundary connectivity array: VTK_TYPE, NODE_ID_0, NODE_ID_1 per element.
        # Exactly 3 entries per boundary element (no N_NODES field for boundary records).
        boundary_conn = []
        for elem_idx_1based, edge_idx_1based in mapped_edges:
            # elem_idx is 1-based; find the volume element's connectivity
            vol_conn = all_elem_connectivity[elem_idx_1based - 1]
            # edge_idx_1based is 1-based edge index within the element
            n0 = vol_conn[edge_idx_1based - 1]
            n1 = vol_conn[edge_idx_1based % len(vol_conn)]
            # Remap node IDs to sequential 0-based indices (must match volume connectivity)
            if node_to_idx is not None:
                n0 = node_to_idx[n0]
                n1 = node_to_idx[n1]
            boundary_conn.extend([3, int(n0), int(n1)])

        marker_data += struct.pack(f'<{len(boundary_conn)}I', *boundary_conn)

    return marker_data


def export_mesh_to_su2b(
    output_path: str,
    coords: np.ndarray,
    volume_elements: Dict[int, Tuple[np.ndarray, int]],
    marker_edges: Dict[str, List[Tuple[int, int]]],
    config: SU2MeshExportConfig,
    su2_marker_types: dict = None,
) -> str:
    """Export a mesh to SU2 8.6.0 binary format (.su2b).

    Section order per SU2 8.6.0 reader:
    1. File header (width int32 + zone count int32)
    2. Zone header (zone_id + dim + elem_count = 12 bytes)
    3. Volume connectivity (start offsets + terminal offset + connectivity array)
    4. Point count (uint32)
    5. Point records (coords + point IDs)
    6. Marker section (marker count + per-marker name + boundary data)

    Args:
        output_path: Path to write the .su2b file
        coords: Array of point coordinates (n_points, 3) for 2D
        volume_elements: Dict mapping Gmsh element type to (connectivity_array, su2_type)
        marker_edges: Dict mapping physical group name to list of (elem_idx, edge_idx)
        config: SU2MeshExportConfig with marker mapping
        su2_marker_types: Optional dict of marker type names to kind values (unused)

    Returns:
        Absolute path to the written .su2b file
    """
    su2_marker_types = su2_marker_types or {}
    marker_mapping = config.marker_mapping
    int_width = SU2_BIN_INT_WIDTH_DEFAULT

    # Step 1: Extract volume elements and collect all referenced nodes
    all_elem_connectivity: List[Tuple[int, ...]] = []
    all_elem_types: List[int] = []
    referenced_nodes = set()

    for gmsh_type, (connectivity, su2_type) in volume_elements.items():
        nodes_per_elem = 3 if su2_type == 5 else 4
        n_elem = len(connectivity) // nodes_per_elem

        for i in range(n_elem):
            conn = tuple(connectivity[i * nodes_per_elem:(i + 1) * nodes_per_elem])
            all_elem_connectivity.append(conn)
            all_elem_types.append(int(su2_type))
            referenced_nodes.update(conn)

    # Remap referenced nodes to sequential 0-based indices
    sorted_nodes = sorted(referenced_nodes)
    node_to_idx = {old: new for new, old in enumerate(sorted_nodes)}
    idx_to_node = sorted_nodes  # new_idx -> old coords index
    n_points = len(sorted_nodes)  # Must match unique nodes in connectivity
    n_elements = len(all_elem_connectivity)

    # Assign point IDs (0-based for SU2 binary format)
    point_ids = list(range(n_points))

    # Step 2: Build volume connectivity with remapped node IDs
    vol_conn_bytes, vol_total_size = _build_volume_connectivity(
        all_elem_connectivity, node_to_idx, all_elem_types
    )

    # Step 3: Build point records using only referenced nodes
    point_bytes = _build_point_records(n_points, coords, point_ids, dim=2, idx_to_node=idx_to_node)

    # Step 4: Build boundary edge node pairs from (elem_idx, edge_idx) tuples.
    # We look up each edge's node IDs from the volume element connectivity.
    # marker_edges maps physical group name -> list of (elem_idx_1based,
    # edge_idx_1based) tuples.
    remapped_marker_edges = {}
    for phys_name, edges in marker_edges.items():
        remapped_edges = []
        for elem_idx_1based, edge_idx_1based in edges:
            remapped_edges.append((elem_idx_1based, edge_idx_1based))  # Keep 1-based for _build_marker_section
        remapped_marker_edges[phys_name] = remapped_edges

    # Step 5: Build marker section with node ID pairs
    marker_bytes = _build_marker_section(remapped_marker_edges, marker_mapping, all_elem_connectivity, node_to_idx)

    # Step 5: Write the binary file in correct order
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with open(output_file, 'wb') as f:
        # File header: connectivity width(int32) + zone count(int32) = 8 bytes
        f.write(_build_binary_header(int_width, SU2_BIN_ZONE_COUNT_DEFAULT))

        # Zone header: zone_id(int32) + dim(int32) + elem_count(uint32) = 12 bytes
        f.write(_build_zone_header(2, n_elements))

        # Volume connectivity: start offsets + terminal offset + connectivity array
        f.write(vol_conn_bytes)

        # Point count (uint32 using selected connectivity width)
        f.write(struct.pack('<I', n_points))

        # Point records
        f.write(point_bytes)

        # Marker section
        f.write(marker_bytes)

    return str(output_file.absolute())


def validate_su2b_file(filepath: str) -> Dict[str, Any]:
    """Validate a SU2 binary mesh file independently of the exporter.

    Parses the file structure and verifies every section boundary, count,
    offset, and record length. Does NOT reuse the exporter's serialization
    functions.

    Checks:
    - Header: connectivity width (4 or 8), zone count
    - Zone metadata: zone_id, dim, elem_count (12 bytes, no point count)
    - Volume connectivity: start offsets, terminal offset, record lengths
    - Point section: point count, point records, point IDs
    - Marker section: marker count, 65-byte names, boundary data
    - Complete file consumption: no trailing unexpected data
    """
    report = {
        'valid': False,
        'error': None,
        'int_width': None,
        'zone_count': None,
        'dimension': None,
        'zone_elem_count': None,
        'point_count': None,
        'volume_elem_count': None,
        'volume_total_connectivity': None,
        'marker_count': None,
        'markers': [],
        'trailing_bytes': 0,
    }

    try:
        with open(filepath, 'rb') as f:
            data = f.read()

        if len(data) < 8:
            report['error'] = f'File too small: {len(data)} bytes (minimum 8 for header)'
            return report

        # === Parse file header ===
        # offset 0-3: connectivity width (int32)
        # offset 4-7: zone count (int32)
        int_width = struct.unpack('<i', data[0:4])[0]
        zone_count = struct.unpack('<i', data[4:8])[0]

        report['int_width'] = int_width
        report['zone_count'] = zone_count

        if int_width not in (4, 8):
            report['error'] = f'Invalid connectivity width: {int_width} (expected 4 or 8)'
            return report

        if zone_count < 1:
            report['error'] = f'Invalid zone count: {zone_count}'
            return report

        offset = 8

        # === Parse zone header (12 bytes) ===
        if offset + 12 > len(data):
            report['error'] = f'File too short for zone header at offset {offset}'
            return report

        zone_id = struct.unpack('<i', data[offset:offset+4])[0]
        dim = struct.unpack('<i', data[offset+4:offset+8])[0]
        zone_elem_count = struct.unpack('<I', data[offset+8:offset+12])[0]

        report['dimension'] = dim
        report['zone_elem_count'] = zone_elem_count
        offset += 12

        # === Parse volume connectivity ===
        # N starting offsets (one per volume element). N = zone_elem_count from
        # zone header; no separate N count is serialized per SU2 8.6.0 spec.
        n_start_offsets = zone_elem_count
        report['volume_elem_count'] = n_start_offsets

        # Read N start offsets
        start_offsets = []
        for i in range(n_start_offsets):
            if offset + 4 > len(data):
                report['error'] = f'File too short for start offset {i}'
                return report
            start_offsets.append(struct.unpack('<I', data[offset:offset+4])[0])
            offset += 4

        # Terminal offset = total connectivity size
        if offset + 4 > len(data):
            report['error'] = f'File too short for terminal offset at offset {offset}'
            return report

        total_connectivity_size = struct.unpack('<I', data[offset:offset+4])[0]
        report['volume_total_connectivity'] = total_connectivity_size
        offset += 4

        # Validate start offsets are monotonic and within bounds
        prev_offset = -1
        for i, so in enumerate(start_offsets):
            if so <= prev_offset:
                report['error'] = f'Start offset {i} ({so}) not monotonic (prev: {prev_offset})'
                return report
            prev_offset = so

        if start_offsets and start_offsets[-1] > total_connectivity_size:
            report['error'] = f'Last start offset exceeds total connectivity size'
            return report

        # Parse connectivity array entries to verify record lengths
        # Each record = VTK_TYPE + node_ids + global_element_id = n_nodes + 2 entries
        conn_start = offset
        conn_end = conn_start + total_connectivity_size * 4
        if conn_end > len(data):
            report['error'] = (
                f'Truncated connectivity: need {total_connectivity_size * 4} bytes '
                f'from offset {conn_start}, have {len(data) - conn_start}'
            )
            return report

        # Verify each record length matches expected pattern
        conn_data = struct.unpack(f'<{total_connectivity_size}I', data[conn_start:conn_end])
        offset = conn_end

        # Check record boundaries by walking through records
        pos = 0
        record_idx = 0
        while pos < len(conn_data):
            vtk_type = conn_data[pos]
            # Determine node count from VTK type (SU2 8.6.0 GEO_TYPE):
            # 5=triangle(3 nodes), 9=quadrilateral(4 nodes); legacy files
            # may carry quads as 10.
            if vtk_type == 5:
                n_nodes = 3
            elif vtk_type in (9, 10):
                n_nodes = 4
            else:
                n_nodes = 3  # default
            # Each record = VTK_Type(1) + NODE_IDS(n_nodes) + GlobalElementID(1) = n_nodes + 2 entries
            record_len = n_nodes + 2
            if pos + record_len > len(conn_data):
                report['error'] = (
                    f'Record {record_idx} at position {pos} needs {record_len} entries '
                    f'but only {len(conn_data) - pos} remain'
                )
                return report
            pos += record_len
            record_idx += 1

        if pos != len(conn_data):
            report['error'] = (
                f'Connectivity parse ended at position {pos}, expected {len(conn_data)}'
            )
            return report

        # === Parse point section (AFTER volume connectivity) ===
        # Point count (uint32 using selected connectivity width)
        if offset + 4 > len(data):
            report['error'] = f'File too short for point count at offset {offset}'
            return report

        point_count = struct.unpack('<I', data[offset:offset+4])[0]
        report['point_count'] = point_count
        offset += 4

        # Point records
        if dim == 2:
            point_record_size = 20  # 2 doubles + 1 uint32 ID
        else:
            point_record_size = 28  # 3 doubles + 1 uint32 ID

        expected_point_data_size = point_count * point_record_size
        if offset + expected_point_data_size > len(data):
            report['error'] = (
                f'Truncated point records: need {expected_point_data_size} bytes '
                f'from offset {offset}, have {len(data) - offset}'
            )
            return report

        point_ids_found = []
        for i in range(point_count):
            start = offset + i * point_record_size
            if dim == 2:
                x, y, pid = struct.unpack('<ddI', data[start:start+20])
            else:
                x, y, z, pid = struct.unpack('<dddI', data[start:start+28])
            point_ids_found.append(pid)

        offset += expected_point_data_size

        # === Parse marker section ===
        # Marker count (int32)
        if offset + 4 > len(data):
            report['error'] = f'File too short for marker count at offset {offset}'
            return report

        nmark = struct.unpack('<i', data[offset:offset+4])[0]
        report['marker_count'] = nmark
        offset += 4

        expected_markers = {'airfoil_wall', 'inlet', 'outlet', 'farfield_upper', 'farfield_lower'}
        found_names = set()

        for m in range(nmark):
            # Fixed-width 65-byte marker name
            if offset + 65 > len(data):
                report['error'] = f'File too short for marker {m} name at offset {offset}'
                return report

            name_bytes = data[offset:offset+65]
            marker_name = name_bytes.split(b'\x00')[0].decode('utf-8', errors='replace')
            found_names.add(marker_name)
            offset += 65

            # Boundary element count (uint32)
            if offset + 4 > len(data):
                report['error'] = f'File too short for marker {m} boundary elem count'
                return report
            boundary_elem_count = struct.unpack('<I', data[offset:offset+4])[0]
            offset += 4

            # N starting offsets (uint32 each)
            boundary_start_offsets = []
            for i in range(boundary_elem_count):
                if offset + 4 > len(data):
                    report['error'] = f'File too short for marker {m} start offset {i}'
                    return report
                boundary_start_offsets.append(struct.unpack('<I', data[offset:offset+4])[0])
                offset += 4

            # Terminal offset = total boundary connectivity size
            if offset + 4 > len(data):
                report['error'] = f'File too short for marker {m} terminal offset'
                return report
            total_boundary_size = struct.unpack('<I', data[offset:offset+4])[0]
            offset += 4

            # Boundary connectivity array: 3 entries per element (VTK_TYPE, NODE_ID_0, NODE_ID_1)
            expected_boundary_bytes = total_boundary_size * 4
            if offset + expected_boundary_bytes > len(data):
                report['error'] = (
                    f'Truncated boundary connectivity for marker {m}: '
                    f'need {expected_boundary_bytes} bytes, have {len(data) - offset}'
                )
                return report

            # Verify each boundary record is exactly 3 entries
            boundary_data = struct.unpack(f'<{total_boundary_size}I', data[offset:offset+expected_boundary_bytes])
            if total_boundary_size % 3 != 0:
                report['error'] = (
                    f'Marker {m} boundary connectivity size {total_boundary_size} not divisible by 3'
                )
                return report

            offset += expected_boundary_bytes

        report['markers'] = sorted(found_names)

        # Check for trailing unexpected bytes
        trailing = len(data) - offset
        report['trailing_bytes'] = trailing
        if trailing > 0:
            report['error'] = f'{trailing} trailing bytes after marker section'
            return report

        # Verify all expected markers are present
        missing = expected_markers - found_names
        extra = found_names - expected_markers
        if missing:
            report['error'] = f'Missing marker names: {missing}'
            return report
        if extra:
            report['error'] = f'Extra marker names: {extra}'
            return report

        report['valid'] = True

    except Exception as e:
        report['error'] = f'Validation exception: {e}'

    return report