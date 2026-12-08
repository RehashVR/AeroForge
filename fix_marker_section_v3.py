#!/usr/bin/env python
"""Fix export_s2b.py: boundary connectivity should use VTK_TYPE, N_NODES, NODE_IDs format."""
path = r'C:\AeroForge\src\aeroforge\cfd\su2\export_s2b.py'
with open(path, encoding='utf-8') as f:
    content = f.read()

old = '''        # Boundary connectivity array: VTK_TYPE, NODE_ID_0, NODE_ID_1 per element.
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
'''

new = '''        # Boundary connectivity array: VTK_TYPE, N_NODES, NODE_ID_0, NODE_ID_1 per element.
        # SU2's binary reader expects each surface connectivity record to contain
        # VTK_TYPE followed by the number of nodes and then the node IDs.
        # For 2D line elements: VTK_TYPE(3), N_NODES(2), NODE_ID_0, NODE_ID_1 = 4 entries.
        boundary_conn = []
        for elem_idx_1based, edge_idx_1based in mapped_edges:
            # elem_idx is 1-based; find the volume element's connectivity
            vol_conn = all_elem_connectivity[elem_idx_1based - 1]
            n_nodes = len(vol_conn)
            # edge_idx_1based is 1-based edge index within the element
            n0 = vol_conn[edge_idx_1based - 1]
            n1 = vol_conn[edge_idx_1based % n_nodes]
            boundary_conn.extend([3, 2, int(n0), int(n1)])
'''

if old not in content:
    print('ERROR: Could not find old string')
    idx = content.find('boundary_conn = []')
    print(repr(content[idx:idx+500]))
else:
    content = content.replace(old, new)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print('Fixed boundary connectivity format')