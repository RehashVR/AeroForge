"""Custom exceptions for the AeroForge core engineering framework."""


class AeroForgeError(Exception):
    """Base exception for all AeroForge errors."""
    pass


class InvalidInputError(AeroForgeError):
    """Raised when an input value is invalid or out of physical range."""
    pass


class DimensionError(AeroForgeError):
    """Raised when dimensional analysis fails (incompatible units)."""
    pass


class UnitConversionError(AeroForgeError):
    """Raised when unit conversion fails."""
    pass


class PhysicallyImpossibleError(AeroForgeError):
    """Raised when a physically impossible combination of parameters is given."""
    pass