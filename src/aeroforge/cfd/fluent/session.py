"""Fluent session lifecycle management.

Provides :class:`FluentSessionManager` which handles launching, connecting,
health-checking, and cleanly terminating Fluent sessions via PyFluent.

The manager supports two strategies:

1. :meth:`launch_session` — use PyFluent's ``launch_fluent`` to spawn Fluent.
   This is the preferred path when the environment allows subprocess creation.

2. :meth:`connect_to_existing` — connect to a Fluent instance already running
   (e.g. launched manually or by another process). This is the fallback when
   subprocess creation is restricted (e.g. certain sandboxed environments).

Every session started by this manager is tracked and can be terminated via
:meth:`terminate_all_sessions`. Sessions owned by other applications are
never terminated.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import time
import os
import warnings
from typing import Any, Optional

from aeroforge.cfd.exceptions import (
    FluentLaunchError,
    FluentNotAvailableError,
    SessionCleanupError,
)

# PyFluent is an optional dependency.  Import it lazily so that
# ``import aeroforge.cfd.fluent.session`` works without PyFluent installed.
_pyfluent: Optional[Any] = None
_FluentVersion: Optional[Any] = None
_Dimension: Optional[Any] = None
_Precision: Optional[Any] = None
_UIMode: Optional[Any] = None
_connect_to_fluent: Optional[Any] = None
_launch_fluent: Optional[Any] = None
_solver: Optional[Any] = None
_PyFluentDeprecationWarning: Optional[Any] = None


def _import_pyfluent():
    """Lazily import PyFluent symbols.  Returns True if available."""
    global _pyfluent, _FluentVersion, _Dimension, _Precision, _UIMode
    global _connect_to_fluent, _launch_fluent, _solver, _PyFluentDeprecationWarning

    if _pyfluent is not None:
        return _pyfluent is not None  # Already attempted

    try:
        import ansys.fluent.core as _pyfluent_mod
        from ansys.fluent.core import (
            FluentVersion as _FluentVersion_mod,
            Dimension as _Dimension_mod,
            Precision as _Precision_mod,
            UIMode as _UIMode_mod,
            connect_to_fluent as _connect_to_fluent_mod,
            launch_fluent as _launch_fluent_mod,
        )
        try:
            from ansys.fluent.core.solver import Solver as _solver_mod  # noqa: N813
        except Exception:
            _solver_mod = None
        try:
            from ansys.fluent.core.exceptions import PyFluentDeprecationWarning as _pyfluent_deprecation_warning_mod  # type: ignore  # noqa: N813
        except ImportError:
            _pyfluent_deprecation_warning_mod = None

        _pyfluent = _pyfluent_mod
        _FluentVersion = _FluentVersion_mod
        _Dimension = _Dimension_mod
        _Precision = _Precision_mod
        _UIMode = _UIMode_mod
        _connect_to_fluent = _connect_to_fluent_mod
        _launch_fluent = _launch_fluent_mod
        _solver = _solver_mod
        _PyFluentDeprecationWarning = _pyfluent_deprecation_warning_mod

        # Suppress PyFluent deprecation warnings when available.
        if _PyFluentDeprecationWarning is not None:
            warnings.filterwarnings("ignore", category=_PyFluentDeprecationWarning)
        return True
    except ImportError:
        _pyfluent = None
        return False


# Locate the Fluent 2026 R1 executable.
FLUENT_EXE = r"C:\Program Files\ANSYS Inc\ANSYS Student\v261\fluent\ntbin\win64\fluent.exe"


class FluentSessionManager:
    """Manage the lifecycle of ANSYS Fluent sessions via PyFluent.

    Parameters
    ----------
    processor_count : int
        Number of processors to request (Student license: max 4).
    precision : str
        ``"single"`` or ``"double"``.
    start_timeout : int
        Timeout in seconds for Fluent launch.
    """

    def __init__(
        self,
        processor_count: int = 2,
        precision: str = "double",
        start_timeout: int = 120,
    ) -> None:
        self.processor_count = processor_count
        self.precision = precision
        self.start_timeout = start_timeout
        self._sessions: list[Any] = []
        self._fluent_version: Optional[str] = None

    # ------------------------------------------------------------------
    # Availability detection
    # ------------------------------------------------------------------

    def is_available(self) -> bool:
        """Return True if PyFluent and Fluent are importable/detectable."""
        return _import_pyfluent()

    @property
    def name(self) -> str:
        return "ANSYS Fluent"

    @property
    def version(self) -> str:
        if self._fluent_version is not None:
            return self._fluent_version
        if _import_pyfluent() and _pyfluent is not None:
            vi = getattr(_pyfluent, "version_info", None)
            if vi is not None:
                return str(vi)
        return "unknown"

    # ------------------------------------------------------------------
    # Launch
    # ------------------------------------------------------------------

    def launch_session(
        self,
        processor_count: Optional[int] = None,
        precision: Optional[str] = None,
        start_timeout: Optional[int] = None,
    ) -> Any:
        """Launch a new Fluent session via PyFluent.

        Parameters
        ----------
        processor_count, precision, start_timeout
            Override the instance-level defaults if provided.

        Returns
        -------
        Any
            The PyFluent solver session object.

        Raises
        ------
        FluentLaunchError
            If Fluent cannot be launched.
        """
        pc = processor_count or self.processor_count
        prec = precision or self.precision
        timeout = start_timeout or self.start_timeout

        if not self.is_available():
            raise FluentNotAvailableError(
                "PyFluent / ANSYS Fluent is not installed or not importable"
            )

        # The configured Fluent executable path is Windows-only
        # (C:\Program Files\ANSYS Inc\...).  Direct subprocess launch is not
        # supported on other platforms — fail early with a clear message
        # instead of letting subprocess.Popen raise a cryptic FileNotFoundError.
        if sys.platform != "win32":
            raise FluentLaunchError(
                "Direct Fluent subprocess launch is only supported on Windows. "
                "Configured executable: " + FLUENT_EXE
            )

        try:
            session = self._launch_via_from_install(
                pc, prec, timeout
            )
        except Exception as exc_install:
            # Fall back to direct subprocess + server-info file launch.
            try:
                session = self._launch_via_sifile(
                    pc, prec, timeout
                )
            except Exception as exc_sifile:
                raise FluentLaunchError(
                    "Failed to launch Fluent via Solver.from_install() "
                    f"({exc_install}) and via server-info file "
                    f"({exc_sifile})"
                ) from exc_sifile

        self._sessions.append(session)
        try:
            self._fluent_version = self._detect_version(session)
        except Exception:
            self._fluent_version = "unknown"

        return session

    # ------------------------------------------------------------------
    # Internal: launch Fluent via Solver.from_install() (preferred)
    # ------------------------------------------------------------------

    def _launch_via_from_install(
        self, processor_count: int, precision: str, timeout: int
    ) -> Any:
        """Launch Fluent using PyFluent's ``Solver.from_install()``.

        This is the recommended modern interface for launching a locally
        installed Fluent release. It selects Fluent 2026 R1 explicitly,
        requests 2D dimensionality, double precision, and solver mode.

        Returns the connected PyFluent solver session.
        """
        if not _import_pyfluent() or _solver is None:
            raise FluentLaunchError(
                "ansys.fluent.core.solver.Solver is not importable"
            )

        assert _UIMode is not None
        assert _Precision is not None
        assert _Dimension is not None
        assert _solver is not None
        assert _FluentVersion is not None

        ui_mode_value = _UIMode.NO_GUI_OR_GRAPHICS
        precision_value = _Precision.DOUBLE if precision == "double" else _Precision.SINGLE
        dimension_value = _Dimension.TWO

        session = _solver.from_install(
            product_version=_FluentVersion.v261,
            dimension=dimension_value,
            precision=precision_value,
            processor_count=processor_count,
            mode="solver",
            ui_mode=ui_mode_value,
            graphics_driver=None,
            start_timeout=timeout,
            py=True,
            cleanup_on_exit=False,
            start_transcript=True,
            cwd=os.getcwd(),
            fluent_path=FLUENT_EXE,
        )

        # from_install may return a session or a (session, info) tuple.
        if isinstance(session, tuple):
            session = session[0]

        return session

    # ------------------------------------------------------------------
    # Internal: launch Fluent via subprocess + sifile
    # ------------------------------------------------------------------

    def _launch_via_sifile(
        self, processor_count: int, precision: str, timeout: int
    ) -> Any:
        """Launch Fluent directly via subprocess and connect via sifile.

        This bypasses PyFluent's ``launch_fluent`` launcher, which can fail
        in sandboxed environments where subprocess creation is restricted.
        Instead we:

        1. Create a temporary server-info file path.
        2. Launch ``fluent.exe 2ddp -py -sifile=<path> ...`` directly.
        3. Wait for the sifile to be written by Fluent.
        4. Parse ip:port:password and call ``connect_to_fluent``.

        Returns the connected PyFluent solver session.
        """
        if not _import_pyfluent():
            raise FluentLaunchError(
                "ansys.fluent.core.connect_to_fluent is not importable"
            )

        assert _connect_to_fluent is not None

        # Create a temporary server-info file. mkstemp returns (fd, path);
        # close the fd immediately — Fluent will open the path itself.
        _fd, sifile_path = tempfile.mkstemp(suffix=".txt", prefix="fluent_sifile_")
        os.close(_fd)
        sifile = os.path.abspath(sifile_path)

        # Build the Fluent command line.
        precision_flag = "2ddp" if precision == "double" else "2dp"
        cmd = [
            FLUENT_EXE,
            precision_flag,
            "-py",
            f"-t{processor_count}",
            "-g",
            "-driver",
            "null",
            "-sifile=" + sifile,
            "-command",
            "(set-session-idle-timeout 300)",
        ]

        # CREATE_NEW_PROCESS_GROUP is Windows-only; use getattr so Linux
        # type checking doesn't fail on the missing attribute.
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
        )

        # Wait for the sifile to appear (Fluent writes it on startup).
        sifile_content = None
        deadline = time.time() + timeout
        while time.time() < deadline:
            if os.path.exists(sifile):
                try:
                    with open(sifile, "r") as f:
                        sifile_content = f.read().strip()
                    break
                except Exception:
                    pass
            if proc.poll() is not None:
                # Fluent exited before writing the sifile.
                break
            time.sleep(2)

        if sifile_content is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except Exception:
                proc.kill()
            raise FluentLaunchError(
                "Fluent did not write a server-info file within the timeout"
            )

        # Parse "ip:port\npassword" from the sifile.
        lines = [ln.strip() for ln in sifile_content.splitlines() if ln.strip()]
        if len(lines) < 2:
            raise FluentLaunchError(
                f"Malformed server-info file: {sifile_content!r}"
            )
        ip_port = lines[0]
        password = lines[1]
        if ":" not in ip_port:
            raise FluentLaunchError(
                f"Malformed ip:port in server-info: {ip_port!r}"
            )
        ip, port_str = ip_port.split(":", 1)
        port = int(port_str)

        # Connect via PyFluent.
        session = _connect_to_fluent(ip=ip, port=port, password=password)

        # Store the process so we can terminate it on close.
        session._fluent_proc = proc  # type: ignore[attr-defined]
        session._sifile = sifile  # type: ignore[attr-defined]

        return session

    # ------------------------------------------------------------------
    # Connect to existing
    # ------------------------------------------------------------------

    def connect_to_existing(self, port: Optional[int] = None) -> Any:
        """Connect to an already-running Fluent session.

        Uses PyFluent's ``connect_to_fluent``. Falls back to launching a new
        session if no connectable instance is found.

        Parameters
        ----------
        port : int, optional
            Port to connect to. If None, PyFluent auto-detects.

        Returns
        -------
        Any
            The PyFluent solver session object.
        """
        if not self.is_available():
            raise FluentNotAvailableError(
                "PyFluent / ANSYS Fluent is not installed or not importable"
            )

        assert _connect_to_fluent is not None

        try:
            if port is not None:
                session = _connect_to_fluent(port=port)
            else:
                session = _connect_to_fluent()
        except Exception as _exc:
            # Fall back to launching a new session
            return self.launch_session()

        self._sessions.append(session)
        try:
            self._fluent_version = self._detect_version(session)
        except Exception:
            self._fluent_version = "unknown"

        return session

    # ------------------------------------------------------------------
    # Health check
    # ------------------------------------------------------------------

    def health_check(self, session: Any) -> bool:
        """Return True if the session is alive and responsive."""
        try:
            # Accessing a lightweight setting probes the session
            _ = session.setup.general
            return True
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Termination
    # ------------------------------------------------------------------

    def close_session(self, session: Any) -> None:
        """Terminate a single Fluent session cleanly.

        Only sessions started or adopted by this manager are terminated.
        Sessions owned by other applications are left untouched.
        """
        proc = getattr(session, "_fluent_proc", None)
        sifile = getattr(session, "_sifile", None)
        try:
            session.exit()
        except Exception as exc:
            raise SessionCleanupError(
                f"Failed to terminate Fluent session: {exc}"
            ) from exc
        finally:
            # Terminate the underlying Fluent process if we launched it.
            if proc is not None:
                try:
                    proc.terminate()
                    proc.wait(timeout=10)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            # Clean up the temp sifile.
            if sifile and os.path.exists(sifile):
                try:
                    os.remove(sifile)
                except Exception:
                    pass
            if session in self._sessions:
                self._sessions.remove(session)

    def terminate_all_sessions(self) -> None:
        """Terminate all sessions tracked by this manager."""
        for session in list(self._sessions):
            try:
                session.exit()
            except Exception:
                pass
        self._sessions.clear()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _detect_version(self, session: Any) -> str:
        """Attempt to detect the Fluent release version."""
        try:
            ver = session.setup.general.settings["solver-version"]
            state = ver.get_state() if hasattr(ver, "get_state") else ver
            return str(state)
        except Exception:
            try:
                return session.setup.general.settings["solver-version"]
            except Exception:
                return "unknown"

    def __enter__(self) -> "FluentSessionManager":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.terminate_all_sessions()


__all__ = ["FluentSessionManager"]
