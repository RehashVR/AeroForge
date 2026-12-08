"""AeroForge geometry module.

2D airfoil geometry data model and processing engine.

Provides AirfoilGeometry representation, import/export, NACA generation,
validation, and geometric properties.
"""

from .models import AirfoilGeometry
from . import naca4
from .validation import validate_airfoil_geometry

__all__ = [
    "AirfoilGeometry",
    "naca4",
    "load_airfoil",
    "validate_airfoil_geometry",
]
