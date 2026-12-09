"""SU2 solver history parsing and convergence assessment.

Parses ``history.csv`` (or ``history.dat``) files written by SU2 8.6.0
in CSV tabular format, extracts residual and force-coefficient columns,
and evaluates multi-indicator convergence for steady RANS cases.

Convergence indicators
----------------------
1. Residual reduction: order-of-magnitude drop of each monitored
   residual between the first recorded iteration and the final one.
2. Force stability: relative range (max - min)/|mean| of CL, CD and Cm
   over a trailing window of the last ``window`` iterations.
3. Sustained oscillation detection: number of sign changes of the
   first difference of each coefficient in the trailing window.

All thresholds are supplied explicitly by the caller so that the
criteria are documented and reproducible.
"""

from __future__ import annotations

import csv
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple


# ---------------------------------------------------------------------------
# History parsing
# ---------------------------------------------------------------------------

def parse_su2_history(filepath: str) -> List[Dict[str, float]]:
    """Parse a SU2 CSV history file into a list of per-iteration records.

    SU2 writes a header row with quoted, whitespace-padded column names
    such as ``"rms[P]"``.  Column names are normalised: surrounding
    whitespace is stripped and quotes removed.  Values are floats.

    Returns
    -------
    list of dict
        One dictionary per iteration mapping normalised column name to
        float value. Missing/unparseable values become ``nan``.
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"SU2 history file not found: {filepath}")

    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        reader = csv.reader(fh)
        rows = [row for row in reader if row]

    if len(rows) < 2:
        return []

    header = [c.strip().strip('"').strip() for c in rows[0]]

    records: List[Dict[str, float]] = []
    for row in rows[1:]:
        rec: Dict[str, float] = {}
        for i, col in enumerate(header):
            if i >= len(row):
                rec[col] = float("nan")
                continue
            raw = row[i].strip().strip('"')
            try:
                rec[col] = float(raw)
            except ValueError:
                rec[col] = float("nan")
        records.append(rec)
    return records


def history_column(records: Sequence[Dict[str, float]], name: str) -> List[float]:
    """Extract a column from parsed history records.

    ``name`` matching is case-insensitive and ignores surrounding
    whitespace.  Raises ``KeyError`` if the column is absent.
    """
    if not records:
        return []
    keys = {k.lower().strip(): k for k in records[0]}
    key = keys.get(name.lower().strip())
    if key is None:
        raise KeyError(
            f"Column '{name}' not in history file; available: {sorted(records[0])}"
        )
    return [rec[key] for rec in records]


# Common SU2 residual column names for INC_RANS
RESIDUAL_COLUMNS = {
    "pressure": "rms[P]",
    "x-velocity": "rms[U]",
    "y-velocity": "rms[V]",
    "tke": "rms[k]",
    "dissipation": "rms[w]",
}


# ---------------------------------------------------------------------------
# Convergence assessment
# ---------------------------------------------------------------------------

@dataclass
class ResidualSummary:
    """Order-of-magnitude reduction of one residual between two iterations."""

    column: str
    start: float
    end: float
    orders: float            # log10(start) - log10(end), in decades
    drop_achieved: bool      # orders >= required


@dataclass
class ForceStability:
    """Force-coefficient stability over a trailing window."""

    coefficient: str              # 'CL' | 'CD' | 'CM'
    window: int
    mean: float
    relative_range: float         # (max-min)/|mean| over the window
    sign_changes: int             # of the first difference
    stable: bool                  # range <= tol_range and sign_changes <= tol_osc


@dataclass
class ConvergenceReport:
    """Multi-indicator steady-state convergence assessment."""

    n_iterations: int
    hit_iteration_limit: bool
    residual_summaries: List[ResidualSummary]
    force_stabilities: List[ForceStability]
    min_residual_orders: float
    converged: bool
    reasons: List[str] = field(default_factory=list)

    def summary_text(self) -> str:
        lines = [
            f"iterations={self.n_iterations}",
            f"iteration_limit_reached={self.hit_iteration_limit}",
            f"min_residual_reduction={self.min_residual_orders:.2f} orders",
        ]
        for rs in self.residual_summaries:
            lines.append(f"  {rs.column}: {rs.orders:.2f} orders "
                         f"({'OK' if rs.drop_achieved else 'INSUFFICIENT'})")
        for fs in self.force_stabilities:
            lines.append(f"  {fs.coefficient}: range={fs.relative_range:.3e} "
                         f"oscillations={fs.sign_changes} "
                         f"({'stable' if fs.stable else 'UNSTABLE'})")
        if self.converged:
            lines.append("CONVERGED")
        else:
            lines.append("NOT CONVERGED: " + "; ".join(self.reasons))
        return "\n".join(lines)


def assess_residuals(records: Sequence[Dict[str, float]],
                     residual_cols: Dict[str, str] = None,
                     required_orders: float = 4.0) -> List[ResidualSummary]:
    """Compute order-of-magnitude reduction for each monitored residual.

    Parameters
    ----------
    records
        Parsed history records.
    residual_cols
        Mapping logical name -> history column. Defaults to
        :data:`RESIDUAL_COLUMNS` filtered to available columns.
    required_orders
        Required decades of reduction for ``drop_achieved``.
    """
    if residual_cols is None:
        residual_cols = {
            k: v for k, v in RESIDUAL_COLUMNS.items()
            if _has_column(records, v)
        }
    summaries = []
    for name, col in residual_cols.items():
        if not _has_column(records, col):
            continue
        values = history_column(records, col)
        vals = [v for v in values if not math.isnan(v)]
        if len(vals) < 2:
            continue
        start, end = vals[0], vals[-1]
        # SU2 history stores residuals as log10 values (negative = good).
        # The order reduction is the difference in log10 values.
        if start <= 0 or end <= 0:
            # Both are negative (log scale): order reduction = |end| - |start|
            # e.g., -4.3 to -7.2 = 2.9 orders of reduction
            orders = abs(end) - abs(start) if (start < 0 and end < 0) else 0.0
        else:
            orders = math.log10(start) - math.log10(end)
        summaries.append(ResidualSummary(
            column=col, start=start, end=end, orders=orders,
            drop_achieved=(orders >= required_orders),
        ))
    return summaries


def assess_force_stability(records: Sequence[Dict[str, float]],
                           coefficients: Sequence[str] = ("CL", "CD", "CM"),
                           window: int = 100,
                           tol_range: float = 1e-3,
                           tol_oscillations: int = 4) -> List[ForceStability]:
    """Assess trailing-window stability of force coefficients.

    A coefficient is *stable* when (max-min)/|mean| over the trailing
    ``window`` iterations is at most ``tol_range`` **and** the first
    difference changes sign at most ``tol_oscillations`` times in the
    window (sustained oscillation guard).
    """
    out = []
    for coeff in coefficients:
        if not _has_column(records, coeff):
            continue
        values = [v for v in history_column(records, coeff)
                  if not math.isnan(v)]
        if len(values) < 3:
            continue
        win = values[-window:] if window and window < len(values) else values
        mean = sum(win) / len(win)
        rng = max(win) - min(win)
        rel_range = rng / abs(mean) if abs(mean) > 1e-30 else float("inf")
        diffs = [b - a for a, b in zip(win, win[1:])]
        signs = [1 if d > 0 else (-1 if d < 0 else 0) for d in diffs]
        signs = [s for s in signs if s != 0]
        n_changes = sum(1 for a, b in zip(signs, signs[1:]) if a != b)
        out.append(ForceStability(
            coefficient=coeff, window=min(window, len(values)),
            mean=mean, relative_range=rel_range,
            sign_changes=n_changes,
            stable=(rel_range <= tol_range and n_changes <= tol_oscillations),
        ))
    return out


def assess_convergence(records: Sequence[Dict[str, float]],
                       max_iterations_configured: Optional[int] = None,
                       required_orders: float = 4.0,
                       force_window: int = 100,
                       force_tol_range: float = 1e-3,
                       force_tol_oscillations: int = 4,
                       residual_cols: Dict[str, str] = None) -> ConvergenceReport:
    """Full multi-indicator convergence assessment for a steady case.

    The case is declared converged when *all* monitored residuals drop
    by at least ``required_orders`` decades and all available force
    coefficients are stable in the trailing window.  Reaching the
    configured iteration cap alone never implies convergence; it is
    recorded separately.
    """
    residual_summaries = assess_residuals(records, residual_cols, required_orders)
    force_stabilities = assess_force_stability(
        records, window=force_window, tol_range=force_tol_range,
        tol_oscillations=force_tol_oscillations)

    n_iter = len(records)
    hit_limit = (max_iterations_configured is not None
                 and n_iter >= max_iterations_configured)

    min_orders = min((s.orders for s in residual_summaries), default=0.0)
    all_res_ok = bool(residual_summaries) and all(s.drop_achieved
                                                  for s in residual_summaries)
    all_force_ok = all(f.stable for f in force_stabilities) if force_stabilities else False

    converged = all_res_ok and all_force_ok and n_iter >= 2

    reasons: List[str] = []
    if not residual_summaries:
        reasons.append("no residual columns available")
    elif not all_res_ok:
        reasons.append(f"residual reduction below {required_orders} orders "
                       f"(min {min_orders:.2f})")
    if not force_stabilities:
        reasons.append("no force coefficient columns available")
    elif not all_force_ok:
        unstable = [f.coefficient for f in force_stabilities if not f.stable]
        reasons.append(f"force coefficients unstable: {', '.join(unstable)}")

    return ConvergenceReport(
        n_iterations=n_iter,
        hit_iteration_limit=hit_limit,
        residual_summaries=residual_summaries,
        force_stabilities=force_stabilities,
        min_residual_orders=min_orders,
        converged=converged,
        reasons=reasons,
    )


def _has_column(records: Sequence[Dict[str, float]], col: str) -> bool:
    return bool(records) and any(
        k.lower().strip() == col.lower().strip() for k in records[0]
    )


# ---------------------------------------------------------------------------
# Forces breakdown file (WRT_FORCES_BREAKDOWN= YES)
# ---------------------------------------------------------------------------

import re as _re


def parse_forces_breakdown(filepath: str) -> Dict[str, Dict[str, float]]:
    """Parse ``forces_breakdown.dat`` written by SU2 8.6.0.

    The file (produced with ``WRT_FORCES_BREAKDOWN= YES``) contains a
    total block and one block per monitored marker, with lines of the
    form::

        Total CL:      -0.302860 | Pressure (   99%):   -0.300778 | ...

    Returns a mapping ``block_name -> {coefficient: value}`` where
    ``block_name`` is ``'total'`` or the marker name, and coefficients
    are CL, CD, CL/CD, CMz, CFx, CFy (present lines only).
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Forces breakdown file not found: {filepath}")

    text = path.read_text(encoding="utf-8", errors="replace")
    blocks: Dict[str, Dict[str, float]] = {}
    current = "total"

    # The marker section starts after "Surface name:"; totals come first.
    line_re = re.compile(
        r"Total\s+(CL(?:/CD)?|CD|CMz|CFx|CFy)\s*:?\s*\(?[^)]*\)?\s*[:|]?\s*"
        r"(-?\d+\.?\d*(?:[eE][-+]?\d+)?)")
    for raw in text.splitlines():
        line = raw.strip()
        m = re.match(r"Surface name:\s*(.+)", line)
        if m:
            current = m.group(1).strip()
            continue
        for cm in line_re.finditer(line):
            coeff, value = cm.group(1), float(cm.group(2))
            blocks.setdefault(current, {})[coeff] = value
    return blocks


__all__ = [
    "parse_su2_history",
    "history_column",
    "RESIDUAL_COLUMNS",
    "ResidualSummary",
    "ForceStability",
    "ConvergenceReport",
    "assess_residuals",
    "assess_force_stability",
    "assess_convergence",
    "parse_forces_breakdown",
]


__all__ = [
    "parse_su2_history",
    "history_column",
    "RESIDUAL_COLUMNS",
    "ResidualSummary",
    "ForceStability",
    "ConvergenceReport",
    "assess_residuals",
    "assess_force_stability",
    "assess_convergence",
]
