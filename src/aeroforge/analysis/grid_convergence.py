"""Grid-convergence assessment: observed order, Richardson extrapolation, GCI.

Implements the standard Richardson-uncertainty procedure (Roache 1994;
Celik et al. 2008, ASME J. Fluids Eng. editorial policy) for a
three-level grid study with a constant refinement ratio ``r``.

Definitions
-----------
With fine (f), medium (m) and coarse (c) solutions of a quantity ``phi``
and refinement ratio ``r = h_coarse/h_medium = h_medium/h_fine``:

    eps21 = phi_medium - phi_fine
    eps32 = phi_coarse - phi_medium
    p     = ln |eps32/eps21| / ln r              (observed order)
    phi_ext21 = phi_fine + eps21 / (r^p - 1)     (Richardson estimate)

    GCI_21 = Fs * |eps21/phi_fine| / (r^p - 1)   (fine-grid index)
    GCI_32 = Fs * |eps32/phi_medium| / (r^p - 1) (medium-grid index)

with safety factor Fs = 1.25 for three or more grids.  The study is
*monotonic* when eps21 and eps32 share the same sign; otherwise GCI is
not meaningful and the report says so.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Optional


@dataclass
class GCIResult:
    """Grid-convergence result for a single scalar quantity."""

    quantity: str
    fine: float
    medium: float
    coarse: float
    refinement_ratio: float
    eps21: float
    eps32: float
    monotonic: bool
    observed_order: Optional[float]
    richardson_estimate: Optional[float]
    gci_fine: Optional[float]
    gci_medium: Optional[float]
    discretization_uncertainty_fine: Optional[float]
    monotonicity_note: str


def richardson_gci(fine: float, medium: float, coarse: float,
                   refinement_ratio: float,
                   quantity: str = "",
                   safety_factor: float = 1.25) -> GCIResult:
    """Observed order, Richardson extrapolation and GCI for three grids.

    Parameters
    ----------
    fine, medium, coarse
        Solution values of the quantity on the three grids.
    refinement_ratio
        Constant refinement ratio r = h_coarse / h_medium = h_medium / h_fine.
    safety_factor
        GCI safety factor (1.25 recommended for >= 3 grids).

    Returns
    -------
    GCIResult
        When the solutions are not monotonic, ``observed_order`` and all
        derived estimates are ``None`` and ``monotonicity_note`` explains
        why.  A degenerate case (zero change between grids) reports the
        fine value with zero uncertainty.
    """
    eps21 = medium - fine
    eps32 = coarse - medium

    monotonic = (eps21 * eps32 > 0) or (eps21 == 0 and eps32 == 0)

    if not monotonic:
        return GCIResult(
            quantity=quantity, fine=fine, medium=medium, coarse=coarse,
            refinement_ratio=refinement_ratio, eps21=eps21, eps32=eps32,
            monotonic=False, observed_order=None,
            richardson_estimate=None, gci_fine=None, gci_medium=None,
            discretization_uncertainty_fine=None,
            monotonicity_note=(
                "Non-monotonic convergence (eps21 and eps32 have opposite "
                "signs); GCI/Richardson not applicable. Report as inconclusive."
            ),
        )

    if abs(eps21) < 1e-14 and abs(eps32) < 1e-14:
        return GCIResult(
            quantity=quantity, fine=fine, medium=medium, coarse=coarse,
            refinement_ratio=refinement_ratio, eps21=eps21, eps32=eps32,
            monotonic=True, observed_order=None,
            richardson_estimate=fine, gci_fine=0.0, gci_medium=0.0,
            discretization_uncertainty_fine=0.0,
            monotonicity_note="Grid-independent to numerical precision.",
        )

    # Observed order: require same sign for the log argument.
    ratio = eps32 / eps21
    if ratio <= 0 or refinement_ratio <= 1.0:
        return GCIResult(
            quantity=quantity, fine=fine, medium=medium, coarse=coarse,
            refinement_ratio=refinement_ratio, eps21=eps21, eps32=eps32,
            monotonic=False, observed_order=None,
            richardson_estimate=None, gci_fine=None, gci_medium=None,
            discretization_uncertainty_fine=None,
            monotonicity_note=(
                "Observed order not computable (eps32/eps21 <= 0 or r <= 1); "
                "solutions may be outside the asymptotic range."
            ),
        )

    p = math.log(abs(ratio)) / math.log(refinement_ratio)

    denom = refinement_ratio ** p - 1.0
    if abs(denom) < 1e-14:
        return GCIResult(
            quantity=quantity, fine=fine, medium=medium, coarse=coarse,
            refinement_ratio=refinement_ratio, eps21=eps21, eps32=eps32,
            monotonic=True, observed_order=p,
            richardson_estimate=fine, gci_fine=float("inf"),
            gci_medium=float("inf"),
            discretization_uncertainty_fine=float("inf"),
            monotonicity_note="r^p - 1 ~ 0; GCI not defined.",
        )

    phi_ext = fine + eps21 / denom

    gci_fine = safety_factor * abs(eps21 / fine) / denom if fine != 0 else float("inf")
    gci_medium = (safety_factor * abs(eps32 / medium) / denom
                  if medium != 0 else float("inf"))

    return GCIResult(
        quantity=quantity, fine=fine, medium=medium, coarse=coarse,
        refinement_ratio=refinement_ratio, eps21=eps21, eps32=eps32,
        monotonic=True, observed_order=p,
        richardson_estimate=phi_ext, gci_fine=gci_fine, gci_medium=gci_medium,
        discretization_uncertainty_fine=abs(phi_ext - fine) if phi_ext is not None else None,
        monotonicity_note="Monotonic convergence observed.",
    )


def effective_grid_spacing(n_nodes: int, n_cells: int,
                           domain_area: float) -> float:
    """Characteristic 2D grid spacing h [m].

    For a two-dimensional mesh, the effective spacing is based on the
    total cell area: ``h = sqrt(A_domain / N_cells)``.  When cell counts
    rather than areas are used, this equals the side of a square cell
    of equal area.
    """
    if n_cells <= 0 or domain_area <= 0:
        raise ValueError("n_cells and domain_area must be positive")
    return math.sqrt(domain_area / n_cells)


def gci_table(results: Dict[str, GCIResult]) -> str:
    """Render a set of GCI results as a plain-text table."""
    lines = [
        f"{'quantity':<12} {'fine':>12} {'medium':>12} {'coarse':>12} "
        f"{'order':>7} {'GCI_fine%':>10} {'monotonic':>9}"
    ]
    for name, r in results.items():
        order_s = f"{r.observed_order:.2f}" if r.observed_order is not None else "n/a"
        gci_s = (f"{r.gci_fine * 100:.2f}"
                 if r.gci_fine is not None and math.isfinite(r.gci_fine) else "n/a")
        lines.append(
            f"{name:<12} {r.fine:>12.5f} {r.medium:>12.5f} {r.coarse:>12.5f} "
            f"{order_s:>7} {gci_s:>10} {str(r.monotonic):>9}"
        )
    return "\n".join(lines)


__all__ = [
    "GCIResult",
    "richardson_gci",
    "effective_grid_spacing",
    "gci_table",
]
