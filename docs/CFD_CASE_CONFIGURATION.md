# CFD Case Configuration

## Overview

`CFDConfiguration` (`cfd/config.py`) captures all parameters needed to set up,
run, and report a 2D external aerodynamic CFD case. It is pydantic-based,
serializable, and validates physically invalid inputs.

## Configuration Structure

```
CFDConfiguration
├── Geometry: airfoil_name, chord, angle_of_attack, mesh_file,
│             geometry_hash, mesh_hash
├── OperatingConditions (op): freestream_velocity, density,
│                             dynamic_viscosity, temperature,
│                             operating_pressure, chord, angle_of_attack
│   → reynolds_number, mach_number (computed)
├── PhysicsConfiguration (phys): formulation, solver_type,
│                                turbulence_model, energy_equation,
│                                near_wall_treatment
├── NumericalConfiguration (num): coupling, gradient,
│                                 pressure_discretization,
│                                 momentum_discretization,
│                                 turbulence_discretization,
│                                 max_iterations, residual_tolerance
├── OutputConfiguration: save_case, save_data, CSV outputs, run_directory
└── Hardware: processor_count (max 4, Student license), precision
```

## Reference Case (NACA 0012 Baseline)

| Parameter | Value |
|-----------|-------|
| Airfoil | NACA 0012 |
| Chord | 1 m |
| Angle of attack | +2° |
| Freestream velocity | 30 m/s |
| Density | 1.225 kg/m³ |
| Dynamic viscosity | 1.7894×10⁻⁵ Pa·s |
| Temperature | 288.15 K |
| Operating pressure | 101325 Pa |
| Reynolds number | ≈ 2.05×10⁶ |
| Mach number | ≈ 0.088 |

## Angle-of-Attack Convention

The airfoil remains aligned with the X-axis. Inlet velocity is rotated by the
angle of attack:

- Ux = V∞·cos(α), Uy = V∞·sin(α)
- Drag direction = (cos α, sin α)
- Lift direction = (-sin α, cos α)

The angle is applied exactly once (inlet velocity), never to the geometry.

## Validation

- Angle of attack must be within [-45°, 45°]
- Processor count limited to 4 (Student license)
- All physical quantities (density, viscosity, velocity, etc.) must be positive

## Serialization

`CFDConfiguration.model_dump()` produces a serializable dictionary for
reproducibility and RunManifest integration.
