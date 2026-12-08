"""CFD case and result data models.

Defines :class:`CFDResult` for storing simulation outputs and
:class:`RunState` for tracking the lifecycle of a CFD run.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class RunState:
    """Run state constants for a CFD case lifecycle.

    States progress as::

        CREATED -> MESH_IMPORTED -> MESH_VALIDATED -> CONFIGURED ->
        INITIALIZED -> RUNNING -> CONVERGED | NOT_CONVERGED -> COMPLETED
        or FAILED at any point.
    """

    CREATED = "CREATED"
    MESH_IMPORTED = "MESH_IMPORTED"
    MESH_VALIDATED = "MESH_VALIDATED"
    CONFIGURED = "CONFIGURED"
    INITIALIZED = "INITIALIZED"
    RUNNING = "RUNNING"
    CONVERGED = "CONVERGED"
    NOT_CONVERGED = "NOT_CONVERGED"
    FAILED = "FAILED"
    COMPLETED = "COMPLETED"

    @classmethod
    def valid_transitions(cls, current: str) -> list[str]:
        """Return the valid next states from ``current``."""
        transitions = {
            cls.CREATED: [cls.MESH_IMPORTED, cls.FAILED],
            cls.MESH_IMPORTED: [cls.MESH_VALIDATED, cls.FAILED],
            cls.MESH_VALIDATED: [cls.CONFIGURED, cls.FAILED],
            cls.CONFIGURED: [cls.INITIALIZED, cls.FAILED],
            cls.INITIALIZED: [cls.RUNNING, cls.FAILED],
            cls.RUNNING: [cls.CONVERGED, cls.NOT_CONVERGED, cls.FAILED],
            cls.CONVERGED: [cls.COMPLETED, cls.FAILED],
            cls.NOT_CONVERGED: [cls.COMPLETED, cls.FAILED],
            cls.COMPLETED: [cls.FAILED],
            cls.FAILED: [],
        }
        return transitions.get(current, [])


class CFDResult(BaseModel):
    """Results from a CFD simulation run.

    Stores extracted aerodynamic quantities, convergence information,
    and references to output files.
    """

    # Convergence
    converged: bool = Field(default=False, description="Whether the run converged")
    converged_iteration: Optional[int] = Field(
        default=None, description="Iteration at which convergence was reached"
    )
    total_iterations: int = Field(
        default=0, description="Total iterations executed"
    )
    runtime_seconds: Optional[float] = Field(
        default=None, description="Total wall-clock runtime (s)"
    )

    # Residuals
    final_continuity_residual: Optional[float] = Field(
        default=None, description="Final continuity residual"
    )
    final_x_momentum_residual: Optional[float] = Field(
        default=None, description="Final x-momentum residual"
    )
    final_y_momentum_residual: Optional[float] = Field(
        default=None, description="Final y-momentum residual"
    )
    final_turb_residual: Optional[float] = Field(
        default=None, description="Final turbulence residual (if applicable)"
    )

    # Forces
    lift_force: Optional[float] = Field(
        default=None, description="Lift force (N)"
    )
    drag_force: Optional[float] = Field(default=None, description="Drag force (N)")
    moment_force: Optional[float] = Field(
        default=None, description="Pitching moment (N·m)"
    )

    # Coefficients
    lift_coefficient: Optional[float] = Field(
        default=None, description="Lift coefficient Cl"
    )
    drag_coefficient: Optional[float] = Field(
        default=None, description="Drag coefficient Cd"
    )
    moment_coefficient: Optional[float] = Field(
        default=None, description="Moment coefficient Cm"
    )

    # Reference values
    reference_velocity: Optional[float] = Field(
        default=None, description="Reference velocity used (m/s)"
    )
    reference_density: Optional[float] = Field(
        default=None, description="Reference density used (kg/m^3)"
    )
    reference_area: Optional[float] = Field(
        default=None, description="Reference area used (m^2)"
    )
    reference_length: Optional[float] = Field(
        default=None, description="Reference length used (m)"
    )

    # Output files
    case_file: Optional[str] = Field(
        default=None, description="Path to saved Fluent case file"
    )
    data_file: Optional[str] = Field(
        default=None, description="Path to saved Fluent data file"
    )
    residual_history_file: Optional[str] = Field(
        default=None, description="Path to residual history CSV"
    )
    force_history_file: Optional[str] = Field(
        default=None, description="Path to force coefficient history CSV"
    )
    pressure_coefficient_file: Optional[str] = Field(
        default=None, description="Path to pressure coefficient CSV"
    )

    # Diagnostics
    warnings: list[str] = Field(
        default_factory=list, description="Non-fatal warnings during the run"
    )
    errors: list[str] = Field(
        default_factory=list, description="Errors encountered during the run"
    )


__all__ = ["CFDResult", "RunState"]
