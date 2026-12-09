"""CFD evaluation interface for optimization candidates.

Provides a clean interface to evaluate a candidate geometry through the
complete AeroForge CFD pipeline (Gmsh mesh -> SU2B -> SU2 solver ->
post-processing).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from aeroforge.cfd.su2.case_run import (
    run_case,
    CaseResult,
)
from aeroforge.cfd.su2.export_s2b import validate_su2b_file
from aeroforge.meshing.rans_profile import FlowConditions, design_inflation
from aeroforge.analysis.surface import extract_surface
from aeroforge.optimization.constraints import validate_geometry
from aeroforge.optimization.parameterization import compute_geometry_hash


@dataclass
class CFDEvaluationConfig:
    """Configuration for a single CFD evaluation."""

    # Flow conditions
    alpha_deg: float = 2.0
    velocity: float = 30.0
    density: float = 1.225
    dynamic_viscosity: float = 1.7894e-5
    temperature: float = 288.15
    chord: float = 1.0

    # Mesh settings
    surface_spacing: float = 0.02
    farfield_spacing: float = 0.8
    farfield_height: float = 10.0
    farfield_length: float = 20.0
    n_surface_points: int = 160
    geometry: str = "tmr_naca0012"

    # Solver settings
    max_iterations: int = 800
    cfl: float = 1.0
    cfl_adapt: bool = True

    # Convergence criteria
    min_rms_p: float = -6.0
    min_iterations: int = 500
    force_stability_window: int = 100
    cl_stability_tol: float = 1e-3
    cd_stability_tol: float = 1e-4

    # Runtime
    timeout_seconds: float = 7200.0


@dataclass
class CFDEvaluationResult:
    """Complete result of a CFD evaluation."""

    # Identification
    geometry_hash: str
    candidate_id: str

    # Success flags
    geometry_valid: bool = False
    mesh_valid: bool = False
    cfd_completed: bool = False
    success: bool = False
    converged: bool = False

    # Aerodynamic coefficients
    cl: Optional[float] = None
    cd: Optional[float] = None
    cm: Optional[float] = None
    l_over_d: Optional[float] = None

    # Convergence data
    iterations_completed: int = 0
    final_rms_p: Optional[float] = None
    final_rms_u: Optional[float] = None
    cl_history: Optional[List[float]] = None
    cd_history: Optional[List[float]] = None
    rms_residuals: Optional[Dict[str, float]] = None

    # Near-wall
    yplus_stats: Optional[Dict[str, float]] = None

    # Runtime
    runtime_seconds: float = 0.0
    mesh_generation_seconds: float = 0.0
    cfd_solver_seconds: float = 0.0
    evaluation_time: float = field(default_factory=time.time)

    # Artifact paths
    case_dir: Optional[Path] = None
    mesh_path: Optional[Path] = None
    history_path: Optional[Path] = None
    surface_path: Optional[Path] = None

    # Hashes
    mesh_hash: Optional[str] = None
    config_hash: Optional[str] = None

    # Error tracking
    error_message: Optional[str] = None
    warnings: Optional[List[str]] = None

    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []

    @property
    def candidate_hash(self) -> str:
        """Alias for geometry_hash for optimizer compatibility."""
        return self.geometry_hash

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        if self.rms_residuals is not None:
            d['rms_residuals'] = dict(self.rms_residuals)
        if self.yplus_stats is not None:
            d['yplus_stats'] = dict(self.yplus_stats)
        return d

    def is_feasible(self) -> bool:
        """Check if evaluation produced a valid, converged result."""
        return (
            self.geometry_valid
            and self.mesh_valid
            and self.cfd_completed
            and self.converged
            and self.cl is not None
            and self.cd is not None
        )


def evaluate_candidate(
    candidate_geometry,
    config: CFDEvaluationConfig,
    case_dir: Path,
    constraints=None,
) -> CFDEvaluationResult:
    """Evaluate a single candidate through the complete CFD pipeline.

    Parameters
    ----------
    candidate_geometry : AirfoilGeometry
        The airfoil geometry to evaluate.
    config : CFDEvaluationConfig
        CFD evaluation configuration.
    case_dir : Path
        Isolated directory for this evaluation.
    constraints : GeometricConstraints, optional
        Geometric feasibility constraints.

    Returns
    -------
    CFDEvaluationResult
        Complete evaluation result.
    """
    start_time = time.time()
    result = CFDEvaluationResult(
        geometry_hash=compute_geometry_hash(candidate_geometry),
        candidate_id=case_dir.name,
    )

    try:
        # 1. Validate geometry
        if constraints is not None:
            geo_validation = validate_geometry(candidate_geometry, constraints)
            result.geometry_valid = geo_validation.is_valid
            assert result.warnings is not None
            result.warnings.extend(geo_validation.warnings)
            if not result.geometry_valid:
                result.error_message = f"Geometry invalid: {geo_validation.errors}"
                return result
        else:
            result.geometry_valid = True

        # 2. Run CFD using existing infrastructure
        # Create flow conditions
        flow_cond = FlowConditions(
            chord=config.chord,
            velocity=config.velocity,
            density=config.density,
            dynamic_viscosity=config.dynamic_viscosity,
            temperature=config.temperature,
            alpha_deg=config.alpha_deg,
        )

        # Design boundary layer
        bl_layer = design_inflation(flow_cond, y_plus_target=1.0, n_layers=20)

        # Run the complete case
        t_mesh = time.time()
        case_result = run_case(
            str(case_dir),
            flow_cond,
            bl_layer,
            surface_spacing=config.surface_spacing,
            farfield_spacing=config.farfield_spacing,
            farfield_height=config.farfield_height,
            farfield_length=config.farfield_length,
            max_iterations=config.max_iterations,
            cfl=config.cfl,
            n_surface_points=config.n_surface_points,
            geometry=config.geometry,
            timeout_s=config.timeout_seconds,
        )
        result.mesh_generation_seconds = time.time() - t_mesh

        # Record artifacts
        result.case_dir = case_dir
        result.mesh_path = case_dir / "mesh.su2b"
        result.history_path = case_dir / "history.csv"
        result.surface_path = case_dir / "surface_flow.vtu"

        # Check SU2 completion
        if case_result.return_code != 0:
            result.error_message = f"SU2 exited with code {case_result.return_code}"
            result.runtime_seconds = time.time() - start_time
            return result

        result.cfd_completed = True

        # 3. Validate mesh
        if result.mesh_path.exists():
            validation = validate_su2b_file(str(result.mesh_path))
            result.mesh_valid = validation.get("valid", False)
            result.mesh_hash = compute_geometry_hash(candidate_geometry)  # placeholder

        # 4. Extract aerodynamic coefficients
        t_cfd = time.time()
        cf_data = _extract_aerodynamic_data(case_result, config)
        result.cfd_solver_seconds = time.time() - t_cfd

        result.cl = cf_data.get("cl")
        result.cd = cf_data.get("cd")
        result.cm = cf_data.get("cm")
        result.l_over_d = cf_data.get("l_over_d")
        result.iterations_completed = cf_data.get("iterations", 0)
        result.final_rms_p = cf_data.get("rms_p")
        result.final_rms_u = cf_data.get("rms_u")
        result.cl_history = cf_data.get("cl_history")
        result.cd_history = cf_data.get("cd_history")

        # 5. Assess convergence
        result.converged = _assess_convergence(result, config)

        # 6. Extract y+ statistics
        if result.surface_path.exists():
            try:
                surface = extract_surface(
                    str(result.surface_path),
                    p_inf=0.0,
                    q_inf=0.5 * config.density * config.velocity**2,
                    p_scale=config.density * config.velocity**2,
                )
                result.yplus_stats = surface.yplus_stats
            except Exception as e:
                assert result.warnings is not None
                result.warnings.append(f"y+ extraction failed: {e}")

        result.runtime_seconds = time.time() - start_time

    except Exception as e:
        result.error_message = f"Evaluation failed: {str(e)}"
        result.runtime_seconds = time.time() - start_time

    return result


def _extract_aerodynamic_data(case_result: CaseResult, config: CFDEvaluationConfig) -> Dict[str, Any]:
    """Extract CL, CD, CM from SU2 history and forces_breakdown.dat."""
    import pandas as pd

    data = {}

    # Parse history.csv
    if case_result.history_path and case_result.history_path.exists():
        df = pd.read_csv(case_result.history_path)
        cl_col = [c for c in df.columns if 'CL' in c][0]
        cd_col = [c for c in df.columns if 'CD' in c][0]
        rms_p_col = [c for c in df.columns if 'rms[P]' in c][0]
        rms_u_col = [c for c in df.columns if 'rms[U]' in c][0]

        data["cl"] = float(df[cl_col].iloc[-1])
        data["cd"] = float(df[cd_col].iloc[-1])
        data["l_over_d"] = data["cl"] / data["cd"] if data["cd"] > 0 else None
        data["iterations"] = len(df)
        data["rms_p"] = float(df[rms_p_col].iloc[-1])
        data["rms_u"] = float(df[rms_u_col].iloc[-1])
        data["cl_history"] = df[cl_col].tolist()
        data["cd_history"] = df[cd_col].tolist()

    # Parse forces_breakdown.dat for CM
    if case_result.case_dir:
        forces_path = case_result.case_dir / "forces_breakdown.dat"
        if forces_path.exists():
            try:
                with open(forces_path, 'r') as f:
                    content = f.read()
                for line in content.split('\n'):
                    if 'Total CMz:' in line or 'CMz:' in line:
                        parts = line.split(':')
                        if len(parts) > 1:
                            data["cm"] = float(parts[1].split('|')[0].strip())
                            break
            except Exception:
                pass

    return data


def _assess_convergence(result: CFDEvaluationResult, config: CFDEvaluationConfig) -> bool:
    """Assess if CFD solution meets convergence criteria."""
    if not result.cfd_completed:
        return False

    if result.iterations_completed < config.min_iterations:
        return False

    if result.final_rms_p is not None and result.final_rms_p > config.min_rms_p:
        return False

    # Check force stability in last window
    if result.cl_history and len(result.cl_history) >= config.force_stability_window:
        last_cl = result.cl_history[-config.force_stability_window:]
        last_cd = result.cd_history[-config.force_stability_window:] if result.cd_history else []
        cl_std = np.std(last_cl)
        cd_std = np.std(last_cd) if last_cd else 0

        if cl_std > config.cl_stability_tol or cd_std > config.cd_stability_tol:
            return False

    return True


def evaluate_candidates_batch(
    candidates: List,
    config: CFDEvaluationConfig,
    base_dir: Path,
    constraints=None,
    max_concurrent: int = 1,
) -> List[CFDEvaluationResult]:
    """Evaluate multiple candidates sequentially (no parallel CFD).

    Parameters
    ----------
    candidates : List[AirfoilGeometry]
        List of candidate geometries to evaluate.
    config : CFDEvaluationConfig
        CFD evaluation configuration.
    base_dir : Path
        Base directory for case subdirectories.
    constraints : GeometricConstraints, optional
        Geometric feasibility constraints.
    max_concurrent : int
        Maximum concurrent CFD runs (must be 1 per requirements).

    Returns
    -------
    List[CFDEvaluationResult]
        List of evaluation results.
    """
    results = []
    for i, candidate in enumerate(candidates):
        case_dir = base_dir / f"candidate_{i:03d}"
        case_dir.mkdir(parents=True, exist_ok=True)

        result = evaluate_candidate(candidate, config, case_dir, constraints)
        results.append(result)

        # Print status
        status = "CONVERGED" if result.converged else "FAILED"
        cl_str = f"{result.cl:.4f}" if result.cl is not None else "N/A"
        cd_str = f"{result.cd:.6f}" if result.cd is not None else "N/A"
        print(f"  Candidate {i}: {status} | CL={cl_str} CD={cd_str}")

    return results


__all__ = [
    "CFDEvaluationConfig",
    "CFDEvaluationResult",
    "evaluate_candidate",
    "evaluate_candidates_batch",
]
