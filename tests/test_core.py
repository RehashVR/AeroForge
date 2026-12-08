"""Tests for AeroForge core engineering framework."""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from aeroforge.core.exceptions import (
    AeroForgeError,
    InvalidInputError,
    DimensionError,
    PhysicallyImpossibleError,
)
from aeroforge.core.validation import (
    validate_positive,
    validate_non_negative,
    validate_density,
    validate_velocity,
    validate_temperature,
    validate_characteristic_length,
    validate_dynamic_viscosity,
    validate_specific_heat_ratio,
    validate_mach_number,
    validate_reynolds_number,
)
from aeroforge.core.constants import (
    GAMMA_AIR,
    R_DRY_AIR,
    get_gamma_air,
    get_r_dry_air,
    get_standard_pressure,
    get_standard_temperature,
    get_standard_density,
)


class TestConstants:
    """Test physical constants."""

    def test_gamma_air_value(self):
        """Gamma for air should be 1.4."""
        assert GAMMA_AIR == 1.4

    def test_get_gamma_air(self):
        """get_gamma_air() should return 1.4."""
        assert get_gamma_air() == 1.4

    def test_r_dry_air_value(self):
        """R_dry_air should be ~287.058."""
        assert abs(R_DRY_AIR - 287.058) < 1e-3

    def test_get_r_dry_air(self):
        """get_r_dry_air() should return ~287.058."""
        assert abs(get_r_dry_air() - 287.058) < 1e-3

    def test_standard_pressure(self):
        """Standard pressure should be 101325 Pa."""
        assert abs(get_standard_pressure() - 101325.0) < 1e-3

    def test_standard_temperature(self):
        """Standard temperature should be 288.15 K."""
        assert abs(get_standard_temperature() - 288.15) < 1e-3

    def test_standard_density(self):
        """Standard density should be 1.225 kg/m³."""
        assert abs(get_standard_density() - 1.225) < 1e-3


class TestValidation:
    """Test input validation functions."""

    def test_validate_positive(self):
        """validate_positive should pass for positive values."""
        validate_positive(5.0, "test")
        validate_positive(0.001, "test")

    def test_validate_positive_fails(self):
        """validate_positive should fail for non-positive values."""
        import pytest
        with pytest.raises(InvalidInputError):
            validate_positive(0, "test")
        with pytest.raises(InvalidInputError):
            validate_positive(-1, "test")

    def test_validate_non_negative(self):
        """validate_non_negative should pass for non-negative values."""
        validate_non_negative(0, "test")
        validate_non_negative(5.0, "test")

    def test_validate_non_negative_fails(self):
        """validate_non_negative should fail for negative values."""
        import pytest
        with pytest.raises(InvalidInputError):
            validate_non_negative(-1, "test")

    def test_validate_density(self):
        """validate_density should pass for positive density."""
        validate_density(1.225)
        validate_density(0.5)

    def test_validate_density_fails(self):
        """validate_density should fail for non-positive density."""
        import pytest
        with pytest.raises(InvalidInputError):
            validate_density(0)
        with pytest.raises(InvalidInputError):
            validate_density(-0.5)

    def test_validate_velocity(self):
        """validate_velocity should pass for non-negative velocity."""
        validate_velocity(0)
        validate_velocity(50.0)

    def test_validate_velocity_fails(self):
        """validate_velocity should fail for negative velocity."""
        import pytest
        with pytest.raises(InvalidInputError):
            validate_velocity(-10.0)

    def test_validate_temperature(self):
        """validate_temperature should pass for positive temperature."""
        validate_temperature(288.15)
        validate_temperature(300.0)

    def test_validate_temperature_fails(self):
        """validate_temperature should fail for non-positive temperature."""
        import pytest
        with pytest.raises(InvalidInputError):
            validate_temperature(0)
        with pytest.raises(InvalidInputError):
            validate_temperature(-50.0)

    def test_validate_characteristic_length(self):
        """validate_characteristic_length should pass for positive length."""
        validate_characteristic_length(1.0)
        validate_characteristic_length(0.05)

    def test_validate_characteristic_length_fails(self):
        """validate_characteristic_length should fail for non-positive length."""
        import pytest
        with pytest.raises(InvalidInputError):
            validate_characteristic_length(0)
        with pytest.raises(InvalidInputError):
            validate_characteristic_length(-0.1)

    def test_validate_dynamic_viscosity(self):
        """validate_dynamic_viscosity should pass for positive viscosity."""
        validate_dynamic_viscosity(1.8e-5)

    def test_validate_dynamic_viscosity_fails(self):
        """validate_dynamic_viscosity should fail for non-positive viscosity."""
        import pytest
        with pytest.raises(InvalidInputError):
            validate_dynamic_viscosity(0)
        with pytest.raises(InvalidInputError):
            validate_dynamic_viscosity(-1e-6)

    def test_validate_specific_heat_ratio(self):
        """validate_specific_heat_ratio should pass for valid gamma."""
        validate_specific_heat_ratio(1.4)
        validate_specific_heat_ratio(1.3)
        validate_specific_heat_ratio(1.67)

    def test_validate_specific_heat_ratio_fails_low(self):
        """validate_specific_heat_ratio should fail for gamma <= 1."""
        import pytest
        with pytest.raises(InvalidInputError):
            validate_specific_heat_ratio(1.0)
        with pytest.raises(InvalidInputError):
            validate_specific_heat_ratio(0.8)

    def test_validate_specific_heat_ratio_fails_high(self):
        """validate_specific_heat_ratio should fail for implausibly high gamma."""
        import pytest
        with pytest.raises(InvalidInputError):
            validate_specific_heat_ratio(3.5)

    def test_validate_mach_number(self):
        """validate_mach_number should pass for non-negative Mach."""
        validate_mach_number(0)
        validate_mach_number(0.8)
        validate_mach_number(2.0)

    def test_validate_mach_number_fails(self):
        """validate_mach_number should fail for negative Mach."""
        import pytest
        with pytest.raises(InvalidInputError):
            validate_mach_number(-0.1)

    def test_validate_reynolds_number(self):
        """validate_reynolds_number should pass for positive Re."""
        validate_reynolds_number(1e6)
        validate_reynolds_number(100.0)

    def test_validate_reynolds_number_fails(self):
        """validate_reynolds_number should fail for non-positive Re."""
        import pytest
        with pytest.raises(InvalidInputError):
            validate_reynolds_number(0)
        with pytest.raises(InvalidInputError):
            validate_reynolds_number(-100.0)


class TestExceptions:
    """Test custom exceptions."""

    def test_aeroforge_error(self):
        """AeroForgeError should be catchable."""
        try:
            raise AeroForgeError("test error")
        except AeroForgeError:
            pass

    def test_invalid_input_error(self):
        """InvalidInputError should be catchable."""
        try:
            raise InvalidInputError("test input error")
        except InvalidInputError:
            pass

    def test_dimension_error(self):
        """DimensionError should be catchable."""
        try:
            raise DimensionError("test dimension error")
        except DimensionError:
            pass