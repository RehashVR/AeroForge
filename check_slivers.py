#!/usr/bin/env python
"""Locate sliver elements in the phase5 mesh."""
import sys, struct
sys.path.insert(0, r'C:\AeroForge\src')
import numpy as np

path = r'C:\AeroForge\phase5_smoke2\mesh.su2b'
with open(path, 'rb') as f:
    data = f.read()

n_elem = struct.unpack('<I', data[16:20])[0]
off = 20
start_offsets = [struct.unpack('<I', data[off+i*4:off+(i+1)*4])[0] for i in range(n_elem)]
off += n_elem * 4
total_conn = struct.unpack('<I', data[off:off+4])[0]
off += 4
conn = struct.unpack(f'<{total_conn}I', data[off:off+total_conn*4])
off += total_conn * 4
n_points = struct.unpack('<I', data[off:off+4])[0]
off += 4
pts = np.zeros((n_points, 2))
for i in range(n_points):
    x, y, pid = struct.unpack_from('<ddI', data, off + i*20)
    pts[i] = (x, y)

slivers = []
for e in range(n_elem):
    pos = start_offsets[e]
    vtk = conn[pos]
    n_nodes = 3 if vtk == 5 else (4 if vtk == 10 else 0)
    if n_nodes == 0:
        continue
    ids = [conn[pos+1+i] for i in range(n_nodes)]
    p = pts[ids]
    if n_nodes == 3:
        a = 0.5*((p[1,0]-p[0,0])*(p[2,1]-p[0,1]) - (p[1,1]-p[0,1])*(p[2,0]-p[0,0]))
    else:
        a = 0.0
        for i in range(4):
            j = (i+1) % 4
            a += p[i,0]*p[j,1] - p[j,0]*p[i,1]
        a *= 0.5
    if abs(a) < 5e-8:
        slivers.append((e, vtk, abs(a), p[:,0].mean(), p[:,1].mean(),
                        max(np.linalg.norm(p[1]-p[0]), np.linalg.norm(p[2]-p[1]),
                            np.linalg.norm(p[3]-p[0]) if n_nodes==4 else 0)))

print(f"Elements with |area| < 5e-8: {len(slivers)}")
slivers.sort(key=lambda s: s[2])
print("  elem  type  area        x_centroid  y_centroid  max_edge")
for e, vtk, a, xm, ym, me in slivers[:25]:
    print(f"  {e:6d}  {vtk}  {a:.3e}  {xm:9.4f}  {ym:9.4f}  {me:.3e}")
