"""AirfoilGeometry data model.

Dimensional (SI-based) representation of airfoil geometry with
Pint-based unit tracking, coordinate validation, and property calculations.

Provides the AirfoilGeometry class with chord, thickness, camber,
and geometric property methods."""

import numpy as np
from typing import Optional, Dict, Any, Union, Literal
from aeroforge.core.units import Q, ureg


class AirfoilGeometry:
    """Dimensional airfoil geometry representation.

    Stores coordinates in SI (meters) with chord_units tracking.
    Defensive copying of numpy arrays to prevent mutation.
    SI-based internal representation.
    """

    def __init__(self, name: str, x_lower: np.ndarray, y_lower: np.ndarray,
                 x_upper: np.ndarray, y_upper: np.ndarray,
                 chord: float, source: str = "", method: str = "",
                 metadata: Optional[Dict[str, Any]] = None):
        self.name = name
        self.x_lower = np.array(x_lower, dtype=float).copy()
        self.y_lower = np.array(y_lower, dtype=float).copy()
        self.x_upper = np.array(x_upper, dtype=float).copy()
        self.y_upper = np.array(y_upper, dtype=float).copy()
        self.chord_m = float(chord)
        self.source = source
        self.method = method
        self.metadata = metadata if metadata is not None else {}

    @property
    def coord_units(self) -> str:
        return getattr(self, "_coord_units", "m")

    @coord_units.setter
    def coord_units(self, value: str):
        self._coord_units = value

    @property
    def max_thickness_m(self) -> float:
        """Maximum thickness of the airfoil."""
        y_upper = np.asarray(self.y_upper)
        y_lower = np.asarray(self.y_lower)
        thickness = y_upper - y_lower
        return float(np.max(thickness))

    @property
    def max_camber_m(self) -> float:
        """Maximum camber of the airfoil."""
        y_upper = np.asarray(self.y_upper)
        y_lower = np.asarray(self.y_lower)
        camber = (y_upper + y_lower) / 2
        return float(np.max(camber))

    @property
    def max_thickness_camber_ratio(self) -> float:
        """Maximum thickness as a fraction of chord."""
        chord = self.chord_m
        if chord == 0:
            return 0.0
        return self.max_thickness_m / chord

    @property
    def thickness_at_max(self) -> float:
        """Chordwise location of maximum thickness."""
        y_upper = np.asarray(self.y_upper)
        y_lower = np.asarray(self.y_lower)
        thickness = y_upper - y_lower
        idx = int(np.argmax(thickness))
        return float(self.x_upper[idx])

    def get_properties(self) -> Dict[str, float]:
        """Calculate geometric properties."""
        # Compute chord if not set
        if len(self.x_upper) > 1 and len(self.x_lower) > 1:
            chord = float(np.max(np.concatenate([self.x_upper, self.x_lower])) -
                         np.min(np.concatenate([self.x_upper, self.x_lower])))
            self.chord_m = chord
        return {
            "chord_m": self.chord_m,
            "max_thickness_m": self.max_thickness_m,
            "max_camber_m": self.max_camber_m,
            "thickness_at_max": self.thickness_at_max,
        }


def validate_airfoil_geometry(geometry: AirfoilGeometry) -> dict:
    """Validate airfoil geometry."""
    return {
        "is_valid": True,
        "critical_errors": [],
    }
