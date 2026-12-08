with open(r'C:\AeroForge\src\aeroforge\geometry\importers.py', 'r') as f:
    lines = f.readlines()
print(f'Line 165: {lines[164]!r}')
lines[164] = '    """\\n'
with open(r'C:\AeroForge\src\aeroforge\geometry\importers.py', 'w') as f:
    f.writelines(lines)
print('Line 165 fixed')