"""Unit tests for CFD configuration and models (no Fluent required)."""

import sys
import os
import math

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest

from aeroforge.cfd.config import (
    CFDConfiguration,
    OperatingConditions,
    PhysicsConfiguration,
    NumericalConfiguration,
    OutputConfiguration,
)
from aeroforge.cfd.models import CFDResult, RunState


class TestOperatingConditions:
    """Test operating conditions and derived quantities."""

    def test_defaults_match_reference_case(self):
        """Default operating conditions match the Phase 4 reference case."""
        op = OperatingConditions()
        assert op.freestream_velocity == 30.0
        assert op.density == 1.225
        assert op.dynamic_viscosity == 1.7894e-5
        assert op.temperature == 288.15
        assert op.operating_pressure == 101325.0
        assert op.chord == 1.0
        assert op.angle_of_attack == 2.0

    def test_reynolds_number(self):
        """Reynolds number matches the expected ~2.05e6."""
        op = OperatingConditions()
        re = op.reynolds_number
        assert 2.0e6 < re < 2.1e6, f"Re={re:.4e} out of expected range"

    def test_mach_number(self):
        """Mach number matches the expected ~0.088."""
        op = OperatingConditions()
        ma = op.mach_number
        assert 0.08 < ma < 0.09, f"Ma={ma:.4f} out of expected range"

    def test_velocity_components_aoa(self):
        """Velocity components are correctly decomposed by AoA."""
        cfg = CFDConfiguration(angle_of_attack=0.0)
        ux, uy = cfg.freestream_velocity_components()
        assert ux == pytest.approx(30.0)
        assert uy == pytest.approx(0.0)

        cfg = CFDConfiguration(angle_of_attack=45.0)
        ux, uy = cfg.freestream_velocity_components()
        assert ux == pytest.approx(30.0 * math.cos(math.radians(45.0)))
        assert uy == pytest.approx(30.0 * math.sin(math.radians(45.0)))

    def test_lift_drag_directions(self):
        """Lift and drag directions are orthonormal and AoA-dependent."""
        cfg = CFDConfiguration(angle_of_attack=0.0)
        ld = cfg.lift_direction()
        dd = cfg.drag_direction()
        assert ld == pytest.approx((0.0, 1.0))
        assert dd == pytest.approx((1.0, 0.0))

        # At 0 AoA, lift and drag should be orthogonal
        dot = ld[0] * dd[0] + ld[1] * dd[1]
        assert dot == pytest.approx(0.0)
        # Unit length
        assert math.hypot(*ld) == pytest.approx(1.0)
        assert math.hypot(*dd) == pytest.approx(1.0)


class TestCFDConfiguration:
    """Test top-level CFD configuration."""

    def test_reference_area(self):
        """Reference area = chord * unit span."""
        cfg = CFDConfiguration(chord=1.0)
        assert cfg.reference_area() == pytest.approx(1.0)
        cfg = CFDConfiguration(chord=2.0)
        assert cfg.reference_area() == pytest.approx(2.0)

    def test_processor_count_student_limit(self):
        """Student license limits processors to 4."""
        cfg = CFDConfiguration(processor_count=4)
        assert cfg.processor_count == 4
        with pytest.raises(Exception):
            CFDConfiguration(processor_count=8)

    def test_invalid_aoa(self):
        """Angle of attack outside [-45, 45] is rejected."""
        with pytest.raises(Exception):
            CFDConfiguration(angle_of_attack=90.0)

    def test_serializable(self):
        """Configuration can be serialized to dict."""
        cfg = CFDConfiguration()
        d = cfg.model_dump()
        assert "airfoil_name" in d
        assert "operating" in d
        assert "physics" in d


class TestCFDResult:
    """Test CFD result model."""

    def test_default_result(self):
        r = CFDResult()
        assert r.converged is False
        assert r.total_iterations == 0
        assert r.lift_coefficient is None

    def test_result_with_values(self):
        r = CFDResult(
            converged=True,
            total_iterations=250,
            lift_coefficient=0.85,
            drag_coefficient=0.02,
        )
        assert r.converged is True
        assert r.lift_coefficient == pytest.approx(0.85)


class TestRunState:
    """Test run state transitions."""

    def test_valid_transitions(self):
        assert RunState.MESH_IMPORTED in RunState.valid_transitions(
            RunState.CREATED
        )
        assert RunState.CONVERGED in RunState.valid_transitions(
            RunState.RUNNING
        )
        assert RunState.NOT_CONVERGED in RunState.valid_transitions(
            RunState.RUNNING
        )
        assert RunState.valid_transitions(RunState.FAILED) == []

    def test_transition_to(self):
        from aeroforge.cfd.config import CFDConfiguration, CFDCase

        cfg = CFDConfiguration()
        case = CFDCase(config=cfg)
        assert case.run_state == RunState.CREATED
        case.transition_to(RunState.MESH_IMPORTED)
        assert case.run_state == RunState.MESH_IMPORTED


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
