# AeroForge Core Framework Documentation

## Overview
The AeroForge core engineering framework provides dimensional analysis, physical constants, input validation, and reproducibility tools for 2D external aerodynamic analysis. This module forms the foundation upon which all other AeroForge components (geometry, meshing, CFD, optimization, AI) are built.

## Package Structure
```
aeroforge/
  core/
    __init__.py     - Package initialization and exports
    exceptions.py   - Custom exception classes
    constants.py    - Physical and mathematical constants
    validation.py   - Input validation functions
    units.py        - Pint-based unit registry
    reproducibility.py - RunManifest and deterministic hashing
```

## Module Details

### 1. `aeroforge.core.exceptions`
Custom exception hierarchy for the AeroForge core framework:

- `AeroForgeError` - Base exception for all AeroForge errors
- `InvalidInputError` - Raised when input values are invalid or out of physical range
- `DimensionError` - Raised when dimensional analysis fails (incompatible units)
- `UnitConversionError` - Raised when unit conversion fails
- `PhysicallyImpossibleError` - Raised when a physically impossible combination of parameters is given

**Usage:**
```python
from aeroforge.core.exceptions import InvalidInputError, DimensionError

try:
    validate_positive(-1.0, "test")
except InvalidInputError as e:
    print(f"Caught error: {e}")
```

### 2. `aeroforge.core.constants`
Physical and mathematical constants for aerodynamic calculations:

| Constant | Value | Description |
|---|---|---|
| `GAMMA_AIR` | 1.4 | Specific heat ratio Cp/Cv for ideal diatomic gas |
| `R_DRY_AIR` | 287.058 J/(kg·K) | Specific gas constant for dry air |
| `get_standard_pressure()` | 101325 Pa | Standard sea-level pressure |
| `get_standard_temperature()` | 288.15 K | Standard sea-level temperature (15 °C) |
| `get_standard_density()` | 1.225 kg/m³ | Standard sea-level density |

**Functions:**
- `get_gamma_air()` → returns 1.4
- `get_r_dry_air()` → returns 287.058
- `get_standard_pressure()` → returns 101325.0
- `get_standard_temperature()` → returns 288.15
- `get_standard_density()` → returns 1.225

### 3. `aeroforge.core.validation`
Input validation functions that raise meaningful exceptions rather than allowing invalid values to propagate:

**Functions:**
- `validate_positive(value, name)` - Validates value > 0
- `validate_non_negative(value, name)` - Validates value >= 0
- `validate_density(rho)` - Validates rho > 0 (kg/m³)
- `validate_velocity(V)` - Validates V >= 0 (m/s)
- `validate_temperature(T)` - Validates T > 0 (K)
- `validate_characteristic_length(L)` - Validates L > 0 (m)
- `validate_dynamic_viscosity(mu)` - Validates mu > 0 (Pa·s)
- `validate_specific_heat_ratio(gamma)` - Validates 1 < gamma <= 3.0
- `validate_mach_number(M)` - Validates M >= 0
- `validate_reynolds_number(Re)` - Validates Re > 0

**Example:**
```python
from aeroforge.core.validation import validate_velocity, validate_density

try:
    validate_velocity(-10.0)  # Raises InvalidInputError
except InvalidInputError as e:
    print(f"Velocity validation: {e}")

validate_density(1.225)  # Passes for valid density
```

### 4. `aeroforge.core.units`
Pint-based unit registry for dimensional analysis:

**Registry Features:**
- Central `UnitRegistry` instance (`ureg`)
- `Q = ureg.Quantity` shortcut for creating dimensioned quantities
- Imperial/US unit definitions (ft, in, mi, psia, atm, etc.)
- SI conversion via `value.to("SI").magnitude`
- `is_dimensionless(value)` check
- `si_value(value)` - converts to SI base units
- `si_units(dim_name)` - gets SI unit string for dimension

**Defined Units:**
- `ft`, `in`, `mi`, `km`, `cm` (length)
- `g`, `lbf`, `slug` (mass)
- `lbmass_per_ft3`, `slug_per_ft3` (density)
- `ft_per_s`, `mph`, `kn` (velocity)
- `psia`, `psf`, `atm`, `inHg`, `mmHg` (pressure)
- `bar`, `mbar` (pressure)

**Functions:**
- `get_registry()` → returns the `UnitRegistry`
- `si_value(value)` → float in SI base units
- `si_units(dim_name)` → SI unit string
- `is_dimensionless(value)` → bool
- `validate_dimension(value, expected_dimension, param_name)` → raises `DimensionError` on mismatch

**Usage:**
```python
from aeroforge.core.units import Q, ureg, is_dimensionless

rho = Q(1.225, "kg/m**3")
V = Q(50, "m/s")
q = 0.5 * rho * V**2  # Dynamic pressure in Pa

# Verify dimension
assert is_dimensionless(q) is False  # q has units (Pa)

# Convert to SI
print(f"Value in SI: {q.to('SI').magnitude}")
```

### 5. `aeroforge.core.reproducibility`
RunManifest system for deterministic run tracking and record-keeping:

**`RunManifest` Class:**
Records all relevant information about a computation run for reproducibility:

- `run_id` - UUID4 unique identifier
- `timestamp_utc` - ISO 8601 UTC timestamp
- `config_hash` - SHA-256 hash of serialized input configuration
- `python_version` - Python version at runtime
- `aeroforge_version` - AeroForge package version
- `os_platform` - Operating system identifier
- `git_commit` - Git commit hash (if available)
- `random_seed` - Random seed (if applicable)
- `extra_metadata` - Additional key-value metadata

**Example:**
```python
from aeroforce.core.reproducibility import RunManifest

# Create a manifest for a computation
manifest = RunManifest(config={"alpha": 5.0, "velocity": 50.0})

# Access manifest properties
print(f"Run ID: {manifest.run_id}")
print(f"Config hash: {manifest.config_hash[:16]}...")
print(f"Python: {manifest.python_version}")
print(f"OS: {manifest.os_platform}")

# Serialize to JSON
json_str = manifest.to_json()

# Create from JSON (deterministic hash recovery)
manifest2 = RunManifest.from_json(json_str)

# Verify identical configs produce identical hashes
manifest3 = RunManifest(config={"alpha": 5.0, "velocity": 50.0})
assert manifest.config_hash == manifest3.config_hash
print("Deterministic hashing: verified")
```

**Module Functions:**
- `generate_run_id()` → returns UUID4 string
- `compute_config_hash(config)` → returns SHA-256 hex digest
- `RunManifest.from_dict(data)` → creates from dictionary
- `RunManifest.from_json(json_str)` → creates from JSON string

**Deterministic Hashing:**
Identical configurations produce identical SHA-256 hashes:
```python
m1 = RunManifest(config={"alpha": 5.0})
m2 = RunManifest(config={"alpha": 5.0})
assert m1.config_hash == m2.config_hash  # Always true
```

## Mathematical Formulations

### Physical Constants
- **Specific heat ratio (gamma):** Cp/Cv = 1.4 for ideal diatomic gas (air)
- **Gas constant (R):** 287.058 J/(kg·K) for dry air
- **Standard conditions:** P0 = 101325 Pa, T0 = 288.15 K, ρ0 = 1.225 kg/m³

### Dimensionless Numbers
- **Reynolds number:** Re = ρ·V·L/μ
  - Flow regime prediction (laminar/turbulent)
  - Geometric similarity for scaled models
- **Mach number:** M = V/a
  - Regime: subsonic (M < 1), transonic (M ≈ 1), supersonic (M > 1)
- **Dynamic pressure:** q = 0.5·ρ·V²
  - Lift coefficient: CL = L/q·S
  - Drag coefficient: CD = D/q·S

### Speed of Sound (Ideal Gas)
- **Formula:** a = √(γ·R·T)
  - γ = specific heat ratio (Cp/Cv)
  - R = specific gas constant
  - T = absolute temperature (K)
- **For air at 288.15 K:** a ≈ 340.3 m/s

### Sutherland's Law (Dynamic Viscosity)
- **Formula:** μ(T) = μ_ref·(T/T_ref)^(3/2)·(T_ref + S)/(T + S)
  - μ_ref = reference viscosity (1.716×1⁻⁵ Pa·s for air at 273.15 K)
  - T_ref = reference temperature (273.15 K)
  - S = Sutherland's constant (110.4 K for air)
- **Physical basis:** Empirical model for gas viscosity-temperature dependence

## Software Interfaces

### Import Patterns
```python
# Core module
from aeroforge.core import (
    units, constants, validation, exceptions, reproducibility
)

# Specific exports
from aeroforge.core.units import Q, ureg, is_dimensionless
from aeroforce.core.constants import GAMMA_AIR, R_DRY_AIR
from aeroforce.core.validation import validate_velocity
from aeroforce.core.exceptions import InvalidInputError
from aeroforce.core.reproducibility import RunManifest, generate_run_id
```

### Key Functions Summary
| Function | Module | Purpose |
|---|---|---|
| `validate_positive()` | core.validation | Validate > 0 |
| `validate_density()` | core.validation | Validate density > 0 |
| `Q(value, units)` | core.units | Create dimensioned quantity |
| `is_dimensionless()` | core.units | Check dimensionless |
| `RunManifest()` | core.reproducibility | Run tracking |
| `speed_of_sound()` | physics | a = √(γRT) |
| `reynolds_number()` | physics | Re = ρVL/μ |
| `dynamic_pressure()` | physics | q = 0.5ρV² |
| `mach_number()` | physics | M = V/a |
| `sutherland_viscosity()` | physics | μ(T) via Sutherland's law |

## Limitations
1. **Pint recursion edge case:** `is_dimensionless()` has a known recursion issue with certain custom unit definitions (workaround: use magnitude-based comparison)
2. **No geometry generation:** Geometry module not implemented (Phase 2)
3. **No meshing:** Meshing module not implemented (Phase 3)
4. **No CFD solver:** Fluent automation not integrated (Phase 4+)
5. **No optimization:** Optimization module not implemented (Phase 5+)
6. **No AI agent:** MCP integration not implemented (Phase 6+)
7. **Sutherland's law constants:** Specific to air; different gases have different S values
8. **Ideal gas assumption:** Speed of sound formula assumes ideal gas behavior

## Known Issues
- `is_dimensionless()` may cause Pint recursion depth exceeded with certain unit definitions
- Workaround: Use `value.dimensionality == "1"` comparison or magnitude-based checks
- Affects: Dynamic pressure, Reynolds number, Mach number dimensionality checks
- Does not affect: Actual calculation correctness

## References
- [Pint Documentation](https://pint.readthedocs.io/)
- [NASA Aerodynamic Fundamentals](https://www.grc.nasa.gov/)
- [Sutherland's Law for Gas Viscosity](https://en.wikipedia.org/wiki/Sutherland's_law)