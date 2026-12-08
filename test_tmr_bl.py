#!/usr/bin/env python
"""Test boundary-layer generation on the TMR sharp-TE NACA 0012."""
import sys, math, time
sys.path.insert(0, r'C:\AeroForge\src')
import numpy as np

from aeroforge.cfd.su2.case_run import (
    run_case, FlowConditions, design_inflation, tmr_naca0012_surface,
)
from aeroforge.analysis.history import parse_su2_history, history_column
from aeroforge.analysis.surface import extract_surface

cond = FlowConditions(alpha_deg=2.0)
layer = design_inflation(cond, y_plus_target=1.0, n_layers=25)

x, y = tmr_naca0012_surface(160)
print(f"TMR TE: y[-1]={y[-1]:.2e}, y[0]={y[0]:.2e} (sharp)")

print("\n=== Building TMR-geometry RANS mesh + SU2 run (60 iters, CFL=5) ===")
t0 = time.time()
result = run_case(
    r'C:\AeroForge\phase5_smoke_tmr',
    cond, layer,
    surface_spacing=0.01,
    farfield_spacing=0.5,
    farfield_height=10.0,
    farfield_length=20.0,
    max_iterations=60,
    cfl=5.0,
    geometry="tmr_naca0012",
)
print(f"Runtime: {time.time()-t0:.1f}s, return code: {result.return_code}")
print(f"Mesh: nodes={result.mesh_stats['n_nodes']}, "
      f"tri={result.mesh_stats['n_triangles']}, quad={result.mesh_stats['n_quads']}")
print(f"Quality: {result.mesh_stats['quality']}")
print(f"Boundary edges: {result.mesh_stats['boundary_edge_counts']}")

if result.return_code != 0:
    print(result.stdout[-2000:])
    sys.exit(1)

records = parse_su2_history(str(result.history_path))
cl = history_column(records, 'CL'); cd = history_column(records, 'CD')
p = history_column(records, 'rms[P]')
print("\niter  CL         CD          rms[P]")
for i in range(0, len(cl), 5):
    print(f"{i:4d}  {cl[i]:10.4g}  {cd[i]:10.4g}  {p[i]:10.4g}")

surf = extract_surface(str(result.surface_path))
print("\n=== y+ statistics (solver-derived) ===")
for k, v in surf.yplus_stats.items():
    print(f"  {k}: {v}")
