#!/usr/bin/env python
"""Debug Gmsh boundary-layer generation with verbose output."""
import sys, math
sys.path.insert(0, r'C:\AeroForge\src')
import numpy as np
import gmsh

from aeroforge.cfd.su2.case_run import naca0012_surface, FlowConditions, design_inflation

cond = FlowConditions(alpha_deg=0.0)
layer = design_inflation(cond, y_plus_target=1.0, n_layers=25)
print(f"BL: h1={layer.first_layer_height:.3e}, N={layer.n_layers}, "
      f"g={layer.growth_rate:.4f}, H={layer.total_thickness:.4f}")

x, y = naca0012_surface(160)
print(f"TE gap: {2*abs(y[0]):.5f} m (y[0]={y[0]:.6f})")

gmsh.initialize(["gmsh", "-v", "99"])  # full verbose
gmsh.model.add("dbg")

n_pts = len(x)
pt_tags = [gmsh.model.geo.addPoint(float(xi), float(yi), 0.0, 0.01) for xi, yi in zip(x, y)]
lines = []
for i in range(n_pts):
    p0 = pt_tags[i]
    p1 = pt_tags[(i + 1) % n_pts]
    lines.append(gmsh.model.geo.addLine(p0, p1))
loop = gmsh.model.geo.addCurveLoop(lines)
surf = gmsh.model.geo.addPlaneSurface([loop])
gmsh.model.geo.synchronize()

bl = gmsh.model.mesh.field.add("BoundaryLayer")
gmsh.model.mesh.field.setNumbers(bl, "CurvesList", lines)
gmsh.model.mesh.field.setNumber(bl, "Size", layer.first_layer_height)
gmsh.model.mesh.field.setNumber(bl, "Ratio", layer.growth_rate)
gmsh.model.mesh.field.setNumber(bl, "Thickness", layer.total_thickness)
gmsh.model.mesh.field.setNumber(bl, "Quads", 1)
gmsh.model.mesh.field.setAsBackgroundMesh(bl)

gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
gmsh.option.setNumber("Mesh.Algorithm", 6)

try:
    gmsh.model.mesh.generate(2)
    et, etags, enodes = gmsh.model.mesh.getElements(2, surf)
    print("\nElement types on surface:", [int(e) for e in et],
          "counts:", [len(t) for t in etags])
except Exception as e:
    print("MESH GENERATION ERROR:", e)
gmsh.finalize()
