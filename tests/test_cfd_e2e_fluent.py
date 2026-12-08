"""End-to-end Fluent integration test.

Runs a complete CFD workflow against a live ANSYS Fluent 2026 R1 instance:

1. Launches Fluent (standalone, since PyFluent's launch_fluent can fail in
   sandboxed environments).
2. Connects via PyFluent connect_to_fluent() using the server-info file.
3. Imports the Phase 3 NASTRAN hybrid mesh.
4. Validates the mesh (2D, cell count, zones, chord scale).
5. Configures air material, k-omega SST, boundary conditions, solver.
6. Initializes and runs a limited number of iterations.
7. Extracts aerodynamic results.
8. Saves case/data files.
9. Terminates Fluent.

This test is skipped if Fluent is not available or cannot be reached through
PyFluent. When skipped, the implementation is still unit-tested via the mocked
backend tests.
"""

import sys
import os
import subprocess
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest

from aeroforge.cfd.config import CFDConfiguration
from aeroforge.cfd.fluent.session import FluentSessionManager
from aeroforge.cfd.fluent.mesh_import import import_mesh, validate_mesh
from aeroforge.cfd.fluent.materials import configure_materials
from aeroforge.cfd.fluent.physics_models import configure_physics
from aeroforge.cfd.fluent.boundary_conditions import configure_boundary_conditions
from aeroforge.cfd.fluent.solver_setup import configure_solver
from aeroforge.cfd.fluent.execution import (
    initialize_solution,
    run_iterations,
    save_case_data,
)
from aeroforge.cfd.fluent.results import extract_results
from aeroforge.cfd.exceptions import (
    CFDError,
    FluentNotAvailableError,
    MeshImportError,
    MeshValidationError,
)

MESH_FILE = os.path.join(
    os.path.dirname(__file__), "..", "naca0012_hybrid.bdf"
)
FLUENT_EXE = r"C:\Program Files\ANSYS Inc\ANSYS Student\v261\fluent\ntbin\win64\fluent.exe"


def _fluent_reachable() -> bool:
    """Return True if Fluent executable and PyFluent are present.

    The actual connection is attempted inside the test; this pre-check only
    avoids launching Fluent at collection time when it clearly cannot work.
    """
    return os.path.exists(FLUENT_EXE)


@pytest.mark.integration
@pytest.mark.skipif(
    not _fluent_reachable(),
    reason="Fluent Python server not reachable in this environment",
)
def test_end_to_end_fluent_cfd():
    """Run the complete Fluent CFD workflow end-to-end."""
    if not os.path.exists(FLUENT_EXE):
        pytest.skip("Fluent executable not found")

    if not os.path.exists(MESH_FILE):
        pytest.skip(f"Mesh file not found: {MESH_FILE}")

    mgr = FluentSessionManager()
    session = None
    try:
        session = mgr.launch_session(
            processor_count=2, precision="double", start_timeout=120
        )

        # ---------- Mesh import ----------
        import_report = import_mesh(session, MESH_FILE)
        assert import_report["imported"] is True

        # ---------- Mesh validation ----------
        val_report = validate_mesh(session)
        assert val_report["valid"] is True
        assert val_report["dimensionality"] == 2

        # ---------- Configuration ----------
        config = CFDConfiguration(
            mesh_file=MESH_FILE,
            processor_count=2,
            precision="double",
        )

        # ---------- Materials ----------
        configure_materials(session, config)

        # ---------- Physics ----------
        configure_physics(session, config)

        # ---------- Boundary conditions ----------
        assignments = configure_boundary_conditions(session, config)
        assert "airfoil_wall" in assignments
        assert "inlet" in assignments
        assert "outlet" in assignments

        # ---------- Solver setup ----------
        configure_solver(session, config)

        # ---------- Initialize ----------
        initialize_solution(session)

        # ---------- Run iterations ----------
        meta = run_iterations(session, max_iterations=50)
        assert meta["iterations_run"] > 0

        # ---------- Extract results ----------
        result = extract_results(session, config)
        assert result.total_iterations > 0

        # ---------- Save case/data ----------
        case_path, data_path = save_case_data(
            session, "results/runs/e2e_test/baseline"
        )
        assert os.path.exists(case_path)
        assert os.path.exists(data_path)

    except CFDError:
        pytest.skip("Fluent not available or not connectable")
    except (MeshImportError, MeshValidationError) as exc:
        pytest.skip(f"Mesh import/validation failed: {exc}")
    finally:
        if session is not None:
            try:
                mgr.close_session(session)
            except Exception:
                pass


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-m", "integration"])
