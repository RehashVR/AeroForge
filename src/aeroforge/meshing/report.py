"""Engineering mesh report generation.

Generates human-readable engineering reports from mesh quality data,
including summary statistics, status classifications, and recommended
action items. Reports are output as plain text suitable for inclusion
in design logs, PRs, or automated CI pipelines.
"""

from __future__ import annotations

from typing import Dict, Optional

import hashlib
import json
from datetime import datetime, timezone

from aeroforge.meshing.quality import assess_quality
from aeroforge.meshing.config import MeshConfiguration


def _format_metric_block(
    name: str,
    metrics: Dict[str, float],
) -> str:
    """Format a single quality metric block for the report."""
    if "error" in metrics:
        return f"  {name.replace('_', ' ').title()}:\n    ERROR: {metrics['error']}"

    lines = [
        f"  {name.replace('_', ' ').title()}:",
        f"    Min: {metrics.get('min', float('nan')):.4f}",
        f"    Mean: {metrics.get('mean', float('nan')):.4f}",
        f"    Max: {metrics.get('max', float('nan')):.4f}",
    ]
    if "median" in metrics:
        lines.append(f"    Median: {metrics.get('median', float('nan')):.4f}")
    if "p5" in metrics:
        lines.append(f"    P5: {metrics.get('p5', float('nan')):.4f}")
    if "p95" in metrics:
        lines.append(f"    P95: {metrics.get('p95', float('nan')):.4f}")
    if "invalid_count" in metrics:
        lines.append(f"    Invalid: {metrics.get('invalid_count', 0)} / {metrics.get('total_count', 0)}")
    if "status" in metrics:
        lines.append(f"    Status: {metrics.get('status', 'unknown')}")
    return "\n".join(lines)


def generate_quality_report(
    quality_data: Dict[str, Dict[str, float]],
    config: MeshConfiguration,
) -> str:
    """Generate a textual engineering mesh quality report.

    Parameters
    ----------
    quality_data
        Output from :func:`~assess_quality`, i.e. a dictionary mapped by
        metric name to statistics dict with keys like ``min``, ``max``,
        ``mean``, ``median``, ``p5``, ``p95``, ``invalid_count``,
        ``total_count``, and optionally ``status`` or ``error``.
    config
        ``MeshConfiguration`` instance, used for domain context (chord,
        boundary-layer settings) that may appear in the report header.

    Returns
    -------
    str
        Plain‑text report string ready for printing, logging, or saving
        to a ``.txt`` file.
    """
    lines = []
    lines.append("=" * 60)
    lines.append("AeroForge Mesh Quality Report")
    lines.append("=" * 60)
    lines.append("")
    lines.append(f"Chord: {config.chord:.4f} m")
    lines.append(f"Angle of Attack: {config.alpha_deg:.2f}°")
    lines.append(f"Boundary-Layer Thickness: {config.boundary_layer_thickness:.4f} m")
    lines.append(f"Boundary-Layer Layers: {config.boundary_layer_layers}")
    lines.append("")

    lines.append("Quality Metrics")
    lines.append("-" * 40)

    for metric_name, metrics in quality_data.items():
        lines.append(_format_metric_block(metric_name, metrics))

    lines.append("")
    lines.append("Summary")
    lines.append("-" * 40)

    # Count statuses (only for metrics that have status)
    status_counts: Dict[str, int] = {}
    for metrics in quality_data.values():
        if "error" in metrics:
            continue
        s: str = str(metrics.get("status", "unknown"))
        status_counts[s] = status_counts.get(s, 0) + 1

    total = len([m for m in quality_data.values() if "error" not in m])
    if total > 0:
        for status, count in sorted(status_counts.items(), key=lambda x: ["good", "fair", "poor"].index(x[0]) if x[0] in ["good", "fair", "poor"] else 99):
            lines.append(f"  {status.title()}: {count}/{total}")

        # Overall assessment
        overall = max(status_counts, key=lambda k: status_counts[k])
        lines.append(f"Overall Assessment: {overall.title()}")

    lines.append("")
    lines.append("=" * 60)

    return "\n".join(lines)


def save_quality_report(
    quality_data: Dict[str, Dict[str, float]],
    config: MeshConfiguration,
    filepath: str,
) -> None:
    """Write a mesh quality report to disk.

    Parameters
    ----------
    quality_data
        Output from :func:`~assess_quality`.
    config
        ``MeshConfiguration`` instance.
    filepath
        Path to the output text file (e.g. ``"mesh_quality_report.txt"``).
    """
    report_text = generate_quality_report(quality_data, config)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(report_text)


# ---------------------------------------------------------------------------
# Convenience wrapper: generate and save in one step
# ---------------------------------------------------------------------------

def run_quality_assessment_and_report(
    config: MeshConfiguration,
    output_path: Optional[str] = None,
) -> str:
    """Run mesh quality assessment and generate a report.

    A convenience function that generates the quality data via
    :func:`~assess_quality` and either writes it to ``output_path`` or
    returns the textual report directly.

    Parameters
    ----------
    config
        ``MeshConfiguration`` instance describing the mesh setup.
    output_path
        Optional path to write the report to. If ``None``, the report
        is returned as a string without writing to disk.

    Returns
    -------
    str
        The textual mesh quality report.
    """
    quality_data = assess_quality(config)
    report = generate_quality_report(quality_data, config)

    if output_path:
        save_quality_report(quality_data, config, output_path)

    return report


class RunManifest:
    """Reproducibility manifest for a mesh generation or CFD run.

    Records all configured values and measured results from a mesh
    generation run or a CFD simulation run, enabling full reproducibility.

    Attributes
    ----------
    geometry_hash : str
        SHA-256 hash of the airfoil geometry coordinates.
    domain_configuration : dict
        Domain configuration values (configured).
    mesh_configuration : dict
        Mesh configuration values (configured).
    boundary_layer_parameters : dict
        Boundary-layer parameter values (configured).
    gmsh_version : str
        Gmsh version string.
    node_count : int
        Measured number of mesh nodes.
    cell_count : int
        Measured number of 2D fluid cells.
    element_distribution : dict
        Measured element count by type.
    quality_statistics : dict
        Measured quality statistics by element type.
    export_format : str
        Export format used (e.g., ".msh", ".bdf").
    file_hash : str
        SHA-256 hash of the exported mesh file.
    timestamp : str
        ISO-8601 timestamp of the run.

    CFD-specific attributes (optional, used for CFD runs):
    run_id : str
        Unique CFD run identifier.
    cfd_configuration : dict
        CFD case configuration values (configured).
    air_properties : dict
        Fluid material properties (configured).
    reynolds_number : float
        Reynolds number (computed).
    mach_number : float
        Mach number (computed).
    turbulence_model : str
        Turbulence model used.
    wall_treatment : str
        Near-wall treatment used.
    solver_settings : dict
        Numerical solver settings (configured).
    fluent_version : str
        Fluent release version.
    pyfluent_version : str
        PyFluent package version.
    processor_count : int
        Number of processors used.
    iterations : int
        Number of solver iterations executed.
    converged : bool
        Whether the CFD run converged.
    runtime_seconds : float
        Total wall-clock runtime.
    output_file_hashes : dict
        SHA-256 hashes of output files.
    warnings : list[str]
        Non-fatal warnings during the run.
    errors : list[str]
        Errors encountered during the run.
    """

    def __init__(
        self,
        geometry_hash: str,
        domain_configuration: dict,
        mesh_configuration: dict,
        boundary_layer_parameters: dict,
        gmsh_version: str,
        node_count: int,
        cell_count: int,
        element_distribution: dict,
        quality_statistics: dict,
        export_format: str,
        file_hash: str,
        timestamp: Optional[str] = None,
        # CFD-specific fields (optional)
        run_id: Optional[str] = None,
        cfd_configuration: Optional[dict] = None,
        air_properties: Optional[dict] = None,
        reynolds_number: Optional[float] = None,
        mach_number: Optional[float] = None,
        turbulence_model: Optional[str] = None,
        wall_treatment: Optional[str] = None,
        solver_settings: Optional[dict] = None,
        fluent_version: Optional[str] = None,
        pyfluent_version: Optional[str] = None,
        processor_count: Optional[int] = None,
        iterations: Optional[int] = None,
        converged: Optional[bool] = None,
        runtime_seconds: Optional[float] = None,
        output_file_hashes: Optional[dict] = None,
        warnings: Optional[list] = None,
        errors: Optional[list] = None,
    ) -> None:
        self.geometry_hash = geometry_hash
        self.domain_configuration = domain_configuration
        self.mesh_configuration = mesh_configuration
        self.boundary_layer_parameters = boundary_layer_parameters
        self.gmsh_version = gmsh_version
        self.node_count = node_count
        self.cell_count = cell_count
        self.element_distribution = element_distribution
        self.quality_statistics = quality_statistics
        self.export_format = export_format
        self.file_hash = file_hash
        self.timestamp = timestamp or datetime.now(timezone.utc).isoformat()

        # CFD-specific fields
        self.run_id = run_id
        self.cfd_configuration = cfd_configuration or {}
        self.air_properties = air_properties or {}
        self.reynolds_number = reynolds_number
        self.mach_number = mach_number
        self.turbulence_model = turbulence_model
        self.wall_treatment = wall_treatment
        self.solver_settings = solver_settings or {}
        self.fluent_version = fluent_version
        self.pyfluent_version = pyfluent_version
        self.processor_count = processor_count
        self.iterations = iterations
        self.converged = converged
        self.runtime_seconds = runtime_seconds
        self.output_file_hashes = output_file_hashes or {}
        self.warnings = warnings or []
        self.errors = errors or []

    def to_dict(self) -> dict:
        """Convert the manifest to a dictionary for serialization."""
        base = {
            "geometry_hash": self.geometry_hash,
            "domain_configuration": self.domain_configuration,
            "mesh_configuration": self.mesh_configuration,
            "boundary_layer_parameters": self.boundary_layer_parameters,
            "gmsh_version": self.gmsh_version,
            "node_count": self.node_count,
            "cell_count": self.cell_count,
            "element_distribution": self.element_distribution,
            "quality_statistics": self.quality_statistics,
            "export_format": self.export_format,
            "file_hash": self.file_hash,
            "timestamp": self.timestamp,
        }
        # Add CFD fields only if at least one is set
        cfd_fields = {
            "run_id": self.run_id,
            "cfd_configuration": self.cfd_configuration,
            "air_properties": self.air_properties,
            "reynolds_number": self.reynolds_number,
            "mach_number": self.mach_number,
            "turbulence_model": self.turbulence_model,
            "wall_treatment": self.wall_treatment,
            "solver_settings": self.solver_settings,
            "fluent_version": self.fluent_version,
            "pyfluent_version": self.pyfluent_version,
            "processor_count": self.processor_count,
            "iterations": self.iterations,
            "converged": self.converged,
            "runtime_seconds": self.runtime_seconds,
            "output_file_hashes": self.output_file_hashes,
            "warnings": self.warnings,
            "errors": self.errors,
        }
        if any(v is not None and v != {} and v != [] for v in cfd_fields.values()):
            base["cfd"] = cfd_fields
        return base

    def to_json(self, indent: int = 2) -> str:
        """Serialize the manifest to JSON."""
        return json.dumps(self.to_dict(), indent=indent)

    def save(self, filepath: str) -> None:
        """Save the manifest to a JSON file."""
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(self.to_json())


def compute_geometry_hash(
    x_upper: list,
    y_upper: list,
    x_lower: list,
    y_lower: list,
) -> str:
    """Compute a SHA-256 hash of airfoil geometry coordinates.

    Parameters
    ----------
    x_upper, y_upper : list
        Upper surface coordinates.
    x_lower, y_lower : list
        Lower surface coordinates.

    Returns
    -------
    str
        SHA-256 hex digest of the concatenated coordinates.
    """
    hasher = hashlib.sha256()
    for x, y in zip(x_upper, y_upper):
        hasher.update(f"{x:.10f},{y:.10f};".encode("utf-8"))
    for x, y in zip(x_lower, y_lower):
        hasher.update(f"{x:.10f},{y:.10f};".encode("utf-8"))
    return hasher.hexdigest()


def compute_file_hash(filepath: str) -> str:
    """Compute a SHA-256 hash of a file on disk.

    Parameters
    ----------
    filepath : str
        Path to the file to hash.

    Returns
    -------
    str
        SHA-256 hex digest of the file contents.
    """
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()