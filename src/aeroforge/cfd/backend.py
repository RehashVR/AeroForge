"""Solver backend interface.

Defines the abstract :class:`CFDBackend` that all CFD solver backends must
implement. Keeps Fluent-specific functionality isolated from the rest of
AeroForge.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional

from aeroforge.cfd.config import CFDConfiguration
from aeroforge.cfd.exceptions import CFDError
from aeroforge.cfd.models import CFDResult, RunState


class CFDBackend(ABC):
    """Abstract interface for a CFD solver backend.

    Concrete backends (e.g. Fluent) implement session lifecycle, mesh import,
    solver configuration, execution, monitoring, and result extraction.
    """

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if the backend solver is installed and detectable."""

    @abstractmethod
    def launch_session(
        self,
        processor_count: int = 2,
        precision: str = "double",
        start_timeout: int = 120,
    ) -> Any:
        """Launch a new solver session and return the session object."""

    @abstractmethod
    def connect_session(self, *args: Any, **kwargs: Any) -> Any:
        """Connect to an already-running solver session."""

    @abstractmethod
    def close_session(self, session: Any) -> None:
        """Terminate a solver session cleanly."""

    @abstractmethod
    def import_mesh(self, session: Any, mesh_file: str) -> None:
        """Import a mesh file into the solver session."""

    @abstractmethod
    def validate_mesh(self, session: Any) -> dict[str, Any]:
        """Validate the imported mesh and return a validation report."""

    @abstractmethod
    def configure_materials(self, session: Any, config: CFDConfiguration) -> None:
        """Configure fluid material properties in the solver."""

    @abstractmethod
    def configure_physics(self, session: Any, config: CFDConfiguration) -> None:
        """Configure physical and turbulence models."""

    @abstractmethod
    def configure_boundary_conditions(
        self, session: Any, config: CFDConfiguration
    ) -> None:
        """Assign boundary conditions to imported zones."""

    @abstractmethod
    def configure_solver(self, session: Any, config: CFDConfiguration) -> None:
        """Configure numerical solver controls."""

    @abstractmethod
    def initialize_solution(self, session: Any) -> None:
        """Initialize the flow solution."""

    @abstractmethod
    def run_iterations(
        self, session: Any, max_iterations: int
    ) -> dict[str, Any]:
        """Run solver iterations and return execution metadata."""

    @abstractmethod
    def extract_results(self, session: Any, config: CFDConfiguration) -> CFDResult:
        """Extract aerodynamic results from the solver."""

    @abstractmethod
    def save_case_data(self, session: Any, base_path: str) -> tuple[str, str]:
        """Save case and data files. Returns (case_path, data_path)."""

    @abstractmethod
    def health_check(self, session: Any) -> bool:
        """Return True if the solver session is alive and responsive."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable backend name."""

    @property
    @abstractmethod
    def version(self) -> str:
        """Backend solver version string."""


__all__ = ["CFDBackend"]
