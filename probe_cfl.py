#!/usr/bin/env python
"""Probe CFL stability: rerun smoke case with CFL=1, 60 iterations."""
import sys, subprocess, shutil, time
from pathlib import Path

src = Path(r"C:\AeroForge\phase5_smoke2")
work = Path(r"C:\AeroForge\probe_cfl1")
if work.exists():
    shutil.rmtree(work)
work.mkdir()
shutil.copy2(src / "mesh.su2b", work / "mesh.su2b")

cfg = (src / "case.cfg").read_text(encoding="utf-8")
cfg = cfg.replace("CFL_NUMBER= 10.0", "CFL_NUMBER= 1.0")
cfg = cfg.replace("ITER= 100", "ITER= 60")
(work / "case.cfg").write_text(cfg, encoding="utf-8")

t0 = time.time()
proc = subprocess.run(
    [r"C:\AeroForge\SU2\bin\SU2_CFD.exe", "case.cfg"],
    cwd=str(work), capture_output=True, text=True, timeout=1200)
print(f"Return code: {proc.returncode} ({time.time()-t0:.0f}s)")

import sys
sys.path.insert(0, r'C:\AeroForge\src')
from aeroforge.analysis.history import parse_su2_history, history_column
recs = parse_su2_history(str(work / "history.csv"))
cl = history_column(recs, 'CL'); cd = history_column(recs, 'CD')
p = history_column(recs, 'rms[P]')
print("iter  CL          CD          rms[P]")
for i in range(0, len(cl), 5):
    print(f"{i:4d}  {cl[i]:10.4g}  {cd[i]:10.4g}  {p[i]:10.4g}")
