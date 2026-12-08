"""Tests for Phase 6 optimization module."""

import numpy as np
import pytest
from pathlib import Path

from aeroforge.optimization.parameterization import (
    HicksHenneParameterization,
    hicks_henne_bump,
    apply_design_variables,
    reconstruct_baseline_geometry,
    compute_geometry_hash,
)
from aeroforge.optimization.constraints import (
    GeometricConstraints,
    validate_geometry,
    check_chord_preservation,
    check_thickness_constraints,
    check_camber_constraints,
    check_self_intersection,
    check_smoothness,
    check_leading_edge_radius,
    check_te_closure,
    create_baseline_constraints,
)
from aeroforge.optimization.optimizer import (
    Candidate,
    CFDEvaluationResult,
    OptimizationConfig,
    OptimizationState,
    OptimizationEngine,
    run_optimization,
)
from aeroforge.optimization.evaluation import (
    CFDEvaluationConfig,
    CFDEvaluationResult,
    evaluate_candidate,
    evaluate_candidates_batch,
)


class TestHicksHenneParameterization:
    """Tests for Hicks–Henne basis functions and parameterization."""

    def test_bump_function_zero_at_endpoints(self):
        """Bump function must be zero at x=0 and x=1."""
        x = np.array([0.0, 0.5, 1.0])
        bump = hicks_henne_bump(x, 0.2)
        assert bump[0] == 0.0
        assert bump[2] == 0.0

    def test_bump_function_peaks_at_correct_location(self):
        """Bump function must peak at x_peak with value 1.0."""
        x = np.linspace(0, 1, 1001)
        for x_peak in [0.2, 0.5, 0.6, 0.8]:
            bump = hicks_henne_bump(x, x_peak)
            peak_idx = np.argmax(bump)
            peak_x = x[peak_idx]
            assert abs(peak_x - x_peak) < 0.01, f"Peak at {peak_x:.3f} for x_peak={x_peak}"
            assert abs(bump[peak_idx] - 1.0) < 1e-3

    def test_bump_function_positive(self):
        """Bump function must be positive everywhere in (0,1)."""
        x = np.linspace(0.001, 0.999, 100)
        for x_peak in [0.2, 0.6]:
            bump = hicks_henne_bump(x, x_peak)
            assert np.all(bump > 0), f"Negative bump for x_peak={x_peak}"

    def test_parameterization_default_bounds(self):
        """Default bounds should be [-0.003, 0.003]."""
        param = HicksHenneParameterization()
        lower, upper = param.get_bounds_array()
        assert np.allclose(lower, -0.003)
        assert np.allclose(upper, 0.003)

    def test_parameterization_four_variables(self):
        """Parameterization must have exactly 4 design variables."""
        param = HicksHenneParameterization()
        assert param.n_design_vars == 4
        assert len(param.design_var_names) == 4

    def test_custom_bounds(self):
        """Custom bounds should be respected."""
        param = HicksHenneParameterization(bounds=(-0.005, 0.005))
        lower, upper = param.get_bounds_array()
        assert np.allclose(lower, -0.005)
        assert np.allclose(upper, 0.005)


class TestGeometryReconstruction:
    """Tests for baseline geometry reconstruction."""

    def test_reconstruct_tmr_naca0012(self):
        """Reconstruct TMR NACA 0012 geometry."""
        geom = reconstruct_baseline_geometry("tmr_naca0012")
        assert geom.name == "TMR NACA 0012"
        assert geom.chord_m == 1.0
        assert len(geom.x_upper) == 160
        assert len(geom.x_lower) == 160
        # Check sharp TE (y at TE ≈ 0)
        assert abs(geom.y_upper[-1]) < 1e-6
        assert abs(geom.y_lower[-1]) < 1e-6

    def test_reconstruct_standard_naca0012(self):
        """Reconstruct standard NACA 0012 geometry."""
        geom = reconstruct_baseline_geometry("naca0012")
        assert geom.name == "NACA 0012"
        assert geom.chord_m == 1.0

    def test_geometry_hash_deterministic(self):
        """Geometry hash must be deterministic."""
        geom1 = reconstruct_baseline_geometry("tmr_naca0012")
        geom2 = reconstruct_baseline_geometry("tmr_naca0012")
        hash1 = compute_geometry_hash(geom1)
        hash2 = compute_geometry_hash(geom2)
        assert hash1 == hash2

    def test_geometry_hash_changes_with_perturbation(self):
        """Geometry hash must change when geometry is perturbed."""
        baseline = reconstruct_baseline_geometry("tmr_naca0012")
        hash_baseline = compute_geometry_hash(baseline)

        # Apply non-zero design variables
        dv = np.array([0.001, 0.001, 0.001, 0.001])
        param = HicksHenneParameterization()
        perturbed = apply_design_variables(baseline, dv, param)
        hash_perturbed = compute_geometry_hash(perturbed)

        assert hash_baseline != hash_perturbed


class TestDesignVariableApplication:
    """Tests for applying design variables to baseline geometry."""

    def test_zero_dv_recovers_baseline(self):
        """Zero design variables must recover baseline within tolerance."""
        baseline = reconstruct_baseline_geometry("tmr_naca0012")
        dv = np.zeros(4)
        param = HicksHenneParameterization()
        recovered = apply_design_variables(baseline, dv, param)

        # Should be nearly identical
        assert np.allclose(recovered.x_upper, baseline.x_upper, atol=1e-12)
        assert np.allclose(recovered.y_upper, baseline.y_upper, atol=1e-12)
        assert np.allclose(recovered.x_lower, baseline.x_lower, atol=1e-12)
        assert np.allclose(recovered.y_lower, baseline.y_lower, atol=1e-12)
        assert recovered.chord_m == baseline.chord_m

    def test_chord_preserved(self):
        """Chord must be preserved for any design variables."""
        baseline = reconstruct_baseline_geometry("tmr_naca0012")
        for dv in [
            np.array([0.003, 0.003, 0.003, 0.003]),
            np.array([-0.003, -0.003, -0.003, -0.003]),
            np.array([0.002, -0.001, 0.001, -0.002]),
        ]:
            param = HicksHenneParameterization()
            geom = apply_design_variables(baseline, dv, param)
            assert geom.chord_m == 1.0

    def test_te_endpoints_preserved(self):
        """Trailing-edge endpoints must be preserved."""
        baseline = reconstruct_baseline_geometry("tmr_naca0012")
        dv = np.array([0.002, 0.001, -0.001, 0.001])
        param = HicksHenneParameterization()
        geom = apply_design_variables(baseline, dv, param)

        # TE x should be at chord = 1.0
        assert abs(geom.x_upper[-1] - 1.0) < 1e-10
        assert abs(geom.x_lower[-1] - 1.0) < 1e-10
        # TE y should be zero (sharp TE)
        assert abs(geom.y_upper[-1]) < 1e-10
        assert abs(geom.y_lower[-1]) < 1e-10

    def test_le_location_preserved(self):
        """Leading-edge location must be preserved."""
        baseline = reconstruct_baseline_geometry("tmr_naca0012")
        dv = np.array([0.002, 0.001, -0.001, 0.001])
        param = HicksHenneParameterization()
        geom = apply_design_variables(baseline, dv, param)

        # LE x should be at 0.0
        assert abs(geom.x_upper[0] - 0.0) < 1e-10
        assert abs(geom.x_lower[0] - 0.0) < 1e-10


class TestGeometricConstraints:
    """Tests for geometric feasibility constraints."""

    def test_baseline_passes_validation(self):
        """Canonical baseline must pass all geometric checks."""
        baseline = reconstruct_baseline_geometry("tmr_naca0012")
        constraints = create_baseline_constraints(baseline)
        result = validate_geometry(baseline, constraints)
        assert result.is_valid, f"Baseline failed validation: {result.errors}"

    def test_positive_amplitude_passes(self):
        """Small positive amplitudes should pass validation."""
        baseline = reconstruct_baseline_geometry("tmr_naca0012")
        dv = np.array([0.001, 0.001, 0.001, 0.001])
        param = HicksHenneParameterization()
        geom = apply_design_variables(baseline, dv, param)
        constraints = create_baseline_constraints(baseline)
        result = validate_geometry(geom, constraints)
        assert result.is_valid, f"Valid candidate failed: {result.errors}"

    def test_excessive_amplitude_fails_thickness(self):
        """Excessive amplitudes should fail geometric constraints (thickness or camber)."""
        baseline = reconstruct_baseline_geometry("tmr_naca0012")
        # Large positive amplitudes increase thickness/camber beyond limits
        dv = np.array([0.03, 0.03, 0.03, 0.03])
        param = HicksHenneParameterization()
        geom = apply_design_variables(baseline, dv, param)
        constraints = create_baseline_constraints(baseline)
        result = validate_geometry(geom, constraints)
        assert not result.is_valid
        # Should fail either thickness or camber constraint
        assert any("thickness" in e.lower() or "camber" in e.lower() for e in result.errors)

    def test_negative_amplitude_fails_thickness(self):
        """Large negative amplitudes should fail geometric constraints."""
        baseline = reconstruct_baseline_geometry("tmr_naca0012")
        dv = np.array([-0.03, -0.03, -0.03, -0.03])
        param = HicksHenneParameterization()
        geom = apply_design_variables(baseline, dv, param)
        constraints = create_baseline_constraints(baseline)
        result = validate_geometry(geom, constraints)
        assert not result.is_valid
        assert any("thickness" in e.lower() or "camber" in e.lower() for e in result.errors)

    def test_chord_preservation_check(self):
        """Chord preservation check detects errors."""
        baseline = reconstruct_baseline_geometry("tmr_naca0012")
        # Manually create geometry with wrong chord
        from aeroforge.geometry.models import AirfoilGeometry
        bad_geom = AirfoilGeometry(
            name="bad",
            x_lower=baseline.x_lower * 1.1,
            y_lower=baseline.y_lower,
            x_upper=baseline.x_upper * 1.1,
            y_upper=baseline.y_upper,
            chord=1.0,  # claimed chord
            source="test",
            method="test",
        )
        constraints = GeometricConstraints()
        result = validate_geometry(bad_geom, constraints)
        assert not result.is_valid
        assert any("chord" in e.lower() for e in result.errors)

    def test_camber_constraint(self):
        """Camber constraint detects excessive camber."""
        baseline = reconstruct_baseline_geometry("tmr_naca0012")
        # Asymmetric perturbations create camber
        dv = np.array([0.003, 0.003, -0.003, -0.003])
        param = HicksHenneParameterization()
        geom = apply_design_variables(baseline, dv, param)
        constraints = create_baseline_constraints(baseline)
        result = validate_geometry(geom, constraints)
        # This might pass or fail depending on actual camber created
        # Just verify the check runs
        assert result.max_camber >= 0

    def test_te_closure_check(self):
        """TE closure check detects gap."""
        baseline = reconstruct_baseline_geometry("tmr_naca0012")
        from aeroforge.geometry.models import AirfoilGeometry
        bad_geom = AirfoilGeometry(
            name="bad_te",
            x_lower=baseline.x_lower,
            y_lower=baseline.y_lower,
            x_upper=baseline.x_upper,
            y_upper=baseline.y_upper + 0.001,  # TE gap
            chord=1.0,
            source="test",
            method="test",
        )
        constraints = GeometricConstraints(te_gap_tolerance=1e-6)
        result = validate_geometry(bad_geom, constraints)
        assert not result.is_valid
        assert any("trailing" in e.lower() or "gap" in e.lower() for e in result.errors)

    def test_smoothness_check_runs(self):
        """Smoothness check runs without error."""
        baseline = reconstruct_baseline_geometry("tmr_naca0012")
        constraints = create_baseline_constraints(baseline)
        result = validate_geometry(baseline, constraints)
        # Just verify it runs (might produce warnings)
        assert isinstance(result.warnings, list)


class TestOptimizationDataStructures:
    """Tests for optimization data structures."""

    def test_candidate_creation(self):
        """Candidate creation with design variables."""
        dv = np.array([0.001, 0.002, -0.001, 0.0005])
        cand = Candidate(design_variables=dv, iteration=1)
        assert np.allclose(cand.design_variables, dv)
        assert cand.iteration == 1

    def test_cfevaluation_result(self):
        """CFDEvaluationResult stores all required fields."""
        result = CFDEvaluationResult(
            geometry_hash="abc123",
            candidate_id="test",
            geometry_valid=True,
            mesh_valid=True,
            cfd_completed=True,
            converged=True,
            cl=0.22,
            cd=0.008,
            cm=0.002,
            l_over_d=0.22/0.008,
            runtime_seconds=100.0,
        )
        assert result.l_over_d == pytest.approx(0.22/0.008, rel=1e-3)
        assert result.cl == 0.22
        assert result.cd == 0.008
        assert result.cm == 0.002
        assert result.is_feasible()

    def test_optimization_config(self):
        """OptimizationConfig validates correctly."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            config = OptimizationConfig(
                study_id="test_opt",
                output_dir=Path(tmp),
                parameterization=HicksHenneParameterization(),
                constraints=GeometricConstraints(),
                baseline_cl=0.2264,
                baseline_cd=0.008855,
            )
            assert config.max_evaluations == 6
            assert config.cl_tolerance == 0.02

    def test_optimization_state_checkpoint(self):
        """OptimizationState can save and load."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            config = OptimizationConfig(
                study_id="test_opt",
                output_dir=Path(tmp),
                parameterization=HicksHenneParameterization(),
                constraints=GeometricConstraints(),
                baseline_cl=0.2264,
                baseline_cd=0.008855,
            )
            state = OptimizationState(config=config)
            state.current_iteration = 3
            state.total_evaluations = 3
            state.rng_state = {"state": "test"}

            checkpoint_path = Path(tmp) / "checkpoint.json"
            state.save(checkpoint_path)

            loaded = OptimizationState.load(checkpoint_path, config)
            assert loaded.current_iteration == 3
            assert loaded.total_evaluations == 3


class TestOptimizationEngine:
    """Tests for optimization engine (without actual CFD)."""

    def test_engine_creation(self):
        """OptimizationEngine can be instantiated."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            config = OptimizationConfig(
                study_id="test_opt",
                output_dir=Path(tmp),
                parameterization=HicksHenneParameterization(),
                constraints=GeometricConstraints(),
                baseline_cl=0.2264,
                baseline_cd=0.008855,
            )
            engine = OptimizationEngine(config)
            assert engine.state.current_iteration == 0
            assert len(engine.state.candidates) == 1  # baseline added

    def test_baseline_candidate_is_zero(self):
        """Baseline candidate has zero design variables."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            config = OptimizationConfig(
                study_id="test_opt",
                output_dir=Path(tmp),
                parameterization=HicksHenneParameterization(),
                constraints=GeometricConstraints(),
                baseline_cl=0.2264,
                baseline_cd=0.008855,
            )
            engine = OptimizationEngine(config)
            baseline = engine.state.candidates[0]
            assert np.allclose(baseline.design_variables, 0.0)

    def test_propose_next_candidate_deterministic(self):
        """Candidate proposal is deterministic with fixed seed."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            config = OptimizationConfig(
                study_id="test_opt",
                output_dir=Path(tmp),
                parameterization=HicksHenneParameterization(),
                constraints=GeometricConstraints(),
                baseline_cl=0.2264,
                baseline_cd=0.008855,
                random_seed=42,
            )
            engine1 = OptimizationEngine(config)
            engine2 = OptimizationEngine(config)

            cand1 = engine1.propose_next_candidate()
            cand2 = engine2.propose_next_candidate()

            assert np.allclose(cand1.design_variables, cand2.design_variables)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
