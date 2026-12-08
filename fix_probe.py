with open(r'C:\AeroForge\probe_coarse_cfl1.py',encoding='utf-8') as f:
    c=f.read()
c=c.replace('print(f"Mesh: {wr}\\"mesh.su2b\\" exists: {(wr/\\"mesh.su2b\\").exists()}\")',
            'print(f"Mesh: {wr / \"mesh.su2b\"} exists: {(wr / \"mesh.su2b\").exists()}\")')
open(r'C:\AeroForge\probe_coarse_cfl1.py','w',encoding='utf-8').write(c)
print('fixed')
"
