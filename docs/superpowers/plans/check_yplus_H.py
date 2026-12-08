import sys

sys.path.insert(0, r"C:\AeroForge\src")
import numpy as np

from aeroforge.analysis.surface import extract_surface

res = extract_surface(sys.argv[1], p_inf=0.0, q_inf=551.25, p_scale=2*551.25)
print(f"upper n={len(res.x_upper)}  lower n={len(res.x_lower)}")
s = res.yplus_stats
print("y+ all:", {k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()})

yp_all = np.concatenate([res.yplus_upper, res.yplus_lower])
x_all = np.concatenate([res.x_upper, res.x_lower])
for lo, hi in [(0.0, 0.05), (0.05, 0.2), (0.2, 0.5), (0.5, 0.8), (0.8, 1.001)]:
    m = (x_all >= lo) & (x_all < hi)
    if m.sum():
        print(f"  x/c [{lo:.2f},{hi:.2f}): y+ median={np.median(yp_all[m]):6.3f} "
              f"max={yp_all[m].max():7.3f} n={m.sum()}")

print(f"Cp range: [{min(res.cp_upper.min(), res.cp_lower.min()):.3f}, "
      f"{max(res.cp_upper.max(), res.cp_lower.max()):.3f}]")
print(f"Cf range: [{min(res.cf_upper.min(), res.cf_lower.min()):.3e}, "
      f"{max(res.cf_upper.max(), res.cf_lower.max()):.3e}]")

# cross-check SU2 Cp vs recomputed
if res.cp_recomputed_upper is not None:
    d = np.nanmax(np.abs(res.cp_recomputed_upper - res.cp_upper))
    print(f"max |Cp_SU2 - Cp_recomputed| (upper): {d:.3e}")
