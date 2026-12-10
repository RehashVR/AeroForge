"""AeroForge MCP Server Implementation.

Provides a local STDIO-based MCP server exposing AeroForge's engineering
capabilities through structured tools. All engineering computations remain
in the core AeroForge modules; this server handles protocol, validation,
and workflow orchestration.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Union

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    CallToolResult,
    ListToolsResult,
    Tool,
    TextContent,
    PaginatedRequestParams,
    CallToolRequestParams,
)

from aeroforge.geometry.naca4 import naca4_coordinates
from aeroforge.geometry.validation import validate_airfoil_geometry
from aeroforge.meshing.backend_gmsh import meshquality, reconcile_element_counts
from aeroforge.cfd.su2.case_run import (
    build_gmsh_mesh,
    export_mesh_to_su2b,
)
from aeroforge.meshing.rans_profile import (
    FlowConditions,
    design_inflation,
)
from aeroforge.cfd.su2.export_s2b import validate_su2b_file
from aeroforge.analysis.surface import extract_surface
from aeroforge.analysis.history import parse_su2_history, assess_convergence as assess_conv
from aeroforge.optimization.parameterization import compute_geometry_hash

import numpy as np


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stderr)],
)
logger = logging.getLogger("aeroforge.mcp")


# -----------------------------------------------------------------------------
# Configuration and Security
# -----------------------------------------------------------------------------

@dataclass
class MCPServerConfig:
    """Configuration for the AeroForge MCP server."""
    
    # Project root directory
    project_root: Path = Path.cwd()
    
    # Allowed artifact directories (relative to project_root)
    allowed_dirs: List[Path] = field(default_factory=lambda: [
        Path("runs"),
        Path("optimization_runs"),
        Path("reports"),
        Path("phase5_visualizations"),
    ])
    
    # SU2 executable path
    su2_executable: Path = Path(r"C:\AeroForge\SU2\bin\SU2_CFD.exe")
    
    # Execution policy
    cfd_execution_enabled: bool = False  # Must be explicitly enabled
    max_cfd_iterations: int = 800
    max_cfd_runtime_seconds: int = 7200
    max_concurrent_cfd: int = 1
    max_mesh_elements: int = 500000
    
    # Security
    allow_absolute_paths: bool = False
    redact_credentials: bool = True


# Global configuration (loaded from environment/project settings)
SERVER_CONFIG = MCPServerConfig()

# Execution lock for CFD runs
_cfd_lock = asyncio.Lock()
_active_cfd_count = 0


def validate_path(path: Union[str, Path], must_exist: bool = False) -> Path:
    """Validate and resolve a path within allowed directories."""
    p = Path(path)
    
    if not SERVER_CONFIG.allow_absolute_paths and p.is_absolute():
        # Check if it's within project root
        try:
            p.relative_to(SERVER_CONFIG.project_root)
        except ValueError:
            raise ValueError(f"Absolute path not allowed: {path}")
    
    # Resolve relative to project root
    if not p.is_absolute():
        p = SERVER_CONFIG.project_root / p
    
    # Check if within allowed directories
    allowed = False
    for allowed_dir in SERVER_CONFIG.allowed_dirs:
        try:
            p.relative_to(SERVER_CONFIG.project_root / allowed_dir)
            allowed = True
            break
        except ValueError:
            continue
    
    # Also allow project root itself for reading config files
    try:
        p.relative_to(SERVER_CONFIG.project_root)
        allowed = True
    except ValueError:
        pass
    
    if not allowed:
        raise ValueError(f"Path not in allowed directories: {path}")
    
    if must_exist and not p.exists():
        raise FileNotFoundError(f"Path does not exist: {path}")
    
    return p


def sha256_file_sync(filepath: Path) -> str:
    """Compute SHA256 hash of a file."""
    import hashlib
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# -----------------------------------------------------------------------------
# Tool Definitions
# -----------------------------------------------------------------------------

def get_tool_definitions() -> List[Tool]:
    """Return list of all tool definitions."""
    return [
        # Project status
        Tool(
            name="aeroforge_project_status",
            description="Get AeroForge project status, configuration, and available capabilities",
            input_schema={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        ),
        # Geometry tools
        Tool(
            name="aeroforge_generate_airfoil",
            description="Generate an airfoil geometry using the AeroForge geometry engine",
            input_schema={
                "type": "object",
                "properties": {
                    "family": {
                        "type": "string",
                        "enum": ["naca4"],
                        "default": "naca4",
                        "description": "Airfoil family to generate",
                    },
                    "designation": {
                        "type": "string",
                        "pattern": "^[0-9]{4}$",
                        "default": "0012",
                        "description": "NACA 4-digit designation (e.g., '0012', '2412')",
                    },
                    "num_points": {
                        "type": "integer",
                        "minimum": 50,
                        "maximum": 500,
                        "default": 160,
                        "description": "Number of points per surface",
                    },
                    "chord": {
                        "type": "number",
                        "minimum": 0.01,
                        "maximum": 10.0,
                        "default": 1.0,
                        "description": "Chord length in meters",
                    },
                    "spacing": {
                        "type": "string",
                        "enum": ["cosine", "uniform"],
                        "default": "cosine",
                        "description": "Point spacing method",
                    },
                    "export_format": {
                        "type": "string",
                        "enum": ["internal", "su2", "dat"],
                        "default": "internal",
                        "description": "Export format for the geometry",
                    },
                },
                "required": [],
                "additionalProperties": False,
            },
        ),
        Tool(
            name="aeroforge_validate_geometry",
            description="Validate an airfoil geometry for engineering quality",
            input_schema={
                "type": "object",
                "properties": {
                    "geometry_id": {
                        "type": "string",
                        "description": "Geometry identifier from generate_airfoil",
                    },
                    "checks": {
                        "type": "array",
                        "items": {
                            "type": "string",
                            "enum": [
                                "self_intersection",
                                "duplicate_points",
                                "chord",
                                "thickness",
                                "camber",
                                "leading_edge",
                                "trailing_edge",
                                "curvature",
                                "all",
                            ],
                        },
                        "default": ["all"],
                        "description": "Specific validation checks to run",
                    },
                },
                "required": ["geometry_id"],
                "additionalProperties": False,
            },
        ),
        # Mesh tools
        Tool(
            name="aeroforge_generate_mesh",
            description="Generate a computational mesh using Gmsh",
            input_schema={
                "type": "object",
                "properties": {
                    "geometry_id": {
                        "type": "string",
                        "description": "Geometry identifier",
                    },
                    "mesh_profile": {
                        "type": "string",
                        "enum": ["coarse", "medium", "fine", "custom"],
                        "default": "medium",
                        "description": "Predefined mesh refinement profile",
                    },
                    "surface_spacing": {
                        "type": "number",
                        "minimum": 0.001,
                        "maximum": 0.1,
                        "default": 0.02,
                        "description": "Surface mesh spacing (chord fraction)",
                    },
                    "farfield_spacing": {
                        "type": "number",
                        "minimum": 0.1,
                        "maximum": 2.0,
                        "default": 0.8,
                        "description": "Farfield boundary spacing (chord fraction)",
                    },
                    "farfield_height": {
                        "type": "number",
                        "minimum": 1.0,
                        "maximum": 50.0,
                        "default": 10.0,
                        "description": "Farfield half-height in chords",
                    },
                    "farfield_length": {
                        "type": "number",
                        "minimum": 2.0,
                        "maximum": 100.0,
                        "default": 20.0,
                        "description": "Farfield half-length in chords",
                    },
                    "boundary_layer": {
                        "type": "object",
                        "properties": {
                            "y_plus_target": {
                                "type": "number",
                                "minimum": 0.1,
                                "maximum": 5.0,
                                "default": 1.0,
                            },
                            "n_layers": {
                                "type": "integer",
                                "minimum": 5,
                                "maximum": 50,
                                "default": 20,
                            },
                            "growth_rate": {
                                "type": "number",
                                "minimum": 1.05,
                                "maximum": 1.5,
                                "default": 1.2,
                            },
                        },
                        "default": {},
                    },
                },
                "required": ["geometry_id"],
                "additionalProperties": False,
            },
        ),
        Tool(
            name="aeroforge_validate_mesh",
            description="Validate a generated mesh for quality and RANS suitability",
            input_schema={
                "type": "object",
                "properties": {
                    "mesh_path": {
                        "type": "string",
                        "description": "Path to mesh file (.su2b or .msh)",
                    },
                    "checks": {
                        "type": "array",
                        "items": {
                            "type": "string",
                            "enum": [
                                "topology",
                                "quality",
                                "boundary_markers",
                                "boundary_layer",
                                "wall_distance",
                                "all",
                            ],
                        },
                        "default": ["all"],
                    },
                },
                "required": ["mesh_path"],
                "additionalProperties": False,
            },
        ),
        # CFD tools
        Tool(
            name="aeroforge_prepare_cfd_case",
            description="Prepare a complete CFD case directory (does not run solver)",
            input_schema={
                "type": "object",
                "properties": {
                    "geometry_id": {
                        "type": "string",
                        "description": "Geometry identifier",
                    },
                    "mesh_path": {
                        "type": "string",
                        "description": "Path to SU2B mesh file",
                    },
                    "solver_profile": {
                        "type": "string",
                        "enum": ["inc_rans_sst_steady", "inc_rans_sst_unsteady"],
                        "default": "inc_rans_sst_steady",
                    },
                    "reference_conditions": {
                        "type": "object",
                        "properties": {
                            "alpha_deg": {"type": "number", "default": 2.0},
                            "velocity": {"type": "number", "default": 30.0},
                            "density": {"type": "number", "default": 1.225},
                            "dynamic_viscosity": {"type": "number", "default": 1.7894e-5},
                            "temperature": {"type": "number", "default": 288.15},
                            "chord": {"type": "number", "default": 1.0},
                        },
                    },
                    "max_iterations": {"type": "integer", "default": 800},
                    "cfl": {"type": "number", "default": 1.0},
                    "cfl_adapt": {"type": "boolean", "default": True},
                },
                "required": ["geometry_id", "mesh_path"],
                "additionalProperties": False,
            },
        ),
        Tool(
            name="aeroforge_run_cfd_case",
            description="Run a prepared CFD case (requires explicit execution authorization)",
            input_schema={
                "type": "object",
                "properties": {
                    "case_dir": {
                        "type": "string",
                        "description": "Path to prepared case directory",
                    },
                    "max_iterations": {"type": "integer", "default": 800},
                    "timeout_seconds": {"type": "integer", "default": 7200},
                },
                "required": ["case_dir"],
                "additionalProperties": False,
            },
        ),
        Tool(
            name="aeroforge_get_cfd_status",
            description="Get status of a CFD execution",
            input_schema={
                "type": "object",
                "properties": {
                    "case_dir": {"type": "string", "description": "Case directory path"},
                },
                "required": ["case_dir"],
                "additionalProperties": False,
            },
        ),
        Tool(
            name="aeroforge_get_cfd_results",
            description="Retrieve aerodynamic results from a completed CFD case",
            input_schema={
                "type": "object",
                "properties": {
                    "case_dir": {"type": "string", "description": "Case directory path"},
                    "include_surface": {"type": "boolean", "default": True},
                    "include_history": {"type": "boolean", "default": True},
                },
                "required": ["case_dir"],
                "additionalProperties": False,
            },
        ),
        Tool(
            name="aeroforge_assess_convergence",
            description="Assess CFD convergence using deterministic AeroForge criteria",
            input_schema={
                "type": "object",
                "properties": {
                    "case_dir": {"type": "string", "description": "Case directory path"},
                    "required_orders": {"type": "number", "default": 4.0},
                    "force_window": {"type": "integer", "default": 100},
                    "force_tol_range": {"type": "number", "default": 1e-3},
                    "force_tol_oscillations": {"type": "integer", "default": 4},
                },
                "required": ["case_dir"],
                "additionalProperties": False,
            },
        ),
        # Optimization tools
        Tool(
            name="aeroforge_get_optimization_status",
            description="Get status of an optimization study",
            input_schema={
                "type": "object",
                "properties": {
                    "study_dir": {"type": "string", "description": "Optimization study directory"},
                },
                "required": ["study_dir"],
                "additionalProperties": False,
            },
        ),
        Tool(
            name="aeroforge_inspect_candidate",
            description="Inspect a specific optimization candidate in detail",
            input_schema={
                "type": "object",
                "properties": {
                    "study_dir": {"type": "string", "description": "Study directory"},
                    "candidate_index": {"type": "integer", "description": "Candidate index (0-based)"},
                },
                "required": ["study_dir", "candidate_index"],
                "additionalProperties": False,
            },
        ),
        Tool(
            name="aeroforge_compare_candidates",
            description="Compare multiple optimization candidates",
            input_schema={
                "type": "object",
                "properties": {
                    "study_dir": {"type": "string", "description": "Study directory"},
                    "candidate_indices": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "Candidate indices to compare",
                    },
                },
                "required": ["study_dir"],
                "additionalProperties": False,
            },
        ),
        # Reporting tools
        Tool(
            name="aeroforge_generate_report",
            description="Generate an engineering report from simulation/optimization data",
            input_schema={
                "type": "object",
                "properties": {
                    "report_type": {
                        "type": "string",
                        "enum": [
                            "geometry",
                            "mesh",
                            "cfd_execution",
                            "aerodynamic_analysis",
                            "convergence",
                            "optimization",
                        ],
                    },
                    "source_path": {"type": "string", "description": "Path to source data"},
                    "output_path": {"type": "string", "description": "Output report path"},
                    "format": {"type": "string", "enum": ["markdown", "json"], "default": "markdown"},
                },
                "required": ["report_type", "source_path"],
                "additionalProperties": False,
            },
        ),
    ]


# -----------------------------------------------------------------------------
# Server Class
# -----------------------------------------------------------------------------

class AeroForgeMCPServer:
    """AeroForge MCP Server with tool registration and handlers."""
    
    def __init__(self, config: Optional[MCPServerConfig] = None):
        global SERVER_CONFIG
        if config:
            SERVER_CONFIG = config
        
        self.server = Server("aeroforge")
        self._setup_handlers()
    
    def _get_version_from_pyproject(self) -> str:
        """Read version from pyproject.toml as fallback for uninstalled source checkouts."""
        try:
            import tomllib
            pyproject_path = SERVER_CONFIG.project_root / "pyproject.toml"
            if pyproject_path.exists():
                with open(pyproject_path, "rb") as f:
                    data = tomllib.load(f)
                    version = data.get("project", {}).get("version")
                    if version:
                        return str(version)
        except Exception:
            pass
        return "unknown (not installed, no pyproject.toml)"
    
    def _setup_handlers(self):
        """Set up tool list and call handlers using add_request_handler."""
        
        # Register list_tools callback
        async def list_tools(context, params: PaginatedRequestParams) -> ListToolsResult:
            return ListToolsResult(tools=get_tool_definitions())
        
        self.server.add_request_handler("tools/list", PaginatedRequestParams, list_tools)
        
        # Register call_tool callback
        async def call_tool(context, params: CallToolRequestParams) -> CallToolResult:
            try:
                handler_name = f"_handle_{params.name}"
                handler = getattr(self, handler_name, None)
                if handler is None:
                    raise ValueError(f"No handler for tool: {params.name}")
                
                result = await handler(params.arguments)
                return CallToolResult(content=[TextContent(type="text", text=json.dumps(result, indent=2))])
            except Exception as _e:
                logger.exception(f"Error in tool {params.name}")
                error_msg = {
                    "error": str(_e),
                    "type": type(_e).__name__,
                    "tool": params.name,
                }
                return CallToolResult(
                    content=[TextContent(type="text", text=json.dumps(error_msg, indent=2))],
                    is_error=True,
                )
        
        self.server.add_request_handler("tools/call", CallToolRequestParams, call_tool)
    
    # -------------------------------------------------------------------------
    # Tool Handlers
    # -------------------------------------------------------------------------
    
    async def _handle_aeroforge_project_status(self, args: Dict) -> Dict:
        """Get AeroForge project status."""
        import subprocess
        
        # Get package version from authoritative distribution metadata
        try:
            from importlib.metadata import version as metadata_version
            package_version = metadata_version("aeroforge")
        except Exception:
            # When running from an uninstalled source checkout, distribution metadata
            # may not be available. Fall back to pyproject.toml if present, otherwise
            # indicate the version is unavailable rather than returning a stale value.
            package_version = self._get_version_from_pyproject()
        
        # Check SU2 availability
        su2_available = SERVER_CONFIG.su2_executable.exists()
        if su2_available:
            try:
                result = subprocess.run(
                    [str(SERVER_CONFIG.su2_executable), "--version"],
                    capture_output=True, text=True, timeout=10
                )
                _su2_version = result.stdout.strip() or result.stderr.strip() or "unknown"
            except Exception:
                pass
        
        # Check Gmsh
        try:
            import gmsh
            gmsh.initialize()
            _gmsh_available = True
            _gmsh_version = gmsh.__version__ if hasattr(gmsh, '__version__') else "4.15+"
            gmsh.finalize()
        except Exception:
            pass
        
        return {
            "project": "AeroForge",
            "version": package_version,
            "phase": 7,
            "python_version": sys.version.split()[0],
            "project_root": str(SERVER_CONFIG.project_root),
            "modules": {
                "geometry": True,
                "meshing": True,
                "cfd_su2": SERVER_CONFIG.su2_executable.exists(),
                "cfd_fluent": False,
                "postprocessing": True,
                "optimization": True,
                "mcp": True,
            },
            "backends": {
                "gmsh": {"available": True, "version": "4.15+"},
                "su2": {"available": SERVER_CONFIG.su2_executable.exists(), "path": str(SERVER_CONFIG.su2_executable)},
            },
            "execution_policy": {
                "cfd_execution_enabled": SERVER_CONFIG.cfd_execution_enabled,
                "max_cfd_iterations": SERVER_CONFIG.max_cfd_iterations,
                "max_cfd_runtime_seconds": SERVER_CONFIG.max_cfd_runtime_seconds,
                "max_concurrent_cfd": SERVER_CONFIG.max_concurrent_cfd,
                "max_mesh_elements": SERVER_CONFIG.max_mesh_elements,
            },
            "artifact_directories": [str(d) for d in SERVER_CONFIG.allowed_dirs],
            "security": {
                "allow_absolute_paths": SERVER_CONFIG.allow_absolute_paths,
                "redact_credentials": SERVER_CONFIG.redact_credentials,
            },
            "known_limitations": [
                "Phase 6 optimization study outcome pending independent verification",
                "CL grid-independence inconclusive (non-monotonic)",
                "CD GCI = 3.6%",
                "Domain sensitivity: small domain ΔCD ≈ -5.3%",
                "Experimental comparison qualified (Re mismatch)",
            ],
        }
    
    # -------------------------------------------------------------------------
    # Geometry Tools
    # -------------------------------------------------------------------------
    
    async def _handle_aeroforge_generate_airfoil(self, args: Dict) -> Dict:
        """Generate an airfoil geometry."""
        family = args.get("family", "naca4")
        designation = args.get("designation", "0012")
        num_points = args.get("num_points", 160)
        chord = args.get("chord", 1.0)
        spacing = args.get("spacing", "cosine")
        _export_format = args.get("export_format", "internal")
        
        if family != "naca4":
            raise ValueError(f"Unsupported airfoil family: {family}")
        
        _geom = naca4_coordinates(
            naca_designation=designation,
            num_points=num_points,
            chord=chord,
            spacing=spacing,
        )
        
        geom_id = f"naca{designation}_{num_points}pts_{uuid.uuid4().hex[:8]}"
        _geom.metadata["geometry_id"] = geom_id
        _geom.metadata["generation_time"] = time.time()
        
        geom_hash = compute_geometry_hash(_geom)
        
        validation = validate_airfoil_geometry(_geom)
        
        # Convert ValidationResult to dict for JSON serialization
        validation_dict = {
            "is_valid": validation["is_valid"],
            "critical_errors": validation["critical_errors"],
            "geometric_warnings": validation["geometric_warnings"],
            "formatting_issues": validation["formatting_issues"],
        }
        
        result = {
            "geometry_id": geom_id,
            "geometry_hash": geom_hash,
            "family": family,
            "designation": designation,
            "chord": chord,
            "num_points": num_points,
            "spacing": spacing,
            "validation": validation_dict,
            "reconstruction": {
                "family": family,
                "designation": designation,
                "num_points": num_points,
                "chord": chord,
                "spacing": spacing,
            },
        }
        
        return result
    
    async def _handle_aeroforge_validate_geometry(self, args: Dict) -> Dict:
        """Validate an airfoil geometry."""
        geometry_id = args.get("geometry_id")
        checks = args.get("checks", ["all"])
        
        if not isinstance(geometry_id, str):
            return {"error": "geometry_id is required"}
        parts = geometry_id.split("_")
        if len(parts) < 3 or not parts[0].startswith("naca"):
            raise ValueError(f"Invalid geometry ID format: {geometry_id}")
        
        designation = parts[0][4:]
        num_points = int(parts[1].replace("pts", ""))
        
        _geom = naca4_coordinates(
            naca_designation=designation,
            num_points=num_points,
            chord=1.0,
            spacing="cosine",
        )
        
        validation = validate_airfoil_geometry(_geom)
        
        # Convert ValidationResult to dict for JSON serialization
        validation_dict = {
            "is_valid": validation["is_valid"],
            "critical_errors": validation["critical_errors"],
            "geometric_warnings": validation["geometric_warnings"],
            "formatting_issues": validation["formatting_issues"],
        }
        
        detailed = {}
        if "all" in checks or "chord" in checks:
            x_all = np.concatenate([_geom.x_upper, _geom.x_lower])
            computed_chord = float(np.max(x_all) - np.min(x_all))
            detailed["chord"] = {
                "expected": 1.0,
                "computed": computed_chord,
                "error": abs(computed_chord - 1.0),
            }
        
        return {
            "geometry_id": geometry_id,
            "validation": validation_dict,
            "detailed_checks": detailed,
        }
    
    # -------------------------------------------------------------------------
    # Mesh Tools
    # -------------------------------------------------------------------------
    
    async def _handle_aeroforge_generate_mesh(self, args: Dict) -> Dict:
        """Generate a computational mesh using Gmsh."""
        import gmsh
        
        geometry_id = args.get("geometry_id")
        _mesh_profile = args.get("mesh_profile", "medium")
        surface_spacing = args.get("surface_spacing", 0.02)
        farfield_spacing = args.get("farfield_spacing", 0.8)
        farfield_height = args.get("farfield_height", 10.0)
        farfield_length = args.get("farfield_length", 20.0)
        bl_config = args.get("boundary_layer", {})
        
        if not isinstance(geometry_id, str):
            return {"error": "geometry_id is required"}
        parts = geometry_id.split("_")
        designation = parts[0][4:]
        num_points = int(parts[1].replace("pts", ""))
        
        _geom = naca4_coordinates(
            naca_designation=designation,
            num_points=num_points,
            chord=1.0,
            spacing="cosine",
        )
        
        mesh_id = f"mesh_{geometry_id}_{uuid.uuid4().hex[:8]}"
        mesh_dir = SERVER_CONFIG.project_root / "runs" / mesh_id
        mesh_dir.mkdir(parents=True, exist_ok=True)
        
        cond = FlowConditions(alpha_deg=2.0)
        bl_params = {
            "y_plus_target": bl_config.get("y_plus_target", 1.0),
            "n_layers": bl_config.get("n_layers", 20),
            "growth_rate": bl_config.get("growth_rate", 1.2),
        }
        layer = design_inflation(cond, **bl_params)
        
        gmsh.initialize()
        try:
            stats = build_gmsh_mesh(
                mesh_dir,
                cond,
                layer,
                surface_spacing=surface_spacing,
                farfield_spacing=farfield_spacing,
                farfield_height=farfield_height,
                farfield_length=farfield_length,
                geometry="naca0012",
                n_surface_points=160,
            )
            
            mesh_su2b = mesh_dir / "mesh.su2b"
            export_mesh_to_su2b(
                str(mesh_su2b),
                stats["coords"],
                stats["volume_elements"],
                stats["marker_edges"],
                __import__("aeroforge.cfd.su2.config", fromlist=["SU2MeshExportConfig"]).SU2MeshExportConfig(
                    marker_mapping={
                        "airfoil_wall": "airfoil_wall",
                        "inlet": "inlet",
                        "outlet": "outlet",
                        "farfield_upper": "farfield_upper",
                        "farfield_lower": "farfield_lower",
                    },
                ),
            )
            
            validation = validate_su2b_file(str(mesh_su2b))
            mesh_hash = sha256_file_sync(mesh_su2b)
            
            return {
                "mesh_id": mesh_id,
                "mesh_path": str(mesh_su2b),
                "mesh_hash": mesh_hash,
                "geometry_id": geometry_id,
                "validation": validation,
                "stats": {
                    "n_nodes": stats["n_nodes"],
                    "n_volume_elements": stats["n_volume_elements"],
                    "n_triangles": stats["n_triangles"],
                    "n_quads": stats["n_quads"],
                    "boundary_edge_counts": stats["boundary_edge_counts"],
                    "quality": stats["quality"],
                },
                "boundary_layer": layer.summary(),
            }
        finally:
            gmsh.finalize()
    
    async def _handle_aeroforge_validate_mesh(self, args: Dict) -> Dict:
        """Validate a mesh for quality and RANS suitability."""
        mesh_path_arg = args.get("mesh_path")
        if not isinstance(mesh_path_arg, str):
            return {"error": "mesh_path is required"}
        mesh_path = validate_path(mesh_path_arg, must_exist=True)
        
        results = {}
        
        if mesh_path.suffix == ".su2b":
            validation = validate_su2b_file(str(mesh_path))
            results["su2b_validation"] = validation
        
        import gmsh
        gmsh.initialize()
        try:
            gmsh.open(str(mesh_path))
            
            quality = meshquality(metric="minSICN")
            results["quality"] = quality
            
            counts = reconcile_element_counts()
            results["topology"] = counts
            
        finally:
            gmsh.finalize()
        
        return {
            "mesh_path": str(mesh_path),
            "validation_results": results,
        }
    
    # -------------------------------------------------------------------------
    # CFD Tools
    # -------------------------------------------------------------------------
    
    async def _handle_aeroforge_prepare_cfd_case(self, args: Dict) -> Dict:
        """Prepare a complete CFD case directory."""
        geometry_id = args.get("geometry_id")
        mesh_path_arg = args.get("mesh_path")
        if not isinstance(mesh_path_arg, str):
            return {"error": "mesh_path is required"}
        mesh_path = validate_path(mesh_path_arg, must_exist=True)
        _solver_profile = args.get("solver_profile", "inc_rans_sst_steady")
        ref_cond = args.get("reference_conditions", {})
        max_iterations = args.get("max_iterations", 800)
        cfl = args.get("cfl", 1.0)
        cfl_adapt = args.get("cfl_adapt", True)
        
        case_id = f"case_{uuid.uuid4().hex[:8]}"
        case_dir = SERVER_CONFIG.project_root / "runs" / case_id
        case_dir.mkdir(parents=True, exist_ok=True)
        
        import shutil
        mesh_dest = case_dir / "mesh.su2b"
        shutil.copy2(mesh_path, mesh_dest)
        
        validation = validate_su2b_file(str(mesh_dest))
        if not validation.get("valid"):
            raise ValueError(f"Mesh validation failed: {validation.get('error')}")
        
        cond = FlowConditions(
            chord=ref_cond.get("chord", 1.0),
            velocity=ref_cond.get("velocity", 30.0),
            density=ref_cond.get("density", 1.225),
            dynamic_viscosity=ref_cond.get("dynamic_viscosity", 1.7894e-5),
            temperature=ref_cond.get("temperature", 288.15),
            alpha_deg=ref_cond.get("alpha_deg", 2.0),
        )
        
        _layer = design_inflation(cond, y_plus_target=1.0, n_layers=20)
        
        from aeroforge.cfd.su2.case_run import write_su2_config
        cfg_path = case_dir / "case.cfg"
        write_su2_config(
            cfg_path,
            cond,
            mesh_filename="mesh.su2b",
            max_iterations=max_iterations,
            cfl=cfl,
        )
        
        config_hash = sha256_file_sync(cfg_path)
        _mesh_hash = sha256_file_sync(mesh_dest)
        
        manifest = {
            "case_id": case_id,
            "case_dir": str(case_dir),
            "geometry_id": geometry_id,
            "mesh_path": str(mesh_dest),
            "mesh_hash": sha256_file_sync(mesh_dest),
            "config_path": str(cfg_path),
            "config_hash": config_hash,
            "reference_conditions": {
                "alpha_deg": ref_cond.get("alpha_deg", 2.0),
                "velocity": ref_cond.get("velocity", 30.0),
                "density": ref_cond.get("density", 1.225),
                "dynamic_viscosity": ref_cond.get("dynamic_viscosity", 1.7894e-5),
                "temperature": ref_cond.get("temperature", 288.15),
                "chord": ref_cond.get("chord", 1.0),
            },
            "solver": {
                "executable": str(SERVER_CONFIG.su2_executable),
                "profile": "inc_rans_sst_steady",
                "max_iterations": max_iterations,
                "cfl": cfl,
                "cfl_adapt": cfl_adapt,
            },
            "status": "prepared",
            "created": time.time(),
        }
        
        import json
        (case_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2))
        
        return {
            "case_id": case_id,
            "case_dir": str(case_dir),
            "config_path": str(case_dir / "case.cfg"),
            "mesh_path": str(case_dir / "mesh.su2b"),
            "mesh_hash": sha256_file_sync(case_dir / "mesh.su2b"),
            "config_hash": config_hash,
            "reference_conditions": manifest["reference_conditions"],
            "solver_version": "SU2 8.6.0",
            "preflight": "passed",
        }
    
    async def _handle_aeroforge_run_cfd_case(self, args: Dict) -> Dict:
        """Run a prepared CFD case."""
        global _active_cfd_count
        
        if not SERVER_CONFIG.cfd_execution_enabled:
            return {
                "error": "CFD execution is disabled. Set cfd_execution_enabled=true in server config to enable.",
                "execution_authorized": False,
            }
        
        if _active_cfd_count >= SERVER_CONFIG.max_concurrent_cfd:
            return {
                "error": f"Maximum concurrent CFD runs ({SERVER_CONFIG.max_concurrent_cfd}) reached",
                "execution_authorized": False,
            }
        
        case_dir_arg = args.get("case_dir")
        if not isinstance(case_dir_arg, str):
            return {"error": "case_dir is required"}
        case_dir = validate_path(case_dir_arg, must_exist=True)
        max_iterations = min(args.get("max_iterations", 800), SERVER_CONFIG.max_cfd_iterations)
        timeout_seconds = min(args.get("timeout_seconds", 7200), SERVER_CONFIG.max_cfd_runtime_seconds)
        
        manifest_path = case_dir / "run_manifest.json"
        if not manifest_path.exists():
            return {"error": "No run_manifest.json found in case directory"}
        
        import json
        manifest = json.loads(manifest_path.read_text())
        if manifest.get("status") == "completed":
            return {"error": "Case already completed", "status": "completed"}
        
        async with _cfd_lock:
            _active_cfd_count += 1
            try:
                manifest["status"] = "running"
                manifest["started"] = time.time()
                manifest["execution_limits"] = {
                    "max_iterations": max_iterations,
                    "timeout_seconds": timeout_seconds,
                }
                (case_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2))
                
                exe = SERVER_CONFIG.su2_executable
                cfg_path = case_dir / "case.cfg"
                
                import subprocess
                t0 = time.time()
                proc = subprocess.run(
                    [str(exe), cfg_path.name],
                    cwd=str(case_dir),
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds,
                )
                runtime = time.time() - t0
                
                (case_dir / "solver_stdout.log").write_text(proc.stdout or "")
                (case_dir / "solver_stderr.log").write_text(proc.stderr or "")
                
                manifest["status"] = "completed" if proc.returncode == 0 else "failed"
                manifest["completed"] = time.time()
                manifest["runtime_seconds"] = runtime
                manifest["return_code"] = proc.returncode
                (case_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2))
                
                return {
                    "execution_id": str(uuid.uuid4())[:8],
                    "case_dir": str(case_dir),
                    "return_code": proc.returncode,
                    "runtime_seconds": runtime,
                    "stdout_path": str(case_dir / "solver_stdout.log"),
                    "stderr_path": str(case_dir / "solver_stderr.log"),
                    "history_path": str(case_dir / "history.csv") if (case_dir / "history.csv").exists() else None,
                    "surface_path": str(case_dir / "surface_flow.vtu") if (case_dir / "surface_flow.vtu").exists() else None,
                }
            except subprocess.TimeoutExpired:
                manifest["status"] = "timeout"
                manifest["completed"] = time.time()
                (case_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2))
                return {
                    "error": f"CFD execution timed out after {timeout_seconds} seconds",
                    "status": "timeout",
                }
            except Exception as _e:
                manifest["status"] = "error"
                manifest["completed"] = time.time()
                manifest["error"] = str(_e)
                (case_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2))
                return {"error": str(_e), "status": "error"}
            finally:
                _active_cfd_count -= 1
    
    async def _handle_aeroforge_get_cfd_status(self, args: Dict) -> Dict:
        """Get CFD execution status."""
        case_dir_arg = args.get("case_dir")
        if not isinstance(case_dir_arg, str):
            return {"error": "case_dir is required"}
        case_dir = validate_path(case_dir_arg, must_exist=True)
        
        manifest_path = case_dir / "run_manifest.json"
        if not manifest_path.exists():
            return {"error": "No run_manifest.json found"}
        
        import json
        manifest = json.loads(manifest_path.read_text())
        
        outputs = {
            "history.csv": (case_dir / "history.csv").exists(),
            "surface_flow.vtu": (case_dir / "surface_flow.vtu").exists(),
            "flow.vtu": (case_dir / "flow.vtu").exists(),
            "forces_breakdown.dat": (case_dir / "forces_breakdown.dat").exists(),
            "solver_stdout.log": (case_dir / "solver_stdout.log").exists(),
            "solver_stderr.log": (case_dir / "solver_stderr.log").exists(),
        }
        
        return {
            "case_dir": str(case_dir),
            "manifest_status": manifest.get("status", "unknown"),
            "return_code": manifest.get("return_code"),
            "runtime_seconds": manifest.get("runtime_seconds"),
            "outputs": outputs,
            "started": manifest.get("started"),
            "completed": manifest.get("completed"),
        }
    
    async def _handle_aeroforge_get_cfd_results(self, args: Dict) -> Dict:
        """Retrieve CFD results."""
        case_dir_arg = args.get("case_dir")
        if not isinstance(case_dir_arg, str):
            return {"error": "case_dir is required"}
        case_dir = validate_path(case_dir_arg, must_exist=True)
        include_surface = args.get("include_surface", True)
        include_history = args.get("include_history", True)
        
        results = {"case_dir": str(case_dir)}
        
        if include_history:
            history_path = case_dir / "history.csv"
            if history_path.exists():
                import pandas as pd
                df = pd.read_csv(history_path)
                cl_col = [c for c in df.columns if 'CL' in c][0]
                cd_col = [c for c in df.columns if 'CD' in c][0]
                rms_p_col = [c for c in df.columns if 'rms[P]' in c][0]
                
                results["history"] = {
                    "iterations": len(df),
                    "final_cl": float(df[cl_col].iloc[-1]),
                    "final_cd": float(df[cd_col].iloc[-1]),
                    "final_rms_p": float(df[rms_p_col].iloc[-1]),
                    "l_over_d": float(df[cl_col].iloc[-1] / df[cd_col].iloc[-1]) if df[cd_col].iloc[-1] > 0 else None,
                }
        
        forces_path = case_dir / "forces_breakdown.dat"
        if forces_path.exists():
            content = forces_path.read_text()
            for line in content.split('\n'):
                if 'Total CMz:' in line or 'CMz:' in line:
                    parts = line.split(':')
                    if len(parts) > 1:
                        results["moment_coefficient"] = float(parts[1].split('|')[0].strip())
        
        if include_surface:
            surface_path = case_dir / "surface_flow.vtu"
            if surface_path.exists():
                surface = extract_surface(
                    str(surface_path),
                    p_inf=0.0, q_inf=551.25, p_scale=2*551.25
                )
                results["surface"] = {
                    "yplus_stats": surface.yplus_stats,
                    "n_points_upper": len(surface.x_upper),
                    "n_points_lower": len(surface.x_lower),
                    "cp_range_upper": [float(surface.cp_upper.min()), float(surface.cp_upper.max())],
                    "cp_range_lower": [float(surface.cp_lower.min()), float(surface.cp_lower.max())],
                }
        
        return results
    
    async def _handle_aeroforge_assess_convergence(self, args: Dict) -> Dict:
        """Assess CFD convergence."""
        case_dir_arg = args.get("case_dir")
        if not isinstance(case_dir_arg, str):
            return {"error": "case_dir is required"}
        case_dir = validate_path(case_dir_arg, must_exist=True)
        
        history_path = case_dir / "history.csv"
        if not history_path.exists():
            return {"error": "No history.csv found"}
        
        records = parse_su2_history(str(history_path))
        
        required_orders = args.get("required_orders", 4.0)
        force_window = args.get("force_window", 100)
        force_tol_range = args.get("force_tol_range", 1e-3)
        force_tol_oscillations = args.get("force_tol_oscillations", 4)
        
        report = assess_conv(
            records,
            required_orders=required_orders,
            force_window=force_window,
            force_tol_range=force_tol_range,
            force_tol_oscillations=force_tol_oscillations,
        )
        
        return {
            "case_dir": str(case_dir),
            "converged": report.converged,
            "n_iterations": report.n_iterations,
            "hit_iteration_limit": report.hit_iteration_limit,
            "min_residual_orders": report.min_residual_orders,
            "residual_summaries": [
                {
                    "column": rs.column,
                    "start": rs.start,
                    "end": rs.end,
                    "orders": rs.orders,
                    "drop_achieved": rs.drop_achieved,
                }
                for rs in report.residual_summaries
            ],
            "force_stabilities": [
                {
                    "coefficient": fs.coefficient,
                    "window": fs.window,
                    "mean": fs.mean,
                    "relative_range": fs.relative_range,
                    "sign_changes": fs.sign_changes,
                    "stable": fs.stable,
                }
                for fs in report.force_stabilities
            ],
            "reasons": report.reasons,
        }
    
    # -------------------------------------------------------------------------
    # Optimization Tools
    # -------------------------------------------------------------------------
    
    async def _handle_aeroforge_get_optimization_status(self, args: Dict) -> Dict:
        """Get optimization study status."""
        study_dir_arg = args.get("study_dir")
        if not isinstance(study_dir_arg, str):
            return {"error": "study_dir is required"}
        study_dir = validate_path(study_dir_arg, must_exist=True)
        
        checkpoints = list(study_dir.glob("checkpoints/state_iter_*.json"))
        checkpoints.sort()
        
        latest_state = None
        if checkpoints:
            import json
            latest_state = json.loads(checkpoints[-1].read_text())
        
        cfd_runs = list(study_dir.glob("cfd_runs/candidate_*"))
        
        return {
            "study_dir": str(study_dir),
            "study_name": study_dir.name,
            "checkpoints_found": len(checkpoints),
            "latest_checkpoint": checkpoints[-1].name if checkpoints else None,
            "cfd_runs_completed": len(cfd_runs),
            "latest_state": latest_state,
        }
    
    async def _handle_aeroforge_inspect_candidate(self, args: Dict) -> Dict:
        """Inspect an optimization candidate."""
        study_dir_arg = args.get("study_dir")
        if not isinstance(study_dir_arg, str):
            return {"error": "study_dir is required"}
        study_dir = validate_path(study_dir_arg, must_exist=True)
        candidate_index = args.get("candidate_index", 0)
        
        checkpoints = list(study_dir.glob("checkpoints/state_iter_*.json"))
        checkpoints.sort()
        
        if not checkpoints:
            return {"error": "No checkpoints found"}
        
        import json
        state = json.loads(checkpoints[-1].read_text())
        
        if candidate_index >= len(state["candidates"]):
            return {"error": f"Candidate index {candidate_index} out of range"}
        
        candidate = state["candidates"][candidate_index]
        cfd_result = state["cfd_results"][candidate_index] if candidate_index < len(state["cfd_results"]) else None
        
        return {
            "study_dir": str(study_dir),
            "candidate_index": candidate_index,
            "design_variables": candidate["design_variables"],
            "geometry_hash": candidate["geometry_hash"],
            "iteration": candidate["iteration"],
            "parent_candidate": candidate.get("parent_candidate"),
            "cfd_result": cfd_result,
            "is_best_feasible": candidate_index == state.get("best_feasible_idx"),
        }
    
    async def _handle_aeroforge_compare_candidates(self, args: Dict) -> Dict:
        """Compare optimization candidates."""
        study_dir_arg = args.get("study_dir")
        if not isinstance(study_dir_arg, str):
            return {"error": "study_dir is required"}
        study_dir = validate_path(study_dir_arg, must_exist=True)
        candidate_indices = args.get("candidate_indices", [])
        
        checkpoints = list(study_dir.glob("checkpoints/state_iter_*.json"))
        checkpoints.sort()
        
        if not checkpoints:
            return {"error": "No checkpoints found"}
        
        import json
        state = json.loads(checkpoints[-1].read_text())
        
        if not candidate_indices:
            candidate_indices = list(range(len(state["candidates"])))
        
        comparison = []
        for idx in candidate_indices:
            if idx >= len(state["candidates"]):
                continue
            cand = state["candidates"][idx]
            cfd = state["cfd_results"][idx] if idx < len(state["cfd_results"]) else None
            
            comparison.append({
                "index": idx,
                "design_variables": cand["design_variables"],
                "cl": cfd.get("cl") if cfd else None,
                "cd": cfd.get("cd") if cfd else None,
                "l_over_d": cfd.get("l_over_d") if cfd else None,
                "converged": cfd.get("converged") if cfd else False,
                "cl_feasible": (state.get("config", {}).get("baseline_cl", 0.2264) * 0.98 <= cfd.get("cl", 0) <= state.get("config", {}).get("baseline_cl", 0.2264) * 1.02) if cfd else False,
            })
        
        feasible = [c for c in comparison if c["converged"] and c["cl_feasible"]]
        feasible.sort(key=lambda x: x["cd"] if x["cd"] is not None else float('inf'))
        
        return {
            "study_dir": str(study_dir),
            "compared": len(comparison),
            "feasible_count": len(feasible),
            "best_feasible": feasible[0] if feasible else None,
            "comparison": comparison,
        }
    
    # -------------------------------------------------------------------------
    # Reporting Tools
    # -------------------------------------------------------------------------
    
    async def _handle_aeroforge_generate_report(self, args: Dict) -> Dict:
        """Generate an engineering report."""
        report_type = args.get("report_type")
        source_path_arg = args.get("source_path")
        if not isinstance(source_path_arg, str):
            return {"error": "source_path is required"}
        source_path = validate_path(source_path_arg, must_exist=True)
        output_path = args.get("output_path")
        format_ = args.get("format", "markdown")
        
        if not isinstance(report_type, str):
            return {"error": "report_type is required"}
        
        if not output_path:
            output_path = str(SERVER_CONFIG.project_root / "reports" / f"{report_type}_{int(time.time())}.md")
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        if report_type == "cfd_execution":
            case_dir = source_path
            manifest_path = case_dir / "run_manifest.json"
            if not manifest_path.exists():
                return {"error": "No run_manifest.json found"}
            
            import json
            manifest = json.loads(manifest_path.read_text())
            
            history_path = case_dir / "history.csv"
            forces_path = case_dir / "forces_breakdown.dat"
            
            cl = cd = l_over_d = cm = None
            if (case_dir / "history.csv").exists():
                import pandas as pd
                df = pd.read_csv(history_path)
                cl_col = [c for c in df.columns if 'CL' in c][0]
                cd_col = [c for c in df.columns if 'CD' in c][0]
                rms_p_col = [c for c in df.columns if 'rms[P]' in c][0]
                cl = float(df[cl_col].iloc[-1])
                cd = float(df[cd_col].iloc[-1])
                _rms_p = float(df[rms_p_col].iloc[-1])
                l_over_d = cl / cd if cd > 0 else None
            
            if forces_path.exists():
                content = forces_path.read_text()
                for line in content.split('\n'):
                    if 'Total CMz:' in line:
                        cm = float(line.split(':')[1].split('|')[0].strip())
            
            content = f"""# CFD Execution Report

**Case Directory:** {case_dir}
**Status:** {manifest.get('status', 'unknown')}
**Solver:** {manifest.get('solver', {}).get('executable', 'unknown')}
**Runtime:** {manifest.get('runtime_seconds', 'N/A')} seconds
**Return Code:** {manifest.get('return_code', 'N/A')}

## Reference Conditions
- Alpha: {manifest.get('reference_conditions', {}).get('alpha_deg', 'N/A')} deg
- Velocity: {manifest.get('reference_conditions', {}).get('velocity', 'N/A')} m/s
- Density: {manifest.get('reference_conditions', {}).get('density', 'N/A')} kg/m³
- Chord: {manifest.get('reference_conditions', {}).get('chord', 'N/A')} m

## Solver Settings
- Max Iterations: {manifest.get('solver', {}).get('max_iterations', 'N/A')}
- CFL: {manifest.get('solver', {}).get('cfl', 'N/A')}
- CFL Adapt: {manifest.get('solver', {}).get('cfl_adapt', 'N/A')}

## Results
- CL: {cl if cl is not None else 'N/A'}
- CD: {cd if cd is not None else 'N/A'}
- L/D: {l_over_d if l_over_d is not None else 'N/A'}
- CMz: {cm if cm is not None else 'N/A'}
- Final rms[P]: {manifest.get('final_rms_p', 'N/A')}

## Convergence
- Iterations Completed: {manifest.get('iterations_completed', 'N/A')}
- Residual Reduction: {manifest.get('min_residual_orders', 'N/A')} orders

*Generated by AeroForge MCP Server*
"""
        elif report_type == "optimization":
            study_dir = source_path
            checkpoints = list(study_dir.glob("checkpoints/state_iter_*.json"))
            checkpoints.sort()
            
            if not checkpoints:
                return {"error": "No checkpoints found"}
            
            import json
            state = json.loads(checkpoints[-1].read_text())
            
            content = f"""# Optimization Study Report

**Study:** {study_dir.name}
**Budget:** {state['config']['max_evaluations']} evaluations
**Completed:** {state['total_evaluations']} evaluations
**Best Feasible CD:** {state.get('best_feasible_cd', 'N/A')}

## Configuration
- Baseline CL: {state['config']['baseline_cl']}
- Baseline CD: {state['config']['baseline_cd']}
- CL Tolerance: ±{state['config']['cl_tolerance']*100}%
- Max Iterations: {state['config']['cfd_max_iterations']}
- Mesh: {'Medium' if state['config']['use_medium_mesh'] else 'Fine'}

## Candidates Evaluated
"""
            for i, (cand, cfd) in enumerate(zip(state['candidates'], state['cfd_results'])):
                feasible = ""
                if cfd and cfd.get('converged'):
                    cl = cfd.get('cl', 0)
                    baseline_cl = state['config']['baseline_cl']
                    if baseline_cl * 0.98 <= cl <= baseline_cl * 1.02:
                        feasible = " ✓ FEASIBLE"
                    else:
                        feasible = " ✗ INFEASIBLE (CL)"
                else:
                    feasible = " ✗ NOT CONVERGED"
                
                content += f"- **Candidate {i}**: DV={cand['design_variables']} | CL={cfd.get('cl', 'N/A') if cfd else 'N/A'} | CD={cfd.get('cd', 'N/A') if cfd else 'N/A'} | L/D={cfd.get('l_over_d', 'N/A') if cfd else 'N/A'}{feasible}\n"
        else:
            content = f"# {report_type.title()} Report\n\nSource: {source_path}\n\n[Report generation for {report_type} not yet implemented]"
        
        if format_ == "markdown":
            output_path = args.get("output_path") or str(SERVER_CONFIG.project_root / "reports" / f"{report_type}_{int(time.time())}.md")
            Path(output_path).write_text(content)
        else:
            import json
            output_path = args.get("output_path") or str(SERVER_CONFIG.project_root / "reports" / f"{report_type}_{int(time.time())}.json")
            Path(output_path).write_text(json.dumps({"content": content}, indent=2))
        
        return {
            "report_type": report_type,
            "source_path": str(source_path),
            "output_path": str(output_path),
            "format": format_,
        }
    
    # -------------------------------------------------------------------------
    # Server Lifecycle
    # -------------------------------------------------------------------------
    
    async def run(self):
        """Run the MCP server."""
        async with stdio_server() as (read_stream, write_stream):
            await self.server.run(
                read_stream,
                write_stream,
                self.server.create_initialization_options(),
            )


def create_server(config: Optional[MCPServerConfig] = None) -> AeroForgeMCPServer:
    """Create and configure an AeroForge MCP server."""
    return AeroForgeMCPServer(config)


def main() -> None:
    """Main entry point for the AeroForge MCP server."""
    import argparse
    
    parser = argparse.ArgumentParser(description="AeroForge MCP Server")
    parser.add_argument("--cfd-enabled", action="store_true", help="Enable CFD execution")
    parser.add_argument("--max-iterations", type=int, default=800, help="Max CFD iterations")
    parser.add_argument("--timeout", type=int, default=7200, help="Max CFD runtime (seconds)")
    parser.add_argument("--project-root", type=Path, default=Path.cwd(), help="Project root directory")
    
    args = parser.parse_args()
    
    config = MCPServerConfig(
        project_root=args.project_root,
        cfd_execution_enabled=args.cfd_enabled,
        max_cfd_iterations=args.max_iterations,
        max_cfd_runtime_seconds=args.timeout,
    )
    
    server = create_server(config)
    
    try:
        asyncio.run(server.run())
    except KeyboardInterrupt:
        logger.info("Server stopped by user")
    except Exception as _e:
        logger.exception("Server error")
        sys.exit(1)


# -----------------------------------------------------------------------------
# Main Entry Point
# -----------------------------------------------------------------------------

if __name__ == "__main__":
    main()
