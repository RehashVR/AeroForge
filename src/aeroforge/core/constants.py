"""Physical and mathematical constants for aerodynamic calculations.

All constants are dimensionless or in SI units unless otherwise noted.
Users should use Pint for unit-aware operations.
"""

# Specific heat ratio for air (ideal gas, room temperature)
# gamma = Cp/Cv for air ≈ 1.4
GAMMA_AIR: float = 1.4

# Gas constant for dry air (J/(kg·K))
# R = 287.058 J/(kg·K) for dry air
R_DRY_AIR: float = 287.058

# Standard sea-level pressure (Pa)
P_STANDARD: float = 101325.0

# Standard sea-level temperature (K)
T_STANDARD: float = 288.15

# Standard sea-level density (kg/m³)
RO_STANDARD: float = 1.225

# Molecular weight of dry air (kg/mol)
M_AIR: float = 0.0289644

# Reference length for dimensionless coefficients
CHORD_REF: float = 1.0


def get_gamma_air() -> float:
    """Return the specific heat ratio for air.

    Returns
    -------
    float
        Gamma (Cp/Cv) for air, typically 1.4 for ideal diatomic gas.
    """
    return GAMMA_AIR


def get_r_dry_air() -> float:
    """Return the specific gas constant for dry air.

    Returns
    -------
    float
        R in J/(kg·K) for dry air.
    """
    return R_DRY_AIR


def get_standard_pressure() -> float:
    """Return standard sea-level pressure in Pa.

    Returns
    -------
    float
        P0 = 101325 Pa
    """
    return P_STANDARD


def get_standard_temperature() -> float:
    """Return standard sea-level temperature in K.

    Returns
    -------
    float
        T0 = 288.15 K (15 °C)
    """
    return T_STANDARD


def get_standard_density() -> float:
    """Return standard sea-level density in kg/m³.

    Returns
    -------
    float
        rho0 = 1.225 kg/m³
    """
    return RO_STANDARD