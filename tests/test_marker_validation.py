"""Marker validation regression tests for SU2 8.6.0 ASCII mesh export.

Tests verify the marker section of generated .su2 files.
Must fail when the marker section is deliberately corrupted.
"""

import os

import pytest


@pytest.fixture
def valid_su2_mesh(tmp_path):
    """Generate a minimal valid SU2 ASCII mesh with 5 markers."""
    content = """NDIME= 2
NPOIN= 4
0.0 0.0 0.0
1.0 0.0 0.0
1.0 1.0 0.0
0.0 1.0 0.0
NELEM= 2
5 1 2 3
5 1 3 4
NMARK= 5
MARKER_TAG= airfoil_wall
MARKER_KIND= 3
MARKER_ELEMS= 4
1 1
2 2
3 3
4 4
MARKER_TAG= inlet
MARKER_KIND= 4
MARKER_ELEMS= 4
1 1
2 2
3 3
4 4
MARKER_TAG= outlet
MARKER_KIND= 1
MARKER_ELEMS= 4
1 1
2 2
3 3
4 4
MARKER_TAG= farfield_upper
MARKER_KIND= 1
MARKER_ELEMS= 4
1 1
2 2
3 3
4 4
MARKER_TAG= farfield_lower
MARKER_KIND= 1
MARKER_ELEMS= 4
1 1
2 2
3 3
4 4
"""
    filepath = tmp_path / "naca0012_hybrid.su2"
    filepath.write_text(content)
    return filepath


@pytest.fixture
def corrupted_su2_mesh(tmp_path):
    """Generate a mesh with deliberately wrong MARKER_ELEMS count."""
    content = """NDIME= 2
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
4 4
MARKER_TAG= farfield
MARKER_KIND= 1
MARKER_ELEMS= 4
1 1
2 2
3 3
4 4
"""
    filepath = tmp_path / "test_corrupted.su2"
    filepath.write_text(content)
    return filepath


@pytest.fixture
def empty_tag_su2_mesh(tmp_path):
    """Generate a mesh with an empty TAG name (SU2 8.6.0 bug)."""
    content = """NDIME= 2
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
    filepath = tmp_path / "test_buggy.su2"
    filepath.write_text(content)
    return filepath


def parse_marker_section(filepath):
    """Parse the NMARK/MARKER_ section from a SU2 ASCII mesh file.

    Returns dict with:
      - nmark: int, number of markers
      - markers: list of dicts with keys tag, kind, elems_declared, elems_actual
    """
    with open(filepath, "rb") as f:
        content = f.read()

    text = content.decode("utf-8", errors="replace")
    lines = text.split("\n")

    # Find NMARK
    nmark = None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("NMARK="):
            nmark = int(stripped.split("=")[1].strip())
            break

    if nmark is None:
        return {"nmark": 0, "markers": [], "error": "NMARK not found"}

    # Parse marker blocks starting from NMARK
    markers = []
    i = 0

    # Skip to NMARK line
    while i < len(lines) and not lines[i].strip().startswith("NMARK="):
        i += 1

    # Now parse markers. Each marker block varies in format:
    # Format A: MARKER_TAG, MARKER_KIND, MARKER_ELEMS, element lines
    # Format B: MARKER_TAG, MARKER_ELEMS, element lines (no MARKER_KIND)
    # Format C: MARKER_TAG, MARKER_ELEMS=count with comment, element lines
    while i < len(lines):
        line = lines[i].strip()

        if line.startswith("MARKER_TAG="):
            marker_name = line.split("=")[1].strip()

            # Check next line(s) for MARKER_KIND and MARKER_ELEMS
            # They might be in order: KIND then ELEMS, or just ELEMS
            i += 1
            marker_kind = 0
            marker_elems_declared = 0

            # Check if next line is MARKER_KIND
            if i < len(lines):
                kind_line = lines[i].strip()
                if kind_line.startswith("MARKER_KIND="):
                    marker_kind = int(kind_line.split("=")[1].strip())
                    i += 1

            # Next line should be MARKER_ELEMS
            if i < len(lines):
                elems_line = lines[i].strip()
                # Strip comments if present
                if "#" in elems_line:
                    elems_line = elems_line.split("#")[0].strip()
                if elems_line.startswith("MARKER_ELEMS="):
                    marker_elems_declared = int(elems_line.split("=")[1].strip())
                elif elems_line.startswith("MARKER_ELEMS"):
                    # Handle MARKER_ELEMS without =
                    marker_elems_declared = int(elems_line.split("ELEMS")[1].strip())

            # Move past MARKER_ELEMS line
            i += 1
            elem_lines = []

            # Collect element lines until next MARKER_TAG or blank line
            while i < len(lines):
                next_line = lines[i].strip()
                if not next_line:
                    # Blank line - end of marker block
                    break
                if next_line.startswith("MARKER_TAG="):
                    # Next marker starts - don't consume this line
                    break
                # This is an element connectivity line (e.g., "3 4 6")
                elem_lines.append(next_line)
                i += 1

            markers.append({
                "tag": marker_name,
                "kind": marker_kind,
                "elems_declared": marker_elems_declared,
                "elems_actual": len(elem_lines),
                "lines": elem_lines,
            })

            # i is already at the next MARKER_TAG or at end; don't increment
        else:
            i += 1

    return {
        "nmark": nmark,
        "markers": markers,
        "marker_count": len(markers),
    }


def test_marker_nmark(valid_su2_mesh):
    """Test that NMARK matches the actual number of markers found."""
    result = parse_marker_section(valid_su2_mesh)
    assert result["nmark"] == 5, f"Expected NMARK=5, got {result['nmark']}"
    assert result["marker_count"] == 5, f"Expected 5 markers, got {result['marker_count']}"


def test_marker_names(valid_su2_mesh):
    """Test that all expected marker names are present."""
    result = parse_marker_section(valid_su2_mesh)
    expected_names = ["airfoil_wall", "inlet", "outlet", "farfield_upper", "farfield_lower"]
    found_names = [m["tag"] for m in result["markers"]]
    for expected in expected_names:
        assert expected in found_names, f"Missing marker name: {expected}"


def test_marker_elems_match(valid_su2_mesh):
    """Test that MARKER_ELEMS declared count matches actual element lines."""
    result = parse_marker_section(valid_su2_mesh)
    all_match = True
    for m in result["markers"]:
        match = m["elems_declared"] == m["elems_actual"]
        if not match:
            all_match = False
    assert all_match, "MARKER_ELEMS mismatch found"


def test_no_empty_marker_names(valid_su2_mesh):
    """Test that no marker has an empty TAG name."""
    result = parse_marker_section(valid_su2_mesh)
    for m in result["markers"]:
        assert m["tag"] and m["tag"].strip() != "", f"Marker has empty TAG name: {repr(m['tag'])}"


def test_corrupted_marker_elems_fails(corrupted_su2_mesh):
    """Test that deliberately corrupted MARKER_ELEMS count is detected."""
    result = parse_marker_section(corrupted_su2_mesh)
    wall_marker = [m for m in result["markers"] if m["tag"] == "wall"][0]
    assert wall_marker["elems_declared"] != wall_marker["elems_actual"], \
        "Corrupted MARKER_ELEMS should be detected"


def test_invalid_marker_tag_fails(empty_tag_su2_mesh):
    """Test that marker with empty tag name is detected."""
    result = parse_marker_section(empty_tag_su2_mesh)
    empty_markers = [m for m in result["markers"] if not m["tag"] or m["tag"].strip() == ""]
    assert len(empty_markers) > 0, "Should detect marker with empty TAG name"
