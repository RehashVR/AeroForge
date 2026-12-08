#!/usr/bin/env python
"""Debug TMR sharp-TE boundary-layer generation with full Gmsh log."""
import sys
sys.path.insert(0, r'C:\AeroForge\src')
import gmsh
from aeroforge.cfd.su2.case_run import (tmr_naca0012_surface, FlowConditions,
                                        design_inflation)

cond = FlowConditions(alpha_deg=0.0)
layer = design_inflation(cond, y_plus_target=1.0, n_layers=25)
print(f"BL: h1={layer.first_layer_height:.3e}, N={layer.n_layers}, "
      f"g={layer.growth_rate:.4f}, H={layer.total_thickness:.4f}")

x, y = tmr_naca0012_surface(160)
print(f"TE closure: {y[-1]:.2e}")

gmsh.initialize(["gmsh", "-v", "99"])
gmsh.model.add("tmr_dbg")

n_pts = len(x)
pt_tags = [gmsh.model.geo.addPoint(float(xi), float(yi), 0.0, 0.01)
           for xi, yi in zip(x, y)]
lines = []
for i in range(n_pts):
    p0 = pt_tags[i]
    p1 = pt_tags[(i + 1) % n_pts]
    lines.append(gmsh.model.geo.addLine(p0, p1))
loop = gmsh.model.geo.addCurveLoop(lines)

H, L = 10.0, 20.0
ff_pts = [gmsh.model.geo.addPoint(-L, -H, 0, 0.5),
          gmsh.model.geo.addPoint(L, -H, 0, 0.5),
          gmsh.model.geo.addPoint(L, H, 0, 0.5),
          gmsh.model.geo.addPoint(-L, H, 0, 0.5)]
ff_lines = [gmsh.model.geo.addLine(ff_pts[0], ff_pts[1]),
            gmsh.model.geo.addLine(ff_pts[1], ff_pts[2]),
            gmsh.model.geo.addLine(ff_pts[2], ff_pts[3]),
            gmsh.model.geo.addLine(ff_pts[3], ff_pts[0])]
ff_loop = gmsh.model.geo.addCurveLoop(ff_lines)
fluid = gmsh.model.geo.addPlaneSurface([ff_loop, loop])
gmsh.model.geo.synchronize()

bl = gmsh.model.mesh.field.add("BoundaryLayer")
gmsh.model.mesh.field.setNumbers(bl, "CurvesList", lines)
gmsh.model.mesh.field.setNumber(bl, "Size", layer.first_layer_height)
gmsh.model.mesh.field.setNumber(bl, "Ratio", layer.growth_rate)
gmsh.model.mesh.field.setNumber(bl, "Thickness", layer.total_thickness)
gmsh.model.mesh.field.setNumber(bl, "Quads", 1)
gmsh.model.mesh.field.setAsBoundaryLayer(bl)

gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
gmsh.option.setNumber("Mesh.Algorithm", 6)

try:
    gmsh.model.mesh.generate(2)
    et, etags, _ = gmsh.model.mesh.getElements(2, fluid)
    print("\nElement types:", [int(e) for e in et], "counts:", [len(t) for t in etags])
except Exception as e:
    print("\nMESH ERROR:", e)
gmsh.finalize()
