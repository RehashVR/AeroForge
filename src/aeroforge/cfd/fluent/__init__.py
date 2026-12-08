"""Fluent subpackage for AeroForge CFD integration.

Isolates all ANSYS Fluent / PyFluent-specific functionality. Geometry and
meshing modules never import from this package directly.
"""

from aeroforge.cfd.fluent.session import FluentSessionManager
from aeroforge.cfd.fluent.mesh_import import import_mesh, validate_mesh
from aeroforge.cfd.fluent.materials import configure_materials
from aeroforge.cfd.fluent.physics_models import configure_physics
from aeroforge.cfd.fluent.boundary_conditions import configure_boundary_conditions
from aeroforge.cfd.fluent.solver_setup import configure_solver
from aeroforge.cfd.fluent.execution import (
    initialize_solution,
    run_iterations,
    save_case_data,
)
from aeroforge.cfd.fluent.monitors import check_convergence
from aeroforge.cfd.fluent.results import extract_results
from aeroforge.cfd.fluent.reporting import generate_cfd_report

__all__ = [
    "FluentSessionManager",
    "import_mesh",
    "validate_mesh",
    "configure_materials",
    "configure_physics",
    "configure_boundary_conditions",
    "configure_solver",
    "initialize_solution",
    "run_iterations",
    "save_case_data",
    "check_convergence",
    "extract_results",
    "generate_cfd_report",
]
