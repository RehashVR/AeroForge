"""Geometry validation engine."""

import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from aeroforge.geometry.models import AirfoilGeometry


class ValidationResult:
    """Result of geometry validation."""

    def __init__(self):
        self.critical_errors: List[str] = []
        self.geometric_warnings: List[str] = []
        self.formatting_issues: List[str] = []
        self.is_valid: bool = True

    def add_critical_error(self, message: str):
        """Add a critical error that makes geometry invalid."""
        self.critical_errors.append(message)
        self.is_valid = False

    def add_warning(self, message: str):
        """Add a geometric warning."""
        self.geometric_warnings.append(message)

    def add_formatting_issue(self, message: str):
        """Add a non-critical formatting issue."""
        self.formatting_issues.append(message)


def validate_airfoil_geometry(geometry: AirfoilGeometry) -> dict:
    """Validate an AirfoilGeometry instance.

    Performs comprehensive checks on coordinate integrity and airfoil integrity.

    Parameters
    ----------
    geometry : AirfoilGeometry
        The geometry to validate.

    Returns
    -------
    dict
        Results of validation with keys: is_valid, critical_errors,
        geometric_warnings, formatting_issues.
    """
    result = ValidationResult()

    # Coordinate integrity checks
    _check_coordinate_integrity(geometry, result)

    # Airfoil integrity checks
    _check_airfoil_integrity(geometry, result)

    # Summarize
    if result.critical_errors:
        result.is_valid = False

    return {
        "is_valid": result.is_valid,
        "critical_errors": result.critical_errors,
        "geometric_warnings": result.geometric_warnings,
        "formatting_issues": result.formatting_issues,
    }


def _check_coordinate_integrity(geometry: AirfoilGeometry, result: ValidationResult):
    """Check coordinate-level integrity.

    Checks:
    - Minimum number of points
    - Finite X and Y values
    - Duplicate consecutive coordinates
    - Zero-length segments
    - Coordinate ordering
    """
    # Minimum number of points
    n_upper = len(geometry.x_upper)
    n_lower = len(geometry.x_lower)

    if n_upper < 3:
        result.add_critical_error(
            f"Upper surface has only {n_upper} points; minimum 3 required"
        )
    if n_lower < 3:
        result.add_critical_error(
            f"Lower surface has only {n_lower} points; minimum 3 required"
        )

    # Finite X and Y values
    for surf_name, x, y in [("upper", geometry.x_upper, geometry.y_upper),
                            ("lower", geometry.x_lower, geometry.y_lower)]:
        if not np.all(np.isfinite(x)):
            bad_idx = np.where(~np.isfinite(x))[0]
            result.add_critical_error(
                f"{surf_name} surface has non-finite x values at indices {bad_idx.tolist()}"
            )
        if not np.all(np.isfinite(y)):
            bad_idx = np.where(~np.isfinite(y))[0]
            result.add_critical_error(
                f"{surf_name} surface has non-finite y values at indices {bad_idx.tolist()}"
            )

    # Duplicate consecutive coordinates
    for surf_name, x, y in [("upper", geometry.x_upper, geometry.y_upper),
                            ("lower", geometry.x_lower, geometry.y_lower)]:
        if len(x) > 1:
            diffs = np.diff(x)
            # Check for duplicate consecutive x (within tolerance)
            tol = 1e-12 * max(1.0, np.max(np.abs(x)))
            duplicate_x = np.where(np.abs(diffs) < tol)[0]
            if len(duplicate_x) > 0:
                result.add_formatting_issue(
                    f"{surf_name} surface has {len(duplicate_x)} duplicate/consecutive "
                    f"x-coordinate pairs (within {tol} tolerance)"
                )

        # Check for duplicate consecutive y
        diffs_y = np.diff(y)
        tol_y = 1e-12 * max(1.0, np.max(np.abs(y)))
        duplicate_y = np.where(np.abs(diffs_y) < tol_y)[0]
        if len(duplicate_y) > 0:
            result.add_formatting_issue(
                f"{surf_name} surface has {len(duplicate_y)} duplicate y-values "
                f"at consecutive x positions (within {tol_y} tolerance)"
            )

    # Zero-length segments (dx = 0)
    for surf_name, x, y in [("upper", geometry.x_upper, geometry.y_upper),
                            ("lower", geometry.x_lower, geometry.y_lower)]:
        if len(x) > 1:
            dx = np.diff(x)
            zero_dx = np.where(np.abs(dx) < 1e-15)[0]
            if len(zero_dx) > 0:
                result.add_warning(
                    f"{surf_name} surface has {len(zero_dx)} zero-length "
                    f"segments (dx approximately 0)"
                )


def _check_airfoil_integrity(geometry: AirfoilGeometry, result: ValidationResult):
    """Check airfoil-level integrity.

    Checks:
    - Valid leading-edge identification
    - Valid upper/lower surface identification
    - Valid trailing-edge endpoints
    - Positive chord length
    - Consistent chordwise progression
    - No self-intersecting contour
    """
    # Positive chord length
    chord = geometry.chord_m
    if chord <= 0:
        result.add_critical_error(
            f"Chord length must be positive, got {chord}"
        )
    elif chord <= 1e-6:
        result.add_warning(
            f"Chord length is very small ({chord:.2e} m)"
        )

    # Consistent chordwise progression: x should increase from LE to TE
    x_upper = geometry.x_upper
    x_lower = geometry.x_lower

    if len(x_upper) > 1 and len(x_lower) > 1:
        # Check upper surface x is monotonically increasing
        upper_dx = np.diff(x_upper)
        if np.any(upper_dx < 0):
            result.add_warning(
                "Upper surface x-coordinates are not monotonically increasing"
            )

        # Check lower surface x is monotonically increasing
        lower_dx = np.diff(x_lower)
        if np.any(lower_dx < 0):
            result.add_warning(
                "Lower surface x-coordinates are not monotonically increasing"
            )

    # Leading edge: point with minimum x (should be at x=0 or close)
    all_x = np.concatenate([geometry.x_upper, geometry.x_lower])
    le_x = np.min(all_x)
    te_x = np.max(all_x)

    # The leading edge should be near x=0 (or at least the minimum)
    # and trailing edge near x=chord
    if abs(le_x) > geometry.chord_m * 0.1:
        result.add_warning(
            f"Leading edge x={le_x:.4f} m is not near origin; "
            f"chord={geometry.chord_m:.4f} m"
        )

    if abs(te_x - geometry.chord_m) > geometry.chord_m * 0.1:
        result.add_warning(
            f"Trailing edge x={te_x:.4f} m not near chord={geometry.chord_m:.4f} m; "
            f"diff={abs(te_x - geometry.chord_m):.4f} m"
        )

    # No self-intersection check: verify that upper and lower surfaces
    # don't intersect except at TE
    # Simple check: at each x station, upper y > lower y (except at TE)
    if len(geometry.x_upper) > 0 and len(geometry.x_lower) > 0:
        # Interpolate both surfaces to common x stations
        n_common = min(len(geometry.x_upper), len(geometry.x_lower))
        x_common = np.linspace(
            min(np.min(geometry.x_upper), np.min(geometry.x_lower)),
            max(np.max(geometry.x_upper), np.max(geometry.x_lower)),
            n_common,
        )

        yu_interp = np.interp(x_common, geometry.x_upper, geometry.y_upper)
        yl_interp = np.interp(x_common, geometry.x_lower, geometry.y_lower)

        # Check that upper > lower at each interior point
        violations = 0
        for i in range(n_common - 1):  # skip last (TE)
            if yu_interp[i] <= yl_interp[i]:
                violations += 1

        if violations > 0:
            result.add_warning(
                f"{violations} x-stations have upper y <= lower y (possible "
                "surface intersection or incorrect surface assignment)"
            )
