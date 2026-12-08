import sys
sys.path.insert(0, r'C:\AeroForge\src')
from aeroforge.analysis.surface import extract_surface
import numpy as np

# Extract from each mesh level
runs = [
    r'runs/p5_mesh_coarse',
    r'runs/p5_mesh_medium', 
    r'runs/p5_mesh_fine',
    r'runs/p5_diag/H_singlestage'
]

for run_path in runs:
    vtu = run_path + '\\surface_flow.vtu'
    try:
        res = extract_surface(vtu, p_inf=0.0, q_inf=551.25, p_scale=2*551.25)
        cl = res.integrated_cl
        cd = res.integrated_cd
        cm = res.integrated_cm
        yp = res.yplus_stats
        print(f'{run_path}:')
        print(f'  CL: {cl:.4f}, CD: {cd:.4f}, CM: {cm:.4f}')
        print(f'  y+ min={yp["min"]:.3f}, mean={yp["mean"]:.3f}, median={yp["median"]:.3f}, p95={yp["p95"]:.3f}, max={yp["max"]:.3f}')
        print(f'  n upper/lower: {len(res.x_upper)}/{len(res.x_lower)}')
    except Exception as e:
        print(f'{run_path}: ERROR - {e}')
    print()
