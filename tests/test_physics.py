"""Tests for AeroForge physics module - core calculations."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import pytest
from aeroforge.core import units, constants, validation
from aeroforge.core.units import Q, ureg, is_dimensionless
from aeroforge.core.constants import GAMMA_AIR, R_DRY_AIR
from aeroforge.core.exceptions import (
    AeroForgeError,
    InvalidInputError,
    DimensionError,
)


class TestCoreConstants:
    """Test core constant values."""

    def test_gamma_air_value(self):
        """Gamma (ratio of specific heats) for air."""
        assert constants.GAMMA_AIR == 1.4

    def test_get_gamma_air(self):
        """Get gamma for air."""
        gamma = constants.get_gamma_air()
        assert gamma == 1.4

    def test_r_dry_air_value(self):
        """Gas constant for dry air."""
        assert constants.R_DRY_AIR == 287.058

    def test_get_r_dry_air(self):
        """Get gas constant for dry air."""
        r = constants.get_r_dry_air()
        assert r == 287.058

    def test_standard_pressure(self):
        """Standard pressure."""
        assert constants.P_STANDARD == 101325.0

    def test_standard_temperature(self):
        """Standard temperature."""
        assert constants.T_STANDARD == 288.15

    def test_standard_density(self):
        """Standard density."""
        assert constants.RO_STANDARD == 1.225


class TestUnitOperations:
    """Test unit operations."""

    def test_validate_positive(self):
        """validate_positive should accept positive values."""
        import inspect
        from aeroforge.core.validation import validate_positive
        # Should not raise for positive value
        try:
            validate_positive(1.0, "test")
        except Exception:
            pytest.fail("validate_positive raised unexpectedly for positive value")

    def test_validate_positive_fails(self):
        """validate_positive should reject non-positive values."""
        import inspect
        from aeroforge.core.validation import validate_positive
        # Should raise for non-positive value
        with pytest.raises((ValueError, InvalidInputError)):
            validate_positive(0.0, "test")
        with pytest.raises((ValueError, InvalidInputError)):
            validate_positive(-1.0, "test")

    def test_validate_non_negative(self):
        """validate_non_negative should accept non-negative values."""
        from aeroforge.core.validation import validate_non_negative
        try:
            validate_non_negative(0.0, "test")
            validate_non_negative(1.0, "test")
        except Exception:
            pytest.fail("validate_non_negative raised unexpectedly for non-negative value")

    def test_validate_non_negative_fails(self):
        """validate_non_negative should reject negative values."""
        from aeroforge.core.validation import validate_non_negative
        with pytest.raises((ValueError, InvalidInputError)):
            validate_non_negative(-1.0, "test")

