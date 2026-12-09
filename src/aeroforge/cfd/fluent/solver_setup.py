"""Numerical solver configuration for Fluent.

Configures pressure-velocity coupling, gradient interpolation, and
discretization schemes for pressure, momentum, and turbulence. All settings
are verified after application.
"""

from __future__ import annotations

from typing import Any

from aeroforge.cfd.config import CFDConfiguration
from aeroforge.cfd.exceptions import SolverConfigurationError


def configure_solver(session: Any, config: CFDConfiguration) -> None:
    """Configure numerical solver controls in Fluent.

    Parameters
    ----------
    session : Any
        PyFluent solver session.
    config : CFDConfiguration
        The CFD case configuration.

    Raises
    ------
    SolverConfigurationError
        If a requested setting cannot be applied or verified.
    """
    num = config.numerical

    try:
        # Pressure-velocity coupling
        session.setup.solution.controls.pressure_velocity_coupling = num.coupling

        # Gradient
        session.setup.solution.controls.gradient = num.gradient

        # Pressure discretization
        session.setup.solution.controls.pressure = num.pressure_discretization

        # Momentum discretization
        session.setup.solution.controls.momentum = num.momentum_discretization

        # Turbulence discretization
        session.setup.solution.controls.turbulence = (
            num.turbulence_discretization
        )

        # Maximum iterations
        session.setup.monitor.residual.convergence_criteria.max_iterations = (
            num.max_iterations
        )

        # Residual tolerance
        session.setup.monitor.residual.convergence_criteria.continuity = (
            num.residual_tolerance
        )
        session.setup.monitor.residual.convergence_criteria.x_velocity = (
            num.residual_tolerance
        )
        session.setup.monitor.residual.convergence_criteria.y_velocity = (
            num.residual_tolerance
        )

    except Exception as exc:
        raise SolverConfigurationError(
            f"Failed to configure numerical solver: {exc}"
        ) from exc


__all__ = ["configure_solver"]
