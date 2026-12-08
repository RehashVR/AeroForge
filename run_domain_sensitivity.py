import sys
sys.path.insert(0, r'C:\AeroForge\src')
from aeroforge.cfd.su2.case_run import run_case, FlowConditions, design_inflation
import time

cond = FlowConditions(alpha_deg=2.0)
layer = design_inflation(cond, y_plus_target=1.0, n_layers=20)

print('Running domain sensitivity study...')

# Domain 1: Standard (H=10, L=20) - already done as p5_ref_coarse
print('Skipping standard domain (already done as p5_ref_coarse)')

# Domain 2: Larger farfield (H=20, L=40)
t0 = time.time()
result_d2 = run_case(
    r'C:\AeroForge\runs\p5_domain_large',
    cond, layer,
    surface_spacing=0.02,
    farfield_spacing=0.8,
    farfield_height=20.0,
    farfield_length=40.0,
    max_iterations=500,
    cfl=1.0,
    n_surface_points=160,
    geometry='tmr_naca0012',
)
print('Domain 2 (H=20, L=40): runtime={:.1f}s rc={}'.format(time.time()-t0, result_d2.return_code))
if result_d2.return_code == 0:
    import pandas as pd
    df = pd.read_csv(result_d2.history_path)
    cl_col = [c for c in df.columns if 'CL' in c][0]
    cd_col = [c for c in df.columns if 'CD' in c][0]
    print('Domain 2: CL={:.4f}, CD={:.4f}'.format(df[cl_col].iloc[-1], df[cd_col].iloc[-1]))

# Domain 3: Smaller farfield (H=5, L=10)
t0 = time.time()
result_d3 = run_case(
    r'C:\AeroForge\runs\p5_domain_small',
    cond, layer,
    surface_spacing=0.02,
    farfield_spacing=0.8,
    farfield_height=5.0,
    farfield_length=10.0,
    max_iterations=500,
    cfl=1.0,
    n_surface_points=160,
    geometry='tmr_naca0012',
)
print('Domain 3 (H=5, L=10): runtime={:.1f}s rc={}'.format(time.time()-t0, result_d3.return_code))
if result_d3.return_code == 0:
    df = pd.read_csv(result_d3.history_path)
    cl_col = [c for c in df.columns if 'CL' in c][0]
    cd_col = [c for c in df.columns if 'CD' in c][0]
    print('Domain 3: CL={:.4f}, CD={:.4f}'.format(df[cl_col].iloc[-1], df[cd_col].iloc[-1]))
