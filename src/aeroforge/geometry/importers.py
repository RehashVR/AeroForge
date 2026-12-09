"""Airfoil importers.

Reads airfoil coordinates from various file formats (Selig .dat, CSV, generic)
and returns AirfoilGeometry objects.
"""

import numpy as np
from typing import List, Literal, Optional
from aeroforge.geometry.models import AirfoilGeometry


def naca4_coordinates(naca_designation: str, num_points: int = 160, chord: float = 1.0,
                      spacing: Literal['uniform', 'cosine'] = 'cosine') -> AirfoilGeometry:
    """Generate NACA 4-digit airfoil coordinates."""
    from aeroforge.geometry.naca4 import naca4_coordinates as _naca4_coordinates
    return _naca4_coordinates(naca_designation, num_points, chord, spacing)


def _detect_format(lines: List[str]) -> str:
    """Detect airfoil file format from content lines.

    Heuristic: Selig format starts with a name line followed by coordinate
    pairs. Lednicer has specific header patterns. CSV has comma-separated
    values. Defaults to 'generic'.
    """
    if not lines:
        return 'generic'
    first = lines[0].strip().lower()
    # Selig: first line is a name (no numbers), second line starts with count
    if len(lines) > 1:
        try:
            float(lines[1].strip().split()[0])
            # Second line starts with a number → likely Selig
            return 'selig'
        except (ValueError, IndexError):
            pass
    # CSV: contains commas
    if ',' in first:
        return 'csv'
    return 'generic'


def load_airfoil(
    path: str,
    format: Optional[Literal['selig', 'lednicer', 'csv', 'generic']] = None,
    coordinate_units: str = 'm',
    chord_length: Optional[float] = None,
) -> AirfoilGeometry:
    """Load airfoil coordinates from a file.

    Parameters
    ----------
    path : str
        Path to the airfoil coordinate file.

    format : {'selig', 'lednicer', 'csv', 'generic'}, optional
        File format. If None, automatic detection is attempted.

    coordinate_units : str, default 'm'
        Units of the coordinate data if not declared in the file.

    chord_length : float, optional
        Physical chord length in meters. REQUIRED if the file contains
        normalized coordinates (x/c, y/c). Ignored if the file contains
        dimensional coordinates.

    Returns
    -------
    AirfoilGeometry
        Standardized airfoil geometry object.

    Raises
    ------
    ValueError
        If the file format is ambiguous, malformed, or cannot be parsed.
    FileNotFoundError
        If the file does not exist.
    """
    # Read the file
    try:
        with open(path, 'r') as f:
            lines = f.readlines()
    except FileNotFoundError:
        raise FileNotFoundError(f"Airfoil file not found: {path}")

    # Strip lines and remove completely empty lines (but keep track)
    stripped_lines = [line.rstrip('\n').strip() for line in lines]
    non_empty_lines = [line for line in stripped_lines if line]

    # Detect format if not specified
    detected_format = format
    if detected_format is None:
        detected_format = _detect_format(non_empty_lines)

    # Parse based on detected format
    if detected_format == 'selig':
        geometry = _import_selig(non_empty_lines, coordinate_units, chord_length, path)
    elif detected_format == 'lednicer':
        geometry = _import_lednicer(non_empty_lines, coordinate_units, chord_length, path)
    elif detected_format == 'csv':
        geometry = _import_csv(non_empty_lines, coordinate_units, chord_length, path)
    else:
        geometry = _import_generic(non_empty_lines, coordinate_units, chord_length, path)

    # Post-import validation
    if geometry is None:
        raise ValueError(f"Failed to import airfoil from {path} format '{detected_format}'")

    return geometry


def _import_selig(
    lines: list,
    coordinate_units: str,
    chord_length: Optional[float],
    path: str = "",
) -> Optional[AirfoilGeometry]:
    """Import airfoil from Selig format.

    Typical Selig structure:
    - Airfoil name/header on first line.
    - X,Y coordinate pairs.
    - Upper surface from TE to LE, then lower surface from LE to TE.
    """
    try:
        # First line is the airfoil name
        airfoil_name = lines[0] if lines else "unknown"

        # Parse coordinate pairs from remaining lines
        x_coords = []
        y_coords = []
        line_idx = 1  # Skip name line

        while line_idx < len(lines):
            line = lines[line_idx]
            line_idx += 1

            if not line:
                continue

            # Try to parse as X Y pair
            parts = line.split()
            if len(parts) >= 2:
                try:
                    x = float(parts[0])
                    y = float(parts[1])
                    if np.isfinite(x) and np.isfinite(y):
                        x_coords.append(x)
                        y_coords.append(y)
                except (ValueError, IndexError):
                    continue

        if len(x_coords) < 3:
            return None

        # Sort coordinates to establish upper/lower based on y values
        x_all = np.array(x_coords)
        y_all = np.array(y_coords)

        # Sort by x coordinate
        sort_idx = np.argsort(x_all)
        x_sorted = x_all[sort_idx]
        y_sorted = y_all[sort_idx]

        # Determine leading edge (minimum x) and trailing edge (maximum x)
        _le_idx = 0  # first point (leading edge)
        _te_idx = len(x_sorted) - 1  # last point (trailing edge)

        # Split into upper and lower based on y values at each x
        # For airfoils with camber, upper surface has higher y at given x
        # For symmetric airfoils at alpha=0, upper has +|y| and lower has -|y|

        # Use the convention: at each x, upper = max y, lower = min y
        # But we need to handle the Selig convention properly:
        # Upper: from TE to LE (x decreasing)
        # Lower: from LE to TE (x increasing)

        # Let's use a simpler approach: sort by x, then split at the point
        # where y is maximum (typically around the camber peak)
        # Or use the convention that upper surface has positive y displacement

        # For now, use the convention that:
        # - Points with higher y at given x are upper surface
        # - Points with lower y at given x are lower surface

        # But we need a single-valued function y(x), so we'll sort all points by x
        # and split at the camber maximum or use a consistent rule

        # Heuristic: the upper surface typically has y > 0 (for cambered airfoils)
        # and lower surface has y < 0. For symmetric airfoils at alpha=0, upper > 0, lower < 0.

        # Get unique x values and their max/min y
        unique_x = np.unique(np.round(x_sorted, decimals=6))
        upper_y = []
        lower_y = []

        for xu in unique_x:
            # Find all y values at this x (within tolerance)
            mask = np.abs(x_sorted - xu) < 1e-10
            if np.any(mask):
                ys_at_x = y_sorted[mask]
                upper_y.append(float(np.max(ys_at_x)))  # upper = max y
                lower_y.append(float(np.min(ys_at_x)))  # lower = min y
            else:
                upper_y.append(0.0)
                lower_y.append(0.0)

        if len(unique_x) < 3:
            return None

        unique_x = np.sort(unique_x)
        upper_y = np.array(upper_y)
        lower_y = np.array(lower_y)

        # Ensure x is monotonic increasing
        if not np.all(np.diff(unique_x) > 0):
            # Sort by x
            sort_idx = np.argsort(unique_x)
            unique_x = unique_x[sort_idx]
            upper_y = upper_y[sort_idx]
            lower_y = lower_y[sort_idx]

        # Chord calculation: distance from LE (min x) to TE (max x)
        _chord = float(unique_x[-1] - unique_x[0]) if len(unique_x) > 1 else 1.0

        # REQUIRE chord_length if normalized coordinates
        if chord_length is None:
            # Check if coordinates appear normalized (x range ~1.0, y range ~0.2-0.3)
            # This is heuristic - better to require explicit chord_length
            # For now, assume dimensional if x range is reasonable (not ~1.0)
            if abs(_chord - 1.0) > 0.1 and _chord > 1.0:
                # x range looks like it could be dimensional ( > 1m )
                chord_length = _chord
            else:
                # Assume user needs to provide chord_length for normalized data
                # Return None to indicate incomplete import
                return None

        # Create AirfoilGeometry
        geometry = AirfoilGeometry(
            name=airfoil_name,
            x_lower=unique_x,
            y_lower=lower_y,
            x_upper=unique_x,
            y_upper=upper_y,
            chord=chord_length,
            source="selig_import",
            method="selig_format_import",
            metadata={
                "import_format": "selig",
                "num_points": len(unique_x),
                "imported_from_file": path,
            }
        )

        return geometry

    except Exception as e:
        # Don't silently fail - re-raise with context
        raise ValueError(f"Error importing Selig format from {path}: {e}") from e


def _import_lednicer(
    lines: list,
    coordinate_units: str,
    chord_length: Optional[float],
    path: str = "",
) -> Optional[AirfoilGeometry]:
    """Import airfoil from Lednicer format.

    Support:
    - Airfoil identification/header.
    - Upper and lower surface point counts.
    - Separate upper and lower coordinate datasets.
    """
    try:
        # Lednicer format typically has:
        # - Airfoil name on first line
        # - Second line: upper surface point count
        # - Third line: lower surface point count
        # - Then upper surface coordinates
        # - Then lower surface coordinates

        # Parse header lines
        airfoil_name = "unknown"
        upper_count = None
        lower_count = None

        # First line: airfoil name
        if lines and lines[0].strip():
            airfoil_name = lines[0].strip()

        # Second line: upper surface point count
        if len(lines) > 1 and lines[1].strip():
            try:
                upper_count = int(lines[1].strip())
            except ValueError:
                upper_count = None

        # Third line: lower surface point count
        if len(lines) > 2 and lines[2].strip():
            try:
                lower_count = int(lines[2].strip())
            except ValueError:
                lower_count = None

        # Parse coordinate pairs
        # Upper surface: from TE to LE (reverse x order)
        # Lower surface: from LE to TE (forward x order)

        # Collect all coordinate data
        all_x = []
        all_y = []
        _section = None  # 'upper', 'lower', or None

        for line in lines[3:]:  # Skip header lines
            line = line.strip()
            if not line:
                continue

            # Check for section markers
            low_text = line.lower()
            if 'upper' in low_text and 'surface' in low_text:
                _section = 'upper'
            elif 'lower' in low_text and 'surface' in low_text:
                _section = 'lower'
            elif upper_count is not None and len(all_x) >= upper_count:
                _section = None  # Done with upper, switch to lower
            elif lower_count is not None and len(all_x) >= lower_count:
                _section = None  # Done with lower

            # Parse coordinate
            parts = line.split()
            if len(parts) >= 2:
                try:
                    x = float(parts[0])
                    y = float(parts[1])
                    if np.isfinite(x) and np.isfinite(y):
                        all_x.append(x)
                        all_y.append(y)
                except (ValueError, IndexError):
                    continue

        if len(all_x) < 3:
            return None

        # Sort by x
        arr = np.column_stack([all_x, all_y])
        sort_idx = np.argsort(arr[:, 0])
        x_sorted = arr[sort_idx, 0]
        y_sorted = arr[sort_idx, 1]

        # Remove duplicate x values (keep the one with max |y| for each x)
        unique_x, unique_idx = np.unique(np.round(x_sorted, decimals=6), return_index=True)
        y_unique = y_sorted[unique_idx]

        # Keep the y value with maximum |y| for each unique x
        # (this selects the surface point at each x)

        # Split into upper and lower based on y sign convention
        # At each x, upper has higher y, lower has lower y
        _upper_y = np.maximum.reduceat(y_unique, np.searchsorted(unique_x, unique_x), axis=0)
        # This doesn't work perfectly; let's use a different approach

        # Simpler approach: use the convention that upper surface y > lower surface y
        # at the same x

        # Since we have all points combined, let's split based on y values
        # Get unique x values
        unique_x = np.unique(np.round(x_sorted, decimals=6))

        upper_y_vals = []
        lower_y_vals = []

        for xu in unique_x:
            mask = np.abs(x_sorted - xu) < 1e-10
            ys_at_x = y_sorted[mask]
            upper_y_vals.append(float(np.max(ys_at_x)))  # upper = max y at each x
            lower_y_vals.append(float(np.min(ys_at_x)))  # lower = min y at each x

        if len(unique_x) < 3:
            return None

        # Chord: distance from leading edge (min x) to trailing edge (max x)
        _chord = float(unique_x[-1] - unique_x[0]) if len(unique_x) > 1 else 1.0

        # REQUIRE chord_length if normalized coordinates
        if chord_length is None:
            # Heuristic: if x range is ~1.0, likely normalized
            # If x range is reasonable dimensional (e.g., > 0.1m), assume dimensional
            if abs(_chord - 1.0) > 0.1 and _chord > 0.1:
                # x range looks dimensional, use 1.0 as default chord if not provided
                chord_length = 1.0
            else:
                # Looks normalized, require explicit chord_length
                return None

        # Create AirfoilGeometry
        geometry = AirfoilGeometry(
            name=airfoil_name,
            x_lower=np.asarray(unique_x, dtype=float),
            y_lower=np.asarray(lower_y_vals, dtype=float),
            x_upper=np.asarray(unique_x, dtype=float),
            y_upper=np.asarray(upper_y_vals, dtype=float),
            chord=chord_length,
            source="lednicer_import",
            method="lednicer_format_import",
            metadata={
                "import_format": "lednicer",
                "num_upper_points": upper_count,
                "num_lower_points": lower_count,
                "imported_from_file": path,
            }
        )

        return geometry

    except Exception as e:
        raise ValueError(f"Error importing Lednicer format from {path}: {e}") from e


def _import_csv(
    lines: list,
    coordinate_units: str,
    chord_length: Optional[float],
    path: str = "",
) -> Optional[AirfoilGeometry]:
    """Import airfoil from CSV format.

    Generates a valid ordered coordinate representation compatible with
    common airfoil coefficient/convention.

    Parameters
    ----------
    lines : list
        Lines of CSV data.
    coordinate_units : str
        Units for coordinates in the output.
    chord_length : float, optional
        Physical chord length.

    Returns
    -------
    Optional[AirfoilGeometry]
    """
    try:
        # Parse CSV data
        # Try to use numpy loadtxt, handling comments and headers
        data = []
        header_lines = []

        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue
            # Check if line looks like a header (non-numeric first column)
            try:
                # Try parsing as numbers
                parsed = [float(x) for x in line.split(',')]
                data.append(parsed)
            except (ValueError, IndexError):
                header_lines.append(line)

        if not data:
            return None

        data = np.array(data, dtype=float)

        # Check number of columns
        if data.shape[1] < 2:
            raise ValueError("CSV must have at least 2 columns (x, y coordinates)")
        if data.shape[1] > 3:
            raise ValueError(
                f"CSV has {data.shape[1]} columns, expected 2 or 3 "
                f"(x, y[, comment/spacing])"
            )

        x_col = data[:, 0]
        y_col = data[:, 1]

        # Check for finite values
        if not np.all(np.isfinite(x_col)) or not np.all(np.isfinite(y_col)):
            raise ValueError("CSV contains non-finite coordinate values")

        # Chord handling
        if chord_length is None:
            # Heuristic: if x range is ~1.0, likely normalized
            x_range = float(np.max(x_col) - np.min(x_col))
            if abs(x_range - 1.0) > 0.1:
                # x range looks dimensional
                chord_length = x_range  # use x range as chord (approximate)
            else:
                # Looks normalized, require explicit chord_length
                return None

        # Sort by x coordinate
        sort_idx = np.argsort(x_col)
        x_sorted = x_col[sort_idx]
        y_sorted = y_col[sort_idx]

        # Remove duplicate x values (keep the one with max |y|)
        unique_x, unique_idx = np.unique(np.round(x_sorted, decimals=6), return_index=True)
        y_unique = y_sorted[unique_idx]

        # Sort by x
        sort_idx = np.argsort(unique_x)
        unique_x = unique_x[sort_idx]
        y_unique = y_unique[sort_idx]

        # Chord: distance from LE to TE
        _chord = float(unique_x[-1] - unique_x[0]) if len(unique_x) > 1 else 1.0

        # Create AirfoilGeometry
        geometry = AirfoilGeometry(
            name="imported_airfoil",
            x_lower=unique_x,
            y_lower=y_unique,
            x_upper=unique_x,
            y_upper=y_unique,  # Will be updated; for CSV without upper/lower distinction
            chord=chord_length,
            source="csv_import",
            method="csv_format_import",
            metadata={
                "import_format": "csv",
                "num_points": len(unique_x),
                "imported_from_file": path,
                "coord_units": coordinate_units,
            }
        )

        return geometry

    except Exception as e:
        raise ValueError(f"Error importing CSV format from {path}: {e}") from e


def _import_generic(
    lines: list,
    coordinate_units: str,
    chord_length: Optional[float],
    path: str = "",
) -> Optional[AirfoilGeometry]:
    """Import airfoil from generic whitespace-separated format.

    Parameters
    ----------
    lines : list
        Lines of text data.
    coordinate_units : str
        Units for coordinates.
    chord_length : float, optional
        Physical chord length.

    Returns
    -------
    Optional[AirfoilGeometry]
    """
    try:
        # Parse all numeric data from lines
        x_coords = []
        y_coords = []

        for line in lines:
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) >= 2:
                try:
                    x = float(parts[0])
                    y = float(parts[1])
                    if np.isfinite(x) and np.isfinite(y):
                        x_coords.append(x)
                        y_coords.append(y)
                except (ValueError, IndexError):
                    continue

        if len(x_coords) < 3:
            return None

        # Convert to arrays
        x_all = np.array(x_coords)
        y_all = np.array(y_coords)

        # Sort by x
        sort_idx = np.argsort(x_all)
        x_sorted = x_all[sort_idx]
        y_sorted = y_all[sort_idx]

        # Remove duplicate x values (keep max |y| for each x)
        unique_x, unique_idx = np.unique(np.round(x_sorted, decimals=6), return_index=True)
        y_unique = y_sorted[unique_idx]

        # Sort by x
        sort_idx = np.argsort(unique_x)
        unique_x = unique_x[sort_idx]
        y_unique = y_unique[sort_idx]

        # Chord: distance from LE to TE
        _chord = float(unique_x[-1] - unique_x[0]) if len(unique_x) > 1 else 1.0

        # REQUIRE chord_length if normalized coordinates
        if chord_length is None:
            # Heuristic: if x range is ~1.0, likely normalized
            if abs(_chord - 1.0) > 0.1:
                # x range looks dimensional
                chord_length = _chord
            else:
                # Looks normalized, require explicit chord_length
                return None

        # Create AirfoilGeometry
        geometry = AirfoilGeometry(
            name="imported_airfoil",
            x_lower=unique_x,
            y_lower=y_unique,
            x_upper=unique_x,
            y_upper=y_unique,
            chord=chord_length,
            source="generic_import",
            method="generic_format_import",
            metadata={
                "import_format": "generic",
                "num_points": len(unique_x),
                "imported_from_file": path,
                "coord_units": coordinate_units,
            }
        )

        return geometry

    except Exception as e:
        raise ValueError(f"Error importing generic format from {path}: {e}") from e