# MCP Server Guide

AeroForge provides an MCP (Model Context Protocol) server for AI agent integration.

## Overview

The MCP server exposes 14 tools for aerodynamic engineering workflows:
- Project status and configuration
- Airfoil geometry generation and validation
- Mesh generation and validation
- CFD case preparation, execution, and results
- Convergence assessment
- Optimization study inspection

## Installation

```bash
# AeroForge includes MCP server
pip install -e .

# Or with MCP extras
pip install "aeroforge[mcp]"
```

## Running the Server

```bash
# Start stdio server (for OpenCode, etc.)
aeroforge-mcp

# Or directly
python -m aeroforge.mcp.server
```

## Client Configuration

### OpenCode

Add to OpenCode configuration:

```json
{
  "mcpServers": {
    "aeroforge": {
      "command": "aeroforge-mcp",
      "args": []
    }
  }
}
```

### Other MCP Clients

```json
{
  "mcpServers": {
    "aeroforge": {
      "command": "python",
      "args": ["-m", "aeroforge.mcp.server"]
    }
  }
}
```

## Available Tools

### Project Status
```json
{
  "name": "aeroforge_project_status",
  "description": "Get project configuration, solver versions, execution policy"
}
```

### Geometry
```json
{
  "name": "aeroforge_generate_airfoil",
  "description": "Generate NACA 4-digit airfoil (family, designation, points, chord, spacing)"
}
```

```json
{
  "name": "aeroforge_validate_geometry",
  "description": "Validate geometry (self-intersection, chord, thickness, camber, LE/TE, curvature)"
}
```

### Meshing
```json
{
  "name": "aeroforge_generate_mesh",
  "description": "Generate Gmsh mesh (geometry, profile, spacing, domain, BL config)"
}
```

```json
{
  "name": "aeroforge_validate_mesh",
  "description": "Validate mesh (topology, quality, boundary markers, BL, wall distance)"
}
```

### CFD
```json
{
  "name": "aeroforge_prepare_cfd_case",
  "description": "Prepare case directory (geometry, mesh, solver config, reference conditions)"
}
```

```json
{
  "name": "aeroforge_run_cfd_case",
  "description": "Run CFD (requires explicit execution authorization)"
}
```

```json
{
  "name": "aeroforge_get_cfd_status",
  "description": "Get execution status"
}
```

```json
{
  "name": "aeroforge_get_cfd_results",
  "description": "Retrieve CL, CD, CM, L/D, Cp, Cf, y+, residuals"
}
```

```json
{
  "name": "aeroforge_assess_convergence",
  "description": "Deterministic convergence assessment"
}
```

### Optimization
```json
{
  "name": "aeroforge_get_optimization_status",
  "description": "Study status, budget, completed evals"
}
```

```json
{
  "name": "aeroforge_inspect_candidate",
  "description": "Detailed candidate inspection"
}
```

```json
{
  "name": "aeroforge_compare_candidates",
  "description": "Compare candidates (sorts feasible by CD)"
}
```

### Reporting
```json
{
  "name": "aeroforge_generate_report",
  "description": "Generate engineering reports (cfd_execution, optimization, etc.)"
}
```

## Example Workflow

```python
# 1. Check project status
status = aeroforge_project_status()

# 2. Generate NACA 0012 airfoil
airfoil = aeroforge_generate_airfoil(
    designation="0012",
    n_points=201,
    spacing="cosine",
    chord=1.0
)

# 3. Validate geometry
geo_report = aeroforge_validate_geometry(airfoil.coordinates)

# 4. Generate mesh
mesh = aeroforge_generate_mesh(
    geometry=airfoil.coordinates,
    spacing_profile="cosine",
    domain={"farfield_radius": 50.0},
    bl_config={"first_cell_height": 1e-5, "growth_rate": 1.2, "n_layers": 30}
)

# 5. Validate mesh
mesh_report = aeroforge_validate_mesh(mesh)

# 6. Prepare CFD case
case = aeroforge_prepare_cfd_case(
    geometry=airfoil.coordinates,
    mesh=mesh,
    reynolds=2.05e6,
    mach=0.088,
    alpha_deg=2.0,
    max_iter=800
)

# 7. Run CFD (requires server with --cfd-enabled)
run = aeroforge_run_cfd_case(case_dir=case.case_dir)

# 8. Get results
results = aeroforge_get_cfd_results(case_dir=case.case_dir)

# 9. Assess convergence
conv = aeroforge_assess_convergence(case_dir=case.case_dir)
```

## Execution Policy

**CFD execution is DISABLED by default.** To enable:

```bash
# Start server with CFD enabled
aeroforge-mcp --cfd-enabled

# Or set environment
export AEROFORGE_CFD_ENABLED=1
aeroforge-mcp
```

Limits:
- Maximum iterations: 800
- Maximum runtime: 7200 seconds
- Maximum concurrent CFD: 1
- Maximum mesh elements: 500,000

## Security Constraints

- All file operations restricted to: `runs/`, `optimization_runs/`, `reports/`, `phase5_visualizations/`
- Path traversal prevented
- Arbitrary shell/Python execution NOT exposed
- CFD execution requires explicit authorization
- SU2 executable path is fixed and validated
- No external network access
- Credentials redacted from logs

## Error Handling

Tools return structured responses:

```json
{
  "success": true,
  "data": { ... },
  "error": null
}
```

On error:
```json
{
  "success": false,
  "data": null,
  "error": "Descriptive error message"
}
```

## Debugging

```bash
# Run server with debug output
AEROFORGE_DEBUG=1 aeroforge-mcp

# Check server logs
# (stderr output from stdio transport)
```

## Integration with OpenCode

```yaml
# .opencode/mcp.yaml
servers:
  aeroforge:
    command: aeroforge-mcp
    args: ["--cfd-enabled"]  # Enable CFD if needed
```

Then in OpenCode:
```
/mcp aeroforge aeroforge_project_status
/mcp aeroforge aeroforge_generate_airfoil designation="0012" n_points=201
```

## Troubleshooting

### Server won't start
```bash
# Check Python path
which python
python -m aeroforge.mcp.server
```

### Tool calls fail
- Check server is running
- Verify MCP client configuration
- Check stderr for error messages

### CFD tools return "execution disabled"
- Start server with `--cfd-enabled` flag
- Or set `AEROFORGE_CFD_ENABLED=1`

### SU2 not found
- Ensure `SU2_CFD.exe` is in PATH
- Verify version: `SU2_CFD --version` should show `8.6.0`

### Gmsh not found
- Ensure `gmsh` is in PATH
- Verify: `gmsh --version` should show `4.15.2+`