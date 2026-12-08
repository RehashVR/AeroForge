with open(r'C:\AeroForge\src\aeroforge\geometry\importers.py', 'r') as f:
    lines = f.readlines()

print(f'Line 165 (index 164): {lines[164]!r}')
print(f'Line 199 (index 198): {lines[198]!r}')

# Line 164 (index 164) currently has '    """\\n' (escaped quotes + literal backslash-n)
# We need: '    """\n'  (3 real quotes, real newline)
lines[164] = '    """\n'

# Line 198 (index 198) should be removed - it's a stray '    """\n'
# But first check what's there
print(f'Line 199 (index 198): {lines[198]!r}')
del lines[198]

with open(r'C:\AeroForge\src\aeroforge\geometry\importers.py', 'w') as f:
    f.writelines(lines)

print('Fixed!')
