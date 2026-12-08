import csv
import statistics
import sys

path = sys.argv[1]
n_last = int(sys.argv[2]) if len(sys.argv) > 2 else 100
rows = list(csv.reader(open(path, encoding="utf-8")))
hdr = [h.strip().strip('"').strip() for h in rows[0]]
data = [[float(c) for c in r] for r in rows[1:] if r and any(c.strip() for c in r)]
idx = {h: i for i, h in enumerate(hdr)}
for name in ("CL", "CD", "CM"):
    if name not in idx:
        continue
    vals = [r[idx[name]] for r in data[-n_last:]]
    print(f"{name}: last-{n_last} mean={statistics.mean(vals):.5f} "
          f"stdev={statistics.stdev(vals):.2e} range={max(vals)-min(vals):.2e}")
print("last row:", [f"{v:.5g}" for v in data[-1]])
