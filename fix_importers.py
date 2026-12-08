with open(r'C:\AeroForge\src\aeroforge\geometry\importers.py', 'r') as f:
    lines = f.readlines()

# Line 165 (index 164): change '    \"\"\"' to '    \"\"\"' to close docstring early
# Line 199 (index 198): remove '    \"\"\"' which opens a new unclosed docstring

print(f'Line 165: {lines[164]!r}')
print(f'Line 199: {lines[198]!r}')

# Fix line 165: change escaped quotes to real closing quotes
lines[164] = '    \"\"\"\\n'

# Remove line 199 (the standalone \"\"\")
lines.pop(198)

with open(r'C:\AeroForge\src\aeroforge\geometry\importers.py', 'w') as f:
    f.writelines(lines)

print('Fixed!')
