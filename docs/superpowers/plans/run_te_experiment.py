#!/usr/bin/env python
"""Experiment D: TMR sharp-TE geometry, otherwise identical to p5_ref_coarse.

Isolates the trailing-edge inflation-stack collision hypothesis (H2):
same numerics (CFL=5, MUSCL 2nd order), same spacings, only the airfoil
TE closes to a single shared point.
"""
import sys
import time

sys.path.insert(0, r"C:\AeroForge\src")

from aeroforge.cfd.su2.case_run import run_case, FlowConditions, design_inflation

cond = FlowConditions(alpha_deg=2.0)
layer = design_inflation(cond, y_plus_target=1.0, n_layers=20)

t0 = time.time()
result = run_case(
    r"C:\AeroForge\runs\p5_diag\D_sharp_te",
    cond, layer,
    surface_spacing=0.02,
    farfield_spacing=0.8,
    farfield_height=10.0,
    farfield_length=20.0,
    max_iterations=400,
    cfl=5.0,
    n_surface_points=160,
    geometry="tmr_naca0012",
)
print(f"runtime={time.time()-t0:.1f}s rc={result.return_code}")
print(f"mesh: nodes={result.mesh_stats['n_nodes']} "
      f"tri={result.mesh_stats.get('n_triangles')} quad={result.mesh_stats.get('n_quads')}")
q = result.mesh_stats.get("quality", {})
print(f"quality: rr_min={q.get('triangle_radius_ratio_min'):.4g} "
      f"slivers={q.get('n_sliver_elements')} neg={q.get('n_negative_area_elements')} "
      f"quad_dev_max={q.get('quad_max_angle_dev_max'):.3g}")
if result.return_code != 0:
    print(result.stdout[-1200:])
