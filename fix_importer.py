with open(r'C:\AeroForge\src\aeroforge\geometry\importers.py', 'r') as f:
    lines = f.readlines()
print(f'Line 165: {lines[164]!r}')
print(f'Line 199: {lines[198]!r}')
# Change line 165 (index 164) from escaped quotes to real closing quotes
lines[164] = '    \"\"\"\\n'
# Remove line 199 (index 198) which opens a new unclosed docstring
del lines[198]
with open(r'C:\AeroForge\src\aeroforge\geometry\importers.py', 'w') as f:
    f.writelines(lines)
print('Fixed!')