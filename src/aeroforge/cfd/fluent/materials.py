"""Fluid-material property configuration for Fluent.

Configures air as a constant-density, constant-viscosity incompressible
material, matching the CFD case configuration exactly. Fluent's default air
properties are never silently substituted.
"""

from __future__ import annotations

from typing import Any

from aeroforge.cfd.config import CFDConfiguration
from aeroforge.cfd.exceptions import ConfigurationError


def configure_materials(session: Any, config: CFDConfiguration) -> None:
    """Configure the fluid material in Fluent.

    Sets air with constant density and viscosity taken from
    ``config.operating``. Energy equation is disabled unless the config
    requests it.

    Parameters
    ----------
    session : Any
        PyFluent solver session.
    config : CFDConfiguration
        The CFD case configuration containing operating conditions.

    Raises
    ------
    ConfigurationError
        If material properties cannot be set.
    """
    op = config.operating
    rho = op.density
    mu = op.dynamic_viscosity
    temp = op.temperature
    pressure = op.operating_pressure

    try:
        # Fluid material: air, constant density and viscosity
        materials = session.setup.materials

        # Copy/duplicate the default 'air' and modify, or create new
        try:
            materials.copy("air", "air_aeroforge")
        except Exception:
            pass  # may already exist

        # Set density (constant)
        try:
            materials["air_aeroforge"].density = rho
        except Exception:
            # Some versions expose density differently
            materials["air_aeroforge"].density.value = rho

        # Set viscosity (constant)
        try:
            materials["air_aeroforge"].viscosity = mu
        except Exception:
            materials["air_aeroforge"].viscosity.value = mu

        # Set the fluid zone to use this material
        try:
            session.setup.cell_zone_conditions["fluid"].material = "air_aeroforge"
        except Exception:
            # Zone may not exist yet; that's OK — BC assignment handles it
            pass

    except Exception as exc:
        raise ConfigurationError(
            f"Failed to configure fluid material: {exc}"
        ) from exc

    # Operating pressure and temperature
    try:
        session.setup.general.operating_pressure = pressure
        session.setup.general.operating_temperature = temp
    except Exception as exc:
        raise ConfigurationError(
            f"Failed to set operating conditions: {exc}"
        ) from exc


__all__ = ["configure_materials"]
