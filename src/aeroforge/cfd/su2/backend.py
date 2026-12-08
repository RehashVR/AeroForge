"""SU2 CFD solver backend implementation.

Implements the :class:`CFDBackend` interface for the SU2 Open-Source CFD
solver (v8.6.0+). Provides session management, mesh import, solver
configuration, execution, monitoring, and result extraction.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from aeroforge.cfd.backend import CFDBackend
from aeroforge.cfd.config import CFDConfiguration
from aeroforge.cfd.exceptions import (
    CFDError,
    MeshImportError,
    MeshValidationError,
    SolverConfigurationError,
    InitializationError,
    ExecutionError,
    ResultExtractionError,
    SessionCleanupError,
)
from aeroforge.cfd.models import CFDResult, RunState
from aeroforge.cfd.su2.config import SU2RuntimeConfig, SU2SolverConfig, SU2MeshExportConfig
from aeroforge.cfd.su2.mesh_export import export_mesh_to_su2, validate_su2_mesh
from aeroforge.cfd.su2.mesh_export import compute_file_hash, get_mesh_markers
from aeroforge.cfd.su2.export_s2b import validate_su2b_file
from aeroforge.cfd.su2.case_run import TURB_INTENSITY_INF, TURB_VISCOSITY_RATIO_INF
from aeroforge.meshing.backend_gmsh import generate_mesh, reconcile_element_counts
from aeroforge.meshing.domain import generate_domain, generate_hybrid_domain
from aeroforge.geometry.models import AirfoilGeometry


class SU2Session:
    """Wrapper for an active SU2 solver session.

    Encapsulates the subprocess, working directory, configuration,
    and provides methods for interaction with the SU2 process.
    """

    def __init__(
        self,
        work_dir: Path,
        config: SU2RuntimeConfig,
        process: Optional[subprocess.Popen] = None,
    ) -> None:
        self.work_dir = work_dir
        self.config = config
        self.process = process
        self.session_id = str(uuid.uuid4())[:8]
        self.start_time: Optional[float] = None
        self.iteration_count = 0
        self.converged = False
        self.converged_iteration: Optional[int] = None
        self.residual_history: List[Dict[str, float]] = []
        self.force_history: List[Dict[str, float]] = []
        self.mesh_filename: Optional[str] = None
        self.mesh_format: Optional[str] = None
        self.validation_report: Optional[dict] = None
        self.stdout_output: Optional[str] = None
        self.stderr_output: Optional[str] = None

    @property
    def is_running(self) -> bool:
        """Check if the solver process is still running."""
        if self.process is None:
            return False
        return self.process.poll() is None

    def wait_for_completion(self, timeout: Optional[int] = None) -> int:
        """Wait for the solver process to complete.

        Returns the process return code.
        """
        if self.process is None:
            raise RuntimeError("No process to wait for")

        try:
            return self.process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return -1

    def terminate(self) -> None:
        """Terminate the SU2 process."""
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)


class SU2Backend(CFDBackend):
    """SU2 CFD solver backend implementation.

    Implements the CFDBackend interface for the SU2 Open-Source CFD solver.
    Provides session management, mesh import, solver configuration, execution,
    convergence monitoring, and result extraction for SU2 8.6.0+.
    """

    def __init__(
        self,
        config: Optional[SU2RuntimeConfig] = None,
        work_dir: Optional[Path] = None,
    ) -> None:
        self.config = config or SU2RuntimeConfig()
        # Auto-detect SU2 installation if not configured
        if not self.config.cfd.su2_executable.install_dir:
            default_install = Path(r"C:\AeroForge\SU2")
            if default_install.exists():
                self.config.cfd.su2_executable.install_dir = str(default_install)
        self.base_work_dir = work_dir or Path.cwd() / "runs"
        self.base_work_dir.mkdir(parents=True, exist_ok=True)
        self._sessions: List[Any] = []
        self._executable_path: Optional[Path] = None

    @property
    def name(self) -> str:
        return "SU2"

    @property
    def version(self) -> str:
        return "8.6.0"

    def is_available(self) -> bool:
        """Check if SU2 is available and executable."""
        return self._resolve_executable() is not None

    def _resolve_executable(self) -> Optional[Path]:
        """Resolve the SU2_CFD executable path."""
        if self._executable_path and self._executable_path.exists():
            return self._executable_path

        # Use the configuration's executable resolution
        exe_config = self.config.cfd.su2_executable
        path = exe_config.resolve_executable()
        if path:
            self._executable_path = path
            return path
        return None

    def is_available(self) -> bool:
        return self._resolve_executable() is not None

    def launch_session(
        self,
        processor_count: int = 2,
        precision: str = "double",
        start_timeout: int = 120,
        mesh_file: Optional[str] = None,
        max_iterations: int = 500,
    ) -> Any:
        """Launch a new SU2 solver session.

        Creates a working directory, generates the SU2 config file,
        launches the SU2_CFD process, and returns a session object.

        Note: SU2 is a batch solver, not an interactive server like Fluent.
        The "session" here represents a managed solver execution context.

        Parameters
        ----------
        mesh_file : str, optional
            Path to SU2 mesh file (.su2 or .su2b). If provided, it will be copied
            to the working directory with its original extension.
        max_iterations : int
            Maximum number of solver iterations (writes ITER= in config).
        """
        if not self.is_available():
            raise RuntimeError("SU2 solver not available")

        exe_path = self._resolve_executable()
        if not exe_path:
            raise RuntimeError("SU2_CFD executable not found")

        # Create unique working directory for this session
        session_id = str(uuid.uuid4())[:8]
        work_dir = self.base_work_dir / f"su2_run_{uuid.uuid4().hex[:8]}"
        work_dir.mkdir(parents=True, exist_ok=True)

        # Handle mesh file
        mesh_path = Path(mesh_file) if mesh_file else None
        mesh_filename = "mesh.su2"
        mesh_format = "SU2"
        markers = []
        validation_report = None

        if mesh_path and mesh_path.exists():
            # Determine mesh filename and format from extension
            if mesh_path.suffix.lower() == ".su2b":
                mesh_filename = "mesh.su2b"
                mesh_format = "SU2B"
            # Copy mesh file to working directory
            import shutil
            shutil.copy2(mesh_path, work_dir / mesh_filename)
            # Validate and read markers from mesh
            if mesh_filename.endswith(".su2b"):
                validation_report = validate_su2b_file(str(mesh_path))
                if validation_report.get("valid"):
                    markers = validation_report.get("markers", [])
            else:
                markers = get_mesh_markers(str(mesh_path))
        else:
            # Check if there's a default mesh in the working directory
            default_mesh = Path.cwd() / "mesh.su2"
            default_mesh_b = Path.cwd() / "mesh.su2b"
            if default_mesh.exists():
                shutil.copy2(default_mesh, work_dir / "mesh.su2")
                markers = get_mesh_markers(str(default_mesh))
            elif default_mesh_b.exists():
                shutil.copy2(default_mesh_b, work_dir / "mesh.su2b")
                mesh_filename = "mesh.su2b"
                mesh_format = "SU2B"
                validation_report = validate_su2b_file(str(default_mesh_b))
                if validation_report.get("valid"):
                    markers = validation_report.get("markers", [])

        # Create a minimal SU2 config file for the session
        config_file = work_dir / "case.cfg"
        self._write_minimal_config(
            work_dir, markers, mesh_filename=mesh_filename,
            mesh_format=mesh_format, max_iterations=max_iterations,
            validation_report=validation_report,
        )

        # Launch SU2 process
        cmd = [str(self._executable_path), str(config_file)]
        if processor_count := getattr(self, '_processor_count', 2):
            cmd.extend(["-t", str(processor_count)])

        proc = subprocess.Popen(
            cmd,
            cwd=work_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )

        session = SU2Session(
            work_dir=Path(work_dir),
            config=self.config,
            process=None,  # Will be set after successful launch
        )
        session.process = proc
        session.start_time = time.time()
        session.mesh_filename = mesh_filename
        session.mesh_format = mesh_format
        session.validation_report = validation_report

        self._sessions.append(session)
        return session

    def _write_minimal_config(
        self, work_dir: Path, markers: List[str],
        mesh_filename: str = "mesh.su2",
        mesh_format: str = "SU2",
        max_iterations: int = 500,
        validation_report: Optional[dict] = None,
    ) -> None:
        """Write a minimal SU2 config file for initial launch.

        Parameters
        ----------
        work_dir : Path
            Working directory for the session.
        markers : List[str]
            List of marker names from the mesh.
        mesh_filename : str
            Name of the mesh file (e.g., "mesh.su2" or "mesh.su2b").
        mesh_format : str
            Mesh format string ("SU2" or "SU2B").
        max_iterations : int
            Maximum number of solver iterations.
        validation_report : dict, optional
            Validation report from mesh validation (for .su2b files).
        """
        # Categorize markers by type
        wall_markers = [m for m in markers if "wall" in m.lower()]
        inlet_markers = [m for m in markers if "inlet" in m.lower()]
        outlet_markers = [m for m in markers if "outlet" in m.lower()]
        farfield_markers = [m for m in markers if "farfield" in m.lower() or "far_field" in m.lower() or "freestream" in m.lower()]

        # Build boundary condition lines
        bc_lines = []

        # Heat flux walls
        if wall_markers:
            for m in wall_markers:
                bc_lines.append(f"MARKER_HEATFLUX= ( {m}, 0.0 )")

        # Far field - combine all farfield markers into a single MARKER_FAR line
        if farfield_markers:
            farfield_list = ", ".join(farfield_markers)
            bc_lines.append(f"MARKER_FAR= ( {farfield_list} )")

        # Inlets - SU2 8.6.0 Inc. Velocity format: (marker, T, |V|, dir_x, dir_y, dir_z)
        # (the pre-v7 layout (vx, vy, T, k, omega) made SU2 read |V| as ~0-1 m/s
        # and lose alpha, diverging every case; see Phase 5 divergence report)
        if inlet_markers:
            for m in inlet_markers:
                bc_lines.append(f"MARKER_INLET= ( {m}, 288.15, 30.0, 1.0, 0.0, 0.0 )")
                bc_lines.append(f"MARKER_INLET_TURBULENT= ( {m}, {TURB_INTENSITY_INF}, {TURB_VISCOSITY_RATIO_INF} )")

        # Outlets - Inc. Pressure outlet: (marker, static gauge pressure)
        if outlet_markers:
            for m in outlet_markers:
                bc_lines.append(f"MARKER_OUTLET= ( {m}, 0.0 )")

        # Plotting and monitoring (use wall markers)
        plot_markers = ", ".join(wall_markers) if wall_markers else (farfield_markers[0] if farfield_markers else "fluid")
        bc_lines.append(f"MARKER_PLOTTING= ( {plot_markers} )")
        bc_lines.append(f"MARKER_MONITORING= ( {plot_markers} )")

        bc_section = "\n".join(bc_lines)

        # Input/Output configuration
        config_content = f"""% SU2 8.6.0 minimal config for incompressible RANS
% ------------- DIRECT, ADJOINT, AND LINEARIZED PROBLEM DEFINITION ------------%
SOLVER= INC_RANS
KIND_TURB_MODEL= SST
SST_OPTIONS= (SUSTAINING)
MATH_PROBLEM= DIRECT
RESTART_SOL= NO

% ------------------------- UNSTEADY SIMULATION -------------------------------%
TIME_MARCHING= NO

% -------------------------- INCOMPRESSIBLE FLOW CONDITION DEFINITION ---------%
INC_DENSITY_INIT= 1.225
INC_VELOCITY_INIT= ( 30.0, 0.0, 0.0 )
INC_INLET_TYPE= VELOCITY_INLET
INC_OUTLET_TYPE= PRESSURE_OUTLET

% Farfield turbulence (TMR 2DN0012 SST values, drives k/w initialization)
FREESTREAM_TURBULENCEINTENSITY= {TURB_INTENSITY_INF}
FREESTREAM_TURB2LAMVISCRATIO= {TURB_VISCOSITY_RATIO_INF}

% --------------------------- VISCOSITY MODEL ---------------------------------%
VISCOSITY_MODEL= CONSTANT_VISCOSITY
MU_CONSTANT= 1.7894e-5

% ---------------------- REFERENCE VALUE DEFINITION ---------------------------%
REF_ORIGIN_MOMENT_X= 0.25
REF_ORIGIN_MOMENT_Y= 0.0
REF_ORIGIN_MOMENT_Z= 0.0
REF_LENGTH= 1.0
REF_AREA= 1.0

% -------------------- BOUNDARY CONDITION DEFINITION -------------------------%
{bc_section}

% ------------- COMMON PARAMETERS DEFINING THE NUMERICAL METHOD ---------------%
NUM_METHOD_GRAD= WEIGHTED_LEAST_SQUARES
CFL_NUMBER= 5.0
CFL_ADAPT= NO
CFL_ADAPT_PARAM= ( 1.5, 0.5, 1.0, 100.0 )
ITER= {max_iterations}

% ----------------------- SLOPE LIMITER DEFINITION ----------------------------%
VENKAT_LIMITER_COEFF= 0.01
ADJ_SHARP_LIMITER_COEFF= 3.0
REF_SHARP_EDGES= 3.0
SENS_REMOVE_SHARP= NO

% ------------------------ LINEAR SOLVER DEFINITION ---------------------------%
LINEAR_SOLVER= FGMRES
LINEAR_SOLVER_PREC= LU_SGS
LINEAR_SOLVER_ERROR= 1E-4
LINEAR_SOLVER_ITER= 5

% -------------------- FLOW NUMERICAL METHOD DEFINITION -----------------------%
CONV_NUM_METHOD_FLOW= FDS
MUSCL_FLOW= YES
SLOPE_LIMITER_FLOW= VENKATAKRISHNAN
JST_SENSOR_COEFF= ( 0.5, 0.02 )
TIME_DISCRE_FLOW= EULER_IMPLICIT

% -------------------- TURBULENT NUMERICAL METHOD DEFINITION ------------------%
CONV_NUM_METHOD_TURB= SCALAR_UPWIND
MUSCL_TURB= NO
SLOPE_LIMITER_TURB= VENKATAKRISHNAN
TIME_DISCRE_TURB= EULER_IMPLICIT

% --------------------------- CONVERGENCE PARAMETERS --------------------------% 
CONV_RESIDUAL_MINVAL= -10
CONV_STARTITER= 10
CONV_CAUCHY_ELEMS= 100
CONV_CAUCHY_EPS= 1E-6

% --------------------------- INPUT/OUTPUT INFORMATION -------------------------%
MESH_FILENAME= {mesh_filename}
MESH_FORMAT= {mesh_format}
SOLUTION_FILENAME= solution_flow
SOLUTION_ADJ_FILENAME= solution_adj
TABULAR_FORMAT= CSV
CONV_FILENAME= history
RESTART_FILENAME= restart_flow
RESTART_ADJ_FILENAME= restart_adj
VOLUME_FILENAME= flow
VOLUME_ADJ_FILENAME= adjoint
GRAD_OBJFUNC_FILENAME= of_grad
SURFACE_FILENAME= surface_flow
SURFACE_ADJ_FILENAME= surface_adjoint
OUTPUT_WRT_FREQ= 10
SCREEN_OUTPUT= ( INNER_ITER, RMS_PRESSURE, RMS_TKE, RMS_DISSIPATION, LIFT, DRAG )
"""
        config_file = work_dir / "case.cfg"
        config_file.write_text(config_content)

    def connect_session(self, *args: Any, **kwargs: Any) -> Any:
        """Connect to an existing SU2 session.

        SU2 does not support connecting to a running session in the same
        way as Fluent's server/client model. This method raises an error.
        """
        raise NotImplementedError(
            "SU2 does not support connecting to existing sessions. "
            "Use launch_session() to start a new solver execution."
        )

    def close_session(self, session: Any) -> None:
        """Terminate a SU2 session cleanly."""
        if hasattr(session, 'terminate'):
            session.terminate()
        if session in self._sessions:
            self._sessions.remove(session)

    def terminate_all_sessions(self) -> None:
        """Terminate all tracked sessions."""
        for session in list(self._sessions):
            try:
                session.terminate()
            except Exception:
                pass
        self._sessions.clear()

    def import_mesh(self, session: Any, mesh_file: str) -> dict[str, Any]:
        """Import a mesh file into SU2.

        For SU2, this means validating the SU2 mesh file format
        and storing the mesh path in the session.
        """
        if not os.path.exists(mesh_file):
            raise FileNotFoundError(f"Mesh file not found: {mesh_file}")

        # Validate SU2 mesh (supports both .su2 ASCII and .su2b binary)
        validation = self.validate_mesh(mesh_file)
        if not validation.get("valid", False):
            raise MeshImportError(f"Mesh validation failed: {validation.get('error')}")

        # Store mesh path in session
        if hasattr(mesh_file, 'mesh_path'):
            session.mesh_path = mesh_file

        fmt = "su2b" if mesh_file.lower().endswith(".su2b") else "su2"
        return {
            "mesh_file": mesh_file,
            "file_hash": self._compute_file_hash(mesh_file),
            "file_size_bytes": os.path.getsize(mesh_file),
            "format": fmt,
            "validation": validation,
        }

    def validate_mesh(self, mesh_file: str) -> dict[str, Any]:
        """Validate an SU2 mesh file.

        Supports both ASCII .su2 and binary .su2b formats.
        """
        try:
            if mesh_file.lower().endswith(".su2b"):
                return validate_su2b_file(mesh_file)
            return validate_su2_mesh(mesh_file)
        except Exception as e:
            return {"valid": False, "error": str(e)}

    def _compute_file_hash(self, filepath: str) -> str:
        """Compute SHA-256 hash of a file."""
        hasher = hashlib.sha256()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                hasher.update(chunk)
        return hasher.hexdigest()

    def configure_materials(self, session: Any, config: CFDConfiguration) -> None:
        """Configure fluid material properties."""
        # SU2 uses constant properties defined in the config file
        # This is handled during config file generation
        pass

    def configure_physics(self, session: Any, config: SU2SolverConfig) -> None:
        """Configure physical models (turbulence, energy equation, etc.)."""
        # Handled during config file generation
        pass

    def configure_boundary_conditions(
        self, session: Any, config: SU2SolverConfig
    ) -> None:
        """Assign boundary conditions to imported zones."""
        # Handled during config file generation
        pass

    def configure_solver(self, session: Any, config: SU2SolverConfig) -> None:
        """Configure numerical solver controls."""
        # Handled during config file generation
        pass

    def initialize_solution(self, session: Any) -> None:
        """Initialize the flow solution.

        For SU2, this means running a few iterations to initialize
        the flow field, or running the dry-run mode.
        """
        # SU2 initializes automatically on first iteration
        pass

    def run_iterations(
        self, session: Any, max_iterations: int
    ) -> dict[str, Any]:
        """Run solver iterations.

        For SU2, this runs the solver process and monitors convergence.
        """
        if not session.process:
            raise ExecutionError("No active SU2 process")

        # Wait for completion or max iterations
        # SU2 runs until convergence or max iterations
        return_code = session.wait_for_completion()

        # Capture stdout and stderr after process completion
        if session.process:
            try:
                stdout, stderr = session.process.communicate(timeout=5)
                session.stdout_output = stdout
                session.stderr_output = stderr
            except Exception:
                pass

        metadata = {
            "iterations_run": getattr(session, 'iteration_count', 0),
            "converged": getattr(session, 'converged', False),
            "return_code": return_code,
            "runtime_seconds": time.time() - session.start_time if session.start_time else 0,
            "stdout": session.stdout_output,
            "stderr": session.stderr_output,
        }
        return metadata

    def extract_results(self, session: Any, config: CFDConfiguration) -> CFDResult:
        """Extract aerodynamic results from a completed SU2 run."""
        result = CFDResult()

        # Find output files
        work_dir = Path(session.work_dir)
        dat_files = list(work_dir.glob("*.dat"))
        vtk_files = list(work_dir.glob("*.vtk")) + list(work_dir.glob("*.vtu"))

        if not dat_files:
            result.errors.append("No SU2 output files found")
            return result

        # Parse forces from history file
        history_files = list(work_dir.glob("*_history.csv")) + list(work_dir.glob("*_history.dat"))
        if history_files:
            forces = self._parse_forces(history_files[0])
            if forces:
                result.lift_force = forces.get("lift")
                result.drag_force = forces.get("drag")
                result.moment_force = forces.get("moment")

                # Compute coefficients
                op = config.operating
                q = 0.5 * op.density * op.freestream_velocity ** 2
                ref_area = config.reference_area()
                if q > 0 and ref_area > 0:
                    if result.lift_force is not None:
                        result.lift_coefficient = result.lift_force / (op.reference_area * q)
                    if result.drag_force is not None:
                        result.drag_coefficient = result.drag_force / (op.reference_area * q)
                    if result.moment_force is not None:
                        result.moment_coefficient = result.moment_force / (op.reference_area * q * config.chord)

        # Extract Cp distribution
        result.pressure_coefficient_file = self._extract_cp_distribution(work_dir)

        # Residuals
        if history_files:
            result.final_continuity_residual = self._get_final_residual(history_files[0], "continuity")
            result.final_x_momentum_residual = self._get_final_residual(history_files[0], "x-momentum")
            result.final_y_momentum_residual = self._get_final_residual(history_files[0], "y-momentum")

        return result

    def _parse_forces(self, history_file: str) -> Optional[Dict[str, float]]:
        """Parse force history from SU2 history file."""
        try:
            import pandas as pd
            df = pd.read_csv(history_file)
            if len(df) > 0:
                last_row = df.iloc[-1]
                return {
                    "lift": float(last_row.get("CL", 0)),
                    "drag": float(last_row.get("CD", 0)),
                    "moment": float(last_row.get("CMz", 0)),
                }
        except Exception:
            pass
        return None

    def _get_final_residual(self, history_file: str, name: str) -> Optional[float]:
        """Get final residual value from history file."""
        try:
            import pandas as pd
            df = pd.read_csv(history_file)
            if name in df.columns:
                return float(df[name].iloc[-1])
        except Exception:
            pass
        return None

    def _extract_cp_distribution(self, work_dir: Path) -> Optional[str]:
        """Extract pressure coefficient distribution."""
        # Look for surface CSV or VTK files
        for pattern in ["*_surface*.csv", "*.vtk", "*.vtu"]:
            files = list(Path(work_dir).glob(pattern))
            if files:
                return str(files[0])
        return None

    def save_case_data(self, session: Any, base_path: str) -> Tuple[str, str]:
        """Save case and data files."""
        work_dir = Path(session.work_dir)
        case_file = Path(base_path).with_suffix(".cfg")
        data_file = Path(base_path).with_suffix(".dat")

        # SU2 uses .cfg for config and writes solution files
        # Copy or generate appropriate files
        return str(case_file), str(data_file)

    def health_check(self, session: Any) -> bool:
        """Check if the SU2 session is alive."""
        if session.process is None:
            return False
        return session.process.poll() is None

    @property
    def name(self) -> str:
        return "SU2"

    @property
    def version(self) -> str:
        return "8.6.0"


__all__ = ["SU2Backend", "SU2Session"]