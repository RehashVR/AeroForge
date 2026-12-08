#!/usr/bin/env python
"""Experiment F: full fixed pipeline (quad type 9 + fixed inlet + turb defaults).

Same spacings/layers as p5_ref_coarse/D_sharp_te, first-order CFL=1 first
(most robust start), 400 iterations, TMR sharp-TE geometry.
"""
import sys
import time

sys.path.insert(0, r"C:\AeroForge\src")

from aeroforge.cfd.su2.case_run import run_case, FlowConditions, design_inflation

cond = FlowConditions(alpha_deg=2.0)
layer = design_inflation(cond, y_plus_target=1.0, n_layers=20)

t0 = time.time()
result = run_case(
    r"C:\AeroForge\runs\p5_diag\F_quadtype_fixed",
    cond, layer,
    surface_spacing=0.02,
    farfield_spacing=0.8,
    farfield_height=10.0,
    farfield_length=20.0,
    max_iterations=400,
    cfl=1.0,
    n_surface_points=160,
    geometry="tmr_naca0012",
)
print(f"runtime={time.time()-t0:.1f}s rc={result.return_code}")
q = result.mesh_stats.get("quality", {})
print(f"mesh: nodes={result.mesh_stats['n_nodes']} "
      f"tri={result.mesh_stats.get('n_triangles')} quad={result.mesh_stats.get('n_quads')} "
      f"slivers={q.get('n_sliver_elements')}")
if result.return_code != 0:
    print(result.stdout[-1200:])

# Note: run_case's write_su2_config now includes SUSTAINING + Tu/mur 0.052%/9;
# E2 showed those were not the divergence trigger on the old mesh, but to keep
# the comparison honest vs C (converged), we test the full new config as-is.
