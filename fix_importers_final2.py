with open(r'C:\AeroForge\src\aeroforge\geometry\importers.py', 'r') as f:
    lines = f.readlines()

print(f'Line 165 (index 164): {lines[164]!r}')
print(f'Line 199 (index 198): {lines[198]!r}')

# Line 164 should be:     """\n  (4 spaces, 3 quotes, real newline)
# Currently it's:         '    """\\n'    (4 spaces, 3 escaped quotes, backslash-n)
lines[164] = '    """\n'

with open(r'C:\AeroForge\src\aeroforge\geometry\importers.py', 'w') as f:
    f.writelines(lines)

print('Fixed!')
