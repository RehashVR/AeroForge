#!/usr/bin/env python
import os

files_to_clean = [
    r'C:\AeroForge\analyze_format.py',
    r'C:\AeroForge\check_git.py',
    r'C:\AeroForge\check_init.py',
    r'C:\AeroForge\check_ports.py',
    r'C:\AeroForge\check_ports2.py',
    r'C:\AeroForge\fix_fixture.py',
    r'C:\AeroForge\fix_geometry.py',
    r'C:\AeroForge\fix_init.py',
    r'C:\AeroForge\fix_models.py',
    r'C:\AeroForge\generate_test_fixture.py',
    r'C:\AeroForge\generate_fixture_v2.py',
    r'C:\AeroForge\debug_parser.py',
    r'C:\AeroForge\install_dev.py',
    r'C:\AeroForge\naca0012_hybrid.su2',
    r'C:\AeroForge\minimal_test.su2b',
    r'C:\AeroForge\test_simple_mesh.su2b',
    r'C:\AeroForge\test_naca_su2b.py',
    r'C:\AeroForge\test_export.py',
    r'C:\AeroForge\test_export_s2b.py',
    r'C:\AeroForge\test_gmsh.py',
    r'C:\AeroForge\test_phase3.py',
    r'C:\AeroForge\test_boundary_layer.py',
    r'C:\AeroForge\verify_fluent_live.py',
    r'C:\AeroForge\verify_implementation.py',
    r'C:\AeroForge\verify_naca.py',
    r'C:\AeroForge\pytest_cfd_all.txt',
    r'C:\AeroForge\pytest_marker.txt',
    r'C:\AeroForge\pytest_cfd_output.txt',
    r'C:\AeroForge\test_import.py',
    r'C:\AeroForge\test_import_result.txt',
    r'C:\AeroForge\import_success.txt',
    r'C:\AeroForge\import_error.txt',
    r'C:\AeroForge\quick_test.py',
    r'C:\AeroForge\quick_test2.py',
    r'C:\AeroForge\quick_test3.py',
    r'C:\AeroForge\test_naca_su2b.py',
    r'C:\AeroForge\naca4_check.py',
    r'C:\AeroForge\naca4_fix.py',
    r'C:\AeroForge\parse_binary.py',
]

for f in files_to_clean:
    if os.path.exists(f):
        os.remove(f)
        print(f'Removed: {f}')

# Also clean pycache
for root, dirs, files in os.walk(r'C:\AeroForge'):
    for f in files:
        if f == '__pycache__':
            pc_dir = os.path.join(root, f)
            try:
                os.rmdir(pc_dir)
                print(f'Removed: {pc_dir}')
            except:
                pass

print('Cleanup done')