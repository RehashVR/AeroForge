with open(r'C:\AeroForge\src\aeroforge\geometry\importers.py', 'r') as f:
    lines = f.readlines()

# Line 164 (index 164) currently has '    \"\"\\"\\"\\"\\n'
# which is: 4 spaces, backslash-quote, backslash-quote, backslash-quote, backslash-n
# We need: '    \"\"\"\\n' which in Python source is:
#   4 spaces, 3 escaped quotes = ""
#   \n = real newline character
lines[164] = '    \"\"\"\\n'

with open(r'C:\AeroForge\src\aeroforge\geometry\importers.py', 'w') as f:
    f.writelines(lines)

print(f'Line 164 after: {lines[164]!r}')
print('Fixed!')