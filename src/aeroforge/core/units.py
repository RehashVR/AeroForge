"""Unit-aware operations using Pint.

Provides a centralized UnitRegistry for dimensional analysis,
explicit unit-aware engineering inputs, consistent SI conversion,
and dimensional compatibility checks.

Uses Pint (https://pint.readthedocs.io/) as the underlying
unit library. All engineering functions expect Pint Quantity
inputs or dimensionless floats.

Pint's default UnitRegistry already includes: kg, m, s, K, Pa, N,
kg/m**3, m/s, J, W, N/m**2, etc. This module adds commonly-needed
imperial units and provides convenience functions.

Example
-------
    >>> from aeroforge.core.units import ur, Q
    >>> rho = Q(1.225, "kg/m**3")
    >>> V = Q(50, "m/s")
    >>> q = 0.5 * rho * V**2  # dynamic pressure
"""

import pint

# Create a UnitRegistry instance
ureg = pint.UnitRegistry()

# Pint already defines these, but we expose convenient aliases:
# Imperial length units
ureg.define("ft = 0.3048 m")   # foot to meter
ureg.define("in = 0.0254 m")   # inch to meter
ureg.define("mi = 1609.344 m")  # mile to meter
ureg.define("km = 1000 m")      # kilometer to meter
ureg.define("cm = 0.01 m")      # centimeter to meter

# Imperial mass units
ureg.define("g = 0.001 kg")     # gram to kilogram
ureg.define("lbf = 4.448222 N") # pound-force to Newton
ureg.define("slug = 14.593903 kg") # slug to kilogram

# Imperial density units (defined via conversion to kg/m**3)
ureg.define("lbmass_per_ft3 = 16.0184634 kg/m**3")  # lbm/ft**3
ureg.define("slug_per_ft3 = 515.3788184 kg/m**3")    # slug/ft**3

# Imperial velocity units
ureg.define("ft_per_s = 0.3048 m/s")   # ft/s
ureg.define("mph = 0.44704 m/s")       # miles per hour
ureg.define("kn = 0.514444 m/s")       # knot

# Imperial pressure units
ureg.define("psia = 6894.76 Pa")   # pounds per square inch absolute
ureg.define("psf = 47.8803 Pa")    # pounds per square foot
ureg.define("atm = 101325 Pa")     # atmosphere
ureg.define("inHg = 3386.39 Pa")   # inches of mercury
ureg.define("mmHg = 133.322 Pa")   # millimeters of mercury

# Pressure units
ureg.define("bar = 100000 Pa")     # bar
ureg.define("mbar = 100 Pa")       # millibar

# Alias: quantity shortcut
Q = ureg.Quantity


def get_registry() -> pint.UnitRegistry:
    """Get the central UnitRegistry instance.

    Returns
    -------
    pint.UnitRegistry
        The global UnitRegistry.
    """
    return ureg


def si_value(value: "pint.Quantity") -> float:
    """Convert a Pint Quantity to its SI base value.

    Parameters
    ----------
    value : pint.Quantity
        The value in any units.

    Returns
    -------
    float
        The value in SI base units.
    """
    return value.to("SI").magnitude


def si_units(dim_name: str) -> str:
    """Get the SI unit string for a given dimension name.

    Parameters
    ----------
    dim_name : str
        The dimension name (e.g., "mass_density", "velocity").

    Returns
    -------
    str
        The SI unit string.
    """
    si_map = {
        "mass_density": "kg/m**3",
        "velocity": "m/s",
        "pressure": "Pa",
        "dynamic_viscosity": "Pa*s",
        "length": "m",
        "temperature": "K",
        "force": "N",
        "energy": "J",
        "power": "W",
        "reynolds_number": "1",
    }
    return si_map.get(dim_name, "1")


# Convenience: dimensionless quantity check
def is_dimensionless(value: "pint.Quantity") -> bool:
    """Check if a Pint Quantity is dimensionless.

    Parameters
    ----------
    value : pint.Quantity
        The value to check.

    Returns
    -------
    bool
        True if the quantity is dimensionless.
    """
    return value.dimensionality == "1"