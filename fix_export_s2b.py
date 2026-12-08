#!/usr/bin/env python
"""Fix export_s2b.py: don't subtract 1 twice - keep 1-based marker_edges."""
path = r'C:\AeroForge\src\aeroforge\cfd\su2\export_s2b.py'
with open(path, encoding='utf-8') as f:
    content = f.read()

old = '''    remapped_marker_edges = {}
    for phys_name, edges in marker_edges.items():
        remapped_edges = []
        for elem_idx_1based, edge_idx_1based in edges:
            new_elem_idx = elem_idx_1based - 1  # 0-based volume element index
            new_edge_idx = edge_idx_1based - 1  # 0-based local edge index
            remapped_edges.append((new_elem_idx, new_edge_idx))
        remapped_marker_edges[phys_name] = remapped_edges'''

new = '''    remapped_marker_edges = {}
    for phys_name, edges in marker_edges.items():
        remapped_edges = []
        for elem_idx_1based, edge_idx_1based in edges:
            remapped_edges.append((elem_idx_1based, edge_idx_1based))  # Keep 1-based for _build_marker_section
        remapped_marker_edges[phys_name] = remapped_edges'''

if old not in content:
    print('ERROR: Could not find old string')
    idx = content.find('remapped_marker_edges = {}')
    print(repr(content[idx:idx+500]))
else:
    content = content.replace(old, new)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print('Fixed export_s2b.py - removed double subtraction')