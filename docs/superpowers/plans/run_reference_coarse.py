#!/usr/bin/env python
"""Phase 5: end-to-end validation of the fixed reference-case pipeline.

Coarse RANS mesh, alpha=2deg, 2000 iterations, fixed v8.6.0 config formats.
Isolated case dir; full manifest. ~2-3 min bounded run.
"""
import sys
import time

sys.path.insert(0, r"C:\AeroForge\src")

from aeroforge.cfd.su2.case_run import run_case, FlowConditions, design_inflation

cond = FlowConditions(alpha_deg=2.0)
layer = design_inflation(cond, y_plus_target=1.0, n_layers=20)
print(f"Re={cond.reynolds_number:.6g}  q={cond.dynamic_pressure:.4g} Pa  "
      f"M={cond.mach_number:.5f}")
print(f"layer: first={layer.first_layer_height:.3e} n={layer.n_layers} "
      f"growth={layer.growth_rate:.4f} total={layer.total_thickness:.4f}")

t0 = time.time()
result = run_case(
    r"C:\AeroForge\runs\p5_ref_coarse",
    cond, layer,
    surface_spacing=0.02,
    farfield_spacing=0.8,
    farfield_height=10.0,
    farfield_length=20.0,
    max_iterations=2000,
    cfl=5.0,
    n_surface_points=160,
)
print(f"runtime={time.time()-t0:.1f}s rc={result.return_code}")
print(f"mesh: nodes={result.mesh_stats['n_nodes']} "
      f"tri={result.mesh_stats.get('n_triangles')} quad={result.mesh_stats.get('n_quads')}")
if result.return_code != 0:
    print(result.stdout[-1500:])
    print(result.stderr[-800:])
    sys.exit(1)
print("artifacts:", result.history_path, result.surface_path)
