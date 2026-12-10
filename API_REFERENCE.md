# API Reference

Complete module and function reference for AeroForge v1.0.0.

## Package Structure

```
aeroforge/
├── core/           # Core types, units, configuration
├── geometry/       # Airfoil generation, validation, import/export
├── meshing/        # Gmsh mesh generation and validation
├── cfd/            # SU2/Fluent CFD preparation, execution, results
├── physics/        # Reference quantities, boundary conditions
├── analysis/       # Post-processing, grid convergence, validation
├── optimization/   # Shape optimization engine
├── mcp/            # MCP server and tools
└── utils/          # Utilities
```

## Core Module

### `aeroforge.core.config`

```python
from aeroforge.core.config import get_config, AeroForgeConfig

config = get_config()
# config.cfd_enabled: bool
# config.max_iterations: int
# config.max_runtime_seconds: int
# config.max_mesh_elements: int
# config.su2_executable: str
```

### `aeroforge.core.units`

```python
from aeroforge.core.units import Q_, ureg

# Quantity creation
rho = Q_(1.225, "kg/m^3")
vel = Q_(50, "m/s")
# Arithmetic with units
dynamic_pressure = 0.5 * rho * vel**2
# Unit conversion
dynamic_pressure.to("Pa")
```

### `aeroforge.core.models`

```python
from aeroforge.core.models import (
    Point2D, AirfoilGeometry, MeshData, CFDCase,
    CFDResults, ConvergenceReport, ValidationReport
)

# Point2D
p = Point2D(x=0.5, y=0.012)

# AirfoilGeometry
geo = AirfoilGeometry(
    coordinates=[Point2D(x=0, y=0), ...],
    chord=1.0,
    designation="0012",
    source="naca4",
    method="cosine"
)
```

## Geometry Module

### `aeroforge.geometry.naca4`

```python
from aeroforge.geometry.naca4 import naca4_coordinates, naca4_parameters

# Generate NACA 4-digit airfoil
coords = naca4_coordinates(
    designation: str,      # e.g., "0012", "2412"
    n_points: int = 201,
    spacing: str = "cosine",  # "cosine" or "uniform"
    chord: float = 1.0
) -> Tuple[np.ndarray, np.ndarray]  # (x, y)

# Get parameters from designation
params = naca4_parameters("2412")
# params.max_camber, params.camber_pos, params.max_thickness
```

### `aeroforge.geometry.validation`

```python
from aeroforge.geometry.validation import validate_geometry, GeometryValidationReport

report = validate_geometry(coords)  # coords: (x, y) arrays

# GeometryValidationReport
report.is_valid: bool
report.errors: List[str]
report.warnings: List[str]
report.chord: float
report.max_thickness: float
report.max_camber: float
report.le_radius: float
report.te_angle: float
report.curvature_checks: Dict
```

### `aeroforge.geometry.importers`

```python
from aeroforge.geometry.importers import (
    import_su2, import_cgns, import_dat, import_airfoil
)

# Import from SU2 format
coords = import_su2("airfoil.su2")

# Import from CGNS
coords = import_cgns("airfoil.cgns")

# Import from DAT (Selig format)
coords = import_dat("airfoil.dat")

# Auto-detect format
coords = import_airfoil("airfoil.su2")
```

### `aeroforge.geometry.exporters`

```python
from aeroforge.geometry.exporters import (
    export_su2, export_cgns, export_dat
)

# Export to SU2 format
export_su2(coords, "airfoil.su2", designation="0012")

# Export to CGNS
export_cgns(coords, "airfoil.cgns")

# Export to DAT
export_dat(coords, "airfoil.dat")
```

## Meshing Module

### `aeroforge.meshing.gmsh_mesher`

```python
from aeroforge.meshing.gmsh_mesher import generate_mesh, MeshData

mesh = generate_mesh(
    coordinates: Tuple[np.ndarray, np.ndarray],
    spacing_profile: str = "cosine",  # "cosine" or "uniform"
    domain_size: Dict = None,
    bl_config: Dict = None,
    mesh_size: Dict = None
) -> MeshData

# Default domain_size
{"farfield_radius": 50.0}

# Default bl_config
{"first_cell_height": 1e-5, "growth_rate": 1.2, "n_layers": 30}

# Default mesh_size
{"farfield": 5.0, "airfoil": 0.02}
```

### `aeroforge.meshing.validation`

```python
from aeroforge.meshing.validation import validate_mesh, MeshValidationReport

report = validate_mesh(mesh)

# MeshValidationReport
report.is_valid: bool
report.errors: List[str]
report.warnings: List[str]
report.n_nodes: int
report.n_elements: int
report.n_boundary_nodes: int
report.quality_metrics: Dict  # min_angle, max_angle, aspect_ratio
report.boundary_markers: Dict  # farfield, wall, etc.
report.bl_stats: Dict  # y_plus, first_cell_height, etc.
```

## CFD Module

### `aeroforge.cfd.su2_runner`

```python
from aeroforge.cfd.su2_runner import (
    prepare_su2_case, run_su2_case, SU2CaseConfig
)

# Prepare case directory
case_dir = prepare_su2_case(
    mesh: MeshData,
    case_dir: str,
    config: SU2CaseConfig
)

# Run CFD (requires CFD enabled)
result = run_su2_case(
    case_dir: str,
    max_iter: int = 800,
    timeout: int = 7200
)
```

### `aeroforge.cfd.config`

```python
from aeroforge.cfd.config import SU2CaseConfig, SolverConfig, BCConfig

config = SU2CaseConfig(
    reynolds: float = 2.05e6,
    mach: float = 0.088,
    alpha_deg: float = 2.0,
    reference: ReferenceConfig = None,
    solver: SolverConfig = None,
    boundary_conditions: BCConfig = None
)
```

### `aeroforge.cfd.results`

```python
from aeroforge.cfd.results import read_results, CFDResults

results = read_results(case_dir)

# CFDResults
results.cl: float
results.cd: float
results.cm: float
results.lift: float
results.drag: float
results.moment: float
results.converged: bool
results.iterations: int
results.residuals: Dict[str, List[float]]  # density, momentum, energy
results.force_history: Dict[str, List[float]]  # cl, cd, cm per iter
results.cp_distribution: np.ndarray  # x, cp
results.cf_distribution: np.ndarray  # x, cf
results.yplus_distribution: np.ndarray  # x, yplus
```

### `aeroforge.cfd.convergence`

```python
from aeroforge.cfd.convergence import assess_convergence, ConvergenceReport

report = assess_convergence(case_dir)

# ConvergenceReport
report.converged: bool
report.residual_reduction: Dict[str, float]  # orders of magnitude
report.force_stability: Dict[str, bool]  # cl, cd, cm stable in trailing window
report.trailing_window_size: int
report.notes: List[str]
```

## Physics Module

### `aeroforge.physics.reference`

```python
from aeroforge.physics.reference import (
    ReferenceQuantities, FreestreamConditions
)

ref = ReferenceQuantities(
    reynolds: float = 2.05e6,
    mach: float = 0.088,
    alpha_deg: float = 2.0,
    rho: float = 1.225,
    mu: float = 1.7894e-5,
    a_inf: float = 340.294,
    chord: float = 1.0
)

# Computed quantities
ref.dynamic_pressure: float  # Pa
ref.velocity: float  # m/s
ref.freestream_vector: np.ndarray  # (u, v)
ref.lift_direction: np.ndarray
ref.drag_direction: np.ndarray
```

### `aeroforge.physics.boundary_conditions`

```python
from aeroforge.physics.boundary_conditions import (
    BoundaryConditions, FarfieldBC, WallBC
)

bc = BoundaryConditions(
    farfield=FarfieldBC(mach=0.088, alpha_deg=2.0),
    wall=WallBC(type="adiabatic_no_slip")
)
```

## Analysis Module

### `aeroforge.analysis.postprocessing`

```python
from aeroforge.analysis.postprocessing import (
    compute_cp, compute_cf, compute_yplus,
    extract_surface_data
)

cp = compute_cf(solution_file, mesh)
cf = compute_cf(solution_file, mesh)
yplus = compute_yplus(solution_file, mesh)
```

### `aeroforge.analysis.grid_convergence`

```python
from aeroforge.analysis.grid_convergence import (
    richardson_extrapolation, compute_gci, GridConvergenceReport
)

report = richardson_extrapolation(
    fine_results: CFDResults,
    medium_results: CFDResults,
    coarse_results: CFDResults,
    refinement_ratio: float = 2.0
)

# GridConvergenceReport
report.observed_order: float
report.gci_fine: float
report.gci_medium: float
report.richardson_value: float
report.converged: bool
```

### `aeroforge.analysis.experimental`

```python
from aeroforge.analysis.experimental import (
    compare_with_experimental, ExperimentalData, ExperimentalComparison
)

comparison = compare_with_experimental(
    cfd_results: CFDResults,
    experimental_data: ExperimentalData,
    reynolds_correction: bool = True
)

# ExperimentalComparison
comparison.cl_diff: float
comparison.cd_diff: float
comparison.cm_diff: float
comparison.qualified: bool  # True if Re mismatch > 2x
comparison.notes: List[str]
```

## Optimization Module

### `aeroforge.optimization.engine`

```python
from aeroforge.optimization.engine import (
    OptimizationEngine, OptimizationConfig, run_optimization
)

config = OptimizationConfig(
    baseline_geometry: AirfoilGeometry,
    design_variables: List[DesignVariable],
    constraints: List[Constraint],
    objective: ObjectiveFunction,
    budget: int = 6,
    method: str = "hicks_henne"
)

engine = OptimizationEngine(config)
engine.run()

# Results
engine.best_candidate: Candidate
engine.history: List[Candidate]
```

### `aeroforge.optimization.parameterization`

```python
from aeroforge.optimization.parameterization import (
    HicksHenneParameterization, DesignVariable
)

param = HicksHenneParameterization(
    n_upper: int = 2,
    n_lower: int = 2,
    chord: float = 1.0
)

# Apply design variables
new_coords = param.apply(baseline_coords, design_vars)
```

### `aeroforge.optimization.constraints`

```python
from aeroforge.optimization.constraints import (
    LiftConstraint, ThicknessConstraint, GeometricFeasibility
)

constraints = [
    LiftConstraint(target_cl=0.108, tolerance=0.02),
    ThicknessConstraint(min_thickness=0.08, max_thickness=0.15),
    GeometricFeasibility()
]
```

## MCP Module

### `aeroforge.mcp.server`

```python
from aeroforge.mcp.server import main, create_server

# Run server
main()  # Blocks, stdio transport

# Or create server instance
server = create_server()
# server.tools: Dict[str, Tool] - 14 tools registered
```

### `aeroforge.mcp.tools`

```python
from aeroforge.mcp.tools import get_all_tools

tools = get_all_tools()
# Returns list of 14 tool definitions
```

## Utility Functions

### `aeroforge.utils.hashing`

```python
from aeroforge.utils.hashing import compute_hash, HashAlgorithm

hash = compute_hash(data, algorithm=HashAlgorithm.SHA256)
```

### `aeroforge.utils.provenance`

```python
from aeroforge.utils.provenance import RunManifest, create_manifest

manifest = create_manifest(
    case_dir: str,
    geometry_hash: str,
    mesh_hash: str,
    config_hash: str
)
manifest.save()
```

## Type Stubs

All modules include `.pyi` type stubs for IDE support.

```python
# Full type hints available
from aeroforge.geometry.naca4 import naca4_coordinates
coords: Tuple[NDArray[np.float64], NDArray[np.float64]] = naca4_coordinates("0012")
```

## Version Information

```python
from importlib.metadata import version
print(version("aeroforge"))  # "1.0.1"
```