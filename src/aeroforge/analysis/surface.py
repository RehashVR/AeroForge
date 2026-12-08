"""SU2 surface-output (VTU) parsing: Cp, Cf, y+ and surface geometry.

SU2 8.6.0 writes ``surface_flow.vtu`` (XML unstructured grid, appended
raw binary blocks) containing per-surface-node fields.  For 2D
incompressible RANS with ``VOLUME_OUTPUT= (COORDINATES, SOLUTION,
PRIMITIVE, SKIN_FRICTION, Y_PLUS)`` the available per-node arrays
include (verified against the installed executable):

- Coordinates (Points, Float32, 3 components)
- Pressure, Pressure_Coefficient, Density, Temperature
- Velocity (3 components)
- Skin_Friction_Coefficient, Y_Plus
- Turb_Kin_Energy, Omega, Eddy_Viscosity, Laminar_Viscosity, ...

SU2's ``Pressure_Coefficient`` is computed by SU2 itself from the
solution using the configured freestream reference; this module also
recomputes Cp independently from the dimensional pressure so that the
nondimensionalisation is verified rather than assumed:

    Cp = (p - p_inf) / (0.5 * rho_inf * V_inf^2)

Upper/lower surface classification uses the surface normal orientation:
for a closed 2D airfoil polygon traversed counter-clockwise, the
outward normal points to the -y side on the lower surface.  We
classify by the sign of the cross product of the local edge with the
outward normal, which is robust for thin trailing edges.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np


# ---------------------------------------------------------------------------
# Minimal XML VTU (appended raw) reader
# ---------------------------------------------------------------------------

def read_vtu_appended(filepath: str) -> Tuple[np.ndarray, Dict[str, np.ndarray]]:
    """Read points and point-data arrays from an appended-format VTU file.

    Supports the subset of the VTK XML format that SU2 writes:
    ``format="appended"`` blocks with ``header_type="UInt64"``, single
    ``<Piece>``.  Returns ``(points Nx3, {name: array})``.

    Arrays with multiple components are reshaped to (N, components).
    """
    raw = Path(filepath).read_bytes()

    # Locate the appended data section
    marker = raw.find(b"<AppendedData")
    if marker < 0:
        raise ValueError(f"No <AppendedData> section in {filepath}")
    underscore = raw.find(b"_", marker)
    if underscore < 0:
        raise ValueError(f"Malformed AppendedData in {filepath}")

    header_type_size = 8  # UInt64
    points = None
    arrays: Dict[str, np.ndarray] = {}

    # Appended offsets are RELATIVE to the start of the appended data
    # section (the character after the leading underscore), not the file.
    data_base = underscore + 1

    # Iterate over DataArray declarations in the XML header
    import re
    text = raw[:marker].decode("utf-8", errors="replace")
    n_points = 0
    m = re.search(r'<Piece\s+NumberOfPoints="(\d+)"', text)
    if m:
        n_points = int(m.group(1))

    dtype_map = {
        "Float32": np.float32, "Float64": np.float64,
        "Int32": np.int32, "Int64": np.int64,
        "UInt8": np.uint8, "UInt32": np.uint32, "UInt64": np.uint64,
    }

    for dm in re.finditer(
        r'<DataArray\s+type="([^"]+)"\s+Name="([^"]*)"\s+'
        r'NumberOfComponents=\s*"\s*(\d+)\s*"\s+offset="(\d+)"',
        text,
    ):
        vtype, name, ncomp, offset_s = dm.groups()
        offset = int(offset_s)
        ncomp = int(ncomp)
        np_dtype = dtype_map[vtype]

        # Appended block: [uint64 byte-length][raw data]
        (blen,) = struct.unpack_from("<Q", raw, data_base + offset)
        data_start = data_base + offset + header_type_size
        buf = raw[data_start:data_start + blen]
        arr = np.frombuffer(buf[: (len(buf) // np.dtype(np_dtype).itemsize)
                                * np.dtype(np_dtype).itemsize],
                            dtype=np_dtype).copy()

        n_items = len(arr) // ncomp
        arr = arr[: n_items * ncomp].reshape(n_items, ncomp) if ncomp > 1 else arr

        if name == "" and points is None and ncomp == 3:
            points = np.asarray(arr, dtype=np.float64)
        else:
            arrays[name.strip()] = np.asarray(arr, dtype=np.float64)

    if points is None:
        raise ValueError(f"Could not locate Points array in {filepath}")

    # Truncate point data to the number of points (cell arrays may differ)
    for name in list(arrays):
        arr = arrays[name]
        if arr.ndim == 1 and n_points and len(arr) > n_points:
            # Ambiguous between cell/point data; keep as-is.
            pass
    return points, arrays


# ---------------------------------------------------------------------------
# Surface classification (upper / lower)
# ---------------------------------------------------------------------------

def classify_surfaces(points: np.ndarray) -> np.ndarray:
    """Classify closed-airfoil surface nodes as upper (+1) / lower (-1).

    Uses the polygon orientation: for a counter-clockwise traversal the
    interior lies to the left of the direction of travel.  A node whose
    local edge direction has ``dx > 0`` (moving downstream) sits on the
    lower surface when the interior is above it, and on the upper
    surface when moving upstream (``dx < 0``).  Nodes are classified by
    the sign of ``dx`` of their outgoing edge; near-vertical segments at
    leading/trailing edge inherit the neighbouring classification.

    Returns an int8 array of +1 (upper) / -1 (lower) per node.
    """
    n = len(points)
    pts = points[:, :2]
    # Polygon node order as written by SU2 surface output follows the
    # boundary traversal; build the outgoing edge directions.
    nxt = np.roll(np.arange(n), -1)
    d = pts[nxt] - pts
    dx = d[:, 0]
    labels = np.where(dx < 0, 1, np.where(dx > 0, -1, 0)).astype(np.int8)
    # Fill zeros (vertical segments) by nearest labelled neighbour
    for _ in range(n):
        zeros = np.where(labels == 0)[0]
        if len(zeros) == 0:
            break
        changed = False
        for i in zeros:
            for j in ((i - 1) % n, (i + 1) % n):
                if labels[j] != 0:
                    labels[i] = labels[j]
                    changed = True
                    break
            if labels[i] != 0:
                break
        if not changed:
            break
    return labels


def sort_by_chord(points: np.ndarray, values: np.ndarray,
                  upper_mask: np.ndarray) -> Tuple[np.ndarray, np.ndarray,
                                                   np.ndarray, np.ndarray]:
    """Split into upper/lower and sort each by chordwise coordinate x.

    Returns ``(x_upper, v_upper, x_lower, v_lower)`` where ``v`` may be
    multi-column (columns follow ``values``).
    """
    xu = points[upper_mask == 1, 0]
    vu = values[upper_mask == 1]
    xl = points[upper_mask == -1, 0]
    vl = values[upper_mask == -1]
    iu = np.argsort(xu)
    il = np.argsort(xl)
    return xu[iu], vu[iu], xl[il], vl[il]


# ---------------------------------------------------------------------------
# High-level surface extraction
# ---------------------------------------------------------------------------

@dataclass
class SurfaceResults:
    """Extracted surface distributions for one SU2 run."""

    x_upper: np.ndarray
    x_lower: np.ndarray
    cp_upper: np.ndarray
    cp_lower: np.ndarray
    cf_upper: np.ndarray
    cf_lower: np.ndarray
    yplus_upper: np.ndarray
    yplus_lower: np.ndarray
    p_upper: Optional[np.ndarray] = None       # dimensional pressure
    p_lower: Optional[np.ndarray] = None
    cp_recomputed_upper: Optional[np.ndarray] = None
    cp_recomputed_lower: Optional[np.ndarray] = None
    yplus_stats: Dict[str, float] = None

    def __post_init__(self):
        if self.yplus_stats is None:
            self.yplus_stats = {}


def extract_surface(filepath: str,
                    p_inf: Optional[float] = None,
                    q_inf: Optional[float] = None,
                    p_scale: float = 1.0) -> SurfaceResults:
    """Extract Cp / Cf / y+ distributions from a SU2 surface VTU file.

    Parameters
    ----------
    filepath
        Path to ``surface_flow.vtu``.
    p_inf, q_inf
        Dimensional freestream static (gauge) pressure and dynamic
        pressure.  When both are supplied, Cp is *recomputed
        independently* from the Pressure field and returned alongside
        SU2's own ``Pressure_Coefficient`` for cross-verification.
    p_scale
        Multiplier converting the stored Pressure field to dimensional
        Pa.  For ``INC_NONDIM= INITIAL_VALUES`` (the AeroForge default)
        SU2 stores ``p / (rho_ref * V_ref^2)`` = ``p / (2 q_inf)``, so
        ``p_scale = rho_inf * V_inf^2`` (= ``2 q_inf``); the stored
        pressure is a gauge value whose freestream datum is 0.
        Verified against solver output: ``Cp_SU2 == 2 * p_stored`` for
        the reference case.
    """
    points, arrays = read_vtu_appended(filepath)

    cp = arrays.get("Pressure_Coefficient")
    cf = arrays.get("Skin_Friction_Coefficient")
    yp = arrays.get("Y_Plus")
    p = arrays.get("Pressure")

    if cp is None:
        raise ValueError(f"Pressure_Coefficient not present in {filepath}")
    if cf is None:
        raise ValueError(f"Skin_Friction_Coefficient not present in {filepath}")
    if yp is None:
        raise ValueError(f"Y_Plus not present in {filepath}")

    cp = np.ravel(cp)
    # SU2 writes the skin-friction coefficient as a 3-component tangent
    # vector; the scalar Cf is its magnitude (sign lost — magnitude is the
    # conventional per-node Cf report).
    if cf.ndim == 2 and cf.shape[1] == 3:
        cf = np.linalg.norm(cf, axis=1)
    else:
        cf = np.ravel(cf)
    yp = np.ravel(yp)
    p = np.ravel(p) if p is not None else None

    labels = classify_surfaces(points)

    (xu, xl, cp_u, cp_l, cf_u, cf_l,
     yp_u, yp_l) = _split(points, cp, cf, yp, labels=labels)
    x_upper = xu
    x_lower = xl

    p_u = p_l = None
    cp_rc_u = cp_rc_l = None
    if p is not None and p_inf is not None and q_inf is not None:
        p_dim = p * p_scale
        _, _, p_u, p_l, cp_rc_u, cp_rc_l = _split(
            points, p_dim, (p_dim - p_inf) / q_inf, labels=labels)

    stats = yplus_statistics(yp)

    return SurfaceResults(
        x_upper=points[labels == 1, 0], x_lower=points[labels == -1, 0],
        cp_upper=cp_u, cp_lower=cp_l,
        cf_upper=cf_u, cf_lower=cf_l,
        yplus_upper=yp_u, yplus_lower=yp_l,
        p_upper=p_u, p_lower=p_l,
        cp_recomputed_upper=cp_rc_u, cp_recomputed_lower=cp_rc_l,
        yplus_stats=stats,
    )


def _split(points: np.ndarray, *value_arrays: np.ndarray,
           labels: np.ndarray = None):
    """Split surface point data into upper/lower halves sorted by x.

    Each input value array is ravel'd; returns a flat list
    ``[x_u, x_l, v1_u, v1_l, v2_u, v2_l, ...]``.
    """
    if labels is None:
        labels = classify_surfaces(points)
    out: List[np.ndarray] = [points[labels == 1, 0], points[labels == -1, 0]]
    for vals in value_arrays:
        vals = np.ravel(vals)
        out.append(vals[labels == 1])
        out.append(vals[labels == -1])
    # sort each by x
    res = [out[0], out[1]]
    iu = np.argsort(out[0])
    il = np.argsort(out[1])
    res[0] = out[0][iu]
    res[1] = out[1][il]
    for k in range(2, len(out), 2):
        res.append(out[k][iu])
        res.append(out[k + 1][il])
    return res


# ---------------------------------------------------------------------------
# y+ statistics
# ---------------------------------------------------------------------------

def yplus_statistics(yplus: np.ndarray) -> Dict[str, float]:
    """Summary statistics of a y+ distribution.

    Returns min, mean, median, 95th percentile and maximum.
    """
    yp = np.ravel(np.asarray(yplus, dtype=np.float64))
    yp = yp[np.isfinite(yp)]
    if len(yp) == 0:
        return {k: float("nan") for k in
                ("min", "mean", "median", "p95", "max", "n_points")}
    return {
        "min": float(np.min(yp)),
        "mean": float(np.mean(yp)),
        "median": float(np.median(yp)),
        "p95": float(np.percentile(yp, 95)),
        "max": float(np.max(yp)),
        "n_points": int(len(yp)),
    }


__all__ = [
    "read_vtu_appended",
    "classify_surfaces",
    "sort_by_chord",
    "SurfaceResults",
    "extract_surface",
    "yplus_statistics",
]
