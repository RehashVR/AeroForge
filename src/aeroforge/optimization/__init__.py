"""AeroForge Phase 6: Constrained Aerodynamic Shape Optimization.

Provides airfoil design parameterization, geometric constraints, optimization
engine, and CFD evaluation integration for single-operating-point
drag-minimization with lift constraints.
"""

from .parameterization import (
    HicksHenneParameterization,
    hicks_henne_bump,
    apply_design_variables,
    reconstruct_baseline_geometry,
)
from .constraints import (
    GeometricConstraints,
    validate_geometry,
    check_chord_preservation,
    check_thickness_constraints,
    check_camber_constraints,
    check_self_intersection,
    check_smoothness,
    check_leading_edge_radius,
    check_te_closure,
)
from .optimizer import (
    OptimizationConfig,
    OptimizationState,
    Candidate,
    CFDEvaluationResult,
    OptimizationEngine,
    run_optimization,
)
from .evaluation import (
    CFDEvaluationConfig,
    CFDEvaluationResult as CFDEvaluationResultEval,
    evaluate_candidate,
    evaluate_candidates_batch,
)

__all__ = [
    # Parameterization
    "HicksHenneParameterization",
    "hicks_henne_bump",
    "apply_design_variables",
    "reconstruct_baseline_geometry",
    # Constraints
    "GeometricConstraints",
    "validate_geometry",
    "check_chord_preservation",
    "check_thickness_constraints",
    "check_camber_constraints",
    "check_self_intersection",
    "check_smoothness",
    "check_leading_edge_radius",
    "check_trailing_edge_closure",
    # Optimizer
    "OptimizationConfig",
    "OptimizationState",
    "Candidate",
    "CFDEvaluationResult",
    "OptimizationEngine",
    "run_optimization",
    # Evaluation
    "CFDEvaluator",
    "evaluate_candidate",
]
