"""Optimization engine for constrained airfoil shape optimization.

Implements a modular, derivative-free optimization framework suitable for
expensive CFD evaluations with four bounded design variables.
Uses a surrogate-assisted strategy with deterministic behavior.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import time
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Callable

import numpy as np

from aeroforge.optimization.parameterization import (
    HicksHenneParameterization,
    apply_design_variables,
    reconstruct_baseline_geometry,
    compute_geometry_hash,
)
from aeroforge.optimization.constraints import (
    GeometricConstraints,
    validate_geometry,
    GeometryValidationResult,
    create_baseline_constraints,
)


@dataclass
class Candidate:
    """A single optimization candidate with all metadata.

    Attributes:
        design_variables: Array of 4 Hicks-Henne amplitudes.
        geometry: Generated AirfoilGeometry.
        geometry_hash: SHA256 of geometry coordinates.
        design_var_bounds: Tuple of (lower, upper) bounds.
        iteration: Optimization iteration when candidate was created.
        parent_candidate: Optional hash of parent candidate (for mutation).
        surrogate_prediction: Optional dict with predicted CL, CD from surrogate.
        creation_time: Unix timestamp.
    """
    design_variables: np.ndarray
    geometry: Optional['AirfoilGeometry'] = None
    geometry_hash: Optional[str] = None
    design_var_bounds: Tuple[float, float] = (-0.003, 0.003)
    iteration: int = 0
    parent_candidate: Optional[str] = None
    surrogate_prediction: Optional[Dict[str, float]] = None
    creation_time: float = field(default_factory=time.time)

    def __post_init__(self):
        if isinstance(self.design_variables, list):
            self.design_variables = np.array(self.design_variables, dtype=float)


@dataclass
class CFDEvaluationResult:
    """Result of a CFD evaluation for a candidate.

    Attributes:
        candidate_hash: Hash of the candidate geometry.
        success: Whether CFD completed successfully.
        converged: Whether CFD residuals met convergence criteria.
        cl: Lift coefficient (None if failed/unconverged).
        cd: Drag coefficient (None if failed/unconverged).
        cm: Moment coefficient (None if failed/unconverged).
        l_over_d: L/D ratio (None if failed/unconverged).
        rms_residuals: Final residual values.
        yplus_stats: Wall y+ statistics.
        runtime_seconds: Wall time for CFD run.
        mesh_hash: Hash of the SU2B mesh file.
        config_hash: Hash of the SU2 config file.
        error_message: Error description if failed.
        evaluation_time: Unix timestamp of evaluation.
    """
    candidate_hash: str
    success: bool = False
    converged: bool = False
    cl: Optional[float] = None
    cd: Optional[float] = None
    cm: Optional[float] = None
    l_over_d: Optional[float] = None
    rms_residuals: Optional[Dict[str, float]] = None
    yplus_stats: Optional[Dict[str, float]] = None
    runtime_seconds: float = 0.0
    mesh_hash: Optional[str] = None
    config_hash: Optional[str] = None
    error_message: Optional[str] = None
    evaluation_time: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        if self.rms_residuals is not None:
            d['rms_residuals'] = dict(self.rms_residuals)
        if self.yplus_stats is not None:
            d['yplus_stats'] = dict(self.yplus_stats)
        return d


@dataclass
class OptimizationConfig:
    """Configuration for the optimization study.

    Attributes:
        study_id: Unique identifier for this optimization.
        output_dir: Directory to store all artifacts.
        parameterization: Hicks-Henne parameterization.
        constraints: Geometric constraints.
        baseline_cl: Baseline lift coefficient for constraint.
        baseline_cd: Baseline drag coefficient for reference.
        cl_tolerance: Relative tolerance for CL constraint (± fraction).
        max_evaluations: Maximum CFD evaluations (budget).
        initial_design: Optional initial design variables.
        random_seed: Seed for deterministic behavior.
        cfd_max_iterations: Max SU2 iterations per evaluation.
        cfd_timeout_seconds: Wall-time limit per CFD evaluation.
        cfl_adapt: Whether to use CFL adaptation in CFD.
        use_medium_mesh: If True, use medium mesh for optimization; fine for final verification.
        checkpoint_interval: Save state every N evaluations.
    """
    study_id: str
    output_dir: Path
    parameterization: HicksHenneParameterization
    constraints: GeometricConstraints
    baseline_cl: float
    baseline_cd: float
    cl_tolerance: float = 0.02  # ±2%
    max_evaluations: int = 6
    initial_design: Optional[np.ndarray] = None
    random_seed: int = 42
    cfd_max_iterations: int = 800
    cfd_timeout_seconds: float = 7200.0
    cfl_adapt: bool = True
    use_medium_mesh: bool = True
    checkpoint_interval: int = 1

    def __post_init__(self):
        self.output_dir = Path(self.output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Create subdirectories
        (self.output_dir / "candidates").mkdir(exist_ok=True)
        (self.output_dir / "cfd_runs").mkdir(exist_ok=True)
        (self.output_dir / "checkpoints").mkdir(exist_ok=True)
        (self.output_dir / "visualizations").mkdir(exist_ok=True)


@dataclass
class OptimizationState:
    """Complete optimization state for checkpointing and restart.

    Attributes:
        config: Optimization configuration.
        candidates: List of all candidates evaluated.
        cfd_results: List of CFD evaluation results.
        best_feasible_idx: Index of best feasible candidate.
        best_feasible_cd: CD of best feasible candidate.
        current_iteration: Current optimization iteration.
        total_evaluations: Total CFD evaluations completed.
        rng_state: NumPy random state for determinism.
        start_time: Study start timestamp.
    """
    config: OptimizationConfig
    candidates: List[Candidate] = field(default_factory=list)
    cfd_results: List[CFDEvaluationResult] = field(default_factory=list)
    best_feasible_idx: Optional[int] = None
    best_feasible_cd: float = float('inf')
    current_iteration: int = 0
    total_evaluations: int = 0
    rng_state: Optional[Dict] = None
    start_time: float = field(default_factory=time.time)

    def save(self, filepath: Path) -> None:
        """Save optimization state to JSON."""
        data = {
            "config": {
                "study_id": self.config.study_id,
                "output_dir": str(self.config.output_dir),
                "baseline_cl": self.config.baseline_cl,
                "baseline_cd": self.config.baseline_cd,
                "cl_tolerance": self.config.cl_tolerance,
                "max_evaluations": self.config.max_evaluations,
                "random_seed": self.config.random_seed,
                "cfd_max_iterations": self.config.cfd_max_iterations,
                "cfd_timeout_seconds": self.config.cfd_timeout_seconds,
                "cfl_adapt": self.config.cfl_adapt,
                "use_medium_mesh": self.config.use_medium_mesh,
            },
            "candidates": [
                {
                    "design_variables": c.design_variables.tolist(),
                    "geometry_hash": c.geometry_hash,
                    "iteration": c.iteration,
                    "parent_candidate": c.parent_candidate,
                    "surrogate_prediction": c.surrogate_prediction,
                    "creation_time": c.creation_time,
                }
                for c in self.candidates
            ],
            "cfd_results": [r.to_dict() for r in self.cfd_results],
            "best_feasible_idx": self.best_feasible_idx,
            "best_feasible_cd": self.best_feasible_cd,
            "current_iteration": self.current_iteration,
            "total_evaluations": self.total_evaluations,
            "rng_state": self.rng_state,
            "start_time": self.start_time,
        }
        filepath.write_text(json.dumps(data, indent=2))

    @classmethod
    def load(cls, filepath: Path, config: OptimizationConfig) -> 'OptimizationState':
        """Load optimization state from JSON."""
        data = json.loads(filepath.read_text())
        state = cls(config=config)
        state.candidates = [
            Candidate(
                design_variables=np.array(c["design_variables"], dtype=float),
                geometry_hash=c["geometry_hash"],
                iteration=c["iteration"],
                parent_candidate=c.get("parent_candidate"),
                surrogate_prediction=c.get("surrogate_prediction"),
                creation_time=c.get("creation_time", time.time()),
            )
            for c in data["candidates"]
        ]
        state.cfd_results = [
            CFDEvaluationResult(
                candidate_hash=r["candidate_hash"],
                success=r["success"],
                converged=r["converged"],
                cl=r["cl"],
                cd=r["cd"],
                cm=r["cm"],
                l_over_d=r["l_over_d"],
                rms_residuals=r.get("rms_residuals"),
                yplus_stats=r.get("yplus_stats"),
                runtime_seconds=r.get("runtime_seconds", 0.0),
                mesh_hash=r.get("mesh_hash"),
                config_hash=r.get("config_hash"),
                error_message=r.get("error_message"),
                evaluation_time=r.get("evaluation_time", time.time()),
            )
            for r in data["cfd_results"]
        ]
        state.best_feasible_idx = data.get("best_feasible_idx")
        state.best_feasible_cd = data.get("best_feasible_cd", float('inf'))
        state.current_iteration = data.get("current_iteration", 0)
        state.total_evaluations = data.get("total_evaluations", 0)
        state.rng_state = data.get("rng_state")
        state.start_time = data.get("start_time", time.time())
        return state


class OptimizationEngine:
    """Main optimization engine coordinating all components.

    Maintains separation between:
    1. Geometry generation
    2. Geometric feasibility evaluation
    3. Mesh generation
    4. CFD simulation
    5. Aerodynamic post-processing
    6. Objective and constraint calculation
    7. Optimizer decision-making
    """

    def __init__(self, config: OptimizationConfig):
        self.config = config
        self.state = OptimizationState(config=config)
        self.rng = np.random.default_rng(config.random_seed)

        # Always initialize with baseline (zero design variables)
        self._add_initial_candidate(np.zeros(config.parameterization.n_design_vars))

    def _add_initial_candidate(self, design_variables: np.ndarray) -> Candidate:
        """Add the initial candidate (baseline or user-provided)."""
        candidate = Candidate(
            design_variables=design_variables.copy(),
            iteration=0,
        )
        candidate.geometry_hash = self._generate_candidate_geometry(candidate)
        self.state.candidates.append(candidate)
        return candidate

    def _generate_candidate_geometry(self, candidate: Candidate) -> str:
        """Generate geometry for a candidate and return its hash."""
        baseline = reconstruct_baseline_geometry("tmr_naca0012")
        geometry = apply_design_variables(
            baseline, candidate.design_variables, self.config.parameterization
        )
        candidate.geometry = geometry
        candidate.geometry_hash = compute_geometry_hash(geometry)
        return candidate.geometry_hash

    def evaluate_candidate(self, candidate: Candidate) -> CFDEvaluationResult:
        """Evaluate a candidate through the complete CFD pipeline.

        This integrates with the existing AeroForge CFD infrastructure:
        1. Validate geometry
        2. Generate mesh using Gmsh
        3. Export to SU2B
        4. Write SU2 config
        5. Run SU2 solver
        6. Extract results
        7. Assess convergence
        8. Return CFDEvaluationResult
        """
        start_time = time.time()
        candidate_hash = candidate.geometry_hash or "unknown"

        # Create run directory
        run_dir = self.config.output_dir / "cfd_runs" / f"candidate_{candidate_hash[:8]}"
        run_dir.mkdir(parents=True, exist_ok=True)

        try:
            # 1. Validate geometry
            geo_result = validate_geometry(candidate.geometry, self.config.constraints)
            if not geo_result.is_valid:
                return CFDEvaluationResult(
                    candidate_hash=candidate_hash,
                    success=False,
                    error_message=f"Geometry validation failed: {'; '.join(geo_result.errors)}",
                    runtime_seconds=time.time() - start_time,
                )

            # 2. Run CFD using existing case_run infrastructure
            from aeroforge.cfd.su2.case_run import (
                run_case,
                FlowConditions,
                design_inflation,
            )

            cond = FlowConditions(alpha_deg=2.0)
            layer = design_inflation(cond, y_plus_target=1.0, n_layers=20)

            # Choose mesh spacing based on config
            if self.config.use_medium_mesh:
                surface_spacing = 0.02
                farfield_spacing = 0.8
            else:
                surface_spacing = 0.01
                farfield_spacing = 0.5

            result = run_case(
                str(run_dir),
                cond,
                layer,
                surface_spacing=surface_spacing,
                farfield_spacing=farfield_spacing,
                farfield_height=10.0,
                farfield_length=20.0,
                max_iterations=self.config.cfd_max_iterations,
                cfl=1.0,
                n_surface_points=160,
                geometry="tmr_naca0012",
            )

            # 3. Extract results
            cf = self._extract_cfd_results(result)
            cf.runtime_seconds = time.time() - start_time
            cf.candidate_hash = candidate_hash

            if result.mesh_path and result.mesh_path.exists():
                cf.mesh_hash = self._file_hash(result.mesh_path)
            if result.config_path and result.config_path.exists():
                cf.config_hash = self._file_hash(result.config_path)

            return cf

        except Exception as e:
            return CFDEvaluationResult(
                candidate_hash=candidate_hash,
                success=False,
                error_message=f"CFD evaluation failed: {str(e)}",
                runtime_seconds=time.time() - start_time,
            )

    def _extract_cfd_results(self, case_result) -> CFDEvaluationResult:
        """Extract aerodynamic coefficients and convergence data from CaseResult."""
        import pandas as pd
        from aeroforge.analysis.surface import extract_surface

        if case_result.return_code != 0:
            return CFDEvaluationResult(
                candidate_hash="",
                success=False,
                error_message=f"SU2 exited with code {case_result.return_code}",
            )

        if not case_result.history_path or not case_result.history_path.exists():
            return CFDEvaluationResult(
                candidate_hash="",
                success=False,
                error_message="No history.csv produced",
            )

        df = pd.read_csv(case_result.history_path)
        cl_col = [c for c in df.columns if 'CL' in c][0]
        cd_col = [c for c in df.columns if 'CD' in c][0]
        rms_p_col = [c for c in df.columns if 'rms[P]' in c][0]

        cl = float(df[cl_col].iloc[-1])
        cd = float(df[cd_col].iloc[-1])
        rms_p = float(df[rms_p_col].iloc[-1])

        # Assess convergence
        converged = self._assess_convergence(df, rms_p)

        # y+ stats
        yplus_stats = {}
        if case_result.surface_path and case_result.surface_path.exists():
            try:
                surface = extract_surface(
                    str(case_result.surface_path),
                    p_inf=0.0, q_inf=551.25, p_scale=2*551.25
                )
                yplus_stats = surface.yplus_stats
            except Exception:
                pass

        return CFDEvaluationResult(
            candidate_hash="",
            success=True,
            converged=converged,
            cl=cl,
            cd=cd,
            l_over_d=cl/cd if cd > 0 else None,
            rms_residuals={"rms[P]": rms_p},
            yplus_stats=yplus_stats,
        )

    def _assess_convergence(self, df: pd.DataFrame, final_rms_p: float) -> bool:
        """Assess if CFD solution is sufficiently converged."""
        # Criteria from Phase 5:
        # - At least 500 iterations (for CFL_ADAPT ramp)
        # - Residuals < -6 orders for pressure
        # - Force oscillations small in last 100 iterations
        if len(df) < 500:
            return False

        cl_col = [c for c in df.columns if 'CL' in c][0]
        cd_col = [c for c in df.columns if 'CD' in c][0]

        # Check last 100 iterations force stability
        last_100 = df.tail(100)
        cl_std = last_100[cl_col].std()
        cd_std = last_100[cd_col].std()

        # Phase 5 thresholds: CL std < 1e-3, CD std < 1e-4
        if cl_std > 1e-3 or cd_std > 1e-4:
            return False

        # Residual threshold
        if final_rms_p > -6:
            return False

        return True

    def _file_hash(self, filepath: Path) -> str:
        h = hashlib.sha256()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    def propose_next_candidate(self) -> Candidate:
        """Propose next candidate using a simple pattern search / random sampling.

        For 4 bounded variables with expensive CFD, we use:
        1. First: baseline (zero amplitudes)
        2. Then: systematic perturbations of each variable
        3. Then: random sampling within bounds
        4. Future: surrogate-assisted proposals
        """
        iteration = self.state.current_iteration
        n_vars = self.config.parameterization.n_design_vars
        lower, upper = self.config.parameterization.get_bounds_array()

        if iteration == 0:
            # Baseline already added in __init__
            return self.state.candidates[0]

        elif iteration < n_vars:
            # Perturb each variable individually
            dv = np.zeros(n_vars)
            dv[iteration] = lower[iteration]  # Try negative first
            candidate = Candidate(design_variables=dv, iteration=iteration)
            candidate.geometry_hash = self._generate_candidate_geometry(candidate)
            return candidate

        elif iteration < 2 * n_vars:
            # Try positive perturbation
            dv = np.zeros(n_vars)
            dv[iteration - n_vars] = upper[iteration - n_vars]
            candidate = Candidate(design_variables=dv, iteration=iteration)
            candidate.geometry_hash = self._generate_candidate_geometry(candidate)
            return candidate

        else:
            # Random sampling within bounds
            dv = self.rng.uniform(lower, upper)
            candidate = Candidate(design_variables=dv, iteration=iteration)
            candidate.geometry_hash = self._generate_candidate_geometry(candidate)
            return candidate

    def run_optimization(self) -> OptimizationState:
        """Run the optimization loop within the evaluation budget."""
        print(f"Starting optimization study: {self.config.study_id}")
        print(f"Budget: {self.config.max_evaluations} CFD evaluations")
        print(f"Baseline CL={self.config.baseline_cl:.4f}, CD={self.config.baseline_cd:.4f}")
        print(f"CL constraint: ±{self.config.cl_tolerance*100:.0f}% "
              f"([{self.config.baseline_cl*(1-self.config.cl_tolerance):.4f}, "
              f"{self.config.baseline_cl*(1+self.config.cl_tolerance):.4f}])")

        # Ensure baseline is evaluated first
        if self.state.total_evaluations == 0:
            self._evaluate_and_record(self.state.candidates[0])

        # Main loop
        while self.state.total_evaluations < self.config.max_evaluations:
            self.state.current_iteration += 1

            # Propose candidate
            candidate = self.propose_next_candidate()
            print(f"\nIteration {self.state.current_iteration}: "
                  f"DV={candidate.design_variables}")

            # Validate geometry before CFD
            geo_result = validate_geometry(candidate.geometry, self.config.constraints)
            if not geo_result.is_valid:
                print(f"  Geometry invalid: {geo_result.errors}")
                # Record as failed evaluation
                self._record_failed_candidate(candidate, geo_result.errors)
                continue

            # Evaluate
            self._evaluate_and_record(candidate)

            # Save checkpoint
            if self.state.total_evaluations % self.config.checkpoint_interval == 0:
                checkpoint_path = self.config.output_dir / "checkpoints" / \
                    f"state_iter_{self.state.current_iteration:03d}.json"
                self.state.save(checkpoint_path)
                print(f"  Checkpoint saved: {checkpoint_path}")

        print(f"\nOptimization complete. Best feasible CD: {self.state.best_feasible_cd:.6f}")
        return self.state

    def _evaluate_and_record(self, candidate: Candidate) -> CFDEvaluationResult:
        """Run CFD evaluation and record results."""
        cf_result = self.evaluate_candidate(candidate)
        self.state.cfd_results.append(cf_result)
        self.state.total_evaluations += 1

        # Update best feasible
        if cf_result.success and cf_result.converged:
            # Check CL constraint
            cl_min = self.config.baseline_cl * (1 - self.config.cl_tolerance)
            cl_max = self.config.baseline_cl * (1 + self.config.cl_tolerance)
            if cl_min <= cf_result.cl <= cl_max:
                if cf_result.cd < self.state.best_feasible_cd:
                    self.state.best_feasible_cd = cf_result.cd
                    self.state.best_feasible_idx = len(self.state.cfd_results) - 1
                    print(f"  *** New best feasible: CL={cf_result.cl:.4f}, CD={cf_result.cd:.6f}, L/D={cf_result.l_over_d:.1f} ***")
            else:
                print(f"  Infeasible (CL={cf_result.cl:.4f} outside [{cl_min:.4f}, {cl_max:.4f}])")
        else:
            status = "converged" if cf_result.success else "failed"
            print(f"  {status}: {cf_result.error_message or 'N/A'}")

        return cf_result

    def _record_failed_candidate(self, candidate: Candidate, errors: List[str]) -> None:
        """Record a geometrically invalid candidate as a failed evaluation."""
        cf_result = CFDEvaluationResult(
            candidate_hash=candidate.geometry_hash,
            success=False,
            error_message=f"Geometry validation: {'; '.join(errors)}",
        )
        self.state.cfd_results.append(cf_result)
        self.state.total_evaluations += 1


def run_optimization(config: OptimizationConfig) -> OptimizationState:
    """Entry point to run a complete optimization study."""
    engine = OptimizationEngine(config)
    return engine.run_optimization()


__all__ = [
    "Candidate",
    "CFDEvaluationResult",
    "OptimizationConfig",
    "OptimizationState",
    "OptimizationEngine",
    "run_optimization",
]
