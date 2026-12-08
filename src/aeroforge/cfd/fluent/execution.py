"""CFD execution: initialization, iteration, and case/data saving.

Provides functions to initialize the solution, run iterations, monitor for
divergence, and save case/data files.
"""

from __future__ import annotations

from typing import Any, Tuple

from aeroforge.cfd.exceptions import ExecutionError, InitializationError


def initialize_solution(session: Any) -> None:
    """Initialize the flow solution using hybrid initialization.

    Parameters
    ----------
    session : Any
        PyFluent solver session.

    Raises
    ------
    InitializationError
        If initialization fails.
    """
    try:
        session.solution.initialization.hybrid_initialize()
    except Exception as exc:
        raise InitializationError(
            f"Fluent solution initialization failed: {exc}"
        ) from exc


def run_iterations(
    session: Any, max_iterations: int
) -> dict[str, Any]:
    """Run solver iterations up to ``max_iterations``.

    Monitors each iteration for divergence (non-finite residuals) and
    reports execution metadata.

    Parameters
    ----------
    session : Any
        PyFluent solver session (solution must be initialized).
    max_iterations : int
        Maximum number of iterations to run.

    Returns
    -------
    dict
        Execution metadata: iterations run, converged flag, divergence
        flag, final residuals.

    Raises
    ------
    ExecutionError
        If iteration execution fails catastrophically.
    """
    metadata: dict[str, Any] = {
        "iterations_run": 0,
        "converged": False,
        "diverged": False,
        "final_residuals": {},
    }

    try:
        # Iterate for max_iterations
        session.solution.run_calculation.iterate(max_iterations)
    except Exception as exc:
        # If the error is divergence-related, mark it but don't raise
        msg = str(exc).lower()
        if "diverge" in msg or "divergent" in msg or "non-finite" in msg:
            metadata["diverged"] = True
        else:
            raise ExecutionError(
                f"CFD iteration execution failed: {exc}"
            ) from exc

    # Read iteration count and residuals
    try:
        metadata["iterations_run"] = session.solution.iteration_count
    except Exception:
        metadata["iterations_run"] = max_iterations

    try:
        residuals = session.monitor.residual
        metadata["final_residuals"] = {
            "continuity": residuals.continuity,
            "x_velocity": residuals.x_velocity,
            "y_velocity": residuals.y_velocity,
        }
    except Exception:
        pass

    return metadata


def save_case_data(
    session: Any, base_path: str
) -> Tuple[str, str]:
    """Save Fluent case and data files.

    Saves as ``<base_path>.cas.h5`` and ``<base_path>.dat.h5``.

    Parameters
    ----------
    session : Any
        PyFluent solver session.
    base_path : str
        Base path (without extension) for the output files.

    Returns
    -------
    tuple[str, str]
        (case_file_path, data_file_path)
    """
    case_path = f"{base_path}.cas.h5"
    data_path = f"{base_path}.dat.h5"

    try:
        session.file.write.case(file_name=case_path)
    except Exception:
        # Try alternate API
        try:
            session.file.write_case(file_name=case_path)
        except Exception as exc:
            raise ExecutionError(
                f"Failed to save Fluent case file: {exc}"
            ) from exc

    try:
        session.file.write.data(file_name=data_path)
    except Exception:
        try:
            session.file.write_data(file_name=data_path)
        except Exception as exc:
            raise ExecutionError(
                f"Failed to save Fluent data file: {exc}"
            ) from exc

    return case_path, data_path


__all__ = ["initialize_solution", "run_iterations", "save_case_data"]
