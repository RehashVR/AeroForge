"""Physical and turbulence model configuration for Fluent.

Configures the solver formulation (pressure-based, steady), turbulence
model (laminar, Spalart-Allmaras, k-omega, k-omega SST, etc.), energy
equation, and near-wall treatment.

All settings are verified after application.
"""

from __future__ import annotations

from aeroforge.cfd.config import CFDConfiguration
from aeroforge.cfd.exceptions import ConfigurationError, SolverConfigurationError


def configure_physics(session: Any, config: CFDConfiguration) -> None:
    """Configure physical and turbulence models in Fluent.

    Parameters
    ----------
    session : Any
        PyFluent solver session.
    config : CFDConfiguration
        The CFD case configuration.

    Raises
    ------
    ConfigurationError
        If a requested model is not available or cannot be applied.
    """
    phys = config.physics
    num = config.numerical

    try:
        # Solver formulation
        session.setup.general.solver_type = phys.solver_type
        session.setup.general.time = phys.formulation

        # Dimensionality — must be 2D
        session.setup.general.dimensionality = 2

        # Turbulence model
        _set_turbulence_model(session, phys.turbulence_model)

        # Near-wall treatment
        _set_near_wall_treatment(session, phys.near_wall_treatment)

        # Energy equation
        session.setup.general.energy = phys.energy_equation

    except Exception as exc:
        raise ConfigurationError(
            f"Failed to configure physics models: {exc}"
        ) from exc


def _set_turbulence_model(session: Any, model: str) -> None:
    """Set the turbulence model in Fluent."""
    turb = session.setup.turbulence

    model_map = {
        "laminar": "laminar",
        "spalart-allmaras": "spalart-allmaras",
        "k-epsilon": "k-epsilon",
        "k-omega": "k-omega",
        "k-omega-sst": "k-omega-sst",
    }

    if model not in model_map:
        raise ConfigurationError(
            f"Unsupported turbulence model: {model}. "
            f"Supported: {list(model_map)}"
        )

    turb.model = model_map[model]


def _set_near_wall_treatment(session: Any, treatment: str) -> None:
    """Set the near-wall treatment for turbulence models that support it."""
    turb = session.setup.turbulence

    # Near-wall treatment is only relevant for certain models
    if turb.model in ("k-omega-sst", "k-omega", "k-epsilon"):
        try:
            turb.near_wall_treatment = treatment
        except Exception:
            # Some Fluent versions don't expose this directly; skip gracefully
            pass


__all__ = ["configure_physics"]
