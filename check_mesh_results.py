import pandas as pd
import sys
sys.path.insert(0, r'C:\AeroForge\src')
from aeroforge.analysis.surface import extract_surface
import numpy as np

# Coarse
df_c = pd.read_csv(r'C:\AeroForge\runs\p5_mesh_coarse\history.csv')
cl_col = [c for c in df_c.columns if 'CL' in c][0]
cd_col = [c for c in df_c.columns if 'CD' in c][0]
rms_col = [c for c in df_c.columns if 'rms[P]' in c][0]
print('Coarse: CL={:.4f}, CD={:.4f}, rms[P]={:.3f}'.format(df_c[cl_col].iloc[-1], df_c[cd_col].iloc[-1], df_c[rms_col].iloc[-1]))

# Medium
df_m = pd.read_csv(r'C:\AeroForge\runs\p5_mesh_medium\history.csv')
cl_col = [c for c in df_m.columns if 'CL' in c][0]
cd_col = [c for c in df_m.columns if 'CD' in c][0]
rms_col = [c for c in df_m.columns if 'rms[P]' in c][0]
print('Medium: CL={:.4f}, CD={:.4f}, rms[P]={:.3f}'.format(df_m[cl_col].iloc[-1], df_m[cd_col].iloc[-1], df_m[rms_col].iloc[-1]))

# Y+ for coarse
res_c = extract_surface(r'C:\AeroForge\runs\p5_mesh_coarse\surface_flow.vtu', p_inf=0.0, q_inf=551.25, p_scale=2*551.25)
print('Coarse y+ stats:', res_c.yplus_stats)

# Y+ for medium
res_m = extract_surface(r'C:\AeroForge\runs\p5_mesh_medium\surface_flow.vtu', p_inf=0.0, q_inf=551.25, p_scale=2*551.25)
print('Medium y+ stats:', res_m.yplus_stats)
