"""Regression tests for SU2 8.6.0 configuration file formats.

Phase 5 divergence root cause: MARKER_INLET was written in the pre-v7
layout ``(marker, vx, vy, T, k, omega)`` while SU2 8.6.0 incompressible
velocity inlets require ``(marker, T, |V|, dir_x, dir_y, dir_z)``.
SU2 therefore read an inlet velocity of ~1 m/s, lost the angle of
attack, and every reference case diverged (rms[w] positive at
iteration 0, forces reaching 1e14).

These tests pin the v8.6.0 formats so the regression cannot return.
They use no mesh files and no solver execution.
"""

import math
import re

from aeroforge.cfd.su2.case_run import (
    write_su2_config,
    farfield_turbulence,
    TURB_INTENSITY_INF,
    TURB_VISCOSITY_RATIO_INF,
)
from aeroforge.meshing.rans_profile import FlowConditions


def _parse_marker_option(content: str, option: str, marker: str):
    """Return the list of values that follows (option, marker) in a config."""
    m = re.search(rf"^{option}=\s*\(([^)]*)\)\s*$", content, re.MULTILINE)
    assert m is not None, f"{option} not found in config"
    tokens = [t.strip() for t in m.group(1).split(",")]
    assert tokens[0] == marker, f"{option} does not reference marker {marker!r}: {tokens[0]!r}"
    return [float(t) for t in tokens[1:]]


def _reference_config(alpha_deg=2.0, tmp_path=None):
    cond = FlowConditions(alpha_deg=alpha_deg)
    path = (tmp_path or __import__("pathlib").Path(".")) / "case.cfg"
    content = write_su2_config(path, cond)
    return content, cond


def test_inlet_uses_v860_temperature_magnitude_direction(tmp_path):
    """Inc. Velocity inlet: (marker, T, |V|, dir_x, dir_y, dir_z)."""
    content, cond = _reference_config(tmp_path=tmp_path)
    vals = _parse_marker_option(content, "MARKER_INLET", "inlet")
    assert len(vals) == 5, f"expected 5 inlet values, got {vals}"
    temperature, velocity, dirx, diry, dirz = vals
    assert math.isclose(temperature, cond.temperature, rel_tol=1e-9)
    assert math.isclose(velocity, cond.velocity, rel_tol=1e-9)
    a = math.radians(cond.alpha_deg)
    assert math.isclose(dirx, math.cos(a), rel_tol=1e-8)
    assert math.isclose(diry, math.sin(a), rel_tol=1e-8)
    assert dirz == 0.0


def test_inlet_direction_is_unit_vector(tmp_path):
    content, cond = _reference_config(tmp_path=tmp_path)
    _, _, dirx, diry, dirz = _parse_marker_option(content, "MARKER_INLET", "inlet")
    assert math.isclose(math.hypot(dirx, diry, dirz), 1.0, rel_tol=1e-9)


def test_inlet_turbulence_uses_marker_inlet_turbulent(tmp_path):
    """Inlet turbulence must NOT be embedded in MARKER_INLET (v7+ layout)."""
    content, cond = _reference_config(tmp_path=tmp_path)
    inlet_vals = _parse_marker_option(content, "MARKER_INLET", "inlet")
    # The old broken format had 6 values (vx, vy, T, k, omega) or velocities first
    assert inlet_vals[0] == cond.temperature
    assert inlet_vals[1] == cond.velocity

    turb_vals = _parse_marker_option(content, "MARKER_INLET_TURBULENT", "inlet")
    assert len(turb_vals) == 2, "SST MARKER_INLET_TURBULENT needs exactly 2 entries"
    assert turb_vals[0] == TURB_INTENSITY_INF
    assert turb_vals[1] == TURB_VISCOSITY_RATIO_INF


def test_freestream_turbulence_options_present(tmp_path):
    """k/omega initialization and inlet values must be consistent."""
    content, cond = _reference_config(tmp_path=tmp_path)
    tu = re.search(r"^FREESTREAM_TURBULENCEINTENSITY=\s*([\d.eE+-]+)\s*$",
                   content, re.MULTILINE)
    mur = re.search(r"^FREESTREAM_TURB2LAMVISCRATIO=\s*([\d.eE+-]+)\s*$",
                    content, re.MULTILINE)
    assert tu and float(tu.group(1)) == TURB_INTENSITY_INF
    assert mur and float(mur.group(1)) == TURB_VISCOSITY_RATIO_INF


def test_heatflux_marker_takes_flux_not_temperature(tmp_path):
    """MARKER_HEATFLUX expects W/m^2; a temperature here is a config error."""
    content, cond = _reference_config(tmp_path=tmp_path)
    vals = _parse_marker_option(content, "MARKER_HEATFLUX", "airfoil_wall")
    assert vals[0] == 0.0


def test_outlet_gauge_pressure_present(tmp_path):
    content, cond = _reference_config(tmp_path=tmp_path)
    vals = _parse_marker_option(content, "MARKER_OUTLET", "outlet")
    assert len(vals) == 1 and vals[0] == 0.0


def test_velocity_init_matches_inlet_direction(tmp_path):
    """Alpha must enter once: INIT vector and inlet direction agree."""
    content, cond = _reference_config(tmp_path=tmp_path)
    m = re.search(r"^INC_VELOCITY_INIT=\s*\(\s*([^\)]*)\)", content, re.MULTILINE)
    assert m
    vx, vy, vz = [float(v) for v in m.group(1).split(",")]
    assert math.isclose(vx, cond.velocity * math.cos(math.radians(cond.alpha_deg)),
                        rel_tol=1e-9)
    assert math.isclose(vy, cond.velocity * math.sin(math.radians(cond.alpha_deg)),
                        rel_tol=1e-9)
    assert vz == 0.0


def test_farfield_turbulence_matches_solver_formula():
    """farfield_turbulence mirrors CTurbSSTSolver: k=1.5(Tu V)^2, w=rho k/(mu mur)."""
    cond = FlowConditions()
    k_inf, w_inf = farfield_turbulence(cond)
    k_expected = 1.5 * (TURB_INTENSITY_INF * cond.velocity) ** 2
    mu_t = TURB_VISCOSITY_RATIO_INF * cond.dynamic_viscosity
    w_expected = cond.density * k_expected / mu_t
    assert math.isclose(k_inf, k_expected, rel_tol=1e-12)
    assert math.isclose(w_inf, w_expected, rel_tol=1e-12)


def test_minimal_backend_config_inlet_format(tmp_path):
    """The backend's minimal-config generator uses the v8.6.0 inlet layout."""
    from aeroforge.cfd.su2.backend import SU2Backend
    backend = SU2Backend()
    backend._write_minimal_config(tmp_path, ["airfoil_wall", "inlet", "outlet",
                                             "farfield_upper", "farfield_lower"])
    content = (tmp_path / "case.cfg").read_text(encoding="utf-8")
    vals = _parse_marker_option(content, "MARKER_INLET", "inlet")
    assert len(vals) == 5
    temperature, velocity = vals[0], vals[1]
    assert math.isclose(temperature, 288.15, rel_tol=1e-9)
    assert math.isclose(velocity, 30.0, rel_tol=1e-9)
    assert math.isclose(math.hypot(vals[2], vals[3], vals[4]), 1.0, rel_tol=1e-9)
    outlet_vals = _parse_marker_option(content, "MARKER_OUTLET", "outlet")
    assert outlet_vals == [0.0]


def test_gmsh_quad_maps_to_su2_quadrilateral():
    """Gmsh quads must export as SU2 GEO_TYPE QUADRILATERAL=9, not 10.

    SU2 8.6.0 reads a 2D type-10 element as a TETRAHEDRON; exporting
    inflation-layer quads as 10 made SU2 're-orient NNNN TETRAHEDRON
    volume elements' and diverged every wall-resolved case.
    """
    from aeroforge.cfd.su2.mesh_export import SU2_ELEMENT_TYPES
    assert SU2_ELEMENT_TYPES[2] == 5      # triangle
    assert SU2_ELEMENT_TYPES[3] == 9      # quadrilateral (not 10 = tetra)
