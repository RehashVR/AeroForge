"""CFD engineering reports and RunManifest integration.

Generates a Markdown engineering report from a completed CFD run and
integrates with the existing RunManifest reproducibility framework.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

from aeroforge.cfd.config import CFDConfiguration
from aeroforge.cfd.models import CFDResult
from aeroforge.meshing.report import RunManifest, compute_file_hash


def generate_cfd_report(
    result: CFDResult,
    config: CFDConfiguration,
    run_id: str,
    output_dir: str = "reports",
) -> str:
    """Generate a Markdown engineering report for a CFD run.

    Parameters
    ----------
    result : CFDResult
        The simulation results.
    config : CFDConfiguration
        The case configuration.
    run_id : str
        Unique run identifier.
    output_dir : str
        Directory to write the report into.

    Returns
    -------
    str
        Path to the generated report file.
    """
    os.makedirs(output_dir, exist_ok=True)
    report_path = os.path.join(output_dir, f"cfd_report_{run_id}.md")

    op = config.operating
    phys = config.physics
    num = config.numerical

    lines = []
    lines.append(f"# CFD Engineering Report — Run {run_id}")
    lines.append("")
    lines.append(f"Generated: {datetime.now(timezone.utc).isoformat()}")
    lines.append("")
    lines.append("## Case Summary")
    lines.append("")
    lines.append(f"- Airfoil: {config.airfoil_name}")
    lines.append(f"- Chord: {config.chord} m")
    lines.append(f"- Angle of attack: {config.angle_of_attack}°")
    lines.append(f"- Mesh file: {config.mesh_file}")
    lines.append(f"- Geometry hash: {config.geometry_hash}")
    lines.append(f"- Mesh hash: {config.mesh_hash}")
    lines.append("")
    lines.append("## Operating Conditions")
    lines.append("")
    lines.append(f"- Freestream velocity: {op.freestream_velocity} m/s")
    lines.append(f"- Density: {op.density} kg/m³")
    lines.append(f"- Dynamic viscosity: {op.dynamic_viscosity} Pa·s")
    lines.append(f"- Temperature: {op.temperature} K")
    lines.append(f"- Operating pressure: {op.operating_pressure} Pa")
    lines.append(f"- Reynolds number: {op.reynolds_number:.4e}")
    lines.append(f"- Mach number: {op.mach_number:.4f}")
    lines.append("")
    lines.append("## Physics & Numerics")
    lines.append("")
    lines.append(f"- Solver: {phys.solver_type}")
    lines.append(f"- Formulation: {phys.formulation}")
    lines.append(f"- Turbulence model: {phys.turbulence_model}")
    lines.append(f"- Near-wall treatment: {phys.near_wall_treatment}")
    lines.append(f"- Energy equation: {phys.energy_equation}")
    lines.append(f"- Coupling: {num.coupling}")
    lines.append(f"- Pressure discretization: {num.pressure_discretization}")
    lines.append(f"- Momentum discretization: {num.momentum_discretization}")
    lines.append(f"- Max iterations: {num.max_iterations}")
    lines.append("")
    lines.append("## Results")
    lines.append("")
    lines.append(f"- Converged: {result.converged}")
    lines.append(f"- Total iterations: {result.total_iterations}")
    lines.append(f"- Runtime: {result.runtime_seconds} s")
    lines.append("")
    lines.append("### Forces")
    lines.append(f"- Lift force: {result.lift_force} N")
    lines.append(f"- Drag force: {result.drag_force} N")
    lines.append(f"- Pitching moment: {result.moment_force} N·m")
    lines.append("")
    lines.append("### Coefficients")
    lines.append(f"- Lift coefficient (Cl): {result.lift_coefficient}")
    lines.append(f"- Drag coefficient (Cd): {result.drag_coefficient}")
    lines.append(f"- Moment coefficient (Cm): {result.moment_coefficient}")
    lines.append("")
    lines.append("### Residuals")
    lines.append(f"- Continuity: {result.final_continuity_residual}")
    lines.append(f"- X-momentum: {result.final_x_momentum_residual}")
    lines.append(f"- Y-momentum: {result.final_y_momentum_residual}")
    if result.final_turb_residual is not None:
        lines.append(f"- Turbulence: {result.final_turb_residual}")
    lines.append("")
    lines.append("## Output Files")
    lines.append("")
    if result.case_file:
        lines.append(f"- Case: {result.case_file}")
    if result.data_file:
        lines.append(f"- Data: {result.data_file}")
    if result.residual_history_file:
        lines.append(f"- Residual history: {result.residual_history_file}")
    if result.force_history_file:
        lines.append(f"- Force history: {result.force_history_file}")
    if result.pressure_coefficient_file:
        lines.append(f"- Pressure coefficient: {result.pressure_coefficient_file}")
    lines.append("")
    if result.warnings:
        lines.append("## Warnings")
        lines.append("")
        for w in result.warnings:
            lines.append(f"- {w}")
        lines.append("")
    if result.errors:
        lines.append("## Errors")
        lines.append("")
        for e in result.errors:
            lines.append(f"- {e}")
        lines.append("")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return report_path


def build_run_manifest(
    result: CFDResult,
    config: CFDConfiguration,
    run_id: str,
    fluent_version: str,
    pyfluent_version: str,
    processor_count: int,
    runtime_seconds: float,
    output_files: dict[str, str],
) -> RunManifest:
    """Build a RunManifest for reproducibility.

    Parameters
    ----------
    result : CFDResult
        The simulation results.
    config : CFDConfiguration
        The case configuration.
    run_id : str
        Unique run identifier.
    fluent_version : str
        Fluent release version.
    pyfluent_version : str
        PyFluent package version.
    processor_count : int
        Processors used.
    runtime_seconds : float
        Total runtime.
    output_files : dict
        Mapping of output type to file path (for hashing).

    Returns
    -------
    RunManifest
        Populated manifest.
    """
    # Hash output files
    file_hashes: dict[str, str] = {}
    for key, path in output_files.items():
        if path and os.path.exists(path):
            file_hashes[key] = compute_file_hash(path)

    return RunManifest(
        run_id=run_id,
        timestamp=datetime.now(timezone.utc).isoformat(),
        geometry_hash=config.geometry_hash or "unknown",
        domain_configuration={},
        mesh_configuration={},
        boundary_layer_parameters={},
        gmsh_version="unknown",
        node_count=0,
        cell_count=0,
        element_distribution={},
        quality_statistics={},
        export_format="su2",
        file_hash=config.mesh_hash or "unknown",
        cfd_configuration={
            "airfoil": config.airfoil_name,
            "chord": config.chord,
            "angle_of_attack": config.angle_of_attack,
            "solver": config.physics.solver_type,
            "formulation": config.physics.formulation,
            "turbulence_model": config.physics.turbulence_model,
            "coupling": config.numerical.coupling,
            "max_iterations": config.numerical.max_iterations,
            "processor_count": processor_count,
            "precision": config.precision,
        },
        air_properties={
            "density": config.operating.density,
            "dynamic_viscosity": config.operating.dynamic_viscosity,
            "temperature": config.operating.temperature,
            "operating_pressure": config.operating.operating_pressure,
        },
        reynolds_number=config.operating.reynolds_number,
        mach_number=config.operating.mach_number,
        turbulence_model=config.physics.turbulence_model,
        wall_treatment=config.physics.near_wall_treatment,
        solver_settings={
            "coupling": config.numerical.coupling,
            "gradient": config.numerical.gradient,
            "pressure_discretization": config.numerical.pressure_discretization,
            "momentum_discretization": config.numerical.momentum_discretization,
            "residual_tolerance": config.numerical.residual_tolerance,
        },
        fluent_version=fluent_version,
        pyfluent_version=pyfluent_version,
        processor_count=processor_count,
        iterations=result.total_iterations,
        converged=result.converged,
        runtime_seconds=runtime_seconds,
        output_file_hashes=file_hashes,
        warnings=list(result.warnings),
        errors=list(result.errors),
    )


__all__ = ["generate_cfd_report", "build_run_manifest"]
