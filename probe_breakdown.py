#!/usr/bin/env python
"""Probe: does SU2 8.6.0 write forces_breakdown.dat (CM source)?"""
import subprocess, shutil
from pathlib import Path

src = Path(r"C:\AeroForge\phase5_smoke")
work = Path(r"C:\AeroForge\probe_breakdown")
if work.exists():
    shutil.rmtree(work)
work.mkdir()
shutil.copy2(src / "mesh.su2b", work / "mesh.su2b")

cfg = (src / "case.cfg").read_text(encoding="utf-8")
cfg = cfg.replace("ITER= 30", "ITER= 12")
(work / "case.cfg").write_text(cfg, encoding="utf-8")

proc = subprocess.run(
    [r"C:\AeroForge\SU2\bin\SU2_CFD.exe", "case.cfg"],
    cwd=str(work), capture_output=True, text=True, timeout=600)
print("Return code:", proc.returncode)
import os
print("Files:", sorted(os.listdir(work)))
fb = work / "forces_breakdown.dat"
if fb.exists():
    print("--- forces_breakdown.dat ---")
    print(fb.read_text(encoding="utf-8", errors="replace"))
