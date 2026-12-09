"""Error metrics for CFD-versus-experiment comparison.

All metrics operate on paired sample arrays of equal length.  Metrics
provided: absolute error, relative error, RMSE, mean absolute error and
maximum absolute error.  Relative error is defined per-sample as
|a - b| / |b| with ``b`` the reference (experimental) value; samples
with |b| below ``rel_eps`` are excluded from the relative-error metric
to avoid divide-by-zero noise but retained in the absolute metrics.
"""

from __future__ import annotations

import math
from typing import Dict, Optional, Sequence, Tuple

import numpy as np


def paired_samples(a: Sequence[float], b: Sequence[float],
                   x_a: Optional[Sequence[float]] = None, x_b: Optional[Sequence[float]] = None,
                   tol: float = 1e-9) -> Tuple[np.ndarray, np.ndarray]:
    """Interpolate series ``a(x_a)`` onto the abscissae of ``b(x_b)``.

    Used to compare a CFD curve against experimental data sampled at
    different stations.  When ``x_a``/``x_b`` are omitted, the inputs
    are assumed already paired and returned unchanged.

    Samples of ``b`` outside the range of ``x_a`` are dropped (no
    extrapolation).  Returns ``(a_interp, b_kept)``.
    """
    if x_a is None or x_b is None:
        if len(a) != len(b):
            raise ValueError("Unpaired inputs must have equal length")
        return np.asarray(a, float), np.asarray(b, float)

    if x_a is None or x_b is None:
        if len(a) != len(b):
            raise ValueError("Unpaired inputs must have equal length")
        return np.asarray(a, float), np.asarray(b, float)

    x_a_arr = np.asarray(x_a, dtype=float)
    x_b_arr = np.asarray(x_b, dtype=float)
    a_arr = np.asarray(a, dtype=float)
    b_arr = np.asarray(b, dtype=float)

    order = np.argsort(x_a_arr)
    x_as, a_s = x_a_arr[order], a_arr[order]

    inside = (x_b_arr >= x_as[0] - tol) & (x_b_arr <= x_as[-1] + tol)
    a_interp = np.interp(x_b_arr[inside], x_as, a_s)
    return a_interp, b_arr[inside]


def error_metrics(cfd: Sequence[float], experiment: Sequence[float],
                  cfd_x: Optional[Sequence[float]] = None,
                  exp_x: Optional[Sequence[float]] = None,
                  rel_eps: float = 1e-6) -> Dict[str, Optional[float]]:
    """Compute the comparison metric set for CFD vs experiment.

    Parameters
    ----------
    cfd, experiment
        CFD values and experimental reference values.  When
        ``cfd_x``/``exp_x`` are given, the CFD series is linearly
        interpolated onto the experimental stations first.
    rel_eps
        Threshold below which relative error is not reported.

    Returns
    -------
    dict
        ``n``, ``mean_abs_error``, ``rmse``, ``max_abs_error``,
        ``mean_rel_error`` (or None), ``bias`` (mean CFD - mean exp).
    """
    a, b = paired_samples(cfd, experiment, cfd_x, exp_x)
    n = len(b)
    if n == 0:
        return {k: None for k in
                ("n", "mean_abs_error", "rmse", "max_abs_error",
                 "mean_rel_error", "bias")}

    err = a - b
    abs_err = np.abs(err)
    rel_mask = np.abs(b) > rel_eps
    rel = abs_err[rel_mask] / np.abs(b[rel_mask]) if rel_mask.any() else None

    return {
        "n": int(n),
        "mean_abs_error": float(np.mean(abs_err)),
        "rmse": float(math.sqrt(np.mean(err ** 2))),
        "max_abs_error": float(np.max(abs_err)),
        "mean_rel_error": (float(np.mean(rel)) if rel is not None else None),
        "bias": float(np.mean(err)),
    }


def metrics_table(metrics_by_case: Dict[str, Dict[str, Optional[float]]]) -> str:
    """Render several metric dicts as a plain-text comparison table."""
    lines = [
        f"{'case':<28} {'n':>4} {'MAE':>12} {'RMSE':>12} {'maxAE':>12} {'rel%':>8}"
    ]
    for case, m in metrics_by_case.items():
        mae = m.get("mean_abs_error")
        rmse = m.get("rmse")
        mx = m.get("max_abs_error")
        rel = m.get("mean_rel_error")
        lines.append(
            f"{case:<28} {m.get('n', 0):>4} "
            f"{mae if mae is not None else float('nan'):>12.5g} "
            f"{rmse if rmse is not None else float('nan'):>12.5g} "
            f"{mx if mx is not None else float('nan'):>12.5g} "
            f"{(rel * 100 if rel is not None else float('nan')):>8.2f}"
        )
    return "\n".join(lines)


__all__ = ["paired_samples", "error_metrics", "metrics_table"]
