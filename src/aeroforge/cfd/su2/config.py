"""SU2 CFD solver configuration.

Defines configuration models for SU2 solver integration, including
executable discovery, solver parameters, and case configuration.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from aeroforge.cfd.config import CFDConfiguration


class SU2ExecutableConfig(BaseModel):
    """Configuration for SU2 executable discovery.

    Supports multiple discovery strategies:
    - Explicit path via ``executable_path``
    - Environment variable ``AEROFORGE_SU2_CFD``
    - Configured installation directory via ``install_dir``
    - System PATH search
    """

    executable_path: Optional[str] = Field(
        default=None,
        description="Explicit path to SU2_CFD executable. Highest priority.",
    )
    install_dir: Optional[str] = Field(
        default=None,
        description="SU2 installation directory (containing bin/SU2_CFD.exe).",
    )
    env_var: str = Field(
        default="AEROFORGE_SU2_CFD",
        description="Environment variable name for executable path override.",
    )

    @field_validator("executable_path", "install_dir", mode="before")
    @classmethod
    def _expand_path(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return os.path.expandvars(os.path.expanduser(v))

    def resolve_executable(self) -> Optional[Path]:
        """Resolve the SU2_CFD executable path using priority order.

        Priority:
        1. Explicit ``executable_path``
        2. Environment variable ``AEROFORGE_SU2_CFD``
        3. ``install_dir``/bin/SU2_CFD.exe
        3. System PATH search for ``SU2_CFD``

        Returns
        -------
        Optional[Path]
            Resolved executable path, or None if not found.
        """
        # 1. Explicit path
        if self.executable_path:
            p = Path(self.executable_path)
            if p.exists():
                return p.resolve()

        # 2. Environment variable
        env_path = os.environ.get(self.env_var)
        if env_path:
            p = Path(env_path)
            if p.exists():
                return p.resolve()

        # 3. Install directory
        if self.install_dir:
            p = Path(self.install_dir) / "bin" / "SU2_CFD.exe"
            if p.exists():
                return p.resolve()

        # 4. PATH search
        for path_dir in os.environ.get("PATH", "").split(os.pathsep):
            p = Path(path_dir) / "SU2_CFD.exe"
            if p.exists():
                return p.resolve()

        return None


class SU2SolverConfig(CFDConfiguration):
    """SU2-specific CFD case configuration.

    Extends the base CFDConfiguration with SU2-specific parameters.
    """

    # SU2 executable configuration
    su2_executable: SU2ExecutableConfig = Field(
        default_factory=SU2ExecutableConfig,
        description="SU2 executable discovery configuration.",
    )

    # SU2-specific solver settings
    su2_solver: Literal["INC_NAVIER_STOKES", "NAVIER_STOKES", "EULER", "RANS"] = Field(
        default="INC_NAVIER_STOKES",
        description="SU2 solver type for incompressible RANS.",
    )
    su2_time_scheme: Literal["EULER_IMPLICIT", "EULER_EXPLICIT", "RUNGE_KUTTA"] = Field(
        default="EULER_IMPLICIT",
        description="Time integration scheme.",
    )
    su2_convective_scheme: Literal["ROE", "AUSM", "CUSP", "LAX_FRIEDRICH"] = Field(
        default="ROE",
        description="Convective numerical scheme.",
    )
    su2_viscous_scheme: Literal["GREEN_GAUSS", "WEIGHTED_LEAST_SQUARES"] = Field(
        default="GREEN_GAUSS",
        description="Viscous flux discretization scheme.",
    )
    su2_turbulence_model: Literal["NONE", "SA", "SST", "K_OMEGA", "K_EPSILON"] = Field(
        default="SST",
        description="Turbulence model. SST recommended for airfoil RANS.",
    )
    su2_cfl_number: float = Field(
        default=1.0,
        gt=0.0,
        le=10.0,
        description="CFL number for time stepping.",
    )
    su2_mg_level: int = Field(
        default=0,
        ge=0,
        le=3,
        description="Multigrid levels (0 = disabled).",
    )
    su2_mg_cycle: Literal["V_CYCLE", "W_CYCLE", "F_CYCLE"] = Field(
        default="V_CYCLE",
        description="Multigrid cycle type.",
    )

    # Convergence monitoring
    su2_convergence_min: float = Field(
        default=1e-6,
        gt=0.0,
        description="Convergence threshold for residuals.",
    )
    su2_force_tolerance: float = Field(
        default=1e-4,
        gt=0.0,
        description="Force coefficient stability tolerance (relative change).",
    )
    su2_force_window: int = Field(
        default=50,
        ge=5,
        description="Iteration window for force coefficient stability check.",
    )

    # Output configuration
    su2_write_solution: bool = Field(
        default=True,
        description="Write solution files (.dat, .vtk).",
    )
    su2_write_solution_freq: int = Field(
        default=100,
        ge=1,
        description="Solution write frequency (iterations).",
    )
    su2_screen_output_freq: int = Field(
        default=10,
        ge=1,
        description="Screen output frequency (iterations).",
    )
    su2_tabular_output_freq: int = Field(
        default=10,
        ge=1,
        description="Tabular history output frequency (iterations).",
    )

    # Output formats
    su2_write_restart: bool = Field(
        default=False,
        description="Write restart files.",
    )
    su2_write_restart_freq: int = Field(
        default=100,
        ge=1,
        description="Restart file write frequency (iterations).",
    )
    su2_write_solution_vtk: bool = Field(
        default=True,
        description="Write VTK/VTU output files for visualization.",
    )

    @field_validator("su2_solver")
    @classmethod
    def _validate_solver(cls, v: str) -> str:
        """Validate solver choice for incompressible RANS."""
        valid = {"INC_NAVIER_STOKES", "NAVIER_STOKES", "EULER", "RANS"}
        if v not in valid:
            raise ValueError(f"Invalid solver: {v}. Valid: {valid}")
        return v

    @field_validator("su2_turbulence_model")
    @classmethod
    def _validate_turb_model(cls, v: str) -> str:
        """Validate turbulence model availability."""
        valid = {"NONE", "SA", "SST", "K_OMEGA", "K_EPSILON"}
        if v not in valid:
            raise ValueError(f"Invalid turbulence model: {v}. Valid: {valid}")
        return v


class SU2MeshExportConfig(BaseModel):
    """Configuration for Gmsh-to-SU2 mesh export."""

    # SU2 mesh format options
    su2_ascii: bool = Field(
        default=True,
        description="Write SU2 mesh in ASCII format (vs binary).",
    )
    su2_element_type_2d: Literal["triangle", "quad"] = Field(
        default="triangle",
        description="Preferred 2D element type for export.",
    )

    # Boundary marker mapping
    marker_mapping: dict[str, str] = Field(
        default_factory=lambda: {
            "airfoil_wall": "airfoil_wall",
            "inlet": "inlet",
            "outlet": "outlet",
            "farfield_upper": "freestream",
            "farfield_lower": "freestream",
            "fluid": "fluid",  # Interior elements
        },
        description="Mapping from AeroForge physical group names to SU2 marker names.",
    )

    # Element filtering
    include_boundary_elements: bool = Field(
        default=True,
        description="Include boundary (1D) elements in export.",
    )
    include_volume_elements: bool = Field(
        default=True,
        description="Include volume (2D) elements in export.",
    )

    # Validation
    validate_connectivity: bool = Field(
        default=True,
        description="Validate mesh connectivity after export.",
    )
    check_element_orientation: bool = Field(
        default=True,
        description="Check and fix element orientation (CCW for 2D).",
    )


class SU2RuntimeConfig(BaseModel):
    """Complete SU2 configuration for a CFD case.

    Combines solver configuration, mesh export settings, and executable discovery.
    """

    cfd: SU2SolverConfig = Field(
        default_factory=SU2SolverConfig,
        description="SU2 solver and case configuration.",
    )
    mesh_export: SU2MeshExportConfig = Field(
        default_factory=SU2MeshExportConfig,
        description="Gmsh-to-SU2 mesh export configuration.",
    )

    def model_dump_su2_config(self) -> dict:
        """Generate SU2 config file content as dictionary."""
        c = self.cfd
        return {
            "MATH_PROBLEM": c.su2_solver,
            "TIME_DOMAIN": "NO" if c.su2_solver.startswith("INC_") else "YES",
            "TIME_STEPPING": c.su2_time_scheme,
            "CFL_NUMBER": c.su2_cfl_number,
            "CFL_REDUCTION": 0.5,
            "CFL_MIN": 0.01,
            "CFL_MAX": 100.0,
            "CONV_NUM_METHOD_FLOW": c.su2_convective_scheme,
            "VISC_NUM_METHOD_FLOW": c.su2_viscous_scheme,
            "TURB_MODEL": c.su2_turbulence_model,
            "MGLEVEL": c.su2_mg_level,
            "MG_CYCLE": c.su2_mg_cycle,
            "CONV_CRITERIA": "CAUCHY",
            "CONV_RESIDUAL_MINVAL": c.su2_convergence_min,
            "EXT_ITER": c.cfd.max_iterations if hasattr(c.cfd, "max_iterations") else 1000,
            "INNER_ITER": 1,
            "LINEAR_SOLVER": "GMRES",
            "LINEAR_SOLVER_PREC": "ILU",
            "LINEAR_SOLVER_ERROR": 1e-8,
            "LINEAR_SOLVER_ITER": 2,
            "GRADIENT_LIMITER_VELOCITY": "VENKAT",
            "GRADIENT_LIMITER_TURB": "VENKAT",
        }


__all__ = [
    "SU2ExecutableConfig",
    "SU2Config",
    "SU2MeshExportConfig",
]