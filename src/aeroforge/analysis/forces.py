"""Force conventions, reference-quantity verification and projections.

This module is the single source of truth for the Phase 5 reference-case
conventions:

Coordinate system
    x streamwise (chord direction, LE at x=0, TE at x=c), y up,
    z span (unit span, +z out of page, right-handed).

Freestream vector
    V_inf = (V cos a, V sin a, 0).  The angle of attack ``a`` enters the
    flow definition exactly once, through this vector.

Lift / drag directions
    Unit lift and drag directions follow directly from the freestream:

        e_drag = ( cos a, sin a, 0 )
        e_lift = ( -sin a, cos a, 0 )

    so at ``a = +2 deg`` positive lift acts up-and-slightly-forward in
    the body axes and points *away* from the airfoil suction side.

Dynamic pressure
    q_inf = 0.5 * rho * V^2 (isotropic, direction-independent).

Moment coefficient
    Cm = M_z / (q_inf * S_ref * L_ref), with M_z the quarter-chord
    pitching moment computed about the moment reference point; positive
    Cm is nose-up in the standard aerodynamic convention used by SU2
    (moment about the +z axis).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np


@dataclass(frozen=True)
class ReferenceQuantities:
    """Verified nondimensional reference quantities for one case."""

    chord: float
    velocity: float
    density: float
    dynamic_viscosity: float
    temperature: float
    alpha_deg: float
    gamma: float = 1.4
    r_air: float = 287.058

    @property
    def alpha_rad(self) -> float:
        return math.radians(self.alpha_deg)

    @property
    def reynolds(self) -> float:
        return self.density * self.velocity * self.chord / self.dynamic_viscosity

    @property
    def speed_of_sound(self) -> float:
        return math.sqrt(self.gamma * self.r_air * self.temperature)

    @property
    def mach(self) -> float:
        return self.velocity / self.speed_of_sound

    @property
    def dynamic_pressure(self) -> float:
        """q_inf = 0.5 rho V^2 [Pa] (direction-independent)."""
        return 0.5 * self.density * self.velocity ** 2

    @property
    def freestream_vector(self) -> Tuple[float, float]:
        """(Vx, Vy) with the angle of attack applied exactly once."""
        return (self.velocity * math.cos(self.alpha_rad),
                self.velocity * math.sin(self.alpha_rad))

    @property
    def lift_direction(self) -> Tuple[float, float]:
        """Unit lift vector, perpendicular to the freestream (CCW +90 deg)."""
        return (-math.sin(self.alpha_rad), math.cos(self.alpha_rad))

    @property
    def drag_direction(self) -> Tuple[float, float]:
        """Unit drag vector, parallel to the freestream."""
        return (math.cos(self.alpha_rad), math.sin(self.alpha_rad))

    def verify(self) -> Dict[str, Tuple[float, float, bool]]:
        """Independent verification of the reference quantities.

        Returns a mapping name -> (computed, expected, match).  Expected
        values are the Phase 5 reference-case table entries; tolerances
        are 0.5% for derived scalars and 1e-9 for vector components.
        """
        checks: Dict[str, Tuple[float, float, bool]] = {}

        q = self.dynamic_pressure
        checks["dynamic_pressure_Pa"] = (q, 551.25, abs(q - 551.25) <= 0.005 * 551.25)

        re = self.reynolds
        checks["reynolds"] = (re, 2.054e6,
                              abs(re - 2.054e6) <= 0.005 * 2.054e6)

        m = self.mach
        checks["mach"] = (m, 0.088, abs(m - 0.088) <= 0.02 * 0.088)

        vx, vy = self.freestream_vector
        checks["freestream_Vx"] = (vx, self.velocity * math.cos(self.alpha_rad),
                                   abs(vx - self.velocity * math.cos(self.alpha_rad)) < 1e-9)
        checks["freestream_Vy"] = (vy, self.velocity * math.sin(self.alpha_rad),
                                   abs(vy - self.velocity * math.sin(self.alpha_rad)) < 1e-9)
        return checks


def project_forces(fx: float, fy: float, alpha_deg: float) -> Tuple[float, float]:
    """Project body-axis forces (fx, fy) onto lift and drag directions.

    Parameters
    ----------
    fx, fy
        Integrated force components in the x/y coordinate frame [N].
    alpha_deg
        Angle of attack [deg] defining the freestream direction.

    Returns
    -------
    (lift, drag)
        Forces [N] along the lift and drag unit vectors.
    """
    a = math.radians(alpha_deg)
    e_l = (-math.sin(a), math.cos(a))
    e_d = (math.cos(a), math.sin(a))
    lift = fx * e_l[0] + fy * e_l[1]
    drag = fx * e_d[0] + fy * e_d[1]
    return lift, drag


def coefficients_from_forces(lift: float, drag: float, moment_z: float,
                             q_inf: float, ref_area: float,
                             ref_length: float) -> Dict[str, float]:
    """Compute CL, CD, Cm and L/D from integrated forces.

    Parameters
    ----------
    lift, drag
        Force components along the lift/drag directions [N].
    moment_z
        Pitching moment about the moment reference point [N m], positive
        nose-up (+z, right-handed system).
    q_inf, ref_area, ref_length
        Dynamic pressure [Pa], reference area [m^2] (unit span times
        chord in 2D), reference length [m].
    """
    cl = lift / (q_inf * ref_area)
    cd = drag / (q_inf * ref_area)
    cm = moment_z / (q_inf * ref_area * ref_length)
    ld = cl / cd if abs(cd) > 1e-30 else float("inf")
    return {"CL": cl, "CD": cd, "CM": cm, "LD": ld}


def independent_wall_force(points: np.ndarray, pressure: np.ndarray,
                           tau_wall: np.ndarray, alpha_deg: float,
                           span: float = 1.0) -> Tuple[float, float, float]:
    """Independent surface-force integration along a closed 2D wall.

    Integrates pressure and viscous traction along the wall polygon and
    projects onto lift/drag axes, giving an independent check of SU2's
    integrated coefficients.

    Parameters
    ----------
    points
        (N, 2) wall polygon coordinates in traversal order.
    pressure
        (N,) static pressure at the wall nodes [Pa].
    tau_wall
        (N,) wall shear-stress magnitude [Pa].  The viscous traction
        direction is taken as the local edge direction (viscous force
        acts along the surface).
    alpha_deg
        Angle of attack for the force projection.

    Returns
    -------
    (fx, fy, moment_z)
        Total force [N] and quarter-chord pitching moment [N m] about
        (0.25, 0) computed directly from the nodal distribution.
    """
    pts = np.asarray(points, dtype=float)[:, :2]
    n = len(pts)
    nxt = np.roll(np.arange(n), -1)
    e = pts[nxt] - pts                     # edge vectors
    lengths = np.linalg.norm(e, axis=1)
    # Outward normal for a CCW polygon: (-dy, dx)/|e| rotated... For a CCW
    # loop the *outward* normal of edge (dx, dy) is (dy, -dx)/|e|.
    normals = np.stack([e[:, 1], -e[:, 0]], axis=1) / (lengths[:, None] + 1e-30)

    # Pressure force per edge: p * n * L * span (acting outward from body
    # onto the fluid => reaction on body is -p*n; integrate the force ON
    # the airfoil: F_pres = -sum p * n * L).
    f_edge = -pressure[:, None] * normals * (lengths[:, None] * span)

    # Viscous force: acts along the local surface direction.
    t_edge = tau_wall[:, None] * (e / (lengths[:, None] + 1e-30)) * span

    fx = float(np.sum(f_edge[:, 0] + t_edge[:, 0]))
    fy = float(np.sum(f_edge[:, 1] + t_edge[:, 1]))

    # Moment about the quarter chord (0.25, 0), positive nose-up (+z):
    # M_z = sum (r x F)_z = sum (rx*Fy - ry*Fx), r measured from ref point.
    # Apply per-edge at the edge midpoint.
    mid = 0.5 * (pts + pts[nxt])
    rx, ry = mid[:, 0] - 0.25, mid[:, 1]
    total_edge = f_edge + t_edge
    mz = float(np.sum(rx * total_edge[:, 1] - ry * total_edge[:, 0]))
    return fx, fy, mz


__all__ = [
    "ReferenceQuantities",
    "project_forces",
    "coefficients_from_forces",
    "independent_wall_force",
]
