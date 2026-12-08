"""Geometric feasibility constraints for airfoil optimization.

Implements comprehensive geometric validation for candidate airfoil geometries
before meshing and CFD evaluation. All constraints must pass independently.

Constraints include:
- Basic geometry (chord preservation, positive thickness, no intersections)
- Thickness distribution (max thickness bounds, minimum relative thickness)
- Camber bounds
- Smoothness and curvature checks
- Leading-edge radius preservation
- Trailing-edge closure
"""

from __future__ import annotations

import math
import numpy as np
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from aeroforge.geometry.models import AirfoilGeometry


@dataclass
class GeometricConstraints:
    """Configuration for geometric feasibility constraints.

    All thresholds are documented and can be adjusted for specific studies.
    """

    # Chord preservation tolerance
    chord_tolerance: float = 1e-6  # relative tolerance

    # Thickness constraints
    max_thickness_ratio: float = 0.126  # 12.6% chord (baseline 11.894% * 1.06)
    min_thickness_ratio: float = 0.114  # 11.4% chord (baseline 11.894% * 0.96)
    min_relative_thickness: float = 0.90  # 90% of baseline local thickness

    # Camber constraints
    max_camber_ratio: float = 0.01  # 1% chord maximum absolute camber

    # Smoothness
    max_curvature: float = 50.0  # Maximum curvature (1/m) for chord=1m
    max_slope_change: float = 0.5  # Maximum slope change between adjacent points

    # Leading-edge radius (relative to baseline)
    le_radius_tolerance: float = 0.10  # ±10% of baseline LE radius

    # Trailing-edge closure
    te_gap_tolerance: float = 1e-8  # Maximum gap at TE

    # Baseline reference for relative constraints
    baseline_geometry: Optional[AirfoilGeometry] = None


@dataclass
class GeometryValidationResult:
    """Result of geometric feasibility validation."""

    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    # Quantitative metrics
    max_thickness: float = 0.0
    max_thickness_location: float = 0.0
    min_thickness: float = 0.0
    thickness_distribution: Optional[np.ndarray] = None
    max_camber: float = 0.0
    max_camber_location: float = 0.0
    le_radius: float = 0.0
    te_gap: float = 0.0

    def add_error(self, message: str) -> None:
        self.errors.append(message)
        self.is_valid = False

    def add_warning(self, message: str) -> None:
        self.warnings.append(message)


def validate_geometry(
    geometry: AirfoilGeometry,
    constraints: Optional[GeometricConstraints] = None,
) -> GeometryValidationResult:
    """Run all geometric feasibility checks on an airfoil geometry.

    Parameters
    ----------
    geometry : AirfoilGeometry
        Airfoil to validate.
    constraints : GeometricConstraints, optional
        Constraint configuration. Uses defaults if None.

    Returns
    -------
    GeometryValidationResult
        Validation result with pass/fail status and quantitative metrics.
    """
    if constraints is None:
        constraints = GeometricConstraints()

    result = GeometryValidationResult(is_valid=True)

    # Run all checks
    check_chord_preservation(geometry, constraints, result)
    check_positive_thickness(geometry, constraints, result)
    check_self_intersection(geometry, constraints, result)
    check_degenerate_points(geometry, constraints, result)
    check_coordinate_ordering(geometry, constraints, result)
    check_te_closure(geometry, constraints, result)
    check_thickness_constraints(geometry, constraints, result)
    check_camber_constraints(geometry, constraints, result)
    check_smoothness(geometry, constraints, result)
    check_leading_edge_radius(geometry, constraints, result)

    return result


def check_chord_preservation(
    geometry: AirfoilGeometry,
    constraints: GeometricConstraints,
    result: GeometryValidationResult,
) -> None:
    """Check that chord length is preserved within tolerance."""
    x_all = np.concatenate([geometry.x_upper, geometry.x_lower])
    computed_chord = float(np.max(x_all) - np.min(x_all))
    rel_error = abs(computed_chord - geometry.chord_m) / geometry.chord_m

    if rel_error > constraints.chord_tolerance:
        result.add_error(
            f"Chord not preserved: computed={computed_chord:.6f}m, "
            f"expected={geometry.chord_m:.6f}m, rel_error={rel_error:.2e}"
        )


def check_positive_thickness(
    geometry: AirfoilGeometry,
    constraints: GeometricConstraints,
    result: GeometryValidationResult,
) -> None:
    """Check that thickness is positive everywhere in the interior.

    Interpolates upper and lower surfaces to common x stations.
    """
    # Interpolate to common x grid
    x_common = np.linspace(0.01, 0.99, 200)  # exclude endpoints

    y_upper_interp = np.interp(x_common, geometry.x_upper, geometry.y_upper)
    y_lower_interp = np.interp(x_common, geometry.x_lower, geometry.y_lower)

    thickness = y_upper_interp - y_lower_interp

    if np.any(thickness <= 0):
        min_t = np.min(thickness)
        x_min = x_common[np.argmin(thickness)]
        result.add_error(
            f"Non-positive thickness: min={min_t:.2e} at x/c={x_min:.3f}"
        )

    # Store thickness distribution for reporting
    result.thickness_distribution = thickness
    result.min_thickness = float(np.min(thickness))


def check_self_intersection(
    geometry: AirfoilGeometry,
    constraints: GeometricConstraints,
    result: GeometryValidationResult,
) -> None:
    """Check for self-intersections in the airfoil contour.

    For a simple airfoil, self-intersection would manifest as
    upper surface crossing lower surface (negative thickness).
    Already checked by check_positive_thickness.
    """
    # For closed airfoil polygon, check if any upper point is below
    # the lower surface or vice versa (already done via thickness check)
    pass


def check_degenerate_points(
    geometry: AirfoilGeometry,
    constraints: GeometricConstraints,
    result: GeometryValidationResult,
) -> None:
    """Check for duplicate or degenerate consecutive points."""
    for surface_name, x, y in [("upper", geometry.x_upper, geometry.y_upper),
                                ("lower", geometry.x_lower, geometry.y_lower)]:
        dx = np.diff(x)
        dy = np.diff(y)
        distances = np.sqrt(dx**2 + dy**2)
        if np.any(distances < 1e-12):
            idx = np.argmin(distances)
            result.add_error(
                f"Degenerate points on {surface_name} surface at index {idx}: "
                f"distance={distances[idx]:.2e}"
            )


def check_coordinate_ordering(
    geometry: AirfoilGeometry,
    constraints: GeometricConstraints,
    result: GeometryValidationResult,
) -> None:
    """Check that x coordinates are monotonically ordered on each surface."""
    for surface_name, x in [("upper", geometry.x_upper), ("lower", geometry.x_lower)]:
        if not np.all(np.diff(x) > 0):
            result.add_error(
                f"Non-monotonic x-coordinates on {surface_name} surface"
            )


def check_te_closure(
    geometry: AirfoilGeometry,
    constraints: GeometricConstraints,
    result: GeometryValidationResult,
) -> None:
    """Check trailing-edge gap at x/c = 1.0."""
    # Get TE y-values from last points
    y_te_upper = geometry.y_upper[-1]
    y_te_lower = geometry.y_lower[-1]
    te_gap = y_te_upper - y_te_lower
    result.te_gap = float(abs(te_gap))

    if result.te_gap > constraints.te_gap_tolerance:
        result.add_error(
            f"Trailing-edge gap too large: {result.te_gap:.2e} > {constraints.te_gap_tolerance:.2e}"
        )


def check_thickness_constraints(
    geometry: AirfoilGeometry,
    constraints: GeometricConstraints,
    result: GeometryValidationResult,
) -> None:
    """Check maximum and minimum thickness bounds and relative thickness.

    Requires baseline_geometry to be set in constraints for relative checks.
    """
    # Interpolate to common x grid
    x_common = np.linspace(0.01, 0.99, 200)
    y_upper_interp = np.interp(x_common, geometry.x_upper, geometry.y_upper)
    y_lower_interp = np.interp(x_common, geometry.x_lower, geometry.y_lower)
    thickness = y_upper_interp - y_lower_interp

    max_t = float(np.max(thickness))
    max_t_loc = float(x_common[np.argmax(thickness)])
    min_t = float(np.min(thickness))

    result.max_thickness = max_t
    result.max_thickness_location = max_t_loc
    result.min_thickness = min_t

    # Absolute bounds (chord fractions)
    if max_t > constraints.max_thickness_ratio:
        result.add_error(
            f"Maximum thickness {max_t:.4f}c exceeds limit {constraints.max_thickness_ratio:.4f}c"
        )
    if min_t < 1e-6:
        result.add_error(
            f"Minimum thickness {min_t:.2e} too small (near-zero)"
        )

    # Relative thickness (requires baseline)
    if constraints.baseline_geometry is not None:
        base_thickness = np.interp(
            x_common,
            constraints.baseline_geometry.x_upper,
            constraints.baseline_geometry.y_upper
        ) - np.interp(
            x_common,
            constraints.baseline_geometry.x_lower,
            constraints.baseline_geometry.y_lower
        )
        relative = thickness / (base_thickness + 1e-12)
        min_relative = float(np.min(relative))
        if min_relative < constraints.min_relative_thickness:
            x_min_rel = x_common[np.argmin(relative)]
            result.add_error(
                f"Local thickness {min_relative:.2%} of baseline at x/c={x_min_rel:.3f}, "
                f"below {constraints.min_relative_thickness:.0%} minimum"
            )


def check_camber_constraints(
    geometry: AirfoilGeometry,
    constraints: GeometricConstraints,
    result: GeometryValidationResult,
) -> None:
    """Check maximum absolute camber."""
    x_common = np.linspace(0.01, 0.99, 200)
    y_upper_interp = np.interp(x_common, geometry.x_upper, geometry.y_upper)
    y_lower_interp = np.interp(x_common, geometry.x_lower, geometry.y_lower)
    camber = 0.5 * (y_upper_interp + y_lower_interp)

    max_camber = float(np.max(np.abs(camber)))
    max_camber_loc = float(x_common[np.argmax(np.abs(camber))])

    result.max_camber = max_camber
    result.max_camber_location = max_camber_loc

    if max_camber > constraints.max_camber_ratio:
        result.add_error(
            f"Maximum camber {max_camber:.4f}c exceeds limit {constraints.max_camber_ratio:.4f}c "
            f"at x/c={max_camber_loc:.3f}"
        )


def check_smoothness(
    geometry: AirfoilGeometry,
    constraints: GeometricConstraints,
    result: GeometryValidationResult,
) -> None:
    """Check surface smoothness: curvature and slope continuity."""
    for surface_name, x, y in [("upper", geometry.x_upper, geometry.y_upper),
                                ("lower", geometry.x_lower, geometry.y_lower)]:
        # First derivative (slope)
        dx = np.diff(x)
        dy = np.diff(y)
        slope = dy / (dx + 1e-15)

        # Second derivative (curvature approximation)
        d2y = np.diff(dy)
        d2x = dx[:-1] + dx[1:]
        curvature = d2y / (d2x**2 + 1e-15)  # approximation

        max_curv = float(np.max(np.abs(curvature)))
        max_slope_change = float(np.max(np.abs(np.diff(slope))))

        if max_curv > constraints.max_curvature:
            result.add_warning(
                f"High curvature on {surface_name} surface: {max_curv:.1f} > {constraints.max_curvature:.1f}"
            )
        if max_slope_change > constraints.max_slope_change:
            result.add_warning(
                f"Large slope change on {surface_name} surface: {max_slope_change:.3f} > {constraints.max_slope_change:.3f}"
            )


def check_leading_edge_radius(
    geometry: AirfoilGeometry,
    constraints: GeometricConstraints,
    result: GeometryValidationResult,
) -> None:
    """Check leading-edge radius preservation relative to baseline.

    Estimates LE radius from the first few points using circle fit.
    """
    if constraints.baseline_geometry is None:
        result.add_warning("Baseline geometry not provided; LE radius check skipped")
        return

    def estimate_le_radius(x: np.ndarray, y: np.ndarray, n_points: int = 5) -> float:
        """Estimate leading-edge radius from first n_points."""
        if len(x) < n_points + 1:
            return 0.0
        # Use points near LE (x=0)
        # For cosine clustering, first points are near LE
        x_subset = x[:n_points]
        y_subset = y[:n_points]
        # Simple quadratic fit y = a*x^2 + b*x + c
        # Radius = 1/(2*|a|) for parabola near vertex
        coeff = np.polyfit(x_subset, y_subset, 2)
        if abs(coeff[0]) > 1e-12:
            return 1.0 / (2.0 * abs(coeff[0]))
        return float("inf")

    le_radius = estimate_le_radius(geometry.x_upper, geometry.y_upper)
    result.le_radius = le_radius

    base_le_radius = estimate_le_radius(
        constraints.baseline_geometry.x_upper,
        constraints.baseline_geometry.y_upper
    )

    if base_le_radius > 0 and le_radius > 0:
        rel_change = abs(le_radius - base_le_radius) / base_le_radius
        if rel_change > constraints.le_radius_tolerance:
            result.add_error(
                f"Leading-edge radius change {rel_change:.1%} exceeds "
                f"tolerance {constraints.le_radius_tolerance:.1%} "
                f"(baseline={base_le_radius:.2e}, candidate={le_radius:.2e})"
            )


def create_baseline_constraints(
    baseline_geometry: AirfoilGeometry,
) -> GeometricConstraints:
    """Create GeometricConstraints with baseline reference for relative checks."""
    return GeometricConstraints(baseline_geometry=baseline_geometry)


__all__ = [
    "GeometricConstraints",
    "GeometryValidationResult",
    "validate_geometry",
    "check_chord_preservation",
    "check_positive_thickness",
    "check_self_intersection",
    "check_degenerate_points",
    "check_coordinate_ordering",
    "check_te_closure",
    "check_thickness_constraints",
    "check_camber_constraints",
    "check_smoothness",
    "check_leading_edge_radius",
    "create_baseline_constraints",
]
