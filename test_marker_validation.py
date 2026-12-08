#!/usr/bin/env python
"""Marker validation regression tests for SU2 8.6.0 ASCII mesh export.

Tests verify the marker section of generated .su2 files.
Must fail when the marker section is deliberately corrupted.
"""

import sys
import os


def parse_marker_section(filepath):
    """Parse the NMARK/MARKER_ section from a SU2 ASCII mesh file.
    
    Returns dict with:
      - nmark: int, number of markers
      - markers: list of dicts with keys tag, kind, elems_declared, elems_actual
    """
    with open(filepath, 'rb') as f:
        content = f.read()
    
    text = content.decode('utf-8', errors='replace')
    lines = text.split('\n')
    
    # Find NMARK
    nmark = None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith('NMARK='):
            nmark = int(stripped.split('=')[1].strip())
            break
    
    if nmark is None:
        return {'nmark': 0, 'markers': [], 'error': 'NMARK not found'}
    
    # Parse marker blocks starting from NMARK
    markers = []
    i = 0
    
    # Skip to NMARK line
    while i < len(lines) and not lines[i].strip().startswith('NMARK='):
        i += 1
    
    # Now parse markers. Each marker block varies in format:
    # Format A: MARKER_TAG, MARKER_KIND, MARKER_ELEMS, element lines
    # Format B: MARKER_TAG, MARKER_ELEMS, element lines (no MARKER_KIND)
    # Format C: MARKER_TAG, MARKER_ELEMS=count with comment, element lines
    while i < len(lines):
        line = lines[i].strip()
        
        if line.startswith('MARKER_TAG='):
            marker_name = line.split('=')[1].strip()
            
            # Check next line(s) for MARKER_KIND and MARKER_ELEMS
            # They might be in order: KIND then ELEMS, or just ELEMS
            i += 1
            marker_kind = 0
            marker_elems_declared = 0
            
            # Check if next line is MARKER_KIND
            if i < len(lines):
                kind_line = lines[i].strip()
                if kind_line.startswith('MARKER_KIND='):
                    marker_kind = int(kind_line.split('=')[1].strip())
                    i += 1
            
            # Next line should be MARKER_ELEMS
            if i < len(lines):
                elems_line = lines[i].strip()
                # Strip comments if present
                if '#' in elems_line:
                    elems_line = elems_line.split('#')[0].strip()
                if elems_line.startswith('MARKER_ELEMS='):
                    marker_elems_declared = int(elems_line.split('=')[1].strip())
                elif elems_line.startswith('MARKER_ELEMS'):
                    # Handle MARKER_ELEMS without =
                    marker_elems_declared = int(elems_line.split('ELEMS')[1].strip())
            
            # Move past MARKER_ELEMS line
            i += 1
            elem_lines = []
            
            # Collect element lines until next MARKER_TAG or blank line
            while i < len(lines):
                next_line = lines[i].strip()
                if not next_line:
                    # Blank line - end of marker block
                    break
                if next_line.startswith('MARKER_TAG='):
                    # Next marker starts - don't consume this line
                    break
                # This is an element connectivity line (e.g., "3 4 6")
                elem_lines.append(next_line)
                i += 1
            
            markers.append({
                'tag': marker_name,
                'kind': marker_kind,
                'elems_declared': marker_elems_declared,
                'elems_actual': len(elem_lines),
                'lines': elem_lines,
            })
            
            # i is already at the next MARKER_TAG or at end; don't increment
        else:
            i += 1
    
    return {
        'nmark': nmark,
        'markers': markers,
        'marker_count': len(markers),
    }


def test_marker_nmark():
    """Test that NMARK matches the actual number of markers found."""
    result = parse_marker_section(r'C:\AeroForge\naca0012_hybrid.su2')
    assert result['nmark'] == 5, f"Expected NMARK=5, got {result['nmark']}"
    assert result['marker_count'] == 5, f"Expected 5 markers, got {result['marker_count']}"
    print("PASS: test_marker_nmark - NMARK=5 matches 5 markers")


def test_marker_names():
    """Test that all expected marker names are present."""
    result = parse_marker_section(r'C:\AeroForge\naca0012_hybrid.su2')
    expected_names = ['airfoil_wall', 'inlet', 'outlet', 'farfield_upper', 'farfield_lower']
    found_names = [m['tag'] for m in result['markers']]
    for expected in expected_names:
        assert expected in found_names, f"Missing marker name: {expected}"
    print("PASS: test_marker_names - All expected marker names present")


def test_marker_elems_match():
    """Test that MARKER_ELEMS declared count matches actual element lines."""
    result = parse_marker_section(r'C:\AeroForge\naca0012_hybrid.su2')
    all_match = True
    for m in result['markers']:
        match = m['elems_declared'] == m['elems_actual']
        status = "OK" if match else "MISMATCH"
        print(f"  {m['tag']}: declared={m['elems_declared']}, actual={m['elems_actual']} [{status}]")
        if not match:
            all_match = False
    if all_match:
        print("PASS: test_marker_elems_match - All MARKER_ELEMS counts match")
    else:
        # Still assert but show detailed output
        assert False, "MARKER_ELEMS mismatch found (check output above)"
    
def test_no_empty_marker_names():
    """Test that no marker has an empty TAG name - this is the SU2 8.6.0 bug."""
    result = parse_marker_section(r'C:\AeroForge\naca0012_hybrid.su2')
    for m in result['markers']:
        if not m['tag'] or m['tag'].strip() == '':
            assert False, f"Marker index {m.get('index', '?')} has empty TAG name: {repr(m['tag'])}"
    print("PASS: test_no_empty_marker_names - No marker has empty TAG name")


def test_corrupted_marker_elems_fails():
    """Test that deliberately corrupted MARKER_ELEMS count is detected."""
    # Create a test mesh with wrong MARKER_ELEMS
    corrupted = """NDIME= 2
NPOIN= 4
0.0 0.0 0.0
1.0 0.0 0.0
1.0 1.0 0.0
0.0 1.0 0.0
NELEM= 2
5 1 2 3
5 1 3 4
NMARK= 2
MARKER_TAG= wall
MARKER_KIND= 3
MARKER_ELEMS= 99  # Deliberately wrong count
1 1
2 2
3 3
MARKER_TAG= farfield
MARKER_KIND= 1
MARKER_ELEMS= 4
1 1
2 2
3 3
4 4
"""
    with open('C:\\AeroForge\\test_corrupted.su2', 'w') as f:
        f.write(corrupted)
    
    result = parse_marker_section('C:\\AeroForge\\test_corrupted.su2')
    # Should detect the mismatch
    wall_marker = [m for m in result['markers'] if m['tag'] == 'wall'][0]
    assert wall_marker['elems_declared'] != wall_marker['elems_actual'], \
        "Corrupted MARKER_ELEMS should be detected"
    print("PASS: test_corrupted_marker_elems_fails - Corrupted count detected")


def test_invalid_marker_tag_fails():
    """Test that marker with empty tag name is detected."""
    # Create a test mesh that would trigger the SU2 8.6.0 bug pattern
    buggy = """NDIME= 2
NPOIN= 4
0.0 0.0 0.0
1.0 0.0 0.0
1.0 1.0 0.0
0.0 1.0 0.0
NELEM= 2
5 1 2 3
5 1 3 4
NMARK= 2
MARKER_TAG= wall
MARKER_KIND= 3
MARKER_ELEMS= 4
1 1
2 2
3 3
4 4

MARKER_TAG=
MARKER_KIND= 1
MARKER_ELEMS= 4
1 1
2 2
3 3
4 4
"""
    with open('C:\\AeroForge\\test_buggy.su2', 'w') as f:
        f.write(buggy)
    
    result = parse_marker_section('C:\\AeroForge\\test_buggy.su2')
    empty_markers = [m for m in result['markers'] if not m['tag'] or m['tag'].strip() == '']
    assert len(empty_markers) > 0, "Should detect marker with empty TAG name"
    print("PASS: test_invalid_marker_tag_fails - Empty TAG name detected")


if __name__ == '__main__':
    # Run all tests
    tests = [
        test_marker_nmark,
        test_marker_names,
        test_marker_elems_match,
        test_no_empty_marker_names,
        test_corrupted_marker_elems_fails,
        test_invalid_marker_tag_fails,
    ]
    
    failures = 0
    for test in tests:
        try:
            test()
        except AssertionError as e:
            print(f"FAIL: {test.__name__}: {e}")
            failures += 1
        except Exception as e:
            print(f"ERROR: {test.__name__}: {type(e).__name__}: {e}")
            failures += 1
    
    # Cleanup temp files
    for f in ['C:\\AeroForge\\test_corrupted.su2', 'C:\\AeroForge\\test_buggy.su2']:
        if os.path.exists(f):
            os.remove(f)
    
    print(f"\n{'='*60}")
    print(f"Results: {len(tests) - failures}/{len(tests)} passed")
    if failures:
        print(f"{failures} test(s) FAILED")
        sys.exit(1)
    else:
        print("All regression tests passed!")
        sys.exit(0)
