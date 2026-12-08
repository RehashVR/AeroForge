"""Phase 6: Constrained Aerodynamic Shape Optimization - Initial Study.

Runs a bounded optimization study using the Phase 5 validated baseline.
"""

import sys
sys.path.insert(0, r'C:\AeroForge\src')

import time
from pathlib import Path

from aeroforge.optimization.parameterization import HicksHenneParameterization
from aeroforge.optimization.constraints import GeometricConstraints, create_baseline_constraints
from aeroforge.optimization.optimizer import (
    OptimizationConfig,
    OptimizationEngine,
    run_optimization,
)
from aeroforge.optimization.parameterization import reconstruct_baseline_geometry


def main():
    # Study configuration
    study_id = f"phase6_opt_{time.strftime('%Y%m%d_%H%M%S')}"
    output_dir = Path(r"C:\AeroForge\optimization_runs") / study_id

    print(f"Starting Phase 6 optimization study: {study_id}")
    print(f"Output directory: {output_dir}")

    # Reconstruct canonical baseline from Phase 5
    baseline_geometry = reconstruct_baseline_geometry("tmr_naca0012")

    # Phase 5 baseline values (H_singlestage, 800 iters, CFL_ADAPT)
    baseline_cl = 0.226401
    baseline_cd = 0.008855

    # Parameterization with default 4 design variables
    parameterization = HicksHenneParameterization()

    # Geometric constraints with baseline reference
    constraints = create_baseline_constraints(baseline_geometry)

    # Optimization configuration
    config = OptimizationConfig(
        study_id=study_id,
        output_dir=output_dir,
        parameterization=parameterization,
        constraints=constraints,
        baseline_cl=baseline_cl,
        baseline_cd=baseline_cd,
        cl_tolerance=0.02,  # ±2%
        max_evaluations=6,  # Budget: 6 CFD evaluations
        random_seed=42,
        cfd_max_iterations=800,
        cfd_timeout_seconds=7200.0,
        cfl_adapt=True,
        use_medium_mesh=True,  # Use medium mesh for optimization
        checkpoint_interval=1,
    )

    print(f"Baseline: CL={baseline_cl:.4f}, CD={baseline_cd:.6f}")
    print(f"CL constraint: ±{config.cl_tolerance*100:.0f}% "
          f"([{baseline_cl*(1-config.cl_tolerance):.4f}, {baseline_cl*(1+config.cl_tolerance):.4f}])")
    print(f"Max evaluations: {config.max_evaluations}")
    print(f"Mesh: {'medium' if config.use_medium_mesh else 'fine'}")
    print(f"CFD iterations: {config.cfd_max_iterations}")

    # Run optimization
    start_time = time.time()
    state = run_optimization(config)
    total_time = time.time() - start_time

    # Print summary
    print("\n" + "="*60)
    print("OPTIMIZATION SUMMARY")
    print("="*60)
    print(f"Total time: {total_time:.1f}s")
    print(f"Total CFD evaluations: {state.total_evaluations}")
    print(f"Iterations: {state.current_iteration}")
    print(f"Best feasible CD: {state.best_feasible_cd:.6f}")
    print(f"Baseline CD: {baseline_cd:.6f}")

    if state.best_feasible_idx is not None:
        best_result = state.cfd_results[state.best_feasible_idx]
        best_candidate = state.candidates[state.best_feasible_idx]
        print(f"\nBest candidate:")
        print(f"  Design variables: {best_candidate.design_variables}")
        print(f"  CL: {best_result.cl:.4f}")
        print(f"  CD: {best_result.cd:.6f}")
        print(f"  L/D: {best_result.l_over_d:.1f}")
        print(f"  CD reduction: {(baseline_cd - best_result.cd)/baseline_cd*100:.1f}%")
        print(f"  Runtime: {best_result.runtime_seconds:.1f}s")
        print(f"  Converged: {best_result.converged}")
    else:
        print("\nNo feasible candidate found within budget.")
        print("All candidates violated CL constraint or failed to converge.")

    # List all evaluations
    print("\nAll evaluations:")
    for i, (cand, cf) in enumerate(zip(state.candidates, state.cfd_results)):
        status = "FEASIBLE" if cf.success and cf.converged and (
            baseline_cl*(1-config.cl_tolerance) <= cf.cl <= baseline_cl*(1+config.cl_tolerance)
        ) else "INFEASIBLE"
        cl_str = f"{cf.cl:.4f}" if cf.cl is not None else "N/A"
        cd_str = f"{cf.cd:.6f}" if cf.cd is not None else "N/A"
        print(f"  {i}: {status} | DV={cand.design_variables} | CL={cl_str} CD={cd_str}")

    # Save final state
    final_state_path = output_dir / "final_state.json"
    state.save(final_state_path)
    print(f"\nFinal state saved: {final_state_path}")

    return state


if __name__ == "__main__":
    main()
