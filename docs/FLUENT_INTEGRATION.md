# Fluent Integration

## Overview

This document describes the integration of AeroForge with ANSYS Fluent 2026 R1
via PyFluent (`ansys.fluent.core` v0.45.0).

## Fluent Installation Audit

The development environment was audited before implementation:

| Item | Value |
|------|-------|
| OS | Windows 11 |
| Python | 3.12.10 |
| PyFluent (`ansys-fluent-core`) | 0.45.0 |
| `ansys-api-fluent` | 0.7.0 |
| ANSYS installation | `C:\Program Files\ANSYS Inc\ANSYS Student\v261` |
| Fluent executable | `...\fluent\ntbin\win64\fluent.exe` |
| Fluent release | 2026 R1 (build 10262, Feb 2 2026) |
| License | ANSYS Student (4-way parallel, 2 cores) |
| PyFluent import | OK |

## Session Management

`FluentSessionManager` (`cfd/fluent/session.py`) manages Fluent session
lifecycle:

1. **Launch** — launches `fluent.exe 2ddp -py -t<N> -g -driver null
   -sifile=<file>` directly via subprocess, then connects via
   `connect_to_fluent(ip, port, password)` parsed from the server-info file.
   This bypasses PyFluent's `launch_fluent` launcher, which can fail in
   sandboxed environments.
2. **Connect to existing** — connects to an already-running Fluent instance.
3. **Health check** — probes `session.setup.general` to confirm responsiveness.
4. **Termination** — calls `session.exit()` and terminates the underlying
   process; temp server-info files are removed.

Sessions launched by the manager are tracked and terminated on close. Sessions
owned by other applications are never terminated.

## Double Precision & 2D

All sessions use double precision (`2ddp`) and 2D dimensionality
(`session.setup.general.dimensionality = 2`).

## Mesh Import

The Phase 3 NASTRAN bulk-data (`.bdf`) export is the primary interchange
format. `import_mesh()` imports the file into Fluent via
`session.tui.file.import_.nastran_mesh()`. The file's SHA-256 hash is verified
before import when an expected hash is supplied.

`validate_mesh()` confirms:
- Dimensionality is 2D
- Cell zones and boundary zones are present
- Mesh check passes

## Environment Limitation

In the current OpenCode sandbox, Fluent launches successfully but its Python
gRPC server refuses connections (`Connection refused, 10061`). This prevents
PyFluent from controlling a live Fluent session. The implementation uses the
correct PyFluent API; live execution requires an environment where Fluent's
Python server accepts connections.
