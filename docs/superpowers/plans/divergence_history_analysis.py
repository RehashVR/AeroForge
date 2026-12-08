#!/usr/bin/env python
"""Phase 5 diagnostic: analyze divergence onset in SU2 history CSV files."""
import csv
import sys
from pathlib import Path


def load_history(path):
    with open(path, newline='', encoding='utf-8') as f:
        rows = list(csv.reader(f))
    header = [h.strip().strip('"').strip() for h in rows[0]]
    data = []
    for r in rows[1:]:
        if not r or all(not c.strip() for c in r):
            continue
        data.append([float(c) for c in r])
    return header, data


def col(header, name):
    return header.index(name)


def analyze(path):
    header, data = load_history(path)
    print(f"=== {path} ===")
    print(f"columns: {header}")
    print(f"rows: {len(data)}")

    it = col(header, 'Inner_Iter')
    res_names = [h for h in header if h.startswith('rms[')]
    forces = [h for h in header if h in ('CL', 'CD', 'CM')]

    # Find onset: last iteration where all residuals below, say, 0
    onset = None
    prev_all_neg = True
    for row in data:
        all_neg = all(float(row[col(header, rn)]) < 0 for rn in res_names)
        if prev_all_neg and not all_neg and onset is None:
            onset = int(row[it])
        prev_all_neg = all_neg
    print(f"first iteration any rms[] >= 0: {onset}")

    # Per-residual: iteration where it first exceeds +1 (strong divergence)
    for rn in res_names:
        c = col(header, rn)
        first = next((int(r[it]) for r in data if float(r[c]) > 1.0), None)
        vals = [float(r[c]) for r in data]
        # biggest one-iter jump
        jumps = [(vals[i+1] - vals[i], int(data[i+1][it])) for i in range(len(vals)-1)]
        big = max(jumps)
        print(f"  {rn:9s} start={vals[0]:9.3f} end={vals[-1]:12.3f} first>1 at iter {first}  max jump {big[0]:+.2f} at iter {big[1]}")

    for fn in forces:
        c = col(header, fn)
        vals = [float(r[c]) for r in data]
        peak = max(abs(v) for v in vals)
        first_expl = next((int(r[it]) for r in data if abs(float(r[c])) > 10.0), None)
        print(f"  {fn:9s} start={vals[0]:10.4f} peak|.|={peak:.3e} |.|>10 at iter {first_expl}")

    # Print every 5 iters around onset
    lo = max(0, (onset or 60) - 25)
    print(f"  -- detail from iter {lo} --")
    for r in data:
        i = int(r[it])
        if i >= lo and (i % 5 == 0 or i < lo + 10):
            line = f"    it={i:4d} " + " ".join(f"{rn.replace('rms[','').rstrip(']')}={float(r[col(header,rn)]):8.3f}" for rn in res_names)
            line += " " + " ".join(f"{fn}={float(r[col(header,fn)]):10.3g}" for fn in forces)
            print(line)
    print()


for p in sys.argv[1:]:
    try:
        analyze(p)
    except Exception as e:
        print(f"{p}: ERROR {e}")
