#!/usr/bin/env python
"""Inspect full surface VTU header."""
with open(r'C:\AeroForge\phase5_smoke\surface_flow.vtu', 'rb') as f:
    data = f.read()
import re
text = data[:2500].decode('utf-8', errors='replace')
out = []
for line in text.splitlines():
    out.append(line)
with open(r'C:\AeroForge\vtu_header.txt', 'w', encoding='utf-8') as f:
    f.write('\n'.join(out))
print('written')
