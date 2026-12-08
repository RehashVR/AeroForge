#!/usr/bin/env python
"""Phase 5 pipeline smoke test #2: fixed turbulence inflow, 100 iters."""
import sys
import time

sys.path.insert(0, r'C:\AeroForge\src')

from aeroforge.cfd.su2.case_run import (
    run_case, FlowConditions, design_inflation, farfield_turbulence,
)
from aeroforge.analysis.history import parse_su2_history, history_column

cond = FlowConditions(alpha_deg=2.0)
layer = design_inflation(cond, y_plus_target=1.0, n_layers=25)
k_inf, w_inf = farfield_turbulence(cond)
print(f"farfield turbulence: k={k_inf:.4g} m2/s2, w={w_inf:.4g} 1/s")

print("\n=== Building mesh + running SU2 (100 iters) ===")
t0 = time.time()
result = run_case(
    r'C:\AeroForge\phase5_smoke2',
    cond, layer,
    surface_spacing=0.01,
    farfield_spacing=0.5,
    farfield_height=10.0,
    farfield_length=20.0,
    max_iterations=100,
    cfl=10.0,
)
print(f"Runtime: {time.time()-t0:.1f}s, return code: {result.return_code}")
print(f"Mesh: nodes={result.mesh_stats['n_nodes']}, "
      f"tri={result.mesh_stats['n_triangles']}, quad={result.mesh_stats['n_quads']}")

if result.return_code != 0:
    print(result.stdout[-2500:])
    sys.exit(1)

records = parse_su2_history(str(result.history_path))
cl = history_column(records, 'CL')
cd = history_column(records, 'CD')
import math
print("\niter  CL         CD")
for i in (0, 9, 19, 49, 99):
    if i < len(cl):
        print(f"{i:4d}  {cl[i]:10.4g}  {cd[i]:10.4g}")

# y+ check
from aeroforge.analysis.surface import extract_surface
surf = extract_surface(str(result.surface_path))
print("\n=== y+ statistics (solver-derived) ===")
for k, v in surf.yplus_stats.items():
    print(f"  {k}: {v}")
