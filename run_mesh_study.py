import sys
sys.path.insert(0, r'C:\AeroForge\src')
from aeroforge.cfd.su2.case_run import run_case, FlowConditions, design_inflation
import time

cond = FlowConditions(alpha_deg=2.0)

# Coarse
layer_c = design_inflation(cond, y_plus_target=1.0, n_layers=10)
print('Running coarse mesh...')
t0 = time.time()
result_c = run_case(
    r'C:\AeroForge\runs\p5_mesh_coarse',
    cond, layer_c,
    surface_spacing=0.04,
    farfield_spacing=0.8,
    farfield_height=10.0,
    farfield_length=20.0,
    max_iterations=500,
    cfl=1.0,
    n_surface_points=160,
    geometry='tmr_naca0012',
)
print('Coarse: runtime={:.1f}s rc={}'.format(time.time()-t0, result_c.return_code))
print('  nodes={} tri={} quad={}'.format(result_c.mesh_stats["n_nodes"], 
    result_c.mesh_stats.get("n_triangles"), result_c.mesh_stats.get("n_quads")))

# Medium (already done as H_singlestage)
layer_m = design_inflation(cond, y_plus_target=1.0, n_layers=20)
print('Running medium mesh...')
t0 = time.time()
result_m = run_case(
    r'C:\AeroForge\runs\p5_mesh_medium',
    cond, layer_m,
    surface_spacing=0.02,
    farfield_spacing=0.8,
    farfield_height=10.0,
    farfield_length=20.0,
    max_iterations=500,
    cfl=1.0,
    n_surface_points=160,
    geometry='tmr_naca0012',
)
print('Medium: runtime={:.1f}s rc={}'.format(time.time()-t0, result_m.return_code))
print('  nodes={} tri={} quad={}'.format(result_m.mesh_stats["n_nodes"], 
    result_m.mesh_stats.get("n_triangles"), result_m.mesh_stats.get("n_quads")))

# Fine
layer_f = design_inflation(cond, y_plus_target=1.0, n_layers=30)
print('Running fine mesh...')
t0 = time.time()
result_f = run_case(
    r'C:\AeroForge\runs\p5_mesh_fine',
    cond, layer_f,
    surface_spacing=0.01,
    farfield_spacing=0.5,
    farfield_height=10.0,
    farfield_length=20.0,
    max_iterations=500,
    cfl=1.0,
    n_surface_points=160,
    geometry='tmr_naca0012',
)
print('Fine: runtime={:.1f}s rc={}'.format(time.time()-t0, result_f.return_code))
print('  nodes={} tri={} quad={}'.format(result_f.mesh_stats["n_nodes"], 
    result_f.mesh_stats.get("n_triangles"), result_f.mesh_stats.get("n_quads")))

# Extract CL/CD from all three
import sys
sys.path.insert(0, r'C:\AeroForge\src')
from aeroforge.analysis.surface import extract_surface

for name, result in [('coarse', result_c), ('medium', result_m), ('fine', result_f)]:
    if result.return_code == 0 and result.history_path:
        import pandas as pd
        df = pd.read_csv(result.history_path)
        cl = df['CL'].iloc[-1]
        cd = df['CD'].iloc[-1]
        print('{} mesh: CL={:.4f}, CD={:.4f}'.format(name, cl, cd))
