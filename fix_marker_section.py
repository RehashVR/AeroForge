#!/usr/bin/env python
"""Fix _build_marker_section to use node IDs instead of element+edge indices."""
path = r'C:\AeroForge\src\aeroforge\cfd\su2\export_s2b.py'
with open(path, encoding='utf-8') as f:
    content = f.read()

old = '''        # Boundary connectivity array: VTK_TYPE, VOLUME_ELEM_IDX, LOCAL_EDGE_IDX
        # per element. SU2's binary reader expects each surface
        # connectivity record to identify which volume element and which local
        # edge within that element the boundary edge belongs to.
        boundary_conn = []
        for elem_idx_1based, edge_idx_1based in mapped_edges:
            boundary_conn.extend([3, int(elem_idx_1based - 1), int(edge_idx_1based - 1)])
'''

new = '''        # Boundary connectivity array: VTK_TYPE, NODE_ID_0, NODE_ID_1
        # per element. SU2's binary reader expects each surface connectivity
        # record to contain VTK_TYPE followed by the global node IDs of the
        # surface element's nodes.
        boundary_conn = []
        for elem_idx_1based, edge_idx_1based in mapped_edges:
            # elem_idx is 1-based; find the volume element's connectivity
            vol_conn = all_elem_connectivity[elem_idx_1based - 1]
            n_nodes = len(vol_conn)
            # edge_idx_1based is 1-based edge index within the element
            n0 = vol_conn[edge_idx_1based - 1]
            n1 = vol_conn[edge_idx_1based % n_nodes]
            boundary_conn.extend([3, int(n0), int(n1)])
'''

if old not in content:
    print('ERROR: Old string not found exactly')
    # Debug: show what's actually there
    idx = content.find('boundary_conn = []')
    print(repr(content[idx:idx+300]))
else:
    content = content.replace(old, new)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print('Fixed boundary connectivity section')