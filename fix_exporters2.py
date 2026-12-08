with open(r'C:\AeroForge\src\aeroforge\geometry\exporters.py', 'r') as f:
    lines = f.readlines()
# Remove line 1 (index 0) which has the opening """
lines.pop(0)
with open(r'C:\AeroForge\src\aeroforge\geometry\exporters.py', 'w') as f:
    f.writelines(lines)
print('Line 1 docstring removed')
