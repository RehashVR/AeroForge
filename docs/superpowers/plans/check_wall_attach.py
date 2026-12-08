#!/usr/bin/env python
"""Check how the inflation layer attaches to the airfoil wall in a SU2B mesh."""
import sys

sys.path.insert(0, r"C:\AeroForge\docs\superpowers\plans")
from locate_bad_cells import read_su2b

import numpy as np

dim, pts, elems, markers = read_su2b(sys.argv[1])
wall = markers["airfoil_wall"]
wall_nodes = set()
for rec in wall:
    wall_nodes.update((int(rec[1]), int(rec[2])))
print(f"wall marker: {len(wall)} edges, {len(wall_nodes)} unique nodes")

count_by_type = {5: 0, 9: 0}
wall_elem_count = 0
for vtk, nodes in elems:
    if wall_nodes.intersection(int(n) for n in nodes):
        wall_elem_count += 1
        count_by_type[vtk] = count_by_type.get(vtk, 0) + 1
print(f"elements referencing wall nodes: {wall_elem_count} by type: {count_by_type}")

# first-layer quad heights: for quads touching wall nodes, distance from wall
# node to the opposite edge
heights = []
for vtk, nodes in elems:
    if vtk != 9:
        continue
    ns = [int(n) for n in nodes]
    hit = [n for n in ns if n in wall_nodes]
    if not hit:
        continue
    p = pts[ns]
    # height = min distance from wall node(s) to the non-wall nodes' edge
    if len(hit) == 2:
        h = np.linalg.norm(p[ns.index(hit[0])] - p[ns.index([n for n in ns if n not in hit][0])])
    hvec = []
    for k, n in enumerate(ns):
        if n in wall_nodes:
            others = [pts[m] for m in ns if m not in hit]
            for o in others:
                hvec.append(np.linalg.norm(pts[n] - o))
    heights.append(min(hvec))
heights = np.array(heights)
if len(heights):
    print(f"wall-touching quads: {len(heights)}")
    print(f"  wall-normal heights: min={heights.min():.3e} mean={heights.mean():.3e} max={heights.max():.3e}")
    print(f"  designed first layer: 2.393e-05")

# check x-coordinates of wall marker nodes: sorted spans
wn = np.array(sorted(wall_nodes))
wx = pts[wn, 0]
print(f"wall node x range: [{wx.min():.4f}, {wx.max():.4f}]")
