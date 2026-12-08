#!/usr/bin/env python
"""Probe SU2 8.6.0 HISTORY_OUTPUT groups on the existing smoke case."""
import sys
import subprocess
import shutil
from pathlib import Path

src = Path(r"C:\AeroForge\phase5_smoke")
work = Path(r"C:\AeroForge\probe_history_case")
if work.exists():
    shutil.rmtree(work)
work.mkdir()
for f in ("mesh.su2b",):
    shutil.copy2(src / f, work / f)

cfg = (src / "case.cfg").read_text(encoding="utf-8")
cfg = cfg.replace(
    "HISTORY_OUTPUT= ( ITER, RMS_RES, LIFT, DRAG, MOMENT )",
    "HISTORY_OUTPUT= ( ITER, RMS_RES, LIFT, DRAG, MOMENT, SURFACE_COEFF, MASS_FLOW )")
cfg = cfg.replace("ITER= 30", "ITER= 3")
(work / "case.cfg").write_text(cfg, encoding="utf-8")

proc = subprocess.run(
    [r"C:\AeroForge\SU2\bin\SU2_CFD.exe", "case.cfg"],
    cwd=str(work), capture_output=True, text=True, timeout=300)
print("Return code:", proc.returncode)
hist = work / "history.csv"
if hist.exists():
    header = hist.read_text(encoding="utf-8").splitlines()[0]
    print("History columns:")
    for col in header.split(","):
        print("  ", col.strip())
else:
    print("No history file; stdout tail:")
    print(proc.stdout[-1500:])
