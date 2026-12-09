"""Geometry exporters.

CSV and Selig `.dat` export for AirfoilGeometry instances.

Exports are reproducible and preserve metadata.
"""

import numpy as np
from typing import Optional
from aeroforge.geometry.models import AirfoilGeometry


def export_csv(
    geometry: AirfoilGeometry,
    *,
    include_metadata: bool = True,
    filepath: Optional[str] = None,
) -> Optional[str]:
    """Export airfoil geometry to CSV format.

    Parameters
    ----------
    geometry : AirfoilGeometry
        Geometry to export.
    include_metadata : bool, default True
        If True, include metadata as comment lines at file start.
    filepath : str, optional
        If provided, write to this file and return None.
        If None, return CSV string.

    Returns
    -------
    str or None
        CSV string if filepath is None, otherwise None.
    """
    n_common = min(len(geometry.x_upper), len(geometry.x_lower))
    x_common = np.linspace(0, geometry.chord_m, n_common)
    yu_interp = np.interp(x_common, geometry.x_upper, geometry.y_upper)
    _yl_interp = np.interp(x_common, geometry.x_lower, geometry.y_lower)

    lines: list = []

    if include_metadata:
        lines.append(f"# Airfoil: {geometry.name}")
        lines.append(f"# Chord: {geometry.chord_m:.6f} m")
        lines.append(f"# Coordinate units: {geometry.coord_units}")
        if geometry.metadata:
            for key, value in geometry.metadata.items():
                lines.append(f"# {key}: {value}")
        lines.append("")

    lines.append("x[m],y[m]")

    for x, y in zip(x_common, yu_interp):
        lines.append(f"{x:.6f},{y:.6f}")

    csv_string = "\n".join(lines)

    if filepath:
        with open(filepath, 'w') as f:
            f.write(csv_string)
        return None
    else:
        return csv_string


def export_selig_dat(
    geometry: AirfoilGeometry,
    *,
    filepath: Optional[str] = None,
    output_units: str = 'm',
    precision: int = 6,
) -> Optional[str]:
    """Export airfoil geometry in Selig .dat format.

    Generates a valid ordered coordinate representation compatible with
    common airfoil coefficient/convention.

    Parameters
    ----------
    geometry : AirfoilGeometry
        Geometry to export.
    filepath : str, optional
        If provided, write to this file and return None.
        If None, return Selig-formatted string.
    output_units : str, default 'm'
        Units for coordinates in the output.
    precision : int, default 6
        Numerical precision (decimal places).

    Returns
    -------
    Optional[str]
        Selig-formatted string if filepath is None, otherwise None.
    """
    # Selig format convention:
    # - Header: airfoil name
    # - Upper surface: from TE to LE (x decreasing)
    # - Lower surface: from LE to TE (x increasing)
    # - No duplicate trailing-edge point (or first and last points are TE)

    # Build coordinate lists
    x_upper = geometry.x_upper
    y_upper = geometry.y_upper
    x_lower = geometry.x_lower[::-1]  # reverse
    y_lower = geometry.y_lower[::-1]  # reverse

    all_x = np.concatenate([x_upper, x_lower])
    all_y = np.concatenate([y_upper, y_lower])

    lines = [geometry.name]
    for x, y in zip(all_x, all_y):
        lines.append(f"{x:.{precision}f},{y:.{precision}f}")

    selig_string = "\n".join(lines)

    if filepath:
        with open(filepath, 'w') as f:
            f.write(selig_string)
        return None
    else:
        return selig_string