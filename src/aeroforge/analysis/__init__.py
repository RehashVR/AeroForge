"""Aerodynamic analysis, verification and validation subsystem.

Modules
-------
- :mod:`aeroforge.analysis.history`    — SU2 history parsing + convergence
- :mod:`aeroforge.analysis.surface`    — surface VTU parsing (Cp, Cf, y+)
- :mod:`aeroforge.analysis.forces`     — force conventions and verification
- :mod:`aeroforge.analysis.grid_convergence` — Richardson/GCI
- :mod:`aeroforge.analysis.metrics`    — CFD-vs-experiment error metrics
- :mod:`aeroforge.analysis.experimental` — TMR NACA 0012 reference data
- :mod:`aeroforge.analysis.plots`      — reproducible engineering plots
"""

from aeroforge.analysis.history import (
    parse_su2_history,
    history_column,
    assess_residuals,
    assess_force_stability,
    assess_convergence,
    ConvergenceReport,
)
from aeroforge.analysis.surface import (
    read_vtu_appended,
    classify_surfaces,
    extract_surface,
    yplus_statistics,
    SurfaceResults,
)
from aeroforge.analysis.grid_convergence import (
    richardson_gci,
    effective_grid_spacing,
    gci_table,
    GCIResult,
)
from aeroforge.analysis.metrics import (
    error_metrics,
    paired_samples,
    metrics_table,
)

__all__ = [
    "parse_su2_history", "history_column", "assess_residuals",
    "assess_force_stability", "assess_convergence", "ConvergenceReport",
    "read_vtu_appended", "classify_surfaces", "extract_surface",
    "yplus_statistics", "SurfaceResults",
    "richardson_gci", "effective_grid_spacing", "gci_table", "GCIResult",
    "error_metrics", "paired_samples", "metrics_table",
]
