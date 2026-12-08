"""Hicks–Henne airfoil shape parameterization.

Implements a controlled Hicks–Henne basis function parameterization for
airfoil shape optimization. Uses four initial design variables:
- Upper-surface bump amplitude at x/c = 0.20
- Upper-surface bump amplitude at x/c = 0.60
- Lower-surface bump amplitude at x/c = 0.20
- Lower-surface bump amplitude at x/c = 0.60

The bump function is:
    b_i(x) = sin³(π * x^[ln(0.5)/ln(x_i)])

This produces a localized perturbation with peak at x_i and zero at x=0,1.

All amplitudes are normalized by chord and bounded to [-0.003, +0.003].
"""

from __future__ import annotations

import math
import numpy as np
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from aeroforge.geometry.models import AirfoilGeometry


# Default Hicks-Henne bump locations (normalized chord)
DEFAULT_BUMP_LOCATIONS = {
    "upper_02": 0.20,
    "upper_06": 0.60,
    "lower_02": 0.20,
    "lower_06": 0.60,
}

# Default design variable bounds
DEFAULT_BOUNDS = (-0.003, 0.003)


@dataclass(frozen=True)
class HicksHenneParameterization:
    """Hicks–Henne parameterization configuration.

    Attributes:
        bump_locations: Dictionary mapping design variable names to x/c locations.
        bounds: Tuple of (lower, upper) amplitude bounds (normalized by chord).
        n_design_vars: Number of design variables (fixed to 4).
    """

    bump_locations: Dict[str, float] = field(default_factory=lambda: DEFAULT_BUMP_LOCATIONS.copy())
    bounds: Tuple[float, float] = DEFAULT_BOUNDS

    def __post_init__(self):
        # Validate bump locations are in (0, 1)
        for name, x in self.bump_locations.items():
            if not (0.0 < x < 1.0):
                raise ValueError(f"Bump location '{name}' = {x:.3f} must be in (0, 1)")
        # Validate bounds
        if self.bounds[0] >= self.bounds[1]:
            raise ValueError(f"Lower bound {self.bounds[0]} must be < upper bound {self.bounds[1]}")
        # Ensure exactly 4 design variables
        if len(self.bump_locations) != 4:
            raise ValueError(f"Expected 4 design variables, got {len(self.bump_locations)}")

    @property
    def design_var_names(self) -> List[str]:
        """Ordered list of design variable names."""
        return ["upper_02", "upper_06", "lower_02", "lower_06"]

    @property
    def n_design_vars(self) -> int:
        return 4

    def get_bounds_array(self) -> Tuple[np.ndarray, np.ndarray]:
        """Return lower and upper bounds as numpy arrays."""
        lower = np.full(self.n_design_vars, self.bounds[0], dtype=float)
        upper = np.full(self.n_design_vars, self.bounds[1], dtype=float)
        return lower, upper


def hicks_henne_bump(x: np.ndarray, x_peak: float) -> np.ndarray:
    """Compute the Hicks–Henne bump function at a single peak location.

    The bump function is:
        b(x) = sin³(π * x^[ln(0.5)/ln(x_peak)])

    This function:
    - Is zero at x = 0 and x = 1
    - Peaks at x = x_peak with value 1.0
    - Is positive everywhere in (0, 1)

    Parameters
    ----------
    x : np.ndarray
        Normalized chord positions (0 ≤ x ≤ 1).
    x_peak : float
        Peak location in (0, 1).

    Returns
    -------
    np.ndarray
        Bump function values at each x.
    """
    if not (0.0 < x_peak < 1.0):
        raise ValueError(f"Bump peak x_peak={x_peak:.3f} must be in (0, 1)")

    # Exponent: ln(0.5)/ln(x_peak) ensures bump is 0.5 at x = sqrt(0.5) * x_peak?
    # Actually: the classic Hicks-Henne function uses exponent = ln(0.5)/ln(x_peak)
    # so that at x = x_peak, x^exp = 0.5, sin(π*0.5) = 1, so b = 1
    exponent = math.log(0.5) / math.log(x_peak)

    # Compute x^exponent, handling x=0 and x=1 edge cases
    x = np.asarray(x, dtype=float)
    x_pow = np.zeros_like(x)
    mask = (x > 0) & (x < 1)
    x_pow[mask] = x[mask] ** exponent
    x_pow[x >= 1.0] = 1.0  # limit as x->1

    # sin³(π * x^exponent)
    bump = np.sin(math.pi * x_pow) ** 3

    # Enforce zero at endpoints
    bump[x <= 0] = 0.0
    bump[x >= 1.0] = 0.0

    return bump


def apply_design_variables(
    baseline_geometry: AirfoilGeometry,
    design_variables: np.ndarray,
    parameterization: Optional[HicksHenneParameterization] = None,
) -> AirfoilGeometry:
    """Apply Hicks–Henne design variables to a baseline airfoil geometry.

    Parameters
    ----------
    baseline_geometry : AirfoilGeometry
        Baseline airfoil to perturb.
    design_variables : np.ndarray
        Array of 4 design variable amplitudes: [upper_02, upper_06, lower_02, lower_06].
    parameterization : HicksHenneParameterization, optional
        Parameterization configuration. Uses defaults if None.

    Returns
    -------
    AirfoilGeometry
        Perturbed airfoil geometry with same chord and structure.
    """
    if parameterization is None:
        parameterization = HicksHenneParameterization()

    dv = np.asarray(design_variables, dtype=float)
    if dv.shape != (4,):
        raise ValueError(f"Expected 4 design variables, got shape {dv.shape}")

    # Get baseline coordinates
    x_upper = baseline_geometry.x_upper.copy()
    y_upper = baseline_geometry.y_upper.copy()
    x_lower = baseline_geometry.x_lower.copy()
    y_lower = baseline_geometry.y_lower.copy()

    # Normalize x to [0, 1] chord
    x_u_norm = x_upper / baseline_geometry.chord_m
    x_l_norm = x_lower / baseline_geometry.chord_m

    # Apply bumps
    bump_locations = parameterization.bump_locations
    bump_names = parameterization.design_var_names

    # Upper surface
    for i, name in enumerate(bump_names[:2]):  # upper_02, upper_06
        amp = dv[i]
        x_peak = bump_locations[name]
        bump = hicks_henne_bump(x_u_norm, x_peak)
        y_upper += amp * baseline_geometry.chord_m * bump

    # Lower surface
    for i, name in enumerate(bump_names[2:]):  # lower_02, lower_06
        amp = dv[i + 2]
        x_peak = bump_locations[name]
        bump = hicks_henne_bump(x_l_norm, x_peak)
        y_lower += amp * baseline_geometry.chord_m * bump

    # Create new geometry with same metadata
    new_geom = AirfoilGeometry(
        name=f"{baseline_geometry.name}_opt",
        x_lower=x_lower,
        y_lower=y_lower,
        x_upper=x_upper,
        y_upper=y_upper,
        chord=baseline_geometry.chord_m,
        source="hicks_henne_optimization",
        method="hicks_henne_bump_superposition",
        metadata={
            **baseline_geometry.metadata,
            "baseline_name": baseline_geometry.name,
            "design_variables": dv.tolist(),
            "parameterization": "hicks_henne",
            "bump_locations": bump_locations,
        }
    )

    return new_geom


def reconstruct_baseline_geometry(
    baseline_name: str = "tmr_naca0012",
    n_points: int = 160,
) -> AirfoilGeometry:
    """Reconstruct the canonical Phase 5 baseline geometry.

    Uses the TMR NACA 0012 sharp-TE geometry with 160 points per surface.

    Parameters
    ----------
    baseline_name : str
        Either "tmr_naca0012" or "naca0012".
    n_points : int
        Number of points per surface (cosine clustering).

    Returns
    -------
    AirfoilGeometry
        Baseline airfoil geometry.
    """
    if baseline_name == "tmr_naca0012":
        # Import from case_run to ensure exact match
        from aeroforge.cfd.su2.case_run import tmr_naca0012_surface
        x_surf, y_surf = tmr_naca0012_surface(n_points)

        # Split into upper/lower (surface is CCW from TE lower -> LE -> upper -> TE)
        # x_surf goes: TE_lower (1.0) -> LE (0.0) -> TE_upper (1.0)
        # Find the LE index (minimum x)
        le_idx = np.argmin(x_surf)

        x_lower = x_surf[:le_idx + 1][::-1]  # LE -> TE_lower
        y_lower = y_surf[:le_idx + 1][::-1]

        x_upper = x_surf[le_idx:]  # LE -> TE_upper
        y_upper = y_surf[le_idx:]

        return AirfoilGeometry(
            name="TMR NACA 0012",
            x_lower=x_lower,
            y_lower=y_lower,
            x_upper=x_upper,
            y_upper=y_upper,
            chord=1.0,
            source="tmr_naca0012_surface",
            method="tmr_sharp_te",
            metadata={
                "naca_designation": "0012",
                "geometry_type": "tmr_sharp_te",
                "n_surface_points": n_points,
            }
        )

    elif baseline_name == "naca0012":
        from aeroforge.geometry.naca4 import naca4_coordinates
        return naca4_coordinates("0012", num_points=n_points, chord=1.0, spacing="cosine")

    else:
        raise ValueError(f"Unknown baseline geometry: {baseline_name}")


def compute_geometry_hash(geometry: AirfoilGeometry) -> str:
    """Compute a deterministic hash of the airfoil geometry.

    Hashes the coordinate arrays to detect geometry changes.
    """
    import hashlib
    hasher = hashlib.sha256()
    # Hash all coordinate arrays in a fixed order
    for arr in [geometry.x_upper, geometry.y_upper, geometry.x_lower, geometry.y_lower]:
        hasher.update(arr.tobytes())
    hasher.update(str(geometry.chord_m).encode())
    return hasher.hexdigest()


__all__ = [
    "HicksHenneParameterization",
    "hicks_henne_bump",
    "apply_design_variables",
    "reconstruct_baseline_geometry",
    "compute_geometry_hash",
    "DEFAULT_BUMP_LOCATIONS",
    "DEFAULT_BOUNDS",
]
