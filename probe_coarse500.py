#!/usr/bin/env python
"""Probe: 500 iterations on the coarse no-BL 5462-element mesh."""
import subprocess, shutil, time
from pathlib import Path
import sys
sys.path.insert(0, r'C:\AeroForge\src')

src = Path(r"C:\AeroForge\su2b_fixed_test")   # 5462-elem mesh, blunt TE, no BL
work = Path(r"C:\AeroForge\probe_coarse500")
if work.exists():
    shutil.rmtree(work)
work.mkdir()
shutil.copy2(src / "mesh.su2b", work / "mesh.su2b")

cfg = (src / "case.cfg").read_text(encoding="utf-8")
cfg = cfg.replace("ITER= 8", "ITER= 500")
cfg = cfg.replace("OUTPUT_WRT_FREQ= 1", "OUTPUT_WRT_FREQ= 100")
cfg = cfg.replace("HISTORY_OUTPUT= ( ITER, RMS_RES, LIFT, DRAG, MOMENT )",
                  "HISTORY_OUTPUT= ( ITER, RMS_RES, LIFT, DRAG )")
# Match the reference config numerics
cfg = cfg.replace("VENKAT_LIMITER_COEFF= 0.01", "VENKAT_LIMITER_COEFF= 0.05")
(work / "case.cfg").write_text(cfg, encoding="utf-8")

t0 = time.time()
proc = subprocess.run(
    [r"C:\AeroForge\SU2\bin\SU2_CFD.exe", "case.cfg"],
    cwd=str(work), capture_output=True, text=True, timeout=1800)
print(f"Return code: {proc.returncode} ({time.time()-t0:.1f}s)")

from aeroforge.analysis.history import parse_su2_history, history_column
recs = parse_su2_history(str(work / "history.csv"))
cl = history_column(recs, 'CL'); cd = history_column(recs, 'CD')
p = history_column(recs, 'rms[P]')
print("iter  CL         CD          rms[P]")
step = max(1, len(cl)//15)
for i in range(0, len(cl), step):
    print(f"{i:4d}  {cl[i]:10.4g}  {cd[i]:10.4g}  {p[i]:10.4g}")
print(f"{len(cl)-1:4d}  {cl[-1]:10.4g}  {cd[-1]:10.4g}  {p[-1]:10.4g}")
