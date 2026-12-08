with open(r'C:\AeroForge\src\aeroforge\geometry\importers.py', 'r') as f:
    lines = f.readlines()

# Fix line 165 (index 164): change '    \"\"\"\\n' to '    \"\"\"\\n'
# Wait, we need a real newline, not escaped
print(f'Line 165: {lines[164]!r}')
print(f'Line 199: {lines[198]!r}')
