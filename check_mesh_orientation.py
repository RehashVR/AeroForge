#!/usr/bin/env python
"""Check phase5 mesh for inverted (negative-area) elements."""
import sys, struct
sys.path.insert(0, r'C:\AeroForge\src')
import numpy as np

path = r'C:\AeroForge\phase5_smoke2\mesh.su2b'
with open(path, 'rb') as f:
    data = f.read()

int_width = struct.unpack('<i', data[0:4])[0]
zone_count = struct.unpack('<i', data[4:8])[0]
zone_id = struct.unpack('<i', data[8:12])[0]
dim = struct.unpack('<i', data[12:16])[0]
n_elem = struct.unpack('<I', data[16:20])[0]
off = 20

# start offsets
start_offsets = [struct.unpack('<I', data[off+i*4:off+(i+1)*4])[0] for i in range(n_elem)]
off += n_elem * 4
total_conn = struct.unpack('<I', data[off:off+4])[0]
off += 4
conn = struct.unpack(f'<{total_conn}I', data[off:off+total_conn*4])
off += total_conn * 4
n_points = struct.unpack('<I', data[off:off+4])[0]
off += 4
coords = np.frombuffer(data[off:off+n_points*20], dtype=np.uint8)
pts = np.zeros((n_points, 2))
for i in range(n_points):
    x, y, pid = struct.unpack_from('<ddI', data, off + i*20)
    pts[i] = (x, y)
off += n_points * 20
# markers
nmark = struct.unpack('<i', data[off:off+4])[0]
off += 4
markers = {}
for m in range(nmark):
    name = data[off:off+65].split(b'\x00')[0].decode()
    off += 65
    ne = struct.unpack('<I', data[off:off+4])[0]
    off += 4
    offs = [struct.unpack('<I', data[off+i*4:off+(i+1)*4])[0] for i in range(ne)]
    off += ne*4
    tot = struct.unpack('<I', data[off:off+4])[0]
    off += 4
    bc = struct.unpack(f'<{tot}I', data[off:off+tot*4])
    off += tot*4
    markers[name] = tot // 3
print(f"points={n_points}, elements={n_elem}, total_conn={total_conn}")
print(f"markers: {markers}")

# Walk connectivity records, compute signed areas
neg_tri = 0
neg_quad = 0
n_tri = n_quad = 0
min_area = 1e30
max_area = -1e30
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
        n_tri += 1
        if a <= 0: neg_tri += 1
        min_area = min(min_area, a); max_area = max(max_area, a)
    else:
        # shoelace
        a = 0.0
        for i in range(4):
            j = (i+1) % 4
            a += p[i,0]*p[j,1] - p[j,0]*p[i,1]
        a *= 0.5
        n_quad += 1
        if a <= 0: neg_quad += 1
        min_area = min(min_area, a); max_area = max(max_area, a)

print(f"triangles={n_tri} (negative: {neg_tri})")
print(f"quads={n_quad} (negative: {neg_quad})")
print(f"area range: [{min_area:.3e}, {max_area:.3e}]")

# Also check y+ proxy: first cell height from wall — find min distance between
# wall nodes and their neighbors... skip, solver reports y+ directly.
