#!/usr/bin/env python
"""Locate sliver / poor-quality elements in a SU2B mesh and report locations.

Reads the SU2B binary directly (8-byte header, 12-byte zone header,
start offsets, terminal offset, connectivity, points, markers).
"""
import struct
import sys
from pathlib import Path

import numpy as np


def cross2(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def tri_radius_ratio(p0, p1, p2):
    a = np.linalg.norm(p1 - p0)
    b = np.linalg.norm(p2 - p1)
    c = np.linalg.norm(p0 - p2)
    s = 0.5 * (a + b + c)
    area2 = max(s * (s - a) * (s - b) * (s - c), 1e-300)
    area = np.sqrt(area2)
    r_in = area / s
    r_circ = a * b * c / (4 * area)
    return 2 * r_in / r_circ


def read_su2b(path):
    data = Path(path).read_bytes()
    off = 8  # skip file header (int_width + zone_count)
    _zone_id, dim, n_elem = struct.unpack("<iIi", data[off:off + 12])
    off += 12
    off += n_elem * 4                      # start offsets
    total_conn = struct.unpack("<I", data[off:off + 4])[0]
    off += 4
    conn = np.frombuffer(data, dtype="<u4", count=total_conn, offset=off)
    off += total_conn * 4
    n_points = struct.unpack("<I", data[off:off + 4])[0]
    off += 4
    pt_dt = np.dtype([("x", "<f8"), ("y", "<f8"), ("pid", "<u4")])
    recs = np.frombuffer(data, dtype=pt_dt, count=n_points, offset=off)
    pts = np.column_stack([recs["x"], recs["y"], np.zeros(n_points)])
    off += n_points * 20
    nmark = struct.unpack("<i", data[off:off + 4])[0]
    off += 4
    markers = {}
    for _ in range(nmark):
        name = data[off:off + 65].split(b"\x00")[0].decode()
        off += 65
        ne = struct.unpack("<I", data[off:off + 4])[0]
        off += 4
        off += ne * 4                      # start offsets
        total = struct.unpack("<I", data[off:off + 4])[0]
        off += 4
        bc = np.frombuffer(data, dtype="<u4", count=total, offset=off)
        off += total * 4
        markers[name] = bc.reshape(-1, 3)  # vtk_type, n0, n1
    elems = []
    pos = 0
    while pos < len(conn):
        vtk = conn[pos]
        n = 3 if vtk == 5 else 4
        elems.append((int(vtk), conn[pos + 1:pos + 1 + n]))
        pos += n + 2
    return dim, pts, elems, markers


def main(path):
    dim, pts, elems, markers = read_su2b(path)
    print(f"dim={dim} points={len(pts)} elements={len(elems)} markers={list(markers)}")

    tri_stats, quad_stats = [], []
    for i, (vtk, nodes) in enumerate(elems):
        p = pts[nodes]
        if vtk == 5:
            rr = tri_radius_ratio(p[0], p[1], p[2])
            area = 0.5 * abs(cross2(p[0], p[1], p[2]))
            tri_stats.append((rr, area, i, p.mean(axis=0)))
        else:
            dev, area = [], 0.0
            for k in range(4):
                e1 = p[(k + 1) % 4] - p[k]
                e2 = p[(k - 1) % 4] - p[k]
                cosang = abs(float(np.dot(e1, e2)) /
                             (np.linalg.norm(e1) * np.linalg.norm(e2) + 1e-300))
                dev.append(abs(90.0 - np.degrees(np.arccos(min(cosang, 1.0)))))
            area = 0.5 * abs(cross2(p[0], p[1], p[2])) + \
                   0.5 * abs(cross2(p[0], p[2], p[3]))
            quad_stats.append((max(dev), area, i, p.mean(axis=0)))

    tri_stats.sort(key=lambda t: t[0])
    print("\n--- worst 10 triangles (radius ratio, area, elem, centroid) ---")
    for rr, area, i, c in tri_stats[:10]:
        print(f"  rr={rr:.4f} area={area:.3e} elem={i} "
              f"centroid=({c[0]:.4f}, {c[1]:.5f})")

    quad_stats.sort(key=lambda t: -t[0])
    print("\n--- worst 10 quads (max angle dev [deg], area, elem, centroid) ---")
    for dev, area, i, c in quad_stats[:10]:
        print(f"  dev={dev:7.3f} area={area:.3e} elem={i} "
              f"centroid=({c[0]:.4f}, {c[1]:.5f})")

    all_stats = tri_stats + [(1.0, a, i, c) for _, a, i, c in quad_stats]
    slivers = [(a, i, c) for _, a, i, c in all_stats if a < 5e-8]
    print(f"\nsliver elements (|area|<5e-8): {len(slivers)}")
    for a, i, c in slivers[:12]:
        print(f"  area={a:.3e} elem={i} centroid=({c[0]:.4f}, {c[1]:.6f})")

    wall = markers.get("airfoil_wall")
    if wall is not None:
        wall_nodes = set()
        for rec in wall:
            wall_nodes.update((int(rec[1]), int(rec[2])))
        ars = []
        for i, (vtk, nodes) in enumerate(elems):
            if vtk != 9:
                continue
            if wall_nodes.intersection(int(n) for n in nodes):
                p = pts[nodes]
                e = [np.linalg.norm(p[(k + 1) % 4] - p[k]) for k in range(4)]
                ars.append((max(e) / (min(e) + 1e-300), i, p.mean(axis=0)))
        ars.sort(key=lambda t: -t[0])
        vals = [a for a, _, _ in ars]
        print(f"\nwall-adjacent quads: {len(ars)}")
        if vals:
            print(f"  AR: min={min(vals):.1f} mean={np.mean(vals):.1f} max={max(vals):.1f}")
            for a, i, c in ars[:5]:
                print(f"  AR={a:.1f} elem={i} centroid=({c[0]:.4f}, {c[1]:.5f})")


if __name__ == "__main__":
    main(sys.argv[1])
