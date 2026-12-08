#!/usr/bin/env python
"""Fix export_s2b.py: terminal_offset_bytes should be total_connectivity_size (entry count), not current_byte_offset (bytes)."""
path = r'C:\AeroForge\src\aeroforge\cfd\su2\export_s2b.py'
with open(path, encoding='utf-8') as f:
    content = f.read()

old = '''    terminal_offset_bytes = struct.pack('<I', current_byte_offset)'''

new = '''    # Terminal offset = total connectivity size in entries (not bytes)
    terminal_offset_bytes = struct.pack('<I', total_connectivity_size)'''

if old not in content:
    print('ERROR: Could not find old string')
    idx = content.find('terminal_offset_bytes')
    print(repr(content[idx:idx+200]))
else:
    content = content.replace(old, new)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print('Fixed terminal_offset_bytes: total_connectivity_size (entries), not current_byte_offset (bytes)')