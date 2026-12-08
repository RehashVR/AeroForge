"""AeroForge meshing engine.

2D computational mesh generation for external aerodynamic flow.

Provides:
- Domain generation around airfoils
- Boundary-layer mesh generation
- Mesh quality assessment
- Mesh export and reporting
- Gmsh backend integration
"""

import gmsh

from aeroforge.geometry.models import AirfoilGeometry
from aeroforge.core.units import Q, ureg, is_dimensionless

from aeroforge.meshing.config import (
    MeshConfiguration,
    DomainConfiguration,
    BoundaryLayerConfiguration,
)
from aeroforge.meshing.domain import generate_domain, generate_hybrid_domain
from aeroforge.meshing.boundary_layer import (
    add_boundary_layer_field,
    geometric_progression_total_thickness,
    geometric_progression_layer_heights,
    compute_first_cell_centre_distance,
    compute_achieved_y_plus,
    measure_first_cell_centre_distance,
    get_wall_adjacent_elements,
    classify_quads_by_wall_proximity,
    get_boundary_layer_rows,
)
from aeroforge.meshing.backend_gmsh import (
    generate_mesh,
    write_mesh,
    export_mesh,
    meshquality,
    reconcile_element_counts,
    add_refinement_fields,
    export_nastran,
)
from aeroforge.meshing.quality import (
    assess_quality,
    assess_quality_by_type,
    compute_minSICN,
    compute_minSJ,
    compute_gamma,
    compute_minDetJac,
    compute_angleShape,
    compute_minEdge,
    compute_maxEdge,
)
from aeroforge.meshing.report import (
    generate_quality_report,
    save_quality_report,
    run_quality_assessment_and_report,
    RunManifest,
    compute_geometry_hash,
    compute_file_hash,
)
from aeroforge.meshing.visualization import (
    plot_mesh,
    plot_near_wall,
    plot_refinement_regions,
)

__all__ = [
    # Configuration
    "MeshConfiguration",
    "DomainConfiguration",
    "BoundaryLayerConfiguration",
    # Domain generation
    "generate_domain",
    # Boundary layer
    "add_boundary_layer_field",
    "geometric_progression_total_thickness",
    "geometric_progression_layer_heights",
    "compute_first_cell_centre_distance",
    "compute_achieved_y_plus",
    "measure_first_cell_centre_distance",
    "get_wall_adjacent_elements",
    "classify_quads_by_wall_proximity",
    "get_boundary_layer_rows",
    # Mesh generation
    "generate_mesh",
    "write_mesh",
    "export_mesh",
    "meshquality",
    "reconcile_element_counts",
    "add_refinement_fields",
    "export_nastran",
    # Quality
    "assess_quality",
    "assess_quality_by_type",
    "compute_minSICN",
    "compute_minSJ",
    "compute_gamma",
    "compute_minDetJac",
    "compute_angleShape",
    "compute_minEdge",
    "compute_maxEdge",
    # Reporting
    "generate_quality_report",
    "save_quality_report",
    "run_quality_assessment_and_report",
    "RunManifest",
    "compute_geometry_hash",
    "compute_file_hash",
    # Visualization
    "plot_mesh",
    "plot_near_wall",
    "plot_refinement_regions",
]