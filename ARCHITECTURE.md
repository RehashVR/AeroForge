# AeroForge System Architecture

## High-Level Modular Design

The AeroForge platform is organized into the following layered modules:

```
aeroforge/
├── core/                   # Core physics and math utilities
├── geometry/               # Geometry creation, import, and validation
├── meshing/                # Mesh generation and topology
├── cfd/                    # CFD setup, solver, and post-processing
│   └── fluent/             # ANSYS Fluent automation interface
├── optimization/           # Design optimization algorithms
├── ai/                     # AI agent and MCP integration
└── utils/                  # Utilities, logging, and reproducibility
```

## Module Responsibilities

### 1. `core/`
- Physical and mathematical basis for aerodynamic calculations
- Unit-aware dimensional analysis
- Standard airfoil coordinate operations
- Reproducibility tools (caching, logging, simulation records)

### 2. `geometry/`
- Airfoil geometry import (NASA, UIUC formats, .dat files)
- Geometry validation and repair
- Parameterization (camber, thickness, etc.)
- Boundary representation (B-Rep) generation

### 3. `meshing/`
- 2D domain generation around airfoils
- Boundary layer inflation
- Mesh quality metrics
- Mesh adaptation tools

### 4. `cfd/fluent/` *(Core automation)*
- **Fluent launcher and session management**
- **Geometry transfer** (parasolid, surface curves)
- **Mesh import and setup**
- **Boundary condition definition** (inlet, outlet, wall, far-field)
- **Solver control** (pressure-based, density-based)
- **Run calculation** (drag, lift, moments)
- **Post-processing** (pressure distribution, skin friction)
- **Result extraction** and data export

### 5. `optimization/`
- Design of experiments (DOE)
- Gradient-based optimization
- Surrogate modeling
- Multi-objective optimization (lift/drag ratio, etc.)

### 6. `ai/`
- AI agent integration (MCP protocol)
- Design space exploration
- Automated hypothesis generation
- Result interpretation assistance

### 7. `utils/`
- Configuration management
- Logging and simulation record-keeping
- Unit conversion and dimensional consistency
- Error handling and validation

## Data Flow

```
Geometry Input
        ↓
Geometry Validation/Import
        ↓
Mesh Generation
        ↓
Fluent CFD Setup (physics, solver, materials)
        ↓
Fluent Solve
        ↓
Post-Processing & Result Extraction
        ↓
Optimization Loop (if applicable)
        ↓
AI Agent Assistance
```

## Key API Design Principles

1. **Fluid-first API**: Primary interface through Fluent automation
2. **Unit-aware**: All quantities carry units; conversions handled automatically
3. **Reproducible**: Every step logs inputs, parameters, and outputs
4. **Modular**: Each component can be used independently or in sequence
5. **Error-resilient**: Validation at each stage; clear error messages
6. **Extensible**: New backends (OpenFOAM, SU2) can be added following same pattern

## Integration Points

- **ANSYS Fluent 26.1** via `ansys.fluent.mcp` Python API (version 0.45.0, 0.7.0)
- **ANSYS MCP** protocol for agent integration
- **Standard data formats**: JSON, CSV for results; STL/OFF for geometry
- **Python scientific stack**: numpy, scipy, pandas, matplotlib