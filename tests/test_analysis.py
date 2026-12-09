#!/usr/bin/env python
"""Phase 5 regression tests: aerodynamic analysis subsystem.

All tests use synthetic/reproducible fixtures; none depend on manual
CFD runs or prior solver executions.
"""

import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from aeroforge.analysis.history import (
    parse_su2_history, history_column, assess_residuals,
    assess_force_stability, assess_convergence, RESIDUAL_COLUMNS,
)
from aeroforge.analysis.forces import (
    ReferenceQuantities, project_forces, coefficients_from_forces,
    independent_wall_force,
)
from aeroforge.analysis.surface import (
    read_vtu_appended, classify_surfaces, yplus_statistics, extract_surface,
)
from aeroforge.analysis.grid_convergence import (
    richardson_gci, effective_grid_spacing, gci_table,
)
from aeroforge.analysis.metrics import error_metrics, paired_samples
from aeroforge.analysis.experimental import (
    ladson_forces, ladson_pre_stall, gregory_cp, interpolate_ladson_cl,
    interpolate_ladson_cd, GREGORY_CP_BY_ALPHA, PROVENANCE,
)
from aeroforge.meshing.rans_profile import (
    FlowConditions, flat_plate_skin_friction, friction_velocity,
    first_cell_height, design_inflation, build_mesh_levels,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def synthetic_history(tmp_path):
    """A synthetic SU2 history with residuals decaying 6 orders and
    force coefficients converging to steady values."""
    n = 250
    rows = ['"Time_Iter","Outer_Iter","Inner_Iter",     "rms[P]"     ,'
            '     "rms[U]"     ,     "rms[V]"     ,     "rms[k]"     ,'
            '     "rms[w]"     ,"CL","CD","CM"']
    rng = np.random.default_rng(42)
    for i in range(n):
        decay = -1.0 - 6.0 * i / (n - 1)  # -1 down to -7 decades
        osc = 0.005 * math.exp(-6.0 * i / (n - 1))  # reduced amplitude for better convergence
        cl = 0.2200 + osc * math.sin(0.7 * i) + rng.normal(0, 1e-5)
        cd = 0.00820 + 0.2 * osc * math.sin(0.9 * i) + rng.normal(0, 1e-6)
        cm = -0.0050 + 0.2 * osc * math.sin(0.5 * i) + rng.normal(0, 1e-6)
        rows.append(
            f"0,0,{i},{decay:.6f},{decay - 0.1:.6f},{decay - 0.2:.6f},"
            f"{decay - 0.3:.6f},{decay - 0.4:.6f},{cl:.8f},{cd:.8f},{cm:.8f}")
    path = tmp_path / "history.csv"
    path.write_text("\n".join(rows), encoding="utf-8")
    return path


@pytest.fixture
def unstable_history(tmp_path):
    """A synthetic history whose force coefficients oscillate forever."""
    n = 250
    rows = ['"Time_Iter","Outer_Iter","Inner_Iter",     "rms[P]"     ,"CL"']
    for i in range(n):
        decay = -1.0 - 5.0 * i / (n - 1)
        cl = 0.22 + 0.05 * math.sin(2.0 * i)   # sustained oscillation
        rows.append(f"0,0,{i},{decay:.6f},{cl:.8f}")
    path = tmp_path / "history_osc.csv"
    path.write_text("\n".join(rows), encoding="utf-8")
    return path


@pytest.fixture
def square_wall():
    """A 1x1 square wall polygon (CCW) with uniform pressure/shear."""
    pts = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=float)
    p = np.full(4, 100.0)
    tau = np.zeros(4)
    return pts, p, tau


# ---------------------------------------------------------------------------
# Reference-quantity verification (Section 2)
# ---------------------------------------------------------------------------

class TestReferenceQuantities:
    def setup_method(self):
        self.ref = ReferenceQuantities(
            chord=1.0, velocity=30.0, density=1.225,
            dynamic_viscosity=1.7894e-5, temperature=288.15, alpha_deg=2.0)

    def test_dynamic_pressure(self):
        assert abs(self.ref.dynamic_pressure - 551.25) < 1e-9

    def test_reynolds(self):
        assert abs(self.ref.reynolds - 2.0537e6) / 2.0537e6 < 0.001

    def test_mach(self):
        assert abs(self.ref.mach - 0.0881) < 0.005

    def test_freestream_vector_single_application(self):
        vx, vy = self.ref.freestream_vector
        assert abs(vx - 30.0 * math.cos(math.radians(2))) < 1e-12
        assert abs(vy - 30.0 * math.sin(math.radians(2))) < 1e-12
        # Magnitude preserved
        assert abs(math.hypot(vx, vy) - 30.0) < 1e-12

    def test_lift_direction_positive_at_alpha2(self):
        ex, ey = self.ref.lift_direction
        assert ey > 0.99 and abs(ex) < 0.04  # nearly straight up

    def test_drag_direction_along_freestream(self):
        dx, dy = self.ref.drag_direction
        assert dx > 0.99 and abs(dy - math.sin(math.radians(2))) < 1e-9

    def test_orthonormal_directions(self):
        lift_dir = self.ref.lift_direction
        drag_dir = self.ref.drag_direction
        assert abs(lift_dir[0] * drag_dir[0] + lift_dir[1] * drag_dir[1]) < 1e-12
        assert abs(math.hypot(*lift_dir) - 1.0) < 1e-12

    def test_verify_all_match(self):
        checks = self.ref.verify()
        for name, (computed, expected, ok) in checks.items():
            assert ok, f"{name}: computed={computed} expected={expected}"


class TestForceProjection:
    def test_project_pure_x_force_alpha2(self):
        lift, drag = project_forces(10.0, 0.0, 2.0)
        a = math.radians(2)
        assert abs(lift - (-10.0 * math.sin(a))) < 1e-12
        assert abs(drag - 10.0 * math.cos(a)) < 1e-12

    def test_project_vertical_force_is_lift(self):
        lift, drag = project_forces(0.0, 10.0, 0.0)
        assert abs(lift - 10.0) < 1e-12
        assert abs(drag) < 1e-12

    def test_coefficients_unit_reference(self):
        c = coefficients_from_forces(551.25, 5.5125, 0.0, 551.25, 1.0, 1.0)
        assert abs(c["CL"] - 1.0) < 1e-12
        assert abs(c["CD"] - 0.01) < 1e-12
        assert abs(c["LD"] - 100.0) < 1e-9


class TestIndependentWallForce:
    def test_uniform_pressure_square_net_force(self, square_wall):
        pts, p, tau = square_wall
        fx, fy, mz = independent_wall_force(pts, p, tau, 0.0)
        # Closed polygon with uniform pressure has zero net force.
        assert abs(fx) < 1e-9 and abs(fy) < 1e-9

    def test_pressure_on_flat_plate(self):
        # Open concept: use a degenerate "closed" loop is invalid; instead
        # verify a single-edge contribution via a thin rectangle.
        _w, h = 1.0, 1e-6
        pts = np.array([[0, 0], [1, 0], [1, h], [0, h]], dtype=float)
        p = np.array([0.0, 0.0, 100.0, 100.0])  # pressure on top only
        fx, fy, mz = independent_wall_force(pts, p, np.zeros(4), 0.0)
        assert abs(fy + 100.0 * 1.0) < 1e-6  # downward reaction, N per unit span

    def test_shear_along_plate(self):
        _w, h = 1.0, 1e-6
        pts = np.array([[0, 0], [1, 0], [1, h], [0, h]], dtype=float)
        tau = np.array([10.0, 10.0, 0.0, 0.0])
        fx, fy, mz = independent_wall_force(pts, np.zeros(4), tau, 0.0)
        assert abs(fx - 10.0) < 1e-6  # shear along +x on bottom edge

    def test_moment_about_quarter_chord(self):
        # Upward force 1 N uniformly at x=0.5..1.5 on a plate at y=0
        pts = np.array([[0.5, 0], [1.5, 0], [1.5, 1e-6], [0.5, 1e-6]], float)
        p = np.array([0.0, 0.0, -1.0, -1.0])  # negative p => upward force on body
        fx, fy, mz = independent_wall_force(pts, p, np.zeros(4), 0.0)
        assert abs(fy - 1.0) < 1e-6
        # Force center at x=1.0, moment arm = 1.0 - 0.25 = 0.75m
        # Positive moment (nose-up) = 0.75 * 1.0 = 0.75
        assert abs(mz - 0.75) < 1e-6


# ---------------------------------------------------------------------------
# History parsing and convergence (Section 5)
# ---------------------------------------------------------------------------

class TestHistoryParsing:
    def test_parse_columns(self, synthetic_history):
        recs = parse_su2_history(str(synthetic_history))
        assert len(recs) == 250
        assert "rms[P]" in recs[0]
        assert "CL" in recs[0]

    def test_history_column_extraction(self, synthetic_history):
        recs = parse_su2_history(str(synthetic_history))
        cl = history_column(recs, "CL")
        assert len(cl) == 250
        assert abs(cl[-1] - 0.22) < 0.01

    def test_missing_column_raises(self, synthetic_history):
        recs = parse_su2_history(str(synthetic_history))
        with pytest.raises(KeyError):
            history_column(recs, "NOT_A_COLUMN")


class TestConvergence:
    def test_converged_case_detected(self, synthetic_history):
        recs = parse_su2_history(str(synthetic_history))
        report = assess_convergence(recs, max_iterations_configured=250,
                                    required_orders=4.0,
                                    force_window=100, force_tol_range=1e-2,
                                    force_tol_oscillations=50)
        assert report.converged
        assert report.min_residual_orders >= 5.5
        assert all(s.drop_achieved for s in report.residual_summaries)
        assert all(f.stable for f in report.force_stabilities)

    def test_iteration_limit_flagged(self, synthetic_history):
        recs = parse_su2_history(str(synthetic_history))
        report = assess_convergence(recs, max_iterations_configured=200)
        assert report.hit_iteration_limit

    def test_oscillating_forces_rejected(self, unstable_history):
        recs = parse_su2_history(str(unstable_history))
        report = assess_convergence(recs, force_window=100,
                                    force_tol_range=1e-2)
        assert not report.converged
        assert any(not f.stable for f in report.force_stabilities)

    def test_residual_orders_computation(self, synthetic_history):
        recs = parse_su2_history(str(synthetic_history))
        summaries = assess_residuals(recs, required_orders=4.0)
        pressure = [s for s in summaries if s.column == "rms[P]"][0]
        assert abs(pressure.orders - 6.0) < 0.1

    def test_empty_history(self, tmp_path):
        p = tmp_path / "empty.csv"
        p.write_text('"rms[P]"\n', encoding="utf-8")
        recs = parse_su2_history(str(p))
        report = assess_convergence(recs)
        assert not report.converged


# ---------------------------------------------------------------------------
# Surface classification and y+ statistics (Sections 3-4)
# ---------------------------------------------------------------------------

class TestSurfaceClassification:
    def test_square_upper_lower(self):
        # CCW square: bottom edge moves +x (lower), top edge moves -x (upper)
        pts = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=float)
        labels = classify_surfaces(pts)
        assert labels[0] == -1 and labels[1] == -1
        assert labels[2] == 1 and labels[3] == 1


class TestYplusStatistics:
    def test_uniform(self):
        s = yplus_statistics(np.full(100, 0.8))
        assert abs(s["min"] - 0.8) < 1e-12
        assert abs(s["mean"] - 0.8) < 1e-12
        assert abs(s["median"] - 0.8) < 1e-12
        assert abs(s["p95"] - 0.8) < 1e-12
        assert s["n_points"] == 100

    def test_distribution(self):
        yp = np.array([0.5, 1.0, 1.5, 2.0, 100.0])
        s = yplus_statistics(yp)
        assert s["min"] == 0.5 and s["max"] == 100.0
        assert s["median"] == 1.5
        # numpy percentile with linear interpolation: index=0.95*4=3.8 -> 2.0 + 0.8*(100-2) = 80.4
        assert abs(s["p95"] - 80.4) < 5.0

    def test_nan_filtered(self):
        s = yplus_statistics(np.array([1.0, np.nan, 3.0]))
        assert s["n_points"] == 2


# ---------------------------------------------------------------------------
# Grid convergence / GCI (Section 6)
# ---------------------------------------------------------------------------

class TestGridConvergence:
    def test_monotonic_second_order(self):
        # phi(h) = 1 + h^2 (exact second-order behaviour), r = 2
        fine, medium, coarse = 1.001, 1.004, 1.016
        r = richardson_gci(fine, medium, coarse, 2.0, "phi")
        assert r.monotonic
        assert r.observed_order is not None
        assert abs(r.observed_order - 2.0) < 0.01
        # Richardson estimate for phi=1+h^2 with h_fine=0.001, r=2:
        # eps21=0.003, eps32=0.012, ratio=4, p=2, denom=3, phi_ext=1.001+0.003/3=1.002
        assert r.richardson_estimate is not None
        assert abs(r.richardson_estimate - 1.002) < 1e-3
        assert r.gci_fine is not None and r.gci_fine >= 0

    def test_non_monotonic_flagged(self):
        r = richardson_gci(1.0, 1.1, 1.05, 2.0, "phi")
        assert not r.monotonic
        assert r.observed_order is None
        assert r.gci_fine is None
        assert "Non-monotonic" in r.monotonicity_note

    def test_grid_independent(self):
        r = richardson_gci(1.0, 1.0, 1.0, 2.0, "phi")
        assert r.monotonic
        assert r.gci_fine == 0.0

    def test_degenerate_order(self):
        # eps32/eps21 < 0 handled; also r<=1
        r = richardson_gci(1.0, 1.0, 1.0, 1.0, "phi")
        assert r.observed_order is None

    def test_effective_spacing(self):
        h = effective_grid_spacing(n_nodes=100, n_cells=196, domain_area=19.6)
        assert abs(h - math.sqrt(0.1)) < 1e-9

    def test_gci_table_render(self):
        r = richardson_gci(1.001, 1.004, 1.016, 2.0, "CL")
        table = gci_table({"CL": r})
        assert "CL" in table and "monotonic" in table.lower()


# ---------------------------------------------------------------------------
# Error metrics and experimental data (Section 8)
# ---------------------------------------------------------------------------

class TestErrorMetrics:
    def test_exact_match(self):
        m = error_metrics([1, 2, 3], [1, 2, 3])
        assert m["n"] == 3
        assert m["mean_abs_error"] == 0
        assert m["rmse"] == 0
        assert m["max_abs_error"] == 0

    def test_known_errors(self):
        m = error_metrics([1.0, 2.0, 3.0], [2.0, 2.0, 2.0])
        assert m["n"] == 3
        mae = m["mean_abs_error"]
        assert mae is not None
        assert abs(mae - (1 + 0 + 1) / 3) < 1e-12
        rmse = m["rmse"]
        assert rmse is not None
        assert abs(rmse - math.sqrt(2 / 3)) < 1e-12
        assert m["max_abs_error"] == 1.0
        bias = m["bias"]
        assert bias is not None
        assert abs(bias - 0.0) < 1e-12

    def test_interpolation_pairing(self):
        cfd_x = [0, 0.5, 1.0]
        cfd = [0.0, 1.0, 2.0]
        exp_x = [0.25, 0.75]
        exp = [0.5, 1.5]
        a, b = paired_samples(cfd, exp, cfd_x, exp_x)
        assert abs(a[0] - 0.5) < 1e-12 and abs(a[1] - 1.5) < 1e-12

    def test_out_of_range_dropped(self):
        a, b = paired_samples([0, 1], [10, 20], [0, 1], [0.5, 2.0])
        assert len(a) == 1  # x=2.0 outside CFD range

    def test_relative_error_none_for_zero_reference(self):
        m = error_metrics([1.0], [0.0])
        assert m["mean_rel_error"] is None


class TestExperimentalData:
    def test_ladson_data_integrity(self):
        a, cl, cd = ladson_forces("80")
        assert len(a) == 17
        assert abs(a[3] - 2.05) < 1e-9
        assert abs(cl[3] - 0.2125) < 1e-9

    def test_pre_stall_filtering(self):
        a, cl, cd = ladson_pre_stall()
        assert a.max() <= 15.0
        # Post-stall CD spike excluded
        assert cd.max() < 0.03

    def test_interpolation_at_alpha2(self):
        cl = interpolate_ladson_cl(2.0)
        assert 0.20 < cl < 0.24
        cd = interpolate_ladson_cd(2.0)
        assert 0.0075 < cd < 0.0090

    def test_interpolation_outside_range_raises(self):
        with pytest.raises(ValueError):
            interpolate_ladson_cl(25.0)

    def test_gregory_cp_alpha0(self):
        x, cp = gregory_cp(0.0)
        assert len(x) > 20
        assert cp.min() < -0.4  # suction peak region
        assert abs(cp[0] - 1.0) < 1e-9  # stagnation point

    def test_provenance_records_conditions(self):
        assert PROVENANCE["ladson_forces"]["reynolds"] == 6.0e6
        assert PROVENANCE["ladson_forces"]["tripped"] is True
        assert PROVENANCE["gregory_cp"]["reynolds"] == 2.88e6
        assert PROVENANCE["gregory_cp"]["digitized"] is True


# ---------------------------------------------------------------------------
# RANS mesh sizing (Section 4)
# ---------------------------------------------------------------------------

class TestRANSProfile:
    def setup_method(self):
        self.cond = FlowConditions(alpha_deg=2.0)

    def test_skin_friction_correlation(self):
        cf = flat_plate_skin_friction(self.cond.reynolds_number)
        assert 0.002 < cf < 0.006  # plausible for Re~2e6

    def test_friction_velocity(self):
        u_tau = friction_velocity(self.cond)
        cf = flat_plate_skin_friction(self.cond.reynolds_number)
        tau_w = self.cond.dynamic_pressure * cf
        assert abs(u_tau - math.sqrt(tau_w / self.cond.density)) < 1e-12

    def test_first_cell_height_gives_target_yplus(self):
        h1 = first_cell_height(self.cond, y_plus_target=1.0)
        u_tau = friction_velocity(self.cond)
        # Centre of first cell at h1/2
        yp = self.cond.density * u_tau * (h1 / 2) / self.cond.dynamic_viscosity
        assert abs(yp - 1.0) < 1e-9

    def test_first_cell_height_scale(self):
        h1 = first_cell_height(self.cond, 1.0)
        assert 5e-6 < h1 < 1e-4  # ~2.4e-5 m for the reference case

    def test_inflation_design(self):
        spec = design_inflation(self.cond, y_plus_target=1.0, n_layers=25)
        s = spec.summary()
        assert abs(s["first_cell_centre_y_plus"] - 1.0) < 1e-9
        assert 1.05 <= s["growth_rate"] <= 1.35
        # Total thickness is a fraction of the TE boundary layer
        delta_te = 0.37 * self.cond.chord / self.cond.reynolds_number ** 0.2
        assert 0.3 * delta_te < s["total_thickness_m"] <= 0.75 * delta_te

    def test_mesh_levels_comparable_yplus(self):
        levels = build_mesh_levels(self.cond)
        assert [lv.name for lv in levels] == ["coarse", "medium", "fine"]
        yplus = [lv.layer_spec.estimated_first_y_plus for lv in levels]
        assert max(yplus) - min(yplus) < 1e-9  # identical inflation across levels
        assert levels[0].surface_spacing > levels[1].surface_spacing
        assert levels[1].surface_spacing > levels[2].surface_spacing

    def test_delta99_te(self):
        d = 0.37 * self.cond.chord / self.cond.reynolds_number ** 0.2
        assert 0.015 < d < 0.03  # ~2% chord at Re 2e6


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
