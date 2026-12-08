"""AeroForge CFD solver integration package.

Provides integration with ANSYS Fluent via PyFluent and SU2 for
2D external aerodynamic analysis of airfoils.

Modules
-------
config
    CFD case configuration and validation.
models
    CFD case and result data models.
exceptions
    CFD-specific exception types.
backend
    Solver backend interface.
fluent.session
    Fluent session lifecycle management.
fluent.mesh_import
    Mesh import and validation.
fluent.materials
    Fluid-material property configuration.
fluent.physics_models
    Solver and turbulence-model configuration.
fluent.boundary_conditions
    Boundary-condition assignment.
fluent.solver_setup
    Numerical solver configuration.
fluent.execution
    Simulation initialization and execution.
fluent.monitors
    Residual and engineering convergence monitoring.
fluent.results
    Aerodynamic quantity extraction.
fluent.reporting
    CFD engineering reports and RunManifest integration.
su2.backend
    SU2 backend implementation.
su2.config
    SU2 configuration and case setup.
su2.mesh_export
    Gmsh-to-SU2 mesh export.

All Fluent-specific functionality is isolated in the ``fluent`` subpackage.
All SU2-specific functionality is isolated in the ``su2`` subpackage.
Geometry and meshing modules never call solver APIs directly.
"""

from __future__ import annotations

from aeroforge.cfd.config import CFDConfiguration, CFDCase
from aeroforge.cfd.models import CFDResult, RunState
from aeroforge.cfd.backend import CFDBackend
from aeroforge.cfd.su2.backend import SU2Backend, SU2Session

__all__ = [
    "CFDConfiguration",
    "CFDCase",
    "CFDResult",
    "RunState",
    "CFDBackend",
    "SU2Backend",
    "SU2Session",
]
