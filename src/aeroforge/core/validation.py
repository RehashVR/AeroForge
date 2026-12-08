"""Input validation for aerodynamic engineering calculations.

Validates that physical inputs are within physically plausible ranges
and raises meaningful exceptions rather than allowing invalid values
to propagate through calculations.
"""
from aeroforge.core.exceptions import InvalidInputError


def validate_positive(value: float, name: str) -> None:
    """Validate that a value is positive.

    Parameters
    ----------
    value : float
        The value to validate.
    name : str
        The name of the parameter, for error messages.

    Raises
    ------
    InvalidInputError
        If value <= 0.
    """
    if value <= 0:
        raise InvalidInputError(
            f"{name} must be positive, got {value}"
        )


def validate_non_negative(value: float, name: str) -> None:
    """Validate that a value is non-negative.

    Parameters
    ----------
    value : float
        The value to validate.
    name : str
        The name of the parameter, for error messages.

    Raises
    ------
    InvalidInputError
        If value < 0.
    """
    if value < 0:
        raise InvalidInputError(
            f"{name} must be non-negative, got {value}"
        )


def validate_density(rho: float) -> None:
    """Validate that density is positive.

    Parameters
    ----------
    rho : float
        Density in kg/m³.

    Raises
    ------
    InvalidInputError
        If rho <= 0.
    """
    validate_positive(rho, "density")


def validate_velocity(V: float) -> None:
    """Validate that velocity is non-negative.

    Parameters
    ----------
    V : float
        Velocity in m/s.

    Raises
    ------
    InvalidInputError
        If V < 0.
    """
    validate_non_negative(V, "velocity")


def validate_temperature(T: float) -> None:
    """Validate that absolute temperature is positive.

    Parameters
    ----------
    T : float
        Temperature in Kelvin.

    Raises
    ------
    InvalidInputError
        If T <= 0.
    """
    validate_positive(T, "temperature")


def validate_characteristic_length(L: float) -> None:
    """Validate that characteristic length is positive.

    Parameters
    ----------
    L : float
        Length in meters.

    Raises
    ------
    InvalidInputError
        If L <= 0.
    """
    validate_positive(L, "characteristic_length")


def validate_dynamic_viscosity(mu: float) -> None:
    """Validate that dynamic viscosity is positive.

    Parameters
    ----------
    mu : float
        Dynamic viscosity in Pa·s (kg/(m·s)).

    Raises
    ------
    InvalidInputError
        If mu <= 0.
    """
    validate_positive(mu, "dynamic_viscosity")


def validate_specific_heat_ratio(gamma: float) -> None:
    """Validate that specific heat ratio is physically plausible.

    For an ideal gas, gamma = Cp/Cv > 1. Monatomic gases have gamma ≈ 1.67,
    diatomic gases have gamma ≈ 1.4, and polyatomic gases have gamma < 1.4.

    Parameters
    ----------
    gamma : float
        Specific heat ratio (Cp/Cv).

    Raises
    ------
    InvalidInputError
        If gamma <= 1 or gamma > 3.0 (physically implausible).
    """
    if gamma <= 1:
        raise InvalidInputError(
            f"specific heat ratio must be > 1, got {gamma}"
        )
    if gamma > 3.0:
        raise InvalidInputError(
            f"specific heat ratio is implausibly high (> 3.0), got {gamma}"
        )


def validate_mach_number(M: float) -> None:
    """Validate that Mach number is non-negative.

    Parameters
    ----------
    M : float
        Mach number (dimensionless).

    Raises
    ------
    InvalidInputError
        If M < 0.
    """
    validate_non_negative(M, "mach_number")


def validate_reynolds_number(Re: float) -> None:
    """Validate that Reynolds number is positive.

    Parameters
    ----------
    Re : float
        Reynolds number (dimensionless).

    Raises
    ------
    InvalidInputError
        If Re <= 0.
    """
    validate_positive(Re, "reynolds_number")