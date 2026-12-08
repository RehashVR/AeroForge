#!/usr/bin/env python
"""Fix _build_marker_section to use node IDs instead of element+edge indices."""
path = r'C:\AeroForge\src\aeroforge\cfd\su2\export_s2b.py'
with open(path, encoding='utf-8') as f:
    content = f.read()

start_marker = 'def _build_marker_section('
start_idx = content.find(start_marker)

end_marker = '\ndef export_mesh_to_su2b'
end_idx = content.find(end_marker, start_idx)

if start_idx < 0 or end_idx < 0:
    print('ERROR: Could not find function boundaries')
    exit(1)

new_section = '''def _build_marker_section(marker_edges: Dict[str, List[Tuple[int, int]]],
                          marker_mapping: Dict[str, str],
                          all_elem_connectivity: List[Tuple[int, ...]]) -> bytes:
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
        name_bytes += b'\\x00' * (65 - len(name_bytes))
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
        # SU2's binary reader expects each surface connectivity record to contain
        # VTK_TYPE followed by the global node IDs of the surface element's nodes.
        # For 2D line elements: VTK_TYPE(3), NODE_ID_0, NODE_ID_1 = 3 entries.
        boundary_conn = []
        for elem_idx_1based, edge_idx_1based in mapped_edges:
            # elem_idx is 1-based; find the volume element's connectivity
            vol_conn = all_elem_connectivity[elem_idx_1based - 1]
            n_nodes = len(vol_conn)
            # edge_idx_1based is 1-based edge index within the element
            n0 = vol_conn[edge_idx_1based - 1]
            n1 = vol_conn[edge_idx_1based % n_nodes]
            boundary_conn.extend([3, int(n0), int(n1)])

        marker_data += struct.pack(f'<{len(boundary_conn)}I', *boundary_conn)

    return marker_data

'''

content = content[:start_idx] + new_section + content[end_idx:]
with open(path, 'w', encoding='utf-8') as f:
    f.write(content)
print('Fixed _build_marker_section successfully')