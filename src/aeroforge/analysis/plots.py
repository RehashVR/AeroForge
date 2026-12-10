"""Reproducible engineering plots for the Phase 5 analysis.

Every figure is generated from stored result objects (never hardcoded
values) and saved as high-resolution PNG plus vector PDF.  All axes use
readable engineering labels with units, legends carry case identifiers,
and Cp plots use the conventional inverted vertical axis.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Sequence, Tuple

import numpy as np

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


def _save(fig: plt.Figure, out_base: Path, formats: Sequence[str] = ("png", "pdf")):
    if not HAS_MATPLOTLIB:
        raise RuntimeError(
            "matplotlib is required for plotting. "
            "Install it with: pip install aeroforge[typing]"
        )
    out_base.parent.mkdir(parents=True, exist_ok=True)
    saved = []
    for ext in formats:
        p = out_base.with_suffix(f".{ext}")
        if ext == "png":
            fig.savefig(p, dpi=200, bbox_inches="tight")
        else:
            fig.savefig(p, bbox_inches="tight")
        saved.append(p)
    plt.close(fig)
    return saved


def plot_cp_comparison(surf, case_id: str, out_base: Path,
                       exp_x: Optional[np.ndarray] = None, exp_cp: Optional[np.ndarray] = None,
                       exp_label: str = "Gregory & O'Reilly (Re=2.88e6)"):
    """Cp vs x/c, upper and lower surfaces, conventional inverted axis."""
    if not HAS_MATPLOTLIB:
        raise RuntimeError(
            "matplotlib is required for plotting. "
            "Install it with: pip install aeroforge[typing]"
        )
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(surf.x_upper, surf.cp_upper, "b-", lw=1.2, label=f"{case_id} upper")
    ax.plot(surf.x_lower, surf.cp_lower, "r-", lw=1.2, label=f"{case_id} lower")
    if exp_x is not None and exp_cp is not None:
        ax.plot(exp_x, exp_cp, "ko", ms=4, mfc="none", label=exp_label)
    ax.invert_yaxis()
    ax.set_xlabel("x/c  [-]")
    ax.set_ylabel("$C_p$  [-]")
    ax.set_title(f"Surface pressure coefficient — {case_id}")
    ax.legend(loc="best", fontsize=9)
    ax.grid(True, alpha=0.3)
    return _save(fig, out_base)


def plot_cf(surf, case_id: str, out_base: Path):
    """Skin-friction coefficient vs x/c (upper and lower)."""
    if not HAS_MATPLOTLIB:
        raise RuntimeError(
            "matplotlib is required for plotting. "
            "Install it with: pip install aeroforge[typing]"
        )
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(surf.x_upper, surf.cf_upper, "b-", label="upper")
    ax.plot(surf.x_lower, surf.cf_lower, "r-", label="lower")
    ax.set_xlabel("x/c  [-]")
    ax.set_ylabel("$C_f$  [-]")
    ax.set_title(f"Skin-friction coefficient — {case_id}")
    ax.legend()
    ax.grid(True, alpha=0.3)
    return _save(fig, out_base)


def plot_yplus(surf, case_id: str, out_base: Path, target: float = 1.0):
    """Wall y+ vs x/c with the design target line."""
    if not HAS_MATPLOTLIB:
        raise RuntimeError(
            "matplotlib is required for plotting. "
            "Install it with: pip install aeroforge[typing]"
        )
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(surf.x_upper, surf.yplus_upper, "b-", label="upper")
    ax.plot(surf.x_lower, surf.yplus_lower, "r-", label="lower")
    ax.axhline(target, color="k", ls="--", lw=0.8, label=f"design target ({target})")
    ax.set_xlabel("x/c  [-]")
    ax.set_ylabel("$y^+$  [-]")
    ax.set_title(f"Wall y+ distribution — {case_id}")
    ax.legend()
    ax.grid(True, alpha=0.3)
    return _save(fig, out_base)


def plot_convergence(records, case_id: str, out_base: Path):
    """Residual convergence history (all available rms columns)."""
    if not HAS_MATPLOTLIB:
        raise RuntimeError(
            "matplotlib is required for plotting. "
            "Install it with: pip install aeroforge[typing]"
        )
    from aeroforge.analysis.history import RESIDUAL_COLUMNS, history_column
    fig, ax = plt.subplots(figsize=(8, 5))
    plotted = 0
    for logical, col in RESIDUAL_COLUMNS.items():
        try:
            vals = np.asarray(history_column(records, col), dtype=float)
        except KeyError:
            continue
        vals = vals[np.isfinite(vals)]
        if len(vals) == 0:
            continue
        ax.plot(np.arange(1, len(vals) + 1), vals, lw=1.0, label=col)
        plotted += 1
    if plotted == 0:
        plt.close(fig)
        return []
    ax.set_yscale("log")
    ax.set_xlabel("Iteration  [-]")
    ax.set_ylabel("RMS residual  [-]")
    ax.set_title(f"Residual convergence — {case_id}")
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3, which="both")
    return _save(fig, out_base)


def plot_force_history(records, case_id: str, out_base: Path):
    """CL, CD, Cm versus iteration (three panels)."""
    if not HAS_MATPLOTLIB:
        raise RuntimeError(
            "matplotlib is required for plotting. "
            "Install it with: pip install aeroforge[typing]"
        )
    from aeroforge.analysis.history import history_column
    coeffs = [("CL", "Lift coefficient $C_L$"),
              ("CD", "Drag coefficient $C_D$"),
              ("CM", "Moment coefficient $C_m$")]
    fig, axes = plt.subplots(3, 1, figsize=(8, 9), sharex=True)
    iters = np.arange(1, len(records) + 1)
    for ax, (col, label) in zip(axes, coeffs):
        try:
            vals = np.asarray(history_column(records, col), dtype=float)
        except KeyError:
            ax.text(0.5, 0.5, f"'{col}' not in history", ha="center",
                    transform=ax.transAxes)
            continue
        ax.plot(iters, vals, lw=1.0)
        ax.set_ylabel(label)
        ax.grid(True, alpha=0.3)
    axes[-1].set_xlabel("Iteration  [-]")
    fig.suptitle(f"Force-coefficient history — {case_id}")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    return _save(fig, out_base)


def plot_polar(cases: Dict[float, Tuple[float, float]],
               ladson_alpha=None, ladson_cl=None, ladson_cd=None,
               out_base: Optional[Path] = None, case_label: str = "AeroForge SST"):
    """CL vs alpha and CD vs CL polar comparison against Ladson data.

    ``cases`` maps alpha_deg -> (CL, CD).
    """
    if not HAS_MATPLOTLIB:
        raise RuntimeError(
            "matplotlib is required for plotting. "
            "Install it with: pip install aeroforge[typing]"
        )
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))

    alphas = sorted(cases)
    cls = [cases[a][0] for a in alphas]
    cds = [cases[a][1] for a in alphas]

    ax1.plot(alphas, cls, "bo-", label=case_label)
    if ladson_alpha is not None:
        ax1.plot(ladson_alpha, ladson_cl, "ks", mfc="none",
                 label="Ladson tripped (Re=6e6)")
    ax1.set_xlabel(r"$\alpha$  [deg]")
    ax1.set_ylabel("$C_L$  [-]")
    ax1.set_title("Lift coefficient vs angle of attack")
    ax1.legend()
    ax1.grid(True, alpha=0.3)

    ax2.plot(cds, cls, "bo-", label=case_label)
    if ladson_cd is not None and ladson_cl is not None:
        ax2.plot(ladson_cd, ladson_cl, "ks", mfc="none",
                 label="Ladson tripped (Re=6e6)")
    ax2.set_xlabel("$C_D$  [-]")
    ax2.set_ylabel("$C_L$  [-]")
    ax2.set_title("Drag polar")
    ax2.legend()
    ax2.grid(True, alpha=0.3)

    fig.tight_layout()
    if out_base is None:
        return None
    return _save(fig, out_base)


def plot_grid_convergence(results: Dict[str, Dict[str, float]],
                          spacings: Dict[str, float],
                          case_label: str, out_base: Path):
    """Coefficient variation with grid spacing (3-level study)."""
    if not HAS_MATPLOTLIB:
        raise RuntimeError(
            "matplotlib is required for plotting. "
            "Install it with: pip install aeroforge[typing]"
        )
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2))
    h = np.array([spacings[k] for k in ("coarse", "medium", "fine")])
    for ax, key, label in zip(
            axes, ("CL", "CD", "CM"),
            ("$C_L$", "$C_D$", "$C_m$")):
        vals = [results[k][key] for k in ("coarse", "medium", "fine")]
        ax.plot(h, vals, "bo-", label=case_label)
        ax.invert_xaxis()  # finer grids to the right
        ax.set_xlabel("Effective spacing $h$  [m]")
        ax.set_ylabel(label)
        ax.grid(True, alpha=0.3)
    fig.suptitle(f"Grid independence — {case_label}")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    return _save(fig, out_base)


def plot_domain_sensitivity(domains: Dict[str, Dict[str, float]],
                            out_base: Path):
    """CL/CD/Cm for each domain extent (bar comparison)."""
    if not HAS_MATPLOTLIB:
        raise RuntimeError(
            "matplotlib is required for plotting. "
            "Install it with: pip install aeroforge[typing]"
        )
    names = list(domains)
    fig, axes = plt.subplots(1, 3, figsize=(12, 4))
    for ax, key, label in zip(axes, ("CL", "CD", "CM"),
                              ("$C_L$", "$C_D$", "$C_m$")):
        vals = [domains[n][key] for n in names]
        ax.bar(names, vals, color=["steelblue", "indianred"][:len(names)])
        ax.set_ylabel(label)
        ax.set_title(label)
        ax.grid(True, alpha=0.3, axis="y")
    fig.suptitle("Computational-domain sensitivity")
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    return _save(fig, out_base)


def plot_cp_exp_overlay(surf, case_id: str, exp_x, exp_cp,
                        out_base: Path, exp_label: str):
    """CFD-vs-experiment Cp overlay (upper surface focus)."""
    if not HAS_MATPLOTLIB:
        raise RuntimeError(
            "matplotlib is required for plotting. "
            "Install it with: pip install aeroforge[typing]"
        )
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(surf.x_upper, surf.cp_upper, "b-", lw=1.2,
            label=f"{case_id} (SST, fully turbulent)")
    ax.plot(exp_x, exp_cp, "ko", ms=5, mfc="none", label=exp_label)
    ax.invert_yaxis()
    ax.set_xlabel("x/c  [-]")
    ax.set_ylabel("$C_p$  [-]")
    ax.set_title(f"Surface pressure — CFD vs experiment ({case_id})")
    ax.legend()
    ax.grid(True, alpha=0.3)
    return _save(fig, out_base)


__all__ = [
    "plot_cp_comparison", "plot_cf", "plot_yplus", "plot_convergence",
    "plot_force_history", "plot_polar", "plot_grid_convergence",
    "plot_domain_sensitivity", "plot_cp_exp_overlay",
]
