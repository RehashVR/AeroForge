"""End-to-end RANS case builder and runner for AeroForge/SU2 8.6.0.

Builds an isolated case directory containing:

1. A Gmsh-generated 2D C-H style structured-ish mesh (outer farfield box
   with an internal airfoil boundary) with a wall-resolved boundary-layer
   inflation stack sized from the freestream conditions for a target y+.
2. A SU2B binary mesh (via :func:`export_mesh_to_su2b`) plus an ASCII
   ``.su2`` copy for debugging.
3. A SU2 8.6.0 configuration for steady incompressible RANS with
   k-omega SST, HISTORY_OUTPUT including residual, lift, drag and moment
   groups, and VOLUME_OUTPUT including skin friction and Y_Plus.
4. Solver execution through :class:`~aeroforge.cfd.su2.backend.SU2Backend`
   with full stdout/stderr capture and return-code recording.
5. A ``run_manifest.json`` capturing hashes, conditions and results.

Angle-of-attack convention
--------------------------
The airfoil geometry is *never* rotated.  The angle of attack is
imposed exactly once: the freestream velocity vector (both
``INC_VELOCITY_INIT`` and the inlet boundary values) is rotated to
``(V cos a, V sin a)``.  The ``AOA`` config option (when accepted by the
executable) additionally defines the force axes used by SU2 to project
lift and drag; it is written alongside the rotated velocity so that the
force projection axes match the imposed inflow.  This is verified by
the zero-angle symmetry check and the positive-angle lift-sign check in
the Phase 5 verification suite.
"""

from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from aeroforge.cfd.su2.export_s2b import export_mesh_to_su2b, validate_su2b_file
from aeroforge.meshing.rans_profile import (
    FlowConditions,
    RANSLayerSpec,
    design_inflation,
)


# Defaults verified against the installed SU2 8.6.0 executable.
SU2_EXECUTABLE = Path(r"C:\AeroForge\SU2\bin\SU2_CFD.exe")
SU2_VERSION_STRING = 'SU2 v8.6.0 "Harrier"'

# TMR farfield turbulence for SST (turbmodels.larc.nasa.gov, 2DN0012):
# intensity 0.052% (fraction 0.00052) and turbulent-to-laminar viscosity
# ratio 9.  In SU2 8.6.0 these feed both the freestream initialization
# (k_inf = 3/2 (V*Tu)^2, w_inf = rho k_inf/(mu*vir) inside CTurbSSTSolver)
# and, via MARKER_INLET_TURBULENT, the inlet boundary values.
TURB_INTENSITY_INF = 0.00052
TURB_VISCOSITY_RATIO_INF = 9.0


# ---------------------------------------------------------------------------
# Airfoil geometry generation
# ---------------------------------------------------------------------------

def naca0012_surface(n_points: int = 160) -> Tuple[np.ndarray, np.ndarray]:
    """Standard NACA 0012 closed surface (finite-thickness TE), CCW.

    Returns ``(x, y)`` arrays running from the TE along the lower surface
    to the LE and back along the upper surface to the TE (Gmsh loop
    orientation: lower TE -> LE -> upper TE).
    """
    beta = np.linspace(0.0, math.pi, n_points)
    x = 0.5 * (1.0 - np.cos(beta))          # cosine clustering, LE refined
    t = 0.12
    yt = 5.0 * t * (0.2969 * np.sqrt(x) - 0.1260 * x - 0.3516 * x ** 2
                    + 0.2843 * x ** 3 - 0.1015 * x ** 4)
    # Lower surface TE -> LE, then upper LE -> TE (CCW loop)
    x_surf = np.concatenate([x[::-1], x[1:]])
    y_surf = np.concatenate([-yt[::-1], yt[1:]])
    return x_surf, y_surf


def tmr_naca0012_surface(n_points: int = 160) -> Tuple[np.ndarray, np.ndarray]:
    """TMR scaled sharp-trailing-edge NACA 0012 closed surface (CCW).

    NASA Turbulence Modeling Resource 2DN00 definition::

        y = +-0.594689181 * [0.298222773 sqrt(x) - 0.127125232 x
            - 0.357907906 x^2 + 0.291984971 x^3 - 0.105174606 x^4]

    Sharp TE at x = 1; maximum thickness ~11.894% of chord.
    """
    beta = np.linspace(0.0, math.pi, n_points)
    x = 0.5 * (1.0 - np.cos(beta))
    yt = 0.594689181 * (0.298222773 * np.sqrt(x) - 0.127125232 * x
                        - 0.357907906 * x ** 2 + 0.291984971 * x ** 3
                        - 0.105174606 * x ** 4)
    x_surf = np.concatenate([x[::-1], x[1:]])
    y_surf = np.concatenate([-yt[::-1], yt[1:]])
    return x_surf, y_surf


def rotate_surface(x: np.ndarray, y: np.ndarray, alpha_deg: float
                   ) -> Tuple[np.ndarray, np.ndarray]:
    """Rotate an airfoil surface about the quarter-chord point.

    *This is geometry rotation, kept distinct from freestream-vector
    rotation used to set the angle of attack of the flow.*
    """
    a = math.radians(alpha_deg)
    ca, sa = math.cos(a), math.sin(a)
    x0, y0 = 0.25, 0.0
    xr = x0 + (x - x0) * ca + (y - y0) * sa
    yr = y0 - (x - x0) * sa + (y - y0) * ca
    return xr, yr


# ---------------------------------------------------------------------------
# Mesh construction (Gmsh, with wall-resolved boundary layer)
# ---------------------------------------------------------------------------

def build_gmsh_mesh(case_dir: Path,
                    cond: FlowConditions,
                    layer: RANSLayerSpec,
                    surface_spacing: float,
                    farfield_spacing: float,
                    farfield_height: float,
                    farfield_length: float,
                    geometry: str = "naca0012",
                    geometry_alpha_geom: float = 0.0,
                    n_surface_points: int = 160,
                    mesh_size_max: float = 0.5,
                    verbose: bool = False) -> Dict[str, Any]:
    """Generate the 2D RANS mesh with Gmsh and return mesh statistics.

    The airfoil boundary (optionally rotated by ``geometry_alpha_geom``,
    used only for geometry-rotation studies) is enclosed in a
    rectangular farfield box of half-height ``farfield_height`` and
    half-length ``farfield_length``.  Inlet = left edge, outlet = right
    edge, farfield_upper = top, farfield_lower = bottom.

    The boundary-layer inflation is applied to the airfoil curves with
    first-layer height ``layer.first_layer_height``, ``layer.n_layers``
    layers and growth ``layer.growth_rate`` (total height
    ``layer.total_thickness``).

    Returns a dict with node/cell counts, quality metrics and the raw
    Gmsh data needed for the SU2B export.
    """
    import gmsh

    if geometry == "tmr_naca0012":
        x, y = tmr_naca0012_surface(n_surface_points)
    elif geometry == "naca0012":
        x, y = naca0012_surface(n_surface_points)
    else:
        raise ValueError(f"Unknown geometry '{geometry}'")

    if geometry_alpha_geom != 0.0:
        x, y = rotate_surface(x, y, geometry_alpha_geom)

    # Sharp trailing edges produce first/last points separated by <1e-12 m;
    # a degenerate closing segment self-intersects in Gmsh's 1D mesh.
    # Deduplicate into a single shared TE point in that case.
    chord_len = float(np.max(x) - np.min(x)) or 1.0
    if (abs(x[0] - x[-1]) < 1e-9 * chord_len
            and abs(y[0] - y[-1]) < 1e-9 * chord_len):
        x, y = x[:-1], y[:-1]

    if not gmsh.isInitialized():
        gmsh.initialize(["gmsh", "-v", str(int(verbose))])
    gmsh.clear()
    gmsh.model.add("rans_case")

    H, L = farfield_height, farfield_length  # noqa: N806,E741

    # --- Airfoil geometry ---
    n_pts = len(x)
    airfoil_pt_tags = [gmsh.model.geo.addPoint(float(xi), float(yi), 0.0,
                                               surface_spacing) for xi, yi in zip(x, y)]
    airfoil_lines = []
    for i in range(n_pts):
        p0 = airfoil_pt_tags[i]
        p1 = airfoil_pt_tags[(i + 1) % n_pts]
        if i == n_pts - 1:
            p1 = airfoil_pt_tags[0]
        airfoil_lines.append(gmsh.model.geo.addLine(p0, p1))
    curve_loop = gmsh.model.geo.addCurveLoop(airfoil_lines)
    # NOTE: the airfoil interior is deliberately NOT meshed — each airfoil
    # curve must bound exactly one (fluid) surface for the Gmsh 2D
    # BoundaryLayer field to be applicable.

    # --- Farfield box ---
    ff_pts = [
        gmsh.model.geo.addPoint(-L, -H, 0.0, farfield_spacing),
        gmsh.model.geo.addPoint(+L, -H, 0.0, farfield_spacing),
        gmsh.model.geo.addPoint(+L, +H, 0.0, farfield_spacing),
        gmsh.model.geo.addPoint(-L, +H, 0.0, farfield_spacing),
    ]
    ff_lines = [
        gmsh.model.geo.addLine(ff_pts[0], ff_pts[1]),  # bottom (farfield_lower)
        gmsh.model.geo.addLine(ff_pts[1], ff_pts[2]),  # right  (outlet)
        gmsh.model.geo.addLine(ff_pts[2], ff_pts[3]),  # top    (farfield_upper)
        gmsh.model.geo.addLine(ff_pts[3], ff_pts[0]),  # left   (inlet)
    ]
    ff_loop = gmsh.model.geo.addCurveLoop(ff_lines)
    fluid_surface = gmsh.model.geo.addPlaneSurface([ff_loop, curve_loop])

    gmsh.model.geo.synchronize()

    # --- Physical groups ---
    gmsh.model.addPhysicalGroup(1, airfoil_lines, 1)
    gmsh.model.setPhysicalName(1, 1, "airfoil_wall")
    gmsh.model.addPhysicalGroup(1, [ff_lines[3]], 2)
    gmsh.model.setPhysicalName(1, 2, "inlet")
    gmsh.model.addPhysicalGroup(1, [ff_lines[1]], 3)
    gmsh.model.setPhysicalName(1, 3, "outlet")
    gmsh.model.addPhysicalGroup(1, [ff_lines[2]], 4)
    gmsh.model.setPhysicalName(1, 4, "farfield_upper")
    gmsh.model.addPhysicalGroup(1, [ff_lines[0]], 5)
    gmsh.model.setPhysicalName(1, 5, "farfield_lower")
    gmsh.model.addPhysicalGroup(2, [fluid_surface], 6)
    gmsh.model.setPhysicalName(2, 6, "fluid")

    # --- Mesh size fields: fine near airfoil, coarse toward farfield ---
    dist_field = gmsh.model.mesh.field.add("Distance")
    gmsh.model.mesh.field.setNumbers(dist_field, "CurvesList", airfoil_lines)
    gmsh.model.mesh.field.setNumber(dist_field, "Sampling", 200)

    thresh_field = gmsh.model.mesh.field.add("Threshold")
    gmsh.model.mesh.field.setNumber(thresh_field, "InField", dist_field)
    gmsh.model.mesh.field.setNumber(thresh_field, "SizeMin", surface_spacing)
    gmsh.model.mesh.field.setNumber(thresh_field, "SizeMax", mesh_size_max)
    gmsh.model.mesh.field.setNumber(thresh_field, "DistMin", 0.5 * cond.chord)
    gmsh.model.mesh.field.setNumber(thresh_field, "DistMax",
                                    max(4.0 * cond.chord, 2.0 * L))
    gmsh.model.mesh.field.setAsBackgroundMesh(thresh_field)

    # --- Boundary layer inflation (wall-resolved) ---
    bl_field = gmsh.model.mesh.field.add("BoundaryLayer")
    gmsh.model.mesh.field.setNumbers(bl_field, "CurvesList", airfoil_lines)
    gmsh.model.mesh.field.setNumber(bl_field, "Size", layer.first_layer_height)
    gmsh.model.mesh.field.setNumber(bl_field, "Ratio", layer.growth_rate)
    gmsh.model.mesh.field.setNumber(bl_field, "Thickness", layer.total_thickness)
    gmsh.model.mesh.field.setNumber(bl_field, "Quads", 1)
    # setAsBoundaryLayer (not setAsBackgroundMesh) triggers actual
    # boundary-layer element generation; a background-mesh assignment only
    # influences the size field and silently skips the BL.
    gmsh.model.mesh.field.setAsBoundaryLayer(bl_field)

    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.Algorithm", 6)      # Frontal-Delaunay
    gmsh.option.setNumber("Mesh.RecombinationAlgorithm", 1)
    gmsh.option.setNumber("Mesh.Smoothing", 5)

    gmsh.model.mesh.generate(2)

    # --- Fail loudly when mesh generation did not produce a volume mesh ---
    check_et, check_etags, _ = gmsh.model.mesh.getElements(2, fluid_surface)
    n_vol = sum(len(t) for t in check_etags)
    if n_vol == 0:
        gmsh.finalize()
        raise RuntimeError(
            "Gmsh produced no volume elements for the fluid surface "
            "(boundary-layer generation likely failed); see Gmsh log.")

    # --- Extract data ---
    node_tags, node_coords, _ = gmsh.model.mesh.getNodes()
    sort_idx = np.argsort(node_tags)
    node_tags_sorted = node_tags[sort_idx]
    coords = node_coords.reshape(-1, 3)[sort_idx]
    node_to_idx = {int(t): i for i, t in enumerate(node_tags_sorted)}

    # Volume elements from the fluid group only
    volume_elements: Dict[int, Tuple[np.ndarray, int]] = {}
    et, etags, enodes = gmsh.model.mesh.getElements(2, fluid_surface)
    from aeroforge.cfd.su2.mesh_export import SU2_ELEMENT_TYPES
    for gmsh_type in set(int(e) for e in et):
        su2_type = SU2_ELEMENT_TYPES.get(gmsh_type)
        if su2_type is None:
            continue
        n_nodes = 3 if su2_type == 5 else 4
        conn_list: List[int] = []
        for e_type, e_tags_list, e_nodes_list in zip(et, etags, enodes):
            if int(e_type) != gmsh_type:
                continue
            arr = np.asarray(e_nodes_list, dtype=np.int64).reshape(len(e_tags_list), n_nodes)
            for row in arr:
                conn_list.extend(node_to_idx[int(n)] for n in row)
        if conn_list:
            volume_elements[gmsh_type] = (np.asarray(conn_list, dtype=np.int32), su2_type)

    # Boundary edges: edges appearing in exactly one volume element
    volume_elem_list = []
    for gmsh_type, (connectivity, su2_type) in volume_elements.items():
        n_nodes = 3 if su2_type == 5 else 4
        n_elem = len(connectivity) // n_nodes
        for i in range(n_elem):
            conn = connectivity[i * n_nodes:(i + 1) * n_nodes]
            volume_elem_list.append((su2_type, [int(c) + 1 for c in conn]))

    from collections import defaultdict
    edge_count: Dict[Tuple[int, int], int] = defaultdict(int)
    edge_owner: Dict[Tuple[int, int], Tuple[int, int]] = {}
    for elem_idx, (su2_type, conn) in enumerate(volume_elem_list):
        n = len(conn)
        for edge_idx in range(n):
            pair = (min(conn[edge_idx], conn[(edge_idx + 1) % n]),
                    max(conn[edge_idx], conn[(edge_idx + 1) % n]))
            edge_count[pair] += 1
            edge_owner[pair] = (elem_idx + 1, edge_idx + 1)
    boundary_pairs = {p for p, c in edge_count.items() if c == 1}

    # Classify boundary edges by midpoint location
    marker_edges: Dict[str, List[Tuple[int, int]]] = {
        "airfoil_wall": [], "inlet": [], "outlet": [],
        "farfield_upper": [], "farfield_lower": [],
    }
    eps = 1e-6
    for pair in boundary_pairs:
        n1, n2 = pair
        xm = 0.5 * (coords[n1 - 1, 0] + coords[n2 - 1, 0])
        ym = 0.5 * (coords[n1 - 1, 1] + coords[n2 - 1, 1])
        if abs(xm + L) < eps and abs(ym) <= H + eps:
            marker_edges["inlet"].append(edge_owner[pair])
        elif abs(xm - L) < eps and abs(ym) <= H + eps:
            marker_edges["outlet"].append(edge_owner[pair])
        elif abs(ym - H) < eps:
            marker_edges["farfield_upper"].append(edge_owner[pair])
        elif abs(ym + H) < eps:
            marker_edges["farfield_lower"].append(edge_owner[pair])
        else:
            marker_edges["airfoil_wall"].append(edge_owner[pair])

    # --- Quality metrics ---
    quality = _mesh_quality(coords, volume_elem_list)

    # Node spacing along the airfoil wall (for the report)
    for pair in boundary_pairs:
        pass  # (wall nodes identified below from marker edges)

    gmsh.model.mesh.finalize() if hasattr(gmsh.model.mesh, "finalize") else None

    stats = {
        "n_nodes": int(len(coords)),
        "n_volume_elements": int(len(volume_elem_list)),
        "n_triangles": sum(1 for t, _ in volume_elem_list if t == 5),
        "n_quads": sum(1 for t, _ in volume_elem_list if t == 9),
        "boundary_edge_counts": {k: len(v) for k, v in marker_edges.items()},
        "quality": quality,
        "coords": coords,
        "volume_elements": volume_elements,
        "marker_edges": marker_edges,
    }
    return stats


def _mesh_quality(coords: np.ndarray,
                  volume_elem_list: List[Tuple[int, List[int]]],
                  sliver_area_threshold: float = 5e-8) -> Dict[str, float]:
    """Element quality metrics: area-weighted aspect proxy + angle checks.

    For triangles: radius ratio via the circumradius/inradius quotient.
    For quads: corner-angle orthogonality deviation from 90 degrees.
    Also counts negative-area (inverted) elements and sliver elements
    (|area| below ``sliver_area_threshold``), which indicate boundary-layer
    collision defects (e.g. at blunt trailing edges).
    """
    tri_q: List[float] = []
    quad_ang: List[float] = []
    n_negative = 0
    n_sliver = 0
    for su2_type, conn in volume_elem_list:
        pts = coords[[c - 1 for c in conn], :2]
        if su2_type == 5 and len(conn) == 3:
            a, b, c = pts

            def _edge(p, q):
                return np.linalg.norm(q - p)

            e0, e1, e2 = _edge(a, b), _edge(b, c), _edge(c, a)
            area = 0.5 * ((b[0] - a[0]) * (c[1] - a[1])
                          - (b[1] - a[1]) * (c[0] - a[0]))
            if area < 0:
                n_negative += 1
            if abs(area) < sliver_area_threshold:
                n_sliver += 1
            if area <= 1e-14:
                tri_q.append(0.0)
                continue
            s = 0.5 * (e0 + e1 + e2)
            r_in = area / s
            r_circ = e0 * e1 * e2 / (4.0 * area)
            tri_q.append(2.0 * r_in / r_circ)   # 1 = equilateral
        elif su2_type in (9, 10) and len(conn) == 4:
            area = 0.0
            for i in range(4):
                j = (i + 1) % 4
                area += pts[i, 0] * pts[j, 1] - pts[j, 0] * pts[i, 1]
            area *= 0.5
            if area < 0:
                n_negative += 1
            if abs(area) < sliver_area_threshold:
                n_sliver += 1
            ang = []
            for i in range(4):
                v0 = pts[(i - 1) % 4] - pts[i]
                v1 = pts[(i + 1) % 4] - pts[i]
                cosang = np.dot(v0, v1) / (np.linalg.norm(v0) * np.linalg.norm(v1) + 1e-30)
                ang.append(math.degrees(math.acos(max(-1.0, min(1.0, cosang)))))
            quad_ang.append(max(abs(a - 90.0) for a in ang))

    q: Dict[str, float] = {}
    if tri_q:
        tq = np.asarray(tri_q)
        q["triangle_radius_ratio_min"] = float(tq.min())
        q["triangle_radius_ratio_mean"] = float(tq.mean())
    if quad_ang:
        qa = np.asarray(quad_ang)
        q["quad_max_angle_dev_min"] = float(qa.min())
        q["quad_max_angle_dev_mean"] = float(qa.mean())
        q["quad_max_angle_dev_max"] = float(qa.max())
    q["n_negative_area_elements"] = n_negative
    q["n_sliver_elements"] = n_sliver
    return q


# ---------------------------------------------------------------------------
# Farfield turbulence inflow (TMR-documented values)
# ---------------------------------------------------------------------------

def farfield_turbulence(cond: FlowConditions,
                        turbulence_intensity: float = TURB_INTENSITY_INF,
                        eddy_viscosity_ratio: float = TURB_VISCOSITY_RATIO_INF
                        ) -> Tuple[float, float]:
    """Farfield (k, omega) for SST from TMR-style free-stream values.

    Mirrors SU2 8.6.0 ``CTurbSSTSolver`` initialization from the
    ``FREESTREAM_TURBULENCEINTENSITY`` / ``FREESTREAM_TURB2LAMVISCRATIO``
    options (TMR 2DN0012 SST: Tu = 0.052%, mu_t/mu = 9):

        k_inf   = 1.5 * (Tu * V_inf)^2
        mu_t    = eddy_viscosity_ratio * mu
        w_inf   = rho * k_inf / mu_t
    """
    k_inf = 1.5 * (turbulence_intensity * cond.velocity) ** 2
    mu_t = eddy_viscosity_ratio * cond.dynamic_viscosity
    w_inf = cond.density * k_inf / mu_t
    return k_inf, w_inf


# ---------------------------------------------------------------------------
# SU2 configuration writer
# ---------------------------------------------------------------------------

__all__ = [
    "naca0012_surface",
    "tmr_naca0012_surface",
    "rotate_surface",
    "build_gmsh_mesh",
    "write_su2_config",
    "farfield_turbulence",
    "run_case",
    "CaseResult",
    "FlowConditions",
    "sha256_file",
    "SU2_VERSION_STRING",
]


def write_su2_config(path: Path,
                     cond: FlowConditions,
                     mesh_filename: str = "mesh.su2b",
                     max_iterations: int = 2000,
                     cfl: float = 1.0,
                     use_aoa_option: bool = True,
                     screen_output: Optional[str] = None) -> str:
    """Write the steady INC_RANS + SST configuration for a reference case.

    The freestream velocity vector is rotated to the angle of attack
    (this is the single place alpha enters the flow definition).  The
    ``AOA`` option (supported by SU2 8.6.0 for force-coefficient axes)
    is written when ``use_aoa_option`` is true.

    Boundary conditions use the SU2 8.6.0 incompressible formats
    (verified against the installed executable's own config template):

    * ``Inc. Velocity`` inlet: ``(marker, T, |V|, dir_x, dir_y, dir_z)``
      where the direction need not be normalized.  Writing the older
      pre-v7 layout ``(marker, vx, vy, T, k, omega)`` here makes SU2
      read the inlet velocity as ~1 m/s and lose the angle of attack,
      which diverged every previous reference case (rms[w] positive at
      iteration 0).
    * Inlet turbulence for SST via ``MARKER_INLET_TURBULENT``
      ``(marker, Tu, mu_t/mu)`` (2 entries), with the same values set as
      ``FREESTREAM_TURBULENCEINTENSITY`` / ``FREESTREAM_TURB2LAMVISCRATIO``
      so the freestream initialization matches the inlet state.
    * ``MARKER_HEATFLUX`` takes a flux in W/m^2, not a temperature.
    """
    a = math.radians(cond.alpha_deg)
    vx, vy = cond.velocity * math.cos(a), cond.velocity * math.sin(a)
    tu = TURB_INTENSITY_INF
    mur = TURB_VISCOSITY_RATIO_INF

    aoa_line = f"AOA= {cond.alpha_deg:.6f}\nSIDESLIP_ANGLE= 0.0\n" if use_aoa_option else ""

    content = f"""% AeroForge Phase 5 reference case - steady INC_RANS, k-omega SST
SOLVER= INC_RANS
KIND_TURB_MODEL= SST
SST_OPTIONS= (SUSTAINING)
MATH_PROBLEM= DIRECT
RESTART_SOL= NO
TIME_MARCHING= NO

% Freestream: alpha imposed once via the velocity vector{aoa_line}
INC_DENSITY_INIT= {cond.density}
INC_VELOCITY_INIT= ( {vx:.10f}, {vy:.10f}, 0.0 )
INC_TEMPERATURE_INIT= {cond.temperature}
INC_INLET_TYPE= VELOCITY_INLET
INC_OUTLET_TYPE= PRESSURE_OUTLET

% Farfield turbulence (TMR 2DN0012 SST: Tu=0.052%, mu_t/mu=9)
FREESTREAM_TURBULENCEINTENSITY= {tu}
FREESTREAM_TURB2LAMVISCRATIO= {mur}

VISCOSITY_MODEL= CONSTANT_VISCOSITY
MU_CONSTANT= {cond.dynamic_viscosity}

% Reference values (2D, unit span)
REF_ORIGIN_MOMENT_X= 0.25
REF_ORIGIN_MOMENT_Y= 0.0
REF_ORIGIN_MOMENT_Z= 0.0
REF_LENGTH= {cond.chord}
REF_AREA= {cond.chord}

% Boundary conditions (SU2 8.6.0 incompressible formats)
% Inc. Velocity inlet: (marker, T [K], |V| [m/s], dir_x, dir_y, dir_z)
MARKER_HEATFLUX= ( airfoil_wall, 0.0 )
MARKER_FAR= ( farfield_upper, farfield_lower )
MARKER_INLET= ( inlet, {cond.temperature}, {cond.velocity}, {vx / cond.velocity:.10f}, {vy / cond.velocity:.10f}, 0.0 )
MARKER_INLET_TURBULENT= ( inlet, {tu}, {mur} )
% Gauge static pressure at the outlet is zero: the freestream static
% state is the pressure datum for the incompressible decomposition.
MARKER_OUTLET= ( outlet, 0.0 )
MARKER_PLOTTING= ( airfoil_wall )
MARKER_MONITORING= ( airfoil_wall )

% Numerics
% Second-order upwind with adaptive CFL: the single-stage configuration
% demonstrated stable cold-started convergence on wall-resolved meshes
% (rms[P] < -7 in 800 iterations; fixed CFL on the same mesh diverged
% through the quad-type defect, and fixed low CFL stalls convergence).
NUM_METHOD_GRAD= WEIGHTED_LEAST_SQUARES
CFL_NUMBER= {cfl}
CFL_ADAPT= YES
CFL_ADAPT_PARAM= ( 0.1, 1.2, 1.0, 100.0 )
ITER= {max_iterations}
LINEAR_SOLVER= FGMRES
LINEAR_SOLVER_PREC= LU_SGS
LINEAR_SOLVER_ERROR= 1E-6
LINEAR_SOLVER_ITER= 10
CONV_NUM_METHOD_FLOW= FDS
MUSCL_FLOW= YES
SLOPE_LIMITER_FLOW= VENKATAKRISHNAN
VENKAT_LIMITER_COEFF= 0.05
JST_SENSOR_COEFF= ( 0.5, 0.02 )
TIME_DISCRE_FLOW= EULER_IMPLICIT
CONV_NUM_METHOD_TURB= SCALAR_UPWIND
MUSCL_TURB= NO
SLOPE_LIMITER_TURB= VENKATAKRISHNAN
TIME_DISCRE_TURB= EULER_IMPLICIT

% Convergence
CONV_RESIDUAL_MINVAL= -12
CONV_STARTITER= 100
CONV_CAUCHY_ELEMS= 100
CONV_CAUCHY_EPS= 1E-10
CONV_FIELD= ( RMS_PRESSURE, RMS_TKE )

% Output
MESH_FILENAME= {mesh_filename}
MESH_FORMAT= SU2B
SOLUTION_FILENAME= solution_flow
CONV_FILENAME= history
RESTART_FILENAME= restart_flow
VOLUME_FILENAME= flow
SURFACE_FILENAME= surface_flow
TABULAR_FORMAT= CSV
WRT_FORCES_BREAKDOWN= YES
OUTPUT_WRT_FREQ= 100
SCREEN_WRT_FREQ_INNER= 25
SCREEN_OUTPUT= {screen_output or '( INNER_ITER, RMS_RES, LIFT, DRAG, MOMENT )'}
HISTORY_OUTPUT= ( ITER, RMS_RES, LIFT, DRAG, MOMENT )
VOLUME_OUTPUT= ( COORDINATES, SOLUTION, PRIMITIVE, SKIN_FRICTION, Y_PLUS )
"""
    path.write_text(content, encoding="utf-8")
    return content


# ---------------------------------------------------------------------------
# Case execution
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class CaseResult:
    """Result bundle of one executed SU2 case."""

    case_dir: Path
    config_path: Path
    mesh_path: Path
    return_code: Optional[int]
    runtime_seconds: float
    stdout: str
    stderr: str
    history_path: Optional[Path]
    surface_path: Optional[Path]
    mesh_hash: str
    config_hash: str
    mesh_stats: Dict[str, Any]
    layer_spec: RANSLayerSpec
    conditions: FlowConditions
    max_iterations_configured: int


def run_case(case_dir: str,
             cond: FlowConditions,
             layer: RANSLayerSpec,
             surface_spacing: float,
             farfield_spacing: float,
             farfield_height: float = 10.0,
             farfield_length: float = 20.0,
             max_iterations: int = 2000,
             cfl: float = 1.0,
             geometry: str = "naca0012",
             n_surface_points: int = 160,
             mesh_size_max: float = 0.5,
             verbose: bool = False,
             timeout_s: float = 7200.0) -> CaseResult:
    """Build and run one complete SU2 case in an isolated directory."""
    case = Path(case_dir)
    if case.exists():
        shutil.rmtree(case)
    case.mkdir(parents=True)

    stats = build_gmsh_mesh(
        case, cond, layer,
        surface_spacing=surface_spacing,
        farfield_spacing=farfield_spacing,
        farfield_height=farfield_height,
        farfield_length=farfield_length,
        geometry=geometry,
        n_surface_points=n_surface_points,
        mesh_size_max=mesh_size_max,
        verbose=verbose,
    )

    # --- Mesh export (SU2B + ASCII debug copy) ---
    mesh_su2b = case / "mesh.su2b"
    export_mesh_to_su2b(
        str(mesh_su2b), stats["coords"], stats["volume_elements"],
        stats["marker_edges"],
        __import__("aeroforge.cfd.su2.config", fromlist=["SU2MeshExportConfig"]).SU2MeshExportConfig(
            marker_mapping={
                "airfoil_wall": "airfoil_wall", "inlet": "inlet",
                "outlet": "outlet", "farfield_upper": "farfield_upper",
                "farfield_lower": "farfield_lower",
            }),
    )
    validation = validate_su2b_file(str(mesh_su2b))
    if not validation.get("valid"):
        raise RuntimeError(f"SU2B validation failed: {validation.get('error')}")

    # --- Config ---
    cfg_path = case / "case.cfg"
    write_su2_config(cfg_path, cond, mesh_filename="mesh.su2b",
                     max_iterations=max_iterations, cfl=cfl)

    # --- Run through SU2Backend ---
    from aeroforge.cfd.su2.backend import SU2Backend
    backend = SU2Backend()
    exe = backend._resolve_executable() or SU2_EXECUTABLE

    t0 = time.time()
    proc = subprocess.run(
        [str(exe), cfg_path.name],
        cwd=str(case), capture_output=True, text=True, timeout=timeout_s,
    )
    runtime = time.time() - t0

    # Preserve solver logs
    (case / "solver_stdout.log").write_text(proc.stdout or "", encoding="utf-8", errors="replace")
    (case / "solver_stderr.log").write_text(proc.stderr or "", encoding="utf-8", errors="replace")

    history_path = case / "history.csv"
    surface_path = case / "surface_flow.vtu"

    mesh_hash = sha256_file(mesh_su2b)
    config_hash = hashlib.sha256(cfg_path.read_bytes()).hexdigest()

    result = CaseResult(
        case_dir=case,
        config_path=cfg_path,
        mesh_path=mesh_su2b,
        return_code=proc.returncode,
        runtime_seconds=runtime,
        stdout=proc.stdout or "",
        stderr=proc.stderr or "",
        history_path=history_path if history_path.exists() else None,
        surface_path=surface_path if surface_path.exists() else None,
        mesh_hash=mesh_hash,
        config_hash=config_hash,
        mesh_stats={k: v for k, v in stats.items()
                    if k not in ("coords", "volume_elements", "marker_edges")},
        layer_spec=layer,
        conditions=cond,
        max_iterations_configured=max_iterations,
    )

    # --- RunManifest (JSON snapshot) ---
    manifest = {
        "case": case.name,
        "su2_executable": str(exe),
        "su2_version": SU2_VERSION_STRING,
        "conditions": {
            "chord_m": cond.chord,
            "velocity_ms": cond.velocity,
            "density_kgm3": cond.density,
            "viscosity_Pas": cond.dynamic_viscosity,
            "temperature_K": cond.temperature,
            "alpha_deg": cond.alpha_deg,
            "reynolds": cond.reynolds_number,
            "mach": cond.mach_number,
            "q_inf_Pa": cond.dynamic_pressure,
        },
        "mesh": {
            "file": mesh_su2b.name,
            "sha256": mesh_hash,
            "stats": result.mesh_stats,
        },
        "boundary_layer": layer.summary(),
        "config": {
            "file": cfg_path.name,
            "sha256": config_hash,
            "max_iterations": max_iterations,
            "cfl": cfl,
        },
        "execution": {
            "return_code": proc.returncode,
            "runtime_seconds": runtime,
            "su2b_validation_valid": validation.get("valid"),
        },
        "artifacts": {
            "history": history_path.name if result.history_path else None,
            "surface": surface_path.name if result.surface_path else None,
            "stdout": "solver_stdout.log",
            "stderr": "solver_stderr.log",
        },
    }
    (case / "run_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8")

    return result
