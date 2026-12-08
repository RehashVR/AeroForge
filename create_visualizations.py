"""Create Phase 5 engineering visualizations."""
import sys
sys.path.insert(0, r'C:\AeroForge\src')

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path

# Load data from H_singlestage run (reference)
df_h = pd.read_csv(r'C:\AeroForge\runs\p5_diag\H_singlestage\history.csv')
cl_col = [c for c in df_h.columns if 'CL' in c][0]
cd_col = [c for c in df_h.columns if 'CD' in c][0]
rms_p = [c for c in df_h.columns if 'rms[P]' in c][0]
rms_u = [c for c in df_h.columns if 'rms[U]' in c][0]
rms_v = [c for c in df_h.columns if 'rms[V]' in c][0]
rms_k = [c for c in df_h.columns if 'rms[k]' in c][0]
rms_w = [c for c in df_h.columns if 'rms[w]' in c][0]

iterations = df_h['Inner_Iter'].values

# Create output directory
output_dir = Path(r'C:\AeroForge\phase5_visualizations')
output_dir.mkdir(parents=True, exist_ok=True)

# 1. Residual convergence
fig, ax = plt.subplots(figsize=(10, 6))
ax.semilogy(iterations, 10**df_h[rms_p].values, label='rms[P]', linewidth=1)
ax.semilogy(iterations, 10**df_h[rms_u].values, label='rms[U]', linewidth=1)
ax.semilogy(iterations, 10**df_h[rms_v].values, label='rms[V]', linewidth=1)
ax.semilogy(iterations, 10**df_h[rms_k].values, label='rms[k]', linewidth=1)
ax.semilogy(iterations, 10**df_h[rms_w].values, label='rms[w]', linewidth=1)
ax.set_xlabel('Iteration')
ax.set_ylabel('RMS Residual (linear scale)')
ax.set_title('Residual Convergence History (H_singlestage, α=2°)')
ax.legend()
ax.grid(True, which='both', ls='--', alpha=0.5)
ax.set_ylim(1e-8, 1e1)
fig.savefig(output_dir / '1_residual_convergence.png', dpi=300, bbox_inches='tight')
plt.close()

# 2. CL/CD/Cm vs iteration
fig, axes = plt.subplots(3, 1, figsize=(10, 10), sharex=True)
axes[0].plot(iterations, df_h[cl_col].values, 'b-', linewidth=1)
axes[0].set_ylabel('CL')
axes[0].set_title('Lift Coefficient History')
axes[0].grid(True, ls='--', alpha=0.5)
axes[0].axhline(y=df_h[cl_col].iloc[-1], color='r', ls='--', alpha=0.5, label=f'Final: {df_h[cl_col].iloc[-1]:.4f}')
axes[0].legend()

axes[1].plot(iterations, df_h[cd_col].values, 'r-', linewidth=1)
axes[1].set_ylabel('CD')
axes[1].set_title('Drag Coefficient History')
axes[1].grid(True, ls='--', alpha=0.5)
axes[1].axhline(y=df_h[cd_col].iloc[-1], color='r', ls='--', alpha=0.5, label=f'Final: {df_h[cd_col].iloc[-1]:.4f}')
axes[1].legend()

if 'CM' in df_h.columns:
    cm_col = [c for c in df_h.columns if 'CM' in c or 'cm' in c][0]
    axes[2].plot(iterations, df_h[cm_col].values, 'g-', linewidth=1)
    axes[2].set_ylabel('CM')
    axes[2].set_title('Pitching Moment Coefficient History')
    axes[2].grid(True, ls='--', alpha=0.5)
else:
    axes[2].text(0.5, 0.5, 'CM not in history', ha='center', va='center', transform=axes[2].transAxes)
axes[2].set_xlabel('Iteration')
axes[2].grid(True, ls='--', alpha=0.5)
fig.suptitle('Force Coefficient Convergence (H_singlestage, α=2°)')
fig.savefig(output_dir / '2_force_coefficients.png', dpi=300, bbox_inches='tight')
plt.close()

# 3. Cp distribution (upper/lower)
from aeroforge.analysis.surface import extract_surface
import numpy as np

res = extract_surface(r'C:\AeroForge\runs\p5_diag\H_singlestage\surface_flow.vtu', 
                      p_inf=0.0, q_inf=551.25, p_scale=2*551.25)

fig, ax = plt.subplots(figsize=(10, 6))
ax.plot(res.x_upper, res.cp_upper, 'b-o', markersize=3, label='Upper surface')
ax.plot(res.x_lower, res.cp_lower, 'r-s', markersize=3, label='Lower surface')
ax.set_xlabel('x/c')
ax.set_ylabel('Cp')
ax.set_title('Pressure Coefficient Distribution (H_singlestage, α=2°)')
ax.legend()
ax.grid(True, ls='--', alpha=0.5)
ax.invert_yaxis()  # Conventional Cp plot
fig.savefig(output_dir / '3_cp_distribution.png', dpi=300, bbox_inches='tight')
plt.close()

# 4. Cf distribution
fig, ax = plt.subplots(figsize=(10, 6))
ax.semilogy(res.x_upper, res.cf_upper, 'b-o', markersize=3, label='Upper surface')
ax.semilogy(res.x_lower, res.cf_lower, 'r-s', markersize=3, label='Lower surface')
ax.set_xlabel('x/c')
ax.set_ylabel('Cf')
ax.set_title('Skin Friction Coefficient Distribution (H_singlestage, α=2°)')
ax.legend()
ax.grid(True, ls='--', alpha=0.5)
fig.savefig(output_dir / '4_cf_distribution.png', dpi=300, bbox_inches='tight')
plt.close()

# 5. y+ distribution
fig, ax = plt.subplots(figsize=(10, 6))
x_all = np.concatenate([res.x_upper, res.x_lower])
yp_all = np.concatenate([res.yplus_upper, res.yplus_lower])
ax.plot(x_all, yp_all, 'k.', markersize=4, alpha=0.6)
ax.set_xlabel('x/c')
ax.set_ylabel('y+')
ax.set_title('Wall y+ Distribution (H_singlestage, α=2°)')
ax.grid(True, ls='--', alpha=0.5)
# Add horizontal lines for y+ targets
ax.axhline(y=1.0, color='g', ls='--', alpha=0.7, label='y+=1 (target)')
ax.axhline(y=5.0, color='y', ls='--', alpha=0.7, label='y+=5')
ax.axhline(y=30.0, color='r', ls='--', alpha=0.7, label='y+=30 (log-layer)')
ax.legend()
fig.savefig(output_dir / '5_yplus_distribution.png', dpi=300, bbox_inches='tight')
plt.close()

# 6. Mesh independence study
fig, axes = plt.subplots(2, 1, figsize=(10, 8), sharex=True)
mesh_labels = ['Coarse\n(0.04)', 'Medium\n(0.02)', 'Fine\n(0.01)']
cl_vals = [0.2243, 0.2291, 0.2032]
cd_vals = [0.0204, 0.0071, 0.0057]
rms_p_vals = [-5.217, -5.868, -6.183]

axes[0].plot(mesh_labels, cl_vals, 'b-o', label='CL', linewidth=2, markersize=8)
axes[0].set_ylabel('CL')
axes[0].set_title('Mesh Independence: Lift Coefficient')
axes[0].grid(True, ls='--', alpha=0.5)
axes[0].legend()

axes[1].plot(mesh_labels, cd_vals, 'r-s', label='CD', linewidth=2, markersize=8)
axes[1].set_ylabel('CD')
axes[1].set_title('Mesh Independence: Drag Coefficient')
axes[1].grid(True, ls='--', alpha=0.5)
axes[1].legend()
axes[1].set_xlabel('Mesh Level (Surface Spacing)')

fig.suptitle('Mesh Independence Study (α=2°, CFL=1.0, MUSCL+Adaptive)')
fig.savefig(output_dir / '6_mesh_independence.png', dpi=300, bbox_inches='tight')
plt.close()

# 7. CD mesh convergence with GCI
from aeroforge.analysis.grid_convergence import richardson_gci
r_cd = richardson_gci(0.0057, 0.0071, 0.0204, 2.0, 'CD')
print(f'CD GCI: observed_order={r_cd.observed_order:.2f}, richardson={r_cd.richardson_estimate:.6f}, GCI_fine={r_cd.gci_fine*100:.1f}%')

# 8. Experimental comparison
fig, ax = plt.subplots(figsize=(10, 6))
# Experimental Ladson at α=2°
ladson_cl = 0.2071
ladson_cd = 0.0082
ax.plot(2.0, ladson_cl, 'ko', markersize=10, label='Ladson Exp. (Re=6e6)')
ax.plot(2.0, ladson_cd, 'ko', markersize=10)
# CFD at various mesh levels
ax.plot(2.0, 0.2243, 'bs', label='Coarse mesh', markersize=8)
ax.plot(2.0, 0.2291, 'rs', label='Medium mesh', markersize=8)
ax.plot(2.0, 0.2032, 'gs', label='Fine mesh', markersize=8)
# Interpolated Richardson estimate
ax.plot(2.0, 0.00586, 'g^', label='Richardson CD', markersize=10)
ax.set_xlabel('Angle of Attack (deg)')
ax.set_ylabel('CL / CD')
ax.set_title('Experimental vs CFD Comparison at α=2°')
ax.legend()
ax.grid(True, ls='--', alpha=0.5)
fig.savefig(output_dir / '8_experimental_comparison.png', dpi=300, bbox_inches='tight')
plt.close()

print('All visualizations saved to', output_dir)