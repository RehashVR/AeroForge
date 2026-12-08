with open(r'C:\AeroForge\src\aeroforge\geometry\exporters.py', 'r') as f:
    content = f.read()
count = content.count('"""')
print(f'Total triple-quote sequences: {count}')
lines = content.split('\n')
for i, line in enumerate(lines, 1):
    if '"""' in line:
        print(f'Line {i}: {line!r}')
