"""NACA 4-digit airfoil generator."""

import numpy as np
from typing import Optional, Tuple, Literal
from aeroforge.core.units import Q, ureg


def naca4_to_m_p(naca_designation: str) -> Tuple[float, float]:
    """Parse NACA 4-digit designation into camber and position parameters."""
    if len(naca_designation) != 4:
        raise ValueError(f"NACA 4-digit designation must have 4 digits, got '{naca_designation}'")
    try:
        d1 = int(naca_designation[0])
        d2 = int(naca_designation[1])
        d3 = int(naca_designation[2])
        d4 = int(naca_designation[3])
    except ValueError:
        raise ValueError(f"NACA designation digits must be 0-9, got '{naca_designation}'")
    m = d1 / 100.0
    p = d2 / 10.0
    return m, p


def naca4_thickness_distribution(x: float, t: float) -> float:
    """Compute NACA 4-digit thickness distribution."""
    thickness = 5.0 * t * (
        0.2969 * np.sqrt(x)
        - 0.1260 * x
        - 0.3516 * x**2
        + 0.2843 * x**3
        - 0.1015 * x**4
    )
    return thickness


def naca4_camber_line(x: float, m: float, p: float) -> float:
    """Compute NACA 4-digit mean camber line ordinate."""
    if m == 0.0:
        # Symmetric airfoil: zero camber
        y_c = 0.0
    elif p <= 0.5:
        y_c = (m / p**2) * (2.0 * p * x - x**2)
    else:
        y_c = (m / (1.0 - p)**2) * ((1.0 - 2.0 * p) + 2.0 * p * x - x**2)
    return y_c


def naca4_coordinates(naca_designation: str, num_points: int = 100, chord: float = 1.0, spacing: Literal['uniform', 'cosine'] = 'cosine'):
    """Generate NACA 4-digit airfoil coordinates."""
    m, p = naca4_to_m_p(naca_designation)
    t = float(naca_designation[2:]) / 100.0
    if spacing == 'uniform':
        x_stations = np.linspace(0, 1, num_points)
    elif spacing == 'cosine':
        i = np.arange(num_points)
        x_stations = (1.0 - np.cos(np.pi * i / (num_points - 1))) / 2.0
    else:
        raise ValueError(f"Invalid spacing '{spacing}'. Must be 'uniform' or 'cosine'.")
    y_c = naca4_camber_line(x_stations, m, p)
    y_t = naca4_thickness_distribution(x_stations, t)
    y_upper = y_c + y_t
    y_lower = y_c - y_t
    x_stations_full = np.linspace(0, chord, num_points)
    from aeroforge.geometry.models import AirfoilGeometry
    geom = AirfoilGeometry(
        name=f"NACA {naca_designation}",
        x_lower=x_stations_full,
        y_lower=y_lower,
        x_upper=x_stations_full,
        y_upper=y_upper,
        chord=chord,
        source="naca4_generator",
        method="naca4_format",
        metadata={
            "import_format": "naca4",
            "naca_designation": naca_designation,
            "m": m,
            "p": p,
            "t": t,
        }
    )
    return geom
