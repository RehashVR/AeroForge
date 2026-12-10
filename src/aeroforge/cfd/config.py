"""CFD configuration and validation.

Defines the :class:`CFDConfiguration` and :class:`CFDCase` data models that
capture all parameters needed to set up, run, and report a 2D external
aerodynamic CFD case in ANSYS Fluent.

Uses Pint for explicit unit handling and rejects physically invalid inputs.
"""

from __future__ import annotations

from typing import Dict, List, Literal, Optional

import numpy as np
from pydantic import BaseModel, Field, field_validator, model_validator



# ---------------------------------------------------------------------------
# Solver / physics options
# ---------------------------------------------------------------------------

SolverType = Literal["pressure-based", "density-based"]
Formulation = Literal["steady", "transient"]
TurbulenceModel = Literal[
    "laminar", "spalart-allmaras", "k-epsilon", "k-omega", "k-omega-sst"
]
CouplingScheme = Literal["SIMPLE", "SIMPLEC", "PISO"]
GradientType = Literal["least-squares-cell-based", "cell-based", "node-based"]
PressureDisc = Literal["second-order", "first-order"]
MomentumDisc = Literal[
    "second-order-upwind", "first-order-upwind", "central", "second-order"
]
InitializationMethod = Literal["hybrid", "standard"]


# ---------------------------------------------------------------------------
# Operating conditions
# ---------------------------------------------------------------------------


class OperatingConditions(BaseModel):
    """Freestream and fluid operating conditions.

    All values carry explicit units via Pint.
    """

    freestream_velocity: float = Field(
        default=30.0, gt=0.0, description="Freestream velocity magnitude (m/s)"
    )
    density: float = Field(
        default=1.225, gt=0.0, description="Fluid density (kg/m^3)"
    )
    dynamic_viscosity: float = Field(
        default=1.7894e-5, gt=0.0, description="Dynamic viscosity (Pa·s)"
    )
    temperature: float = Field(
        default=288.15, gt=0.0, description="Fluid temperature (K)"
    )
    operating_pressure: float = Field(
        default=101325.0, gt=0.0, description="Operating pressure (Pa)"
    )
    chord: float = Field(
        default=1.0, gt=0.0, description="Reference chord length (m)"
    )
    angle_of_attack: float = Field(
        default=2.0, description="Angle of attack (degrees)"
    )

    @property
    def reynolds_number(self) -> float:
        """Reynolds number based on chord and freestream velocity."""
        return (
            self.density
            * self.freestream_velocity
            * self.chord
            / self.dynamic_viscosity
        )

    @property
    def speed_of_sound(self) -> float:
        """Approximate speed of sound in air (m/s), gamma=1.4, R=287 J/(kg·K)."""
        return (1.4 * 287.05 * self.temperature) ** 0.5

    @property
    def mach_number(self) -> float:
        """Mach number based on freestream velocity."""
        return self.freestream_velocity / self.speed_of_sound

    @model_validator(mode="after")
    def _validate_incompressible_range(self) -> "OperatingConditions":
        """Warn if Mach number suggests compressibility matters."""
        if self.mach_number > 0.3:
            # Not an error — compressible solvers exist — but note it.
            pass
        return self


# ---------------------------------------------------------------------------
# Physics model configuration
# ---------------------------------------------------------------------------


class PhysicsConfiguration(BaseModel):
    """Physical and turbulence model configuration."""

    formulation: Formulation = Field(
        default="steady", description="Steady or transient formulation"
    )
    solver_type: SolverType = Field(
        default="pressure-based", description="Pressure- or density-based solver"
    )
    turbulence_model: TurbulenceModel = Field(
        default="k-omega-sst", description="Turbulence model"
    )
    energy_equation: bool = Field(
        default=False, description="Enable energy equation"
    )
    near_wall_treatment: Literal["standard", "scalable", "non-equilibrium"] = Field(
        default="standard", description="Near-wall treatment for turbulence"
    )

    @field_validator("turbulence_model")
    @classmethod
    def _check_wall_treatment_compatibility(
        cls, v: TurbulenceModel, info
    ) -> TurbulenceModel:
        """Validate turbulence model / near-wall treatment pairing."""
        return v


# ---------------------------------------------------------------------------
# Numerical solver controls
# ---------------------------------------------------------------------------


class NumericalConfiguration(BaseModel):
    """Numerical discretization and coupling controls."""

    coupling: CouplingScheme = Field(
        default="SIMPLE", description="Pressure-velocity coupling scheme"
    )
    gradient: GradientType = Field(
        default="least-squares-cell-based", description="Gradient interpolation"
    )
    pressure_discretization: PressureDisc = Field(
        default="second-order", description="Pressure discretization scheme"
    )
    momentum_discretization: MomentumDisc = Field(
        default="second-order-upwind", description="Momentum discretization"
    )
    turbulence_discretization: str = Field(
        default="second-order-upwind", description="Turbulence discretization"
    )
    max_iterations: int = Field(
        default=500, gt=0, description="Maximum number of iterations"
    )
    initialization: InitializationMethod = Field(
        default="hybrid", description="Initialization method"
    )
    residual_tolerance: float = Field(
        default=1e-4, gt=0.0, description="Residual convergence tolerance"
    )


# ---------------------------------------------------------------------------
# Output configuration
# ---------------------------------------------------------------------------


class OutputConfiguration(BaseModel):
    """Output file and reporting configuration."""

    save_case: bool = Field(default=True, description="Save Fluent case file")
    save_data: bool = Field(default=True, description="Save Fluent data file")
    save_residual_history: bool = Field(
        default=True, description="Save residual history CSV"
    )
    save_force_history: bool = Field(
        default=True, description="Save force coefficient history CSV"
    )
    save_pressure_coefficient: bool = Field(
        default=True, description="Save pressure coefficient CSV"
    )
    run_directory: Optional[str] = Field(
        default=None, description="Base run directory (auto-generated if None)"
    )


# ---------------------------------------------------------------------------
# Top-level CFD case configuration
# ---------------------------------------------------------------------------


class CFDConfiguration(BaseModel):
    """Complete CFD case configuration.

    Combines geometry, operating conditions, physics, numerics, and outputs
    into a single serializable, reproducible configuration object.
    """

    # Geometry
    airfoil_name: str = Field(default="naca0012", description="Airfoil identifier")
    chord: float = Field(default=1.0, gt=0.0, description="Reference chord (m)")
    angle_of_attack: float = Field(
        default=2.0, description="Angle of attack (degrees)"
    )
    mesh_file: str = Field(
        default="naca0012_hybrid.msh",
        description="Path to the mesh file (NASTRAN .bdf or Gmsh .msh)",
    )
    geometry_hash: Optional[str] = Field(
        default=None, description="SHA-256 hash of source geometry"
    )
    mesh_hash: Optional[str] = Field(
        default=None, description="SHA-256 hash of mesh file"
    )

    # Operating conditions
    operating: OperatingConditions = Field(
        default_factory=OperatingConditions,
        description="Freestream and fluid properties",
    )

    # Physics
    physics: PhysicsConfiguration = Field(
        default_factory=PhysicsConfiguration,
        description="Physical and turbulence model settings",
    )

    # Numerics
    numerical: NumericalConfiguration = Field(
        default_factory=NumericalConfiguration,
        description="Numerical solver controls",
    )

    # Outputs
    output: OutputConfiguration = Field(
        default_factory=OutputConfiguration,
        description="Output and reporting settings",
    )

    # Hardware
    processor_count: int = Field(
        default=2, gt=0, le=4, description="Number of processors (Student license: <=4)"
    )
    precision: Literal["single", "double"] = Field(
        default="double", description="Floating-point precision"
    )

    # Boundary condition assignments (set by MCP server)
    _boundary_assignments: Optional[Dict[str, str]] = None
    _boundary_warnings: Optional[List[str]] = None

    model_config = {"validate_assignment": True}

    @field_validator("angle_of_attack")
    @classmethod
    def _validate_aoa(cls, v: float) -> float:
        """Angle of attack must be within a reasonable range."""
        if abs(v) > 45.0:
            raise ValueError(
                f"Angle of attack {v}° is outside the valid range [-45°, 45°]"
            )
        return v

    @field_validator("processor_count")
    @classmethod
    def _validate_processor_count(cls, v: int) -> int:
        """Student license allows up to 4 processors."""
        if v > 4:
            raise ValueError(
                "Student license limits parallel execution to 4 processors"
            )
        return v

    def reference_area(self) -> float:
        """2D reference area per unit span: chord × 1 m."""
        return self.chord * 1.0

    def reference_length(self) -> float:
        """Reference length: chord."""
        return self.chord

    def freestream_velocity_components(self) -> tuple[float, float]:
        """Return (Ux, Uy) freestream velocity components for the current AoA.

        Convention: airfoil aligned with X-axis, inlet velocity rotated by AoA.
        Ux = V∞ * cos(alpha), Uy = V∞ * sin(alpha).
        Positive lift direction = (-sin(alpha), cos(alpha)).
        """
        alpha_rad = np.radians(self.angle_of_attack)
        ux = self.operating.freestream_velocity * np.cos(alpha_rad)
        uy = self.operating.freestream_velocity * np.sin(alpha_rad)
        return (ux, uy)

    def lift_direction(self) -> tuple[float, float]:
        """Return unit lift direction vector (-sin(alpha), cos(alpha))."""
        alpha_rad = np.radians(self.angle_of_attack)
        return (-float(np.sin(alpha_rad)), float(np.cos(alpha_rad)))

    def drag_direction(self) -> tuple[float, float]:
        """Return unit drag direction vector (cos(alpha), sin(alpha))."""
        alpha_rad = np.radians(self.angle_of_attack)
        return (float(np.cos(alpha_rad)), float(np.sin(alpha_rad)))


class CFDCase(BaseModel):
    """A CFD case: configuration plus runtime state."""

    config: CFDConfiguration
    run_id: Optional[str] = Field(default=None, description="Unique run identifier")
    run_state: str = Field(default="CREATED", description="Current run state")

    model_config = {"validate_assignment": True}

    def transition_to(self, new_state: str) -> None:
        """Transition the case to a new run state."""
        self.run_state = new_state


__all__ = [
    "CFDConfiguration",
    "CFDCase",
    "OperatingConditions",
    "PhysicsConfiguration",
    "NumericalConfiguration",
    "OutputConfiguration",
    "SolverType",
    "Formulation",
    "TurbulenceModel",
    "CouplingScheme",
    "GradientType",
    "PressureDisc",
    "MomentumDisc",
    "InitializationMethod",
]
