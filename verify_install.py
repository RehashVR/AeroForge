import sys
import sys
sys.path.insert(0, r'C:\AeroForge\release_test_env2\venv\Lib\site-packages')

import numpy as np
import tempfile
import os

# Test 1: Import aeroforge
import aeroforge
print(f'aeroforge imported OK')

# Test 2: Import geometry modules
from aeroforge.geometry.naca4 import naca4_coordinates
from aeroforge.geometry.importers import load_airfoil
from aeroforge.geometry.exporters import export_csv, export_selig_dat
from aeroforge.geometry.validation import validate_airfoil_geometry
from aeroforge.geometry.models import AirfoilGeometry

print('All imports OK')

# Test 1: Generate NACA 0012 geometry
geom = naca4_coordinates('0012', num_points=160, chord=1.0)
print(f'Geometry: {geom.name}, chord={geom.chord_m}, n_upper={len(geom.x_upper)}, n_lower={len(geom.y_lower)}')

# Test 2: Validate geometry
result = validate_airfoil_geometry(geom)
print(f'Valid: {result["is_valid"]}')

# Test 3: Export CSV
csv_str = export_csv(geom)
assert csv_str is not None and len(csv_str) > 0
print(f'CSV export: {len(csv_str)} chars')

# Test 4: Export Selig
selig_str = export_selig_dat(geom)
assert selig_str is not None and len(selig_str) > 0
print(f'Selig export: {len(selig_str)} chars')

# Test 5: Import Selig
with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
    f.write(selig_str)
    tmp_path = f.name

try:
    geom2 = load_airfoil(tmp_path, format='selig', chord_length=1.0)
    print(f'Imported CL: {geom2 is not None}')
    if geom2:
        print(f'  Imported CL chord: {geom2.chord_m}')
finally:
    os.unlink(tmp_path)

print()
print('All smoke tests passed!')