"""NASA TMR NACA 0012 experimental reference data (verbatim, with provenance).

Data source: NASA Langley Turbulence Modeling Resource, 2D NACA 0012
Airfoil Validation Case, https://tmbwg.github.io/turbmodels/naca0012_val.html
(retrieved 2026-12-05).  The data files are verbatim digitizations
distributed by the TMR; they are approximate where digitized and carry
the following experimental distinctions:

- **Ladson force data** (``NASA TM 4074, 1988``): Re = 6 million,
  M = 0.15, boundary layers *tripped* (80/120/180 grit).  This is the
  dataset the TMR recommends for comparison with fully turbulent CFD
  forces.
- **Gregory & O'Reilly pressure data** (``R&M 3726, Jan 1970``):
  Re = 2.88 million, digitized from a photocopy, *upper surface only*,
  alpha = 0, 10, 15.  These are the better-resolved surface pressures
  per the TMR but at a lower Reynolds number than the force data.
- Drag levels are strongly affected by tripping; untripped data are not
  comparable with fully turbulent CFD.
- The TMR CFD reference geometry is a *scaled sharp-trailing-edge*
  NACA 0012 (max thickness 11.894% of chord) defined by

      y = +/- 0.594689181 * [0.298222773 sqrt(x) - 0.127125232 x
          - 0.357907906 x^2 + 0.291984971 x^3 - 0.105174606 x^4]

  implemented in
  :func:`aeroforge.cfd.su2.case_run.tmr_naca0012_surface`.
- The TMR grids place the farfield ~500 chords away; with a nearer
  farfield, comparisons must be qualified as domain-limited.
- No experimental skin-friction data exist for this case.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

import numpy as np

PROVENANCE = {
    "ladson_forces": {
        "source": "Ladson, C. L., NASA TM 4074, 1988 (via NASA TMR)",
        "url": "https://tmbwg.github.io/turbmodels/NACA0012_validation/CLCD_Ladson_expdata.dat",
        "reynolds": 6.0e6,
        "mach": 0.15,
        "tripped": True,
        "retrieved": "2026-12-05",
    },
    "gregory_cp": {
        "source": "Gregory, N. and O'Reilly, C. L., R&M 3726, Jan 1970 (via NASA TMR)",
        "url": "https://tmbwg.github.io/turbmodels/NACA0012_validation/CP_Gregory_expdata.dat",
        "reynolds": 2.88e6,
        "mach": "low speed (essentially incompressible)",
        "tripped": True,
        "digitized": True,
        "surfaces": "upper only",
        "retrieved": "2026-12-05",
    },
    "geometry": {
        "source": "NASA TMR 2DN00 scaled sharp-TE NACA 0012 definition",
        "max_thickness_fraction": 0.11894,
        "trailing_edge": "sharp",
    },
}


# ---------------------------------------------------------------------------
# Ladson tripped force data (Re=6e6, M=0.15) — 80 grit trip set
# ---------------------------------------------------------------------------

LADSON_80GRIT: List[Tuple[float, float, float]] = [
    # (alpha_deg, CL, CD)
    (-4.04, -0.4417, 0.00871),
    (-2.14, -0.2385, 0.00800),
    (-0.05, -0.0126, 0.00809),
    (2.05, 0.2125, 0.00816),
    (4.04, 0.4316, 0.00823),
    (6.09, 0.6546, 0.00885),
    (8.30, 0.8873, 0.01050),
    (10.12, 1.0707, 0.01201),
    (11.13, 1.1685, 0.01239),
    (12.12, 1.2605, 0.01332),
    (13.08, 1.3455, 0.01503),
    (14.22, 1.4365, 0.01625),
    (15.26, 1.5129, 0.01900),
    (16.30, 1.5739, 0.02218),
    (17.13, 1.6116, 0.02560),
    (18.02, 0.9967, 0.18785),
    (19.08, 1.1358, 0.27292),
]

# 120 grit trip set
LADSON_120GRIT: List[Tuple[float, float, float]] = [
    (-4.01, -0.4466, 0.00843),
    (-2.12, -0.2425, 0.00789),
    (-0.01, -0.0120, 0.00811),
    (0.01, -0.0122, 0.00804),
    (2.15, 0.2236, 0.00823),
    (4.11, 0.4397, 0.00879),
    (6.01, 0.6487, 0.00842),
    (8.08, 0.8701, 0.00995),
    (10.10, 1.0775, 0.01175),
    (11.23, 1.1849, 0.01248),
    (12.13, 1.2720, 0.01282),
    (13.26, 1.3699, 0.01408),
    (14.30, 1.4571, 0.01628),
    (15.27, 1.5280, 0.01790),
    (16.16, 1.5838, 0.02093),
    (17.24, 1.6347, 0.02519),
    (18.18, 1.1886, 0.25194),
    (19.25, 1.1888, 0.28015),
]

# 180 grit trip set
LADSON_180GRIT: List[Tuple[float, float, float]] = [
    (-3.99, -0.4363, 0.00871),
    (-1.98, -0.2213, 0.00792),
    (-0.03, -0.0115, 0.00803),
    (0.04, -0.0013, 0.00811),
    (2.00, 0.2213, 0.00814),
    (4.06, 0.4365, 0.00814),
    (6.09, 0.6558, 0.00851),
    (8.09, 0.8689, 0.00985),
    (10.18, 1.0809, 0.01165),
    (11.13, 1.1731, 0.01247),
    (12.10, 1.2644, 0.01299),
    (13.31, 1.3676, 0.01408),
    (14.08, 1.4316, 0.01533),
    (15.24, 1.5169, 0.01870),
    (16.33, 1.5855, 0.02186),
    (17.13, 1.6219, 0.02513),
    (18.21, 1.0104, 0.25899),
    (19.27, 1.0664, 0.43446),
]


# ---------------------------------------------------------------------------
# Gregory & O'Reilly Cp data (Re = 2.88e6, upper surface, digitized)
# ---------------------------------------------------------------------------

GREGORY_CP_ALPHA0: List[Tuple[float, float]] = [
    (0.0, 1.0), (0.0023497, 0.847673), (0.00496048, 0.456198),
    (0.00526903, 0.173569), (0.0142406, -0.044407),
    (0.0209337, -0.175278), (0.0473501, -0.372653),
    (0.0779437, -0.396388), (0.0976194, -0.41941),
    (0.128166, -0.418874), (0.150001, -0.411087),
    (0.178387, -0.402938), (0.289702, -0.36672),
    (0.322431, -0.347115), (0.387891, -0.307906),
    (0.448983, -0.268412), (0.514442, -0.229203),
    (0.579902, -0.189994), (0.638834, -0.159098),
    (0.704317, -0.114629), (0.767593, -0.065278),
    (0.835236, -0.026211), (0.896305, 0.03502),
    (0.959533, 0.0978565), (1.0009, 0.173854),
]

GREGORY_CP_ALPHA10: List[Tuple[float, float]] = [
    (0.0, -3.66423), (0.00218341, -5.04375), (0.00873362, -5.24068),
    (0.0131004, -4.67125), (0.0174672, -4.32079),
    (0.0480349, -2.74347), (0.0742358, -2.26115),
    (0.0982533, -1.95405), (0.124454, -1.7345),
    (0.146288, -1.55884), (0.176856, -1.36109),
    (0.28821, -1.00829), (0.320961, -0.941877),
    (0.384279, -0.787206), (0.447598, -0.654432),
    (0.515284, -0.543461), (0.576419, -0.432633),
    (0.637555, -0.343703), (0.700873, -0.254725),
    (0.766376, -0.1657), (0.831878, -0.098572),
    (0.893013, -0.00964205), (0.958515, 0.0793835), (1.0, 0.124088),
]

GREGORY_CP_ALPHA15: List[Tuple[float, float]] = [
    (-7.59438e-05, -8.65066), (0.0024302, -10.1789),
    (0.00450442, -9.72033), (0.00870506, -9.04329),
    (0.0129722, -8.67192), (0.0167741, -6.16084),
    (0.0467387, -3.99796), (0.0769928, -3.16694),
    (0.0964534, -2.68574), (0.146315, -2.05038),
    (0.174528, -1.83081), (0.287443, -1.23636),
    (0.317853, -1.12586), (0.380854, -0.9266),
    (0.443854, -0.727343), (0.509042, -0.593492),
    (0.576404, -0.459546), (0.635076, -0.347813),
    (0.698095, -0.235891), (0.761123, -0.167637),
    (0.8285, -0.0991921), (0.893707, -0.0526765),
    (0.954576, -0.0500185), (1.00022, -0.00435728),
]

GREGORY_CP_BY_ALPHA: Dict[float, List[Tuple[float, float]]] = {
    0.0: GREGORY_CP_ALPHA0,
    10.0: GREGORY_CP_ALPHA10,
    15.0: GREGORY_CP_ALPHA15,
}


# ---------------------------------------------------------------------------
# Access helpers
# ---------------------------------------------------------------------------

def ladson_forces(grit: str = "80") -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Ladson tripped force data as (alpha, CL, CD) arrays.

    Pre-stall samples only by default is NOT applied here; callers must
    exclude the post-stall points (alpha > ~17 deg) explicitly since the
    fully turbulent steady CFD comparison is only valid pre-stall.
    """
    table = {"80": LADSON_80GRIT, "120": LADSON_120GRIT,
             "180": LADSON_180GRIT}[grit]
    arr = np.asarray(table, dtype=float)
    return arr[:, 0], arr[:, 1], arr[:, 2]


def ladson_pre_stall(grit: str = "80") -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Ladson data restricted to the pre-stall linear range (alpha <= 15 deg)."""
    a, cl, cd = ladson_forces(grit)
    mask = a <= 15.0
    return a[mask], cl[mask], cd[mask]


def gregory_cp(alpha_deg: float = 0.0) -> Tuple[np.ndarray, np.ndarray]:
    """Gregory & O'Reilly upper-surface Cp data for one angle."""
    data = GREGORY_CP_BY_ALPHA[float(alpha_deg)]
    arr = np.asarray(data, dtype=float)
    return arr[:, 0], arr[:, 1]


def interpolate_ladson_cl(alpha_deg: float, grit: str = "80",
                          pre_stall_only: bool = True) -> float:
    """Interpolate the Ladson CL at an angle (linear, pre-stall by default)."""
    a, cl, _ = ladson_pre_stall(grit) if pre_stall_only else ladson_forces(grit)
    if a.min() - 1e-9 <= alpha_deg <= a.max() + 1e-9:
        return float(np.interp(alpha_deg, a, cl))
    raise ValueError(f"alpha={alpha_deg} outside Ladson pre-stall data range")


def interpolate_ladson_cd(alpha_deg: float, grit: str = "80",
                          pre_stall_only: bool = True) -> float:
    """Interpolate the Ladson CD at an angle (linear, pre-stall by default)."""
    a, _, cd = ladson_pre_stall(grit) if pre_stall_only else ladson_forces(grit)
    if a.min() - 1e-9 <= alpha_deg <= a.max() + 1e-9:
        return float(np.interp(alpha_deg, a, cd))
    raise ValueError(f"alpha={alpha_deg} outside Ladson pre-stall data range")


def tmr_geometry_note() -> str:
    """Human-readable geometry-matching statement for reports."""
    return (
        "The NASA TMR 2DN00 validation geometry is a scaled sharp-trailing-edge "
        "NACA 0012 (maximum thickness 11.894% of chord). AeroForge's standard "
        "NACA 0012 uses the classic 4-digit formula (12% thickness, finite "
        "0.25%-chord trailing edge). Benchmark simulations for experimental "
        "comparison use the TMR geometry implemented in "
        "aeroforge.cfd.su2.case_run.tmr_naca0012_surface; the engineering "
        "reference case retains the standard geometry and is NOT directly "
        "comparable to the TMR datasets without this geometry match."
    )


__all__ = [
    "PROVENANCE",
    "LADSON_80GRIT", "LADSON_120GRIT", "LADSON_180GRIT",
    "GREGORY_CP_ALPHA0", "GREGORY_CP_ALPHA10", "GREGORY_CP_ALPHA15",
    "GREGORY_CP_BY_ALPHA",
    "ladson_forces", "ladson_pre_stall",
    "gregory_cp",
    "interpolate_ladson_cl", "interpolate_ladson_cd",
    "tmr_geometry_note",
]
