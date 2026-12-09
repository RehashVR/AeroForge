"""AeroForge physics module.

Implementes fundamental aerodynamic calculations with explicit
physical units and dimensional analysis.

Available calculations:
- Dynamic pressure
- Reynolds number
- Mach number
- Speed of sound
- Sutherland's law for dynamic viscosity
"""

from __future__ import annotations

from typing import Any, Annotated

from aeroforge.core.units import ureg, Q, is_dimensionless
from aeroforge.core.constants import GAMMA_AIR, R_DRY_AIR, get_gamma_air, get_r_dry_air
from aeroforge.core.validation import (
    validate_positive,
    validate_non_negative,
    validate_density,
    validate_temperature,
    validate_characteristic_length,
    validate_dynamic_viscosity,
    validate_specific_heat_ratio,
    validate_mach_number,
    validate_reynolds_number,
    validate_velocity,
)
from aeroforge.core.exceptions import (
    AeroForgeError,
    InvalidInputError,
    DimensionError,
)

# Type alias for pint.Quantity that ty can handle.
# pint.Quantity is a generic class (Quantity[D]) and cannot be used
# directly as a type annotation. Annotated[Any, "pint.Quantity"]
# preserves the semantic meaning while satisfying ty.
Quantity = Annotated[Any, "pint.Quantity"]


def dynamic_pressure(rho: Quantity, V: Quantity) -> Quantity:
    """Compute dynamic pressure.

    q = 0.5 * rho * V**2

    Parameters
    ----------
    rho : pint.Quantity
        Density with units of mass/volume (e.g., kg/m**3).
    V : pint.Quantity
        Velocity with units of length/time (e.g., m/s).

    Returns
    -------
    pint.Quantity
        Dynamic pressure q in Pa (N/m**2 = Pa).

    Raises
    ------
    InvalidInputError
        If rho or V are not positive, or have wrong dimensions.
    DimensionError
        If rho or V have incompatible dimensions.
    """
    # Validate inputs
    validate_density(rho.magnitude if hasattr(rho, "magnitude") else rho)
    validate_non_negative(V.magnitude if hasattr(V, "magnitude") else V, "velocity")

    # Check dimensional compatibility
    # rho should have dimension of mass/volume
    # V should have dimension of length/time
    if hasattr(rho, "dimensionality"):
        if rho.dimensionality != "mass/volume":
            raise DimensionError(
                f"rho must have dimension of mass/volume, got {rho.dimensionality}"
            )
    if hasattr(V, "dimensionality"):
        if V.dimensionality != "length/time":
            raise DimensionError(
                f"V must have dimension of length/time, got {V.dimensionality}"
            )

    # Compute q = 0.5 * rho * V**2
    # Pint will handle unit arithmetic automatically
    q = 0.5 * rho * V**2

    return q


def reynolds_number(
    rho: Quantity,
    V: Quantity,
    L: Quantity,
    mu: Quantity,
) -> Quantity:
    """Compute Reynolds number.

    Re = rho * V * L / mu

    Parameters
    ----------
    rho : pint.Quantity
        Density with units of mass/volume (e.g., kg/m**3).
    V : pint.Quantity
        Velocity with units of length/time (e.g., m/s).
    L : pint.Quantity
        Characteristic length with units of length (e.g., m).
    mu : pint.Quantity
        Dynamic viscosity with units of mass/(length·time) (e.g., Pa·s).

    Returns
    -------
    pint.Quantity
        Reynolds number Re (dimensionless).

    Raises
    ------
    InvalidInputError
        If any input is not physically valid.
    DimensionError
        If inputs have incompatible dimensions.
    """
    # Validate inputs
    validate_density(rho.magnitude if hasattr(rho, "magnitude") else rho)
    validate_velocity(V.magnitude if hasattr(V, "magnitude") else V)
    validate_characteristic_length(L.magnitude if hasattr(L, "magnitude") else L)
    validate_dynamic_viscosity(mu.magnitude if hasattr(mu, "magnitude") else mu)

    # Check dimensional compatibility
    # Re = rho * V * L / mu should be dimensionless
    if hasattr(rho, "dimensionality"):
        if rho.dimensionality != "mass/volume":
            raise DimensionError(
                f"rho must have dimension of mass/volume, got {rho.dimensionality}"
            )
    if hasattr(V, "dimensionality"):
        if V.dimensionality != "length/time":
            raise DimensionError(
                f"V must have dimension of length/time, got {V.dimensionality}"
            )
    if hasattr(L, "dimensionality"):
        if L.dimensionality != "length":
            raise DimensionError(
                f"L must have dimension of length, got {L.dimensionality}"
            )
    if hasattr(mu, "dimensionality"):
        if mu.dimensionality != "mass/(length*time)":
            raise DimensionError(
                f"mu must have dimension of mass/(length*time), got {mu.dimensionality}"
            )

    # Compute Re = rho * V * L / mu
    # Pint will handle unit cancellation automatically, resulting in dimensionless
    re = (rho * V * L) / mu

    # Verify it's dimensionless
    if not is_dimensionless(re):
        raise DimensionError(
            f"Reynolds number should be dimensionless, got {re.dimensionality}"
        )

    return re


def speed_of_sound(
    gamma: Quantity,
    R: Quantity,
    T: Quantity,
) -> Quantity:
    """Compute speed of sound in an ideal gas.

    a = sqrt(gamma * R * T)

    Parameters
    ----------
    gamma : pint.Quantity or float
        Specific heat ratio Cp/Cv (dimensionless). If float, assumed
        without units. If pint.Quantity, should be dimensionless.
    R : pint.Quantity or float
        Specific gas constant. If float, assumed in J/(kg·K).
        If pint.Quantity, should have dimension of length**2/(time²·temperature).
    T : pint.Quantity or float
        Absolute temperature. If float, assumed in Kelvin.
        If pint.Quantity, should have dimension of temperature.

    Returns
    -------
    pint.Quantity
        Speed of sound a in m/s.

    Raises
    ------
    InvalidInputError
        If inputs are not physically valid.
    DimensionError
        If inputs have incompatible dimensions.
    """
    # Convert to float if Pint Quantity
    if hasattr(gamma, "magnitude"):
        gamma_val = gamma.magnitude
        gamma_dim = gamma.dimensionality
    else:
        gamma_val = float(gamma)
        gamma_dim = "1"

    if hasattr(R, "magnitude"):
        R_val = R.magnitude
        R_dim = R.dimensionality
    else:
        R_val = float(R)
        R_dim = "length**2/(time**2*temperature)"

    if hasattr(T, "magnitude"):
        T_val = T.magnitude
        T_dim = T.dimensionality
    else:
        T_val = float(T)
        T_dim = "temperature"

    # Validate gamma
    validate_specific_heat_ratio(gamma_val)

    # Validate temperature is positive
    if T_val <= 0:
        raise InvalidInputError(
            f"Temperature must be positive, got {T_val} K"
        )

    # Compute a = sqrt(gamma * R * T)
    # dimension: [a] = sqrt(1 * length²/(time²·K) * K) = length/time = m/s
    a_squared = gamma_val * R_val * T_val

    if a_squared <= 0:
        raise InvalidInputError(
            f"Speed of sound squared must be positive, got {a_squared}"
        )

    a = a_squared ** 0.5

    # Return as Pint Quantity if any input was a Quantity
    if gamma_dim != "1" or R_dim != "length**2/(time**2*temperature)" or T_dim != "temperature":
        # Reconstruct with units using Pint
        try:
            a_q = Q(a, "m/s")
            return a_q
        except Exception:
            pass
        return Q(a, "m/s")
    else:
        # No units specified, return bare float but document as m/s
        return Q(a, "m/s")


def mach_number(V: Quantity, a: Quantity) -> Quantity:
    """Compute Mach number.

    M = V / a

    Parameters
    ----------
    V : pint.Quantity
        Flow velocity with units of length/time (e.g., m/s).
    a : pint.Quantity
        Speed of sound with units of length/time (e.g., m/s).

    Returns
    -------
    pint.Quantity
        Mach number M (dimensionless).

    Raises
    ------
    InvalidInputError
        If inputs are not physically valid.
    DimensionError
        If V and a have incompatible dimensions or V has wrong sign.
    """
    validate_velocity(V.magnitude if hasattr(V, "magnitude") else V)
    if hasattr(a, "magnitude"):
        if a.magnitude <= 0:
            raise InvalidInputError(
                f"Speed of sound must be positive, got {a.magnitude}"
            )
    else:
        raise InvalidInputError(
            "Speed of sound (a) must have units and be positive"
        )

    # Check dimensional compatibility: both should be length/time
    if hasattr(V, "dimensionality") and hasattr(a, "dimensionality"):
        if V.dimensionality != a.dimensionality:
            raise DimensionError(
                f"V and a must have the same dimensions, "
                f"got V={V.dimensionality}, a={a.dimensionality}"
            )

    # Compute M = V / a
    M = V / a

    # Verify dimensionless
    if not is_dimensionless(M):
        raise DimensionError(
            f"Mach number should be dimensionless, got {M.dimensionality}"
        )

    return M


def sutherland_viscosity(
    T: Quantity,
    T_ref: float = 273.15,
    mu_ref: float = 1.716e-5,
    S: float = 110.4,
) -> Quantity:
    """Compute dynamic viscosity using Sutherland's law.

    mu(T) = mu_ref * (T/T_ref)^(3/2) * (T_ref + S) / (T + S)

    Parameters
    ----------
    T : pint.Quantity
        Temperature. If float, assumed in Kelvin.
        If pint.Quantity, should have dimension of temperature.
    T_ref : float, default 273.15
        Reference temperature in Kelvin (standard for Sutherland's law).
    mu_ref : float, default 1.716e-5
        Reference dynamic viscosity in Pa·s (for air at 273.15 K).
    S : float, default 110.4
        Sutherland's constant for air in K.

    Returns
    -------
    pint.Quantity
        Dynamic viscosity mu in Pa·s.

    Raises
    ------
    InvalidInputError
        If temperature is not positive.
    """
    # Get temperature value
    if hasattr(T, "magnitude"):
        T_val = T.magnitude
        T_dim = T.dimensionality
    else:
        T_val = float(T)
        T_dim = "temperature"

    # Validate temperature is positive
    if T_val <= 0:
        raise InvalidInputError(
            f"Temperature must be positive, got {T_val} K"
        )

    # Sutherland's law: mu = mu_ref * (T/T_ref)^(3/2) * (T_ref + S) / (T + S)
    mu = mu_ref * (T_val / T_ref) ** 1.5 * (T_ref + S) / (T_val + S)

    # Return as Pint Quantity if T was a Quantity
    if T_dim != "temperature":
        try:
            return Q(mu, "Pa*s")
        except Exception:
            pass
        return Q(mu, "Pa*s")
    else:
        # Return bare value but documented as Pa·s
        return Q(mu, "Pa*s")
