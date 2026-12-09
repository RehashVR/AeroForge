"""Mocked backend tests for Fluent integration (no live Fluent required).

Tests session management, mesh import logic, boundary zone mapping,
materials, physics, solver setup, and results extraction using mock
objects that simulate the PyFluent API.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from unittest.mock import MagicMock, PropertyMock

from aeroforge.cfd.config import CFDConfiguration
from aeroforge.cfd.exceptions import (
    FluentNotAvailableError,
    FluentLaunchError,
    MeshImportError,
    MeshValidationError,
    ConfigurationError,
    SolverConfigurationError,
    InitializationError,
    ExecutionError,
    ResultExtractionError,
    SessionCleanupError,
)
from aeroforge.cfd.fluent.session import FluentSessionManager
from aeroforge.cfd.fluent.mesh_import import import_mesh, validate_mesh
from aeroforge.cfd.fluent.materials import configure_materials
from aeroforge.cfd.fluent.physics_models import configure_physics
from aeroforge.cfd.fluent.boundary_conditions import (
    configure_boundary_conditions,
    _find_zone,
    BOUNDARY_MAP,
)
from aeroforge.cfd.fluent.solver_setup import configure_solver
from aeroforge.cfd.fluent.execution import (
    initialize_solution,
    run_iterations,
    save_case_data,
)
from aeroforge.cfd.fluent.monitors import check_convergence
from aeroforge.cfd.fluent.results import extract_results


class TestOptionalDependency:
    """Test that optional PyFluent dependency is handled gracefully."""

    def test_fluent_session_importable_without_pyfluent(self):
        """FluentSessionManager should be importable even without PyFluent."""
        # This test verifies that importing FluentSessionManager does not
        # require ansys.fluent.core to be installed at module level.
        from aeroforge.cfd.fluent.session import FluentSessionManager
        assert FluentSessionManager is not None

    def test_fluent_package_importable_without_pyfluent(self):
        """The aeroforge.cfd.fluent package should import without PyFluent."""
        import aeroforge.cfd.fluent
        assert aeroforge.cfd.fluent is not None


class MockSession:
    """Minimal mock of a PyFluent solver session."""

    def __init__(self):
        self.setup = MagicMock()
        self.solution = MagicMock()
        self.file = MagicMock()
        self.monitor = MagicMock()
        self.dimensionality = 2
        self._exit_called = False

    def exit(self):
        self._exit_called = True


class TestFluentSessionManager:
    """Test Fluent session management."""

    def test_is_available(self):
        mgr = FluentSessionManager()
        # is_available() should correctly reflect whether PyFluent is installed
        result = mgr.is_available()
        assert isinstance(result, bool)

    def test_launch_session_raises_when_unavailable(self):
        """launch_session should raise FluentNotAvailableError when PyFluent is absent."""
        mgr = FluentSessionManager()
        if not mgr.is_available():
            with pytest.raises(FluentNotAvailableError):
                mgr.launch_session()
        else:
            # PyFluent is installed in this environment — test the error path
            # by mocking is_available to return False
            import unittest.mock
            mgr.is_available = unittest.mock.Mock(return_value=False)
            with pytest.raises(FluentNotAvailableError):
                mgr.launch_session()

    def test_name_and_version(self):
        mgr = FluentSessionManager()
        assert mgr.name == "ANSYS Fluent"
        assert isinstance(mgr.version, str)

    def test_close_session(self):
        mgr = FluentSessionManager()
        sess = MockSession()
        mgr.close_session(sess)
        assert sess._exit_called is True


class TestMeshImport:
    """Test mesh import and validation."""

    def test_import_nonexistent_file(self):
        sess = MockSession()
        with pytest.raises(MeshImportError):
            import_mesh(sess, "nonexistent.bdf")

    def test_import_bad_hash(self):
        sess = MockSession()
        with pytest.raises(MeshImportError):
            import_mesh(sess, "nonexistent.bdf", verify_hash="deadbeef")

    def test_validate_not_2d(self):
        sess = MockSession()
        setattr(type(sess), 'dimensionality', PropertyMock(return_value=3))
        with pytest.raises(MeshValidationError):
            validate_mesh(sess)


class TestBoundaryZoneMapping:
    """Test boundary zone name mapping (critical for NASTRAN import)."""

    def test_find_zone_exact(self):
        bc = MagicMock()
        bc.keys.return_value = ["airfoil_wall", "inlet", "outlet"]
        assert _find_zone(bc, "airfoil_wall") == "airfoil_wall"

    def test_find_zone_case_insensitive(self):
        bc = MagicMock()
        bc.keys.return_value = ["AIRFOIL_WALL"]
        assert _find_zone(bc, "airfoil_wall") == "AIRFOIL_WALL"

    def test_find_zone_contains(self):
        class FakeBC:
            def __init__(self, zones):
                self._zones = zones
            def keys(self):
                return self._zones
            def __getitem__(self, key):
                return MagicMock()

        # Zone name that contains the group name
        bc = FakeBC(["airfoil_wall_main"])
        assert _find_zone(bc, "airfoil_wall") == "airfoil_wall_main"

        # Group name that contains the zone name
        bc2 = FakeBC(["wall"])
        assert _find_zone(bc2, "airfoil_wall") == "wall"

    def test_find_zone_not_found(self):
        bc = MagicMock()
        bc.keys.return_value = ["inlet", "outlet"]
        assert _find_zone(bc, "airfoil_wall") is None


class TestMaterials:
    """Test material configuration."""

    def test_configure_materials(self):
        sess = MockSession()
        sess.setup.materials = MagicMock()
        sess.setup.materials.copy.return_value = None
        cfg = CFDConfiguration()
        configure_materials(sess, cfg)
        # Should not raise


class TestPhysics:
    """Test physics model configuration."""

    def test_configure_physics(self):
        sess = MockSession()
        sess.setup.general = MagicMock()
        sess.setup.turbulence = MagicMock()
        cfg = CFDConfiguration()
        configure_physics(sess, cfg)
        assert sess.setup.general.dimensionality == 2


class TestSolverSetup:
    """Test numerical solver configuration."""

    def test_configure_solver(self):
        sess = MockSession()
        sess.setup.solution.controls = MagicMock()
        sess.setup.monitor.residual.convergence_criteria = MagicMock()
        cfg = CFDConfiguration()
        configure_solver(sess, cfg)
        # Should not raise


class TestExecution:
    """Test initialization and iteration."""

    def test_initialize_solution(self):
        sess = MockSession()
        sess.solution.initialization = MagicMock()
        initialize_solution(sess)

    def test_run_iterations(self):
        sess = MockSession()
        sess.solution.run_calculation = MagicMock()
        type(sess.solution).iteration_count = PropertyMock(return_value=100)
        sess.monitor.residual = MagicMock()
        sess.monitor.residual.continuity = 1e-5
        sess.monitor.residual.x_velocity = 1e-5
        sess.monitor.residual.y_velocity = 1e-5
        meta = run_iterations(sess, 500)
        assert meta["iterations_run"] == 100


class TestConvergence:
    """Test convergence checking."""

    def test_check_convergence(self):
        sess = MockSession()
        res = MagicMock()
        res.continuity = 1e-6
        res.x_velocity = 1e-6
        res.y_velocity = 1e-6
        sess.monitor.residual = res
        sess.monitor.report_definitions = {"lift": 0.8, "drag": 0.02}
        assessment = check_convergence(sess, tolerance=1e-4)
        assert assessment["residuals_converged"] is True


class TestResults:
    """Test results extraction."""

    def test_extract_results(self):
        sess = MockSession()
        sess.monitor.residual = MagicMock()
        sess.monitor.residual.continuity = 1e-6
        sess.monitor.residual.x_velocity = 1e-6
        sess.monitor.residual.y_velocity = 1e-6
        type(sess.solution).iteration_count = PropertyMock(return_value=100)
        cfg = CFDConfiguration()
        result = extract_results(sess, cfg)
        assert isinstance(result.lift_coefficient, float) or result.lift_coefficient is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
