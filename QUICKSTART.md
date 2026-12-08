# Quickstart Guide

Get AeroForge running in 5 minutes.

## Prerequisites

- Python 3.12+
- Gmsh 4.15.2+ (`pip install gmsh>=4.15.2`)
- SU2 8.6.0 (`SU2_CFD.exe` in PATH)

```bash
# Verify prerequisites
python --version        # 3.12+
python -c "import gmsh; print(gmsh.__version__)"  # 4.15+
SU2_CFD --version       # 8.6.0
```

## Installation

```bash
# Create virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# Install AeroForge
pip install -e .

# Or from wheel (when published)
pip install aeroforge==1.0.0
```

## First Analysis: NACA 0012 at Re=2.05M, M=0.088, α=2°

### 1. Generate Airfoil

```python
from aeroforge.geometry.naca4 import naca4_coordinates

coords = naca4_coordinates("0012", n_points=201, spacing="cosine")
# coords: (x, y) arrays, chord = 1.0m
```

### 2. Validate Geometry

```python
from aeroforge.geometry.validation import validate_geometry

report = validate_geometry(coords)
print(f"Valid: {report.is_valid}")
print(f"Chord: {report.chord:.6f} m")
print(f"Max thickness: {report.max_thickness:.6f}")
```

### 3. Generate Mesh

```python
from aeroforge.meshing.gmsh_mesher import generate_mesh

mesh = generate_mesh(
    coords,
    spacing_profile="cosine",
    domain_size={"farfield_radius": 50.0},
    bl_config={"first_cell_height": 1e-5, "growth_rate": 1.2, "n_layers": 30}
)
```

### 4. Run CFD (requires SU2)

```python
from aeroforge.cfd.su2_runner import run_su2_case

case_dir = "runs/naca0012_baseline"
run_su2_case(
    mesh=mesh,
    case_dir=case_dir,
    reynolds=2.05e6,
    mach=0.088,
    alpha_deg=2.0,
    max_iter=800
)
```

### 5. Get Results

```python
from aeroforge.cfd.results import read_results

results = read_results(case_dir)
print(f"CL = {results.cl:.6f}")
print(f"CD = {results.cd:.6f}")
print(f"CM = {results.cm:.6f}")
print(f"L/D = {results.cl/results.cd:.2f}")
print(f"Converged: {results.converged}")
```

## Complete Script

Save as `run_baseline.py`:

```python
#!/usr/bin/env python
"""NACA 0012 baseline analysis at Re=2.05M, M=0.088, alpha=2°."""

from aeroforge.geometry.naca4 import naca4_coordinates
from aeroforge.geometry.validation import validate_geometry
from aeroforge.meshing.gmsh_mesher import generate_mesh
from aeroforge.cfd.su2_runner import run_su2_case
from aeroforge.cfd.results import read_results

def main():
    # 1. Generate NACA 0012
    coords = naca4_coordinates("0012", n_points=201, spacing="cosine")
    print(f"Generated NACA 0012: {len(coords[0])} points")

    # 2. Validate
    report = validate_geometry(coords)
    if not report.is_valid:
        print(f"Geometry validation FAILED: {report.errors}")
        return 1
    print(f"Geometry OK: chord={report.chord:.6f}, max_t={report.max_thickness:.6f}")

    # 3. Mesh
    mesh = generate_mesh(
        coords,
        spacing_profile="cosine",
        domain_size={"farfield_radius": 50.0},
        bl_config={"first_cell_height": 1e-5, "growth_rate": 1.2, "n_layers": 30}
    )
    print(f"Mesh: {mesh.n_nodes} nodes, {mesh.n_elements} elements")

    # 4. CFD
    case_dir = "runs/naca0012_baseline"
    run_su2_case(
        mesh=mesh,
        case_dir=case_dir,
        reynolds=2.05e6,
        mach=0.088,
        alpha_deg=2.0,
        max_iter=800
    )

    # 5. Results
    results = read_results(case_dir)
    print(f"\nResults:")
    print(f"  CL = {results.cl:.6f}")
    print(f"  CD = {results.cd:.6f}")
    print(f"  CM = {results.cm:.6f}")
    print(f"  L/D = {results.cl/results.cd:.2f}")
    print(f"  Converged: {results.converged}")

if __name__ == "__main__":
    main()
```

Run:
```bash
python run_baseline.py
```

## MCP Server (AI Agent Integration)

```bash
# Start MCP server
aeroforge-mcp
```

Available tools (14):
- `aeroforge_project_status`
- `aeroforge_generate_airfoil`
- `aeroforge_validate_geometry`
- `aeroforge_generate_mesh`
- `aeroforge_validate_mesh`
- `aeroforge_prepare_cfd_case`
- `aeroforge_run_cfd_case`
- `aeroforge_get_cfd_status`
- `aeroforge_get_cfd_results`
- `aeroforge_assess_convergence`
- `aeroforge_get_optimization_status`
- `aeroforge_inspect_candidate`
- `aeroforge_compare_candidates`
- `aeroforge_generate_report`

## Next Steps

- [API Reference](API_REFERENCE.md) — Full module documentation
- [Architecture](ARCHITECTURE.md) — System design
- [Validation Guide](VALIDATION.md) — Grid convergence, experimental comparison
- [Optimization Guide](OPTIMIZATION.md) — Shape optimization workflow
- [MCP Guide](MCP_GUIDE.md) — AI agent integration

## Expected Baseline Results (Reference)

| Quantity | Value | Notes |
|----------|-------|-------|
| CL | ~0.108 | Lift coefficient |
| CD | ~0.00886 | Drag coefficient (GCI=3.6%) |
| CM | ~-0.002 | Moment coefficient (25% chord) |
| L/D | ~12.2 | Lift-to-drag ratio |
| Convergence | Yes | Residuals -4 orders, forces stable |

*Results from Phase 5 validation study on fine mesh (h=0.01, 800 iter).*