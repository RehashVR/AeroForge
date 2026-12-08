with open(r'C:\AeroForge\src\aeroforge\geometry\exporters.py', 'r') as f:
    lines = f.readlines()
# Remove line 1's docstring opening
lines[0] = '# docstring removed\n'
with open(r'C:\AeroForge\src\aeroforge\geometry\exporters.py', 'w') as f:
    f.writelines(lines)
print('Line 1 docstring removed')
