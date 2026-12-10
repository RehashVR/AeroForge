"""Meshing engine configuration.

Defines the configuration and constants for the AeroForge mesh generation
workflow, including domain dimensions, mesh parameters, and boundary layer
settings.
"""

from pydantic import BaseModel, Field, field_validator
from typing import Literal


class MeshConfiguration(BaseModel):
    """Configuration for 2D mesh generation.

    Holds all tunable parameters for the meshing workflow, from domain size
    to boundary-layer resolution. All values use SI units internally.

    Attributes
    ----------
    chord : float
        Airfoil chord length in metres (default: 1.0).
    alpha_deg : float
        Angle of attack in degrees (default: 0.0).
    farfield_height : float
        Height of the farfield boundary above the airfoil in metres
        (default: 10.0 * chord).
    farfield_length : float
        Length of the farfield boundary upstream/downstream in metres
        (default: 20.0 * chord).
    airfoil_wall_group : str
        Name of the physical group for the airfoil surface (default:
        ``"airfoil_wall"``).
    inlet_group : str
        Name of the physical group for the inflow boundary (default:
        ``"inlet"``).
    outlet_group : str
        Name of the physical group for the outflow boundary (default:
        ``"outlet"``).
    farfield_upper_group : str
        Name of the physical group for the farfield upper boundary
        (default: ``"farfield_upper"``).
    farfield_lower_group : str
        Name of the physical group for the farfield lower boundary
        (default: ``"farfield_lower"``).
    fluid_group : str
        Name of the physical group for the fluid domain (default: ``"fluid"``).
    boundary_layer_thickness : float
        Total boundary-layer thickness in metres, as a fraction of chord
        (default: 0.01 * chord, i.e. 1% chord).
    boundary_layer_layers : int
        Number of boundary-layer prism layers (default: 5).
    boundary_layer growth_rate : float
        Geometric growth factor between successive prism layers (default:
        1.2).
    mesh_size_min : float
        Minimum mesh size in metres (default: 0.001 * chord).
    mesh_size_max : float
        Maximum mesh size in metres (default: 0.5 * chord).
    mesh_size_field : Literal["uniform", "graded", "geometric"]
        Mesh size field distribution (default: ``"graded"``).
    """

    chord: float = Field(default=1.0, ge=0.0, description="Airfoil chord in metres")
    alpha_deg: float = Field(default=0.0, ge=-180.0, le=180.0, description="Angle of attack in degrees")
    farfield_height: float = Field(
        default=10.0, ge=0.0, description="Farfield height in metres"
    )
    farfield_length: float = Field(
        default=20.0, ge=0.0, description="Farfield length in metres"
    )
    airfoil_wall_group: str = Field(
        default="airfoil_wall", description="Airfoil wall physical group name"
    )
    inlet_group: str = Field(
        default="inlet", description="Inlet physical group name"
    )
    outlet_group: str = Field(
        default="outlet", description="Outlet physical group name"
    )
    farfield_upper_group: str = Field(
        default="farfield_upper", description="Farfield upper physical group name"
    )
    farfield_lower_group: str = Field(
        default="farfield_lower", description="Farfield lower physical group name"
    )
    fluid_group: str = Field(
        default="fluid", description="Fluid domain physical group name"
    )
    boundary_layer_thickness: float = Field(
        default=0.01, ge=0.0, description="Boundary layer thickness (fraction of chord)"
    )
    boundary_layer_layers: int = Field(
        default=5, ge=1, le=20, description="Number of prism layers"
    )
    boundary_layer_growth_rate: float = Field(
        default=1.2, ge=1.0, le=2.0, description="Growth factor between layers"
    )
    mesh_size_min: float = Field(
        default=0.001, ge=0.0, description="Minimum mesh size in metres"
    )
    mesh_size_max: float = Field(
        default=0.5, ge=0.0, description="Maximum mesh size in metres"
    )
    mesh_size_field: Literal["uniform", "graded", "geometric"] = Field(
        default="graded", description="Mesh size field distribution"
    )

    @field_validator("farfield_height")
    def farfield_height_must_be_larger_than_thickness(cls, v, info):  # noqa: N805
        """Ensure farfield height exceeds boundary-layer thickness."""
        thickness = info.data.get("boundary_layer_thickness", 0.01) if info.data else 0.01
        if v <= thickness * 2:
            raise ValueError(
                f"farfield_height ({v}) must be at least twice the boundary-layer thickness ({thickness})"
            )
        return v

    @field_validator("farfield_length")
    def farfield_length_must_be_positive(cls, v):  # noqa: N805
        """Ensure farfield length is positive."""
        if v <= 0:
            raise ValueError("farfield_length must be positive")
        return v

    model_config = {"protected_namespaces": ()}


class DomainConfiguration(MeshConfiguration):
    """Domain layout configuration inherited from MeshConfiguration.

    Defines how the computational domain is arranged around the airfoil,
    including padding, padding type, and farfield shape.
    """

    padding_type: Literal["uniform", "padding"] = Field(
        default="uniform", description="Type of domain padding"
    )
    padding_size: float = Field(
        default=5.0, ge=0.0, description="Padding size in metres"
    )


class BoundaryLayerConfiguration(MeshConfiguration):
    """Boundary-layer specific configuration.

    Holds parameters specific to prism layer generation near the
    airfoil surface, including growth rate, number of layers, and
    viscous spacings.
    """

    @field_validator("boundary_layer_growth_rate")
    def growth_rate_reasonable(cls, v):  # noqa: N805
        """Validate growth rate is in a reasonable range for prism layers."""
        if v < 1.05 or v > 1.4:
            raise ValueError("growth_rate should typically be between 1.05 and 1.4 for prism layers")
        return v


__all__ = [
    "MeshConfiguration",
    "DomainConfiguration",
    "BoundaryLayerConfiguration",
]