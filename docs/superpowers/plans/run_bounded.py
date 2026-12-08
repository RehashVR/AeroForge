#!/usr/bin/env python
"""Bounded SU2 diagnostic runner: executes one case dir, prints history tail.

Usage: python run_bounded.py <case_dir> [timeout_s]
"""
import csv
import subprocess
import sys
import time
from pathlib import Path

case = Path(sys.argv[1])
timeout = int(sys.argv[2]) if len(sys.argv) > 2 else 240
t0 = time.time()
try:
    p = subprocess.run([r"C:\AeroForge\SU2\bin\SU2_CFD.exe", "case.cfg"],
                       cwd=str(case), capture_output=True, text=True, timeout=timeout)
    rc = p.returncode
    err = p.stderr[-400:]
except subprocess.TimeoutExpired as e:
    rc = "TIMEOUT"
    err = ""
print(f"{case.name}: return={rc} elapsed={time.time()-t0:.1f}s")
if err:
    print("STDERR:", err)

hist = case / "history.csv"
if hist.exists():
    rows = list(csv.reader(open(hist, encoding="utf-8")))
    hdr = [h.strip().strip('"').strip() for h in rows[0]]
    data = [[float(c) for c in r] for r in rows[1:] if r and any(c.strip() for c in r)]
    print(f"history rows={len(data)}")
    idx = {h: i for i, h in enumerate(hdr)}
    cols = [c for c in ("Inner_Iter", "rms[P]", "rms[U]", "rms[V]", "rms[k]", "rms[w]", "CD", "CL") if c in idx]
    print("  " + " ".join(f"{c:>12s}" for c in cols))
    show = data[:2] + data[len(data)//2:len(data)//2+1] + data[-3:]
    for r in show:
        print("  " + " ".join(f"{r[idx[c]]:12.4g}" for c in cols))
else:
    print("NO history.csv")
