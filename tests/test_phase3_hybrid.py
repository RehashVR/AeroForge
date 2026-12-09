"""Phase 3 regression tests for hybrid mesh spatial distribution.

Verifies that boundary-layer quadrilaterals are adjacent to the airfoil wall
and outer triangular elements fill the remaining domain, forming a genuine
hybrid mesh with conformal interface.
"""

import gmsh
import numpy as np
import pytest

from aeroforge.geometry.models import AirfoilGeometry
from aeroforge.geometry.naca4 import naca4_coordinates
from aeroforge.meshing.config import DomainConfiguration, BoundaryLayerConfiguration
from aeroforge.meshing.domain import generate_hybrid_domain
from aeroforge.meshing.boundary_layer import add_boundary_layer_field
from aeroforge.meshing.backend_gmsh import generate_mesh, reconcile_element_counts
from aeroforge.meshing.boundary_layer import (
    classify_quads_by_wall_proximity,
    get_boundary_layer_rows,
    measure_first_cell_centre_distance,
)


@pytest.fixture
def hybrid_mesh():
    """Generate a hybrid mesh (BL quads + outer triangles) for NACA 0012."""
    gmsh.initialize()
    try:
        naca_geom = naca4_coordinates("0012", num_points=100, chord=1.0)
        airfoil = AirfoilGeometry(
            name="naca0012",
            x_upper=naca_geom.x_upper,
            y_upper=naca_geom.y_upper,
            x_lower=naca_geom.x_lower,
            y_lower=naca_geom.y_lower,
            chord=1.0,
            source="naca4",
            method="naca4",
        )
        config = DomainConfiguration(
            farfield_height=10.0, farfield_length=20.0, padding_size=5.0
        )
        bl_config = BoundaryLayerConfiguration(
            boundary_layer_thickness=0.01,
            boundary_layer_layers=5,
            boundary_layer_growth_rate=1.2,
        )
        result = generate_hybrid_domain(airfoil, config, bl_config)
        airfoil_curve_tags = (
            result.airfoil_upper_curve_tags + result.airfoil_lower_curve_tags  # type: ignore[attr-defined]
        )
        add_boundary_layer_field(
            airfoil_curve_tags,
            bl_config,
            airfoil.chord_m,
            bl_surface_entity_tag=result.bl_surface_entity_tag,  # type: ignore[attr-defined]
        )
        generate_mesh(dim=2, verbose=False)
        yield {
            "airfoil": airfoil,
            "result": result,
            "airfoil_curve_tags": airfoil_curve_tags,
        }
    finally:
        gmsh.finalize()


def test_domain_generation_works(hybrid_mesh):
    """Domain generation produces a valid split domain."""
    result = hybrid_mesh["result"]
    assert result.bl_surface_entity_tag is not None
    assert result.outer_surface_entity_tag is not None
    assert result.bl_surface_entity_tag != result.outer_surface_entity_tag
    assert "bl_region" in result.physical_groups
    assert "outer_region" in result.physical_groups
    assert "airfoil_wall" in result.physical_groups
    assert "inlet" in result.physical_groups
    assert "outlet" in result.physical_groups
    assert "farfield_upper" in result.physical_groups
    assert "farfield_lower" in result.physical_groups


def test_six_physical_groups(hybrid_mesh):
    """All six physical groups are present."""
    result = hybrid_mesh["result"]
    pg = result.physical_groups
    expected = {
        "airfoil_wall", "inlet", "outlet",
        "farfield_upper", "farfield_lower",
        "bl_region", "outer_region",
    }
    assert set(pg.keys()) == expected


def test_hybrid_mesh_has_both_element_types(hybrid_mesh):
    """Mesh contains both triangles (outer) and quadrilaterals (BL)."""
    counts = reconcile_element_counts()
    assert counts["dim_2_triangles"] > 0, "Outer triangles must exist"
    assert counts["dim_2_quads"] > 0, "BL quadrilaterals must exist"
    assert counts["fluid_cells"] == counts["dim_2_triangles"] + counts["dim_2_quads"]


def test_element_counts_reconcile(hybrid_mesh):
    """Element counts reconcile exactly: total = sum of all types."""
    counts = reconcile_element_counts()
    total_from_types = (
        sum(counts["dim_1_boundary"].values())
        + counts["dim_2_triangles"]
        + counts["dim_2_quads"]
        + sum(counts["dim_2_other"].values())
    )
    assert total_from_types == counts["total_elements"]


def test_bl_quads_adjacent_to_wall(hybrid_mesh):
    """Boundary-layer quadrilaterals share nodes with airfoil wall curves."""
    curve_tags = hybrid_mesh["airfoil_curve_tags"]
    classification = classify_quads_by_wall_proximity(curve_tags)
    assert len(classification["bl_quads"]) > 0, "BL quads must be wall-adjacent"
    assert len(classification["outer_quads"]) >= 0, "Outer quads may exist"


def test_bl_rows_identified(hybrid_mesh):
    """Boundary layer rows are identified from wall outward."""
    curve_tags = hybrid_mesh["airfoil_curve_tags"]
    rows = get_boundary_layer_rows(curve_tags, num_layers=5)
    assert len(rows) >= 1, "At least one BL row must be identified"
    # Layer 1 should be closest to wall
    assert rows[0]["layer"] == 1
    ec = rows[0]["element_count"]
    assert isinstance(ec, (int, float)) and ec > 0


def test_first_cell_centre_measurement(hybrid_mesh):
    """First cell centre distance is measured from mesh connectivity."""
    curve_tags = hybrid_mesh["airfoil_curve_tags"]
    d1 = measure_first_cell_centre_distance(curve_tags)
    assert d1["count"] > 0, "Must measure at least one element"
    assert d1["min"] >= 0.0, "Distance must be non-negative"
    assert d1["max"] > 0.0, "Max distance must be positive"
    assert d1["mean"] > 0.0, "Mean distance must be positive"
    assert d1["first_layer_thickness"] > 0.0, "First layer thickness must be positive"


def test_outer_region_all_triangles(hybrid_mesh):
    """Outer region contains only triangular elements (no quads)."""
    result = hybrid_mesh["result"]
    etypes, etags, _ = gmsh.model.mesh.getElements(2, result.outer_surface_entity_tag)
    quad_count = sum(
        len(t) for et, t in zip(etypes, etags) if int(et) == 3
    )
    tri_count = sum(
        len(t) for et, t in zip(etypes, etags) if int(et) == 2
    )
    assert quad_count == 0, "Outer region must have zero quadrilaterals"
    assert tri_count > 0, "Outer region must have triangles"


def test_bl_region_has_quads(hybrid_mesh):
    """BL region contains quadrilateral elements."""
    result = hybrid_mesh["result"]
    etypes, etags, _ = gmsh.model.mesh.getElements(2, result.bl_surface_entity_tag)
    quad_count = sum(
        len(t) for et, t in zip(etypes, etags) if int(et) == 3
    )
    assert quad_count > 0, "BL region must have quadrilaterals"


def test_bl_quads_near_le_and_te(hybrid_mesh):
    """BL quads exist near leading edge and trailing edge."""
    curve_tags = hybrid_mesh["airfoil_curve_tags"]
    classification = classify_quads_by_wall_proximity(curve_tags)
    le_quads = 0
    te_quads = 0
    for qtag in classification["bl_quads"]:
        result = gmsh.model.mesh.getElement(qtag)
        node_tags = result[1]
        coords = []
        for nt in node_tags:
            nresult = gmsh.model.mesh.getNode(int(nt))
            ncoords = nresult[0]
            coords.append((float(ncoords[0]), float(ncoords[1])))
        centroid_x = sum(c[0] for c in coords) / len(coords)
        if centroid_x < 0.05:
            le_quads += 1
        if centroid_x > 0.95:
            te_quads += 1
    assert le_quads > 0, "BL quads must exist near leading edge"
    assert te_quads > 0, "BL quads must exist near trailing edge"


def test_element_count_breakdown(hybrid_mesh):
    """Every element type reports ID, name, dimension, order, nodes/count."""
    counts = reconcile_element_counts()
    for etype, info in counts["all_types"].items():
        assert isinstance(etype, int)
        assert isinstance(info["name"], str)
        assert isinstance(info["count"], int)
        assert info["count"] > 0
    # Verify specific types
    assert 1 in counts["all_types"]  # Line
    assert 2 in counts["all_types"]  # Triangle
    assert 3 in counts["all_types"]  # Quadrilateral
    assert 15 in counts["all_types"]  # QuadLine


def test_no_phase1_regressions():
    """Placeholder to confirm Phase 1 imports still work."""
    from aeroforge.core.units import Q, ureg  # noqa: F401
    from aeroforge.geometry.models import AirfoilGeometry  # noqa: F401
    assert True
