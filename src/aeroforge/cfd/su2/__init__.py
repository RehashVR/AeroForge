"""SU2 CFD solver backend package.

Provides SU2 integration for the AeroForge CFD workflow.
"""

from aeroforge.cfd.su2.backend import SU2Backend, SU2Session
from aeroforge.cfd.su2.config import (
    SU2RuntimeConfig,
    SU2SolverConfig,
    SU2ExecutableConfig,
    SU2MeshExportConfig,
)
from aeroforge.cfd.su2.mesh_export import (
    export_mesh_to_su2,
    compute_file_hash,
    validate_su2_mesh,
    SU2_ELEMENT_TYPES,
    SU2_MARKER_TYPES,
    GMSH_ELEMENT_NAMES,
)

__all__ = [
    "SU2Backend",
    "SU2Session",
    "SU2RuntimeConfig",
    "SU2SolverConfig",
    "SU2ExecutableConfig",
    "SU2MeshExportConfig",
    "export_mesh_to_su2",
    "compute_file_hash",
    "validate_su2_mesh",
    "SU2_ELEMENT_TYPES",
    "SU2_MARKER_TYPES",
    "GMSH_ELEMENT_NAMES",
]