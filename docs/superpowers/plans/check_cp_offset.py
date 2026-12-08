import sys

sys.path.insert(0, r"C:\AeroForge\src")
import numpy as np

from aeroforge.analysis.surface import read_vtu_appended

pts, fields = read_vtu_appended(sys.argv[1])
p = np.ravel(fields["Pressure"])
cp = np.ravel(fields["Pressure_Coefficient"])
q = 551.25
# Cp_SU2 = (p - p_ref)/q  =>  p_ref = p - Cp*q ; should be constant if the
# reference is a single scalar
p_ref = p - cp * q
print(f"implied p_ref: min={p_ref.min():.6f} max={p_ref.max():.6f} "
      f"mean={p_ref.mean():.6f} std={p_ref.std():.3e}")
print(f"p field range: [{p.min():.3f}, {p.max():.3f}]")
print(f"velocity magnitude range: "
      f"[{np.linalg.norm(fields['Velocity'].reshape(-1,3),axis=1).min():.4f}, "
      f"{np.linalg.norm(fields['Velocity'].reshape(-1,3),axis=1).max():.4f}]")
