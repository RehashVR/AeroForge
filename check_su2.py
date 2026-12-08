#!/usr/bin/env python
import os

exe = r'C:\AeroForge\SU2\bin\SU2_CFD.exe'
if os.path.exists(exe):
    print(f'SU2 executable exists: {exe}')
    print(f'Size: {os.path.getsize(exe)} bytes')
else:
    print(f'SU2 executable NOT found: {exe}')

# Also check if SU2_CFD is anywhere
su2_root = r'C:\AeroForge\SU2'
if os.path.exists(su2_root):
    print(f'SU2 root exists: {su2_root}')
    bin_dir = os.path.join(su2_root, 'bin')
    if os.path.exists(bin_dir):
        files = os.listdir(bin_dir)
        exe_files = [f for f in files if f.endswith('.exe')]
        print(f'EXE files in bin: {exe_files}')