#!/usr/bin/env python
"""Inspect the surface_flow.vtu DataArray fields."""
import re

with open(r'C:\AeroForge\su2b_fixed_test\surface_flow.vtu', 'rb') as f:
    data = f.read()

for m in re.finditer(rb'Name="([^"]+)"[^>]*offset="(\d+)"', data):
    print(m.group(1).decode(), m.group(2).decode())
