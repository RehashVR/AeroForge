"""CFD-specific exception types.

Defines exceptions raised by the AeroForge CFD integration layer so that
callers can distinguish CFD failures from geometry/meshing failures.
"""

from __future__ import annotations


class CFDError(Exception):
    """Base exception for all CFD integration errors."""


class FluentNotAvailableError(CFDError):
    """Raised when ANSYS Fluent cannot be detected or launched."""


class FluentLaunchError(CFDError):
    """Raised when a Fluent session cannot be started."""


class FluentConnectionError(CFDError):
    """Raised when PyFluent cannot connect to a running Fluent session."""


class MeshImportError(CFDError):
    """Raised when mesh import into Fluent fails."""


class MeshValidationError(CFDError):
    """Raised when imported mesh fails validation checks."""


class ConfigurationError(CFDError):
    """Raised when a CFD configuration is invalid or incomplete."""


class SolverConfigurationError(CFDError):
    """Raised when Fluent solver settings cannot be applied."""


class InitializationError(CFDError):
    """Raised when Fluent solution initialization fails."""


class ExecutionError(CFDError):
    """Raised when CFD iteration execution fails."""


class ResultExtractionError(CFDError):
    """Raised when aerodynamic results cannot be extracted from Fluent."""


class SessionCleanupError(CFDError):
    """Raised when a Fluent session cannot be terminated cleanly."""


__all__ = [
    "CFDError",
    "FluentNotAvailableError",
    "FluentLaunchError",
    "FluentConnectionError",
    "MeshImportError",
    "MeshValidationError",
    "ConfigurationError",
    "SolverConfigurationError",
    "InitializationError",
    "ExecutionError",
    "ResultExtractionError",
    "SessionCleanupError",
]
