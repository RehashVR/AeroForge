"""RANS-quality mesh profile for wall-resolved k-omega SST simulations.

This module computes the near-wall spacing required for a wall-resolved
SST simulation from the physical freestream conditions and drives the
existing Gmsh boundary-layer meshing backend with a documented
three-level refinement strategy (coarse / medium / fine).

Physics
-------
The friction velocity is estimated from a flat-plate turbulent
skin-friction correlation evaluated at the reference chord Reynolds
number (Schlichting, "Boundary-Layer Theory", 8th ed.):

    Cf = 0.455 / [ln²(0.06 Re_c)]            (Prandtl-Schlichting, Re > 1e4)

    tau_w   = 0.5 * rho * V² * Cf
    u_tau   = sqrt(tau_w / rho)
    y_first = y+_target * mu / (rho * u_tau)

The first-cell-centre distance is half the first-layer thickness
(centre of a wall-adjacent cell of height ``y_first``).

Layer growth uses a geometric strategy with a target total inflation
height expressed as a fraction of the local boundary-layer thickness
estimate ``delta99 = 0.37 x / Re_x^(1/5)`` evaluated at the trailing
edge (x = chord), so that the inflation stack covers most of the
boundary layer at the trailing edge while keeping the first cell at
the y+ target.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from aeroforge.meshing.config import MeshConfiguration, BoundaryLayerConfiguration


# ---------------------------------------------------------------------------
# Physical condition dataclass
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FlowConditions:
    """Freestream conditions for the reference RANS case (SI units)."""

    chord: float = 1.0                # m
    velocity: float = 30.0            # m/s
    density: float = 1.225            # kg/m^3
    dynamic_viscosity: float = 1.7894e-5  # Pa s
    temperature: float = 288.15       # K
    alpha_deg: float = 2.0            # degrees

    @property
    def reynolds_number(self) -> float:
        """Chord Reynolds number rho * V * c / mu."""
        return self.density * self.velocity * self.chord / self.dynamic_viscosity

    @property
    def dynamic_pressure(self) -> float:
        """Freestream dynamic pressure 0.5 rho V^2 [Pa]."""
        return 0.5 * self.density * self.velocity ** 2

    @property
    def mach_number(self) -> float:
        """Mach number using ideal-gas speed of sound at T."""
        gamma = 1.4
        r_air = 287.058
        a = math.sqrt(gamma * r_air * self.temperature)
        return self.velocity / a


# ---------------------------------------------------------------------------
# First-cell / layer sizing
# ---------------------------------------------------------------------------

def flat_plate_skin_friction(reynolds: float) -> float:
    """Turbulent flat-plate skin-friction coefficient (Prandtl-Schlichting).

    Cf = 0.455 / ln^2(0.06 Re), valid for Re > 1e4, fully turbulent.
    """
    if reynolds <= 1e4:
        raise ValueError(f"Correlation invalid for Re={reynolds:.3g} <= 1e4")
    return 0.455 / math.log(0.06 * reynolds) ** 2


def friction_velocity(cond: FlowConditions, cf: Optional[float] = None) -> float:
    """Friction velocity u_tau = sqrt(tau_w / rho) [m/s]."""
    if cf is None:
        cf = flat_plate_skin_friction(cond.reynolds_number)
    tau_w = cond.dynamic_pressure * cf
    return math.sqrt(tau_w / cond.density)


def first_cell_height(cond: FlowConditions, y_plus_target: float = 1.0,
                      cf: Optional[float] = None) -> float:
    """First-cell (first-layer) height [m] for the requested centre y+.

    Convention: ``y_plus_target`` is the y+ evaluated at the *centre* of
    the wall-adjacent cell, i.e. at half the first-layer height.  The
    first-layer height is therefore

        h1 = 2 * y+_target * mu / (rho * u_tau)

    SU2 reports ``Y_Plus`` at the wall-adjacent cell centre, so this
    convention matches the solver output directly.
    """
    u_tau = friction_velocity(cond, cf)
    return 2.0 * y_plus_target * cond.dynamic_viscosity / (cond.density * u_tau)


def boundary_layer_thickness_te(cond: FlowConditions) -> float:
    """Turbulent boundary-layer thickness at the trailing edge [m].

    delta99 = 0.37 x / Re_x^(1/5), evaluated at x = chord.
    """
    re_x = cond.density * cond.velocity * cond.chord / cond.dynamic_viscosity
    return 0.37 * cond.chord / re_x ** 0.2


@dataclass
class RANSLayerSpec:
    """Boundary-layer inflation specification derived from flow conditions."""

    first_layer_height: float      # m
    n_layers: int
    growth_rate: float
    total_thickness: float         # m
    y_plus_target: float
    skin_friction: float           # flat-plate estimate used
    friction_velocity: float       # m/s
    estimated_first_y_plus: float  # achieved y+ at the first cell centre

    def summary(self) -> Dict[str, float]:
        """Dictionary summary for reports/manifests."""
        return {
            "first_layer_height_m": self.first_layer_height,
            "n_layers": self.n_layers,
            "growth_rate": self.growth_rate,
            "total_thickness_m": self.total_thickness,
            "y_plus_target": self.y_plus_target,
            "cf_flat_plate": self.skin_friction,
            "u_tau_ms": self.friction_velocity,
            "first_cell_centre_y_plus": self.estimated_first_y_plus,
        }


def design_inflation(cond: FlowConditions,
                     y_plus_target: float = 1.0,
                     n_layers: int = 25,
                     growth_rate: float = 1.2,
                     bl_coverage: float = 0.7) -> RANSLayerSpec:
    """Design a geometric inflation stack for a wall-resolved SST mesh.

    Parameters
    ----------
    cond
        Freestream conditions.
    y_plus_target
        Target y+ for the first cell centre (default 1.0).
    n_layers
        Number of inflation layers (default 25).
    growth_rate
        Geometric growth ratio between layers (default 1.2).
    bl_coverage
        Fraction of the trailing-edge boundary-layer thickness the
        inflation stack should span (default 0.7). The growth rate is
        solved so the geometric sum of the layer heights matches
        ``bl_coverage * delta99(TE)`` while the first layer stays at the
        y+ target. If the required growth rate falls outside
        [1.05, 1.35], it is clamped and the achieved thickness reported.

    Returns
    -------
    RANSLayerSpec
        Fully resolved inflation specification.
    """
    cf = flat_plate_skin_friction(cond.reynolds_number)
    u_tau = friction_velocity(cond, cf)
    h1 = first_cell_height(cond, y_plus_target, cf)

    target_total = bl_coverage * boundary_layer_thickness_te(cond)

    # Geometric sum: total = h1 * (g^n - 1) / (g - 1).  Solve g by bisection.
    def total_for(g: float) -> float:
        return h1 * (g ** n_layers - 1.0) / (g - 1.0)

    lo, hi = 1.02, 1.60
    if total_for(lo) > target_total:
        growth = lo
    elif total_for(hi) < target_total:
        growth = hi
    else:
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if total_for(mid) < target_total:
                lo = mid
            else:
                hi = mid
        growth = 0.5 * (lo + hi)

    growth = max(1.05, min(1.35, growth))
    total = total_for(growth)

    # y+ achieved at the first cell *centre* (half the first-layer height).
    first_centre = 0.5 * h1
    y_plus_first = cond.density * u_tau * first_centre / cond.dynamic_viscosity

    return RANSLayerSpec(
        first_layer_height=h1,
        n_layers=n_layers,
        growth_rate=growth,
        total_thickness=total,
        y_plus_target=y_plus_target,
        skin_friction=cf,
        friction_velocity=u_tau,
        estimated_first_y_plus=y_plus_first,
    )


# ---------------------------------------------------------------------------
# Three-level refinement strategy
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class MeshLevel:
    """One level of the three-level grid-independence study."""

    name: str                    # "coarse" | "medium" | "fine"
    surface_spacing: float       # airfoil surface node spacing [m]
    farfield_spacing: float      # farfield boundary spacing [m]
    growth_refine: float         # factor applied to spacing per level
    layer_spec: RANSLayerSpec
    mesh_size_min: float
    mesh_size_max: float


def build_mesh_levels(cond: FlowConditions,
                      y_plus_target: float = 1.0,
                      n_layers: int = 25) -> List[MeshLevel]:
    """Create the coarse/medium/fine mesh levels with comparable y+.

    Refinement strategy: surface and farfield spacing shrink by a factor
    ~1.4 per level while the wall-normal inflation specification (first
    cell height at the y+ target, same layer count and growth) is held
    fixed so that wall y+ remains comparable across levels, as required
    for a meaningful Richardson/GCI study.
    """
    layer = design_inflation(cond, y_plus_target=y_plus_target, n_layers=n_layers)

    levels = []
    # Base (medium) surface spacing: ~200 points around the airfoil
    base_surface = cond.chord / 100.0
    base_farfield = 0.5 * cond.chord

    for name, factor, fr_factor in (
        ("coarse", 1.4, 1.4),
        ("medium", 1.0, 1.0),
        ("fine", 1.0 / 1.4, 1.0 / 1.4),
    ):
        levels.append(MeshLevel(
            name=name,
            surface_spacing=base_surface * factor,
            farfield_spacing=base_farfield * fr_factor,
            growth_refine=factor,
            layer_spec=layer,
            mesh_size_min=max(layer.first_layer_height * 0.5, 1e-6),
            mesh_size_max=0.5 * cond.chord * factor,
        ))
    return levels


def mesh_config_for_level(cond: FlowConditions, level: MeshLevel,
                          farfield_height: float = 10.0,
                          farfield_length: float = 20.0) -> MeshConfiguration:
    """Build a MeshConfiguration for one study level.

    The farfield extent is a parameter so the same helper serves the
    domain-sensitivity study (Section 7).  ``boundary_layer_thickness``
    is expressed as a *fraction of chord*, matching the existing
    MeshConfiguration convention.
    """
    layer = level.layer_spec
    return MeshConfiguration(
        chord=cond.chord,
        alpha_deg=cond.alpha_deg,
        farfield_height=farfield_height,
        farfield_length=farfield_length,
        boundary_layer_thickness=layer.total_thickness / cond.chord,
        boundary_layer_layers=layer.n_layers,
        boundary_layer_growth_rate=round(layer.growth_rate, 4),
        mesh_size_min=level.mesh_size_min,
        mesh_size_max=level.mesh_size_max,
        mesh_size_field="graded",
    )


def bl_config_for_level(cond: FlowConditions, level: MeshLevel) -> BoundaryLayerConfiguration:
    """BoundaryLayerConfiguration matching a study level (thickness as chord fraction)."""
    layer = level.layer_spec
    return BoundaryLayerConfiguration(
        chord=cond.chord,
        boundary_layer_thickness=layer.total_thickness / cond.chord,
        boundary_layer_layers=layer.n_layers,
        boundary_layer_growth_rate=round(layer.growth_rate, 4),
        mesh_size_min=level.mesh_size_min,
        mesh_size_max=level.mesh_size_max,
    )


__all__ = [
    "FlowConditions",
    "RANSLayerSpec",
    "flat_plate_skin_friction",
    "friction_velocity",
    "first_cell_height",
    "boundary_layer_thickness_te",
    "design_inflation",
    "build_mesh_levels",
    "mesh_config_for_level",
    "bl_config_for_level",
    "MeshLevel",
]
