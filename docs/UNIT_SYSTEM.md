# AeroForge Unit System Documentation

## Overview
The AeroForge unit system uses [Pint](https://pint.readthedocs.io/) as the underlying
dimensional analysis library. All engineering calculations are unit-aware, with explicit
dimensional tracking and automatic SI conversion. This ensures dimensional consistency
across all aerodynamic calculations and prevents unit-related errors from propagating
through the codebase.

## Central Unit Registry
A single `UnitRegistry` instance (`ureg`) is created at module import and serves as
the central authority for all unit definitions and conversions.

```python
from aeroforge.core.units import ureg, Q

# Create quantified values
rho = Q(1.225, "kg/m**3")      # Density
V = Q(50, "m/s")               # Velocity
q = 0.5 * rho * V**2         # Dynamic pressure
```

## Unit Registry Initialization
The registry is created with `pint.UnitRegistry()` and includes commonly-used
imperial and SI units. Pint's default definitions for base SI units (kg, m, s, K,
Pa, N, J, W) are supplemented with aerospace-specific imperial units.

**Registry access:**
```python
from aeroforge.core.units import get_registry
reg = get_registry()  # Returns the global pint.UnitRegistry
```

## Unit Definitions

### Imperial Length Units
| Unit | Conversion | Description |
|---|---|---|
| `ft` | 1 ft = 0.3048 m | Foot |
| `in` | 1 in = 0.0254 m | Inch |
| `mi` | 1 mi = 1609.344 m | Mile |
| `km` | 1 km = 1000 m | Kilometer |
| `cm` | 1 cm = 0.01 m | Centimeter |

### Imperial Mass Units
| Unit | Conversion | Description |
|---|---|---|
| `g` | 1 g = 0.001 kg | Gram |
| `lbf` | 1 lbf = 4.448222 N | Pound-force |
| `slug` | 1 slug = 14.593903 kg | Slug (imperial mass) |

### Imperial Density Units
| Unit | Conversion | Description |
|---|---|---|
| `lbmass_per_ft3` | 1 lbm/ft³ = 16.0184634 kg/m³ | Pound-mass per cubic foot |
| `slug_per_ft3` | 1 slug/ft³ = 515.3788184 kg/m³ | Slug per cubic foot |

### Imperial Velocity Units
| Unit | Conversion | Description |
|---|---|---|
| `ft_per_s` | 1 ft/s = 0.3048 m/s | Feet per second |
| `mph` | 1 mph = 0.44704 m/s | Miles per hour |
| `kn` | 1 kn = 0.514444 m/s | Knot (nautical mile per hour) |

### Imperial Pressure Units
| Unit | Conversion | Description |
|---|---|---|
| `psia` | 1 psia = 6894.76 Pa | Pounds per square inch (absolute) |
| `psf` | 1 psf = 47.8803 Pa | Pounds per square foot |
| `atm` | 1 atm = 101325 Pa | Standard atmosphere |
| `inHg` | 1 inHg = 3386.39 Pa | Inches of mercury |
| `mmHg` | 1 mmHg = 133.322 Pa | Millimeters of mercury |

### Additional Pressure Units
| Unit | Conversion | Description |
|---|---|---|
| `bar` | 1 bar = 100000 Pa | Bar |
| `mbar` | 1 mbar = 100 Pa | Millibar |

### Unit Shortcuts
```python
from aeroforge.core.units import Q

# Create quantity with units
rho = Q(1.225, "kg/m**3")
V = Q(50, "m/s")
q = 0.5 * rho * V**2  # Automatically in Pa

# Or using shortcut
Q = ureg.Quantity
rho_alt = Q(1.225, "kg/m**3")
```

## Dimensional Analysis

### Base Dimensions
Pint tracks the following base dimensions:
- **mass** (M)
- **length** (L)
- **time** (T)
- **temperature** (θ)
- **amount of substance**
- **electric current**
- **luminous intensity**

### Common Engineering Dimensions
| Dimension | Symbol | SI Unit |
|---|---|---|
| Mass density | ρ | kg/m³ |
| Velocity | V | m/s |
| Acceleration | a | m/s² |
| Force | F | N (kg·m/s²) |
| Pressure | p | Pa (N/m² = kg/(m·s²)) |
| Energy | E | J (kg·m²/s²) |
| Power | P | W (J/s = kg·m²/s³) |
| Dynamic viscosity | μ | Pa·s (kg/(m·s)) |
| Temperature | T | K |
| Reynolds number | Re | dimensionless (1) |
| Mach number | M | dimensionless (1) |

### Dimensional Checking
All core engineering functions perform dimensional validation:

```python
from aeroforge.core.units import validate_dimension, DimensionError
from aeroforge.core.units import Q

rho = Q(1.225, "kg/m**3")
V = Q(50, "m/s")

# Validate that rho has mass/volume dimension
try:
    validate_dimension(rho, "mass/volume", "rho")
    print("rho has correct dimensions")
except DimensionError as e:
    print(f"Dimension error: {e}")

# Validate that V has length/time dimension
try:
    validate_dimension(V, "length/time", "V")
    print("V has correct dimensions")
except DimensionError as e:
    print(f"Dimension error: {e}")
```

### Unit Conversion
Pint handles all unit conversion automatically through arithmetic:

```python
from aeroforge.core.units import Q

# Convert velocity from mph to m/s
V_mph = Q(100, "mph")
V_ms = Q(100, "m/s")

# Arithmetic with automatic conversion
V_combined = V_mph + V_ms  # Pint converts to common units
print(f"Combined velocity: {V_combined}")

# Conversion via .to()
V_knots = Q(1, "kn")
V_mps = V_knots.to("m/s")
print(f"1 knot = {float(V_mps.magnitude):.4f} m/s")
```

### SI Base Conversion
```python
from aeroforge.core.units import Q, si_value

rho = Q(1.225, "kg/m**3")
print(f"SI value: {si_value(rho)}")  # 1.225

# Or directly
print(f"rho in SI: {rho.to('SI').magnitude}")
```

## Unit Aware Calculations

### Dynamic Pressure
```python
from aeroforge.core.units import Q

rho = Q(1.225, "kg/m**3")
V = Q(50, "m/s")
q = 0.5 * rho * V**2
print(f"Dynamic pressure: {q}")  # 1531.25 kg/(m·s²) = 1531.25 Pa
print(f"Units: {q.units}")  # Pa or kg/(m·s²)
```

### Reynolds Number
```python
from aeroforge.core.units import Q

rho = Q(1.225, "kg/m**3")
V = Q(50, "m/s")
L = Q(1.0, "m")
mu = Q(1.8e-5, "Pa*s")
Re = (rho * V * L) / mu
print(f"Reynolds number: {Re}")  # ~3.4e6 (dimensionless)
print(f"Is dimensionless: {Re.dimensionality == '1'}")
```

### Speed of Sound (Ideal Gas)
```python
from aeroforge.core.units import Q
from aeroforce.core.constants import GAMMA_AIR, R_DRY_AIR

a = Q(GAMMA_AIR * R_DRY_AIR * 288.15, "m**2/s**2") ** 0.5
# Or use the physics function
from aeroforce.physics import speed_of_sound
a = speed_of_sound(GAMMA_AIR, R_DRY_AIR, Q(288.15, "K"))
print(f"Speed of sound: {a}")  # ~340.3 m/s
```

### Mach Number
```python
from aeroforge.core.units import Q
from aeroforce.physics import mach_number

V = Q(100, "m/s")
a = Q(340.3, "m/s")
M = mach_number(V, a)
print(f"Mach number: {M}")  # ~0.294 (dimensionless)
```

### Sutherland's Law
```python
from aeroforge.core.units import Q
from aeroforce.physics import sutherland_viscosity

mu = sutherland_viscosity(Q(273.15, "K"))
print(f"Dynamic viscosity at 273.15K: {mu}")  # ~1.716e-5 Pa·s
```

## Supported Unit Systems

### SI (Système International)
Base units: m, kg, s, K
Derived units: Pa, N, J, W, kg/m³, m/s, etc.

### Imperial / US Customary
Length: ft, in, mi, km, cm
Mass: g, lbf, slug
Density: lbmass_per_ft3, slug_per_ft3
Velocity: ft_per_s, mph, kn
Pressure: psia, psf, atm, inHg, mmHg, bar, mbar

### Mixed Systems
Pint automatically handles mixed systems through arithmetic:
```python
# Mix SI and imperial (Pint converts)
rho_imperial = Q(1, "lbmass_per_ft3")
rho_si = Q(1, "kg/m**3")
# Arithmetic converts between them
```

## Limitations and Edge Cases

### Known Issues
1. **Pint dimensionality recursion:** `is_dimensionless()` may raise
   `RecursionError` with certain custom unit definitions. This is a Pint
   internals issue, not an AeroForge bug. Workaround: use
   `value.dimensionality == "1"` or `si_value(value)` instead.

2. **Temperature in non-Kelvin units:** The unit system assumes absolute
   temperature in Kelvin for engineering calculations. Converting temperature
   intervals (not absolute values) from Fahrenheit or Rankine requires care.

3. **Imperial density:** `lbmass_per_ft3` uses pound-mass, not pound-force.
   Confusion between lbm and lbf is a common source of errors in aerospace
   engineering; this library explicitly distinguishes them.

### What Is NOT Supported
- Temperature conversion between Fahrenheit/Kelvin/Celsius as absolute values
  (use only Kelvin for engineering calculations)
- Imperial volume units (gallons, barrels, etc.) - not currently defined
- Imperial force/weight conversions beyond lbf (use standard g_c = 32.174 lbm·ft/(lbf·s²))

## Best Practices

### Do
- Use `Q(value, "unit")` for all quantified inputs
- Validate inputs with `validate_*` functions before computation
- Check `is_dimensionless()` for expected dimensionless results
- Use `si_value()` for numeric comparisons and storage
- Document units in function signatures and docstrings
- Rely on Pint's automatic dimensional consistency checking

### Don't
- Mix quantities with incompatible dimensions in arithmetic
- Assume unit conversions are free (they add computational overhead)
- Use non-Kelvin units for absolute temperature in aerodynamic formulas
- Omit units on function inputs (lose the safety net of dimensional checking)
- Rely on `is_dimensionless()` when Pint recursion issues are detected

### Example: Safe Calculation Pattern
```python
def safe_dynamic_pressure(rho, V):
    """Compute dynamic pressure with validation."""
    # Validate inputs have correct dimensions
    from aeroforge.core.units import validate_dimension, DimensionError
    
    try:
        validate_dimension(rho, "mass/volume", "rho")
        validate_dimension(V, "length/time", "V")
    except DimensionError as e:
        raise InvalidInputError(str(e))
    
    # Compute
    q = 0.5 * rho * V**2
    
    # Verify result has expected dimensions
    from aeroforge.core.units import is_dimensionless
    if is_dimensionless(q) is False:
        raise DimensionError("Dynamic pressure should have dimensions of pressure")
    
    return q
```

## Integration with Other AeroForge Modules

### Core → Physics
```python
from aeroforge.core.units import Q
from aeroforce.physics import dynamic_pressure, speed_of_sound, mach_number

# All physics functions accept and return Pint Quantities
rho = Q(1.225, "kg/m**3")
V = Q(50, "m/s")
q = dynamic_pressure(rho, V)  # Returns Q in Pa

a = speed_of_sound(1.4, 287.058, Q(288.15, "K"))  # Returns Q in m/s
M = mach_number(Q(100, "m/s"), Q(340.3, "m/s"))  # Returns dimensionless Q
```

### Core → Validation
```python
from aeroforge.core.validation import validate_positive, validate_density

# Validation happens before unit-aware computation
validate_density(Q(1.225, "kg/m**3"))  # Passes
validate_velocity(Q(-10, "m/s"))  # Raises InvalidInputError
```

### Core → Reproducibility
```python
from aeroforge.core.reproducibility import RunManifest
from aeroforge.core.units import Q

# Record run with unit-aware configuration
manifest = RunManifest(config={
    "density": Q(1.225, "kg/m**3").to("SI").magnitude,
    "velocity": Q(50, "m/s").to("SI").magnitude
})
```

## Documentation Conventions
- All unit strings follow Pint's unit syntax
- Dimensions are described using physical quantity names
- SI base units are preferred for storage and comparison
- Imperial units are supported for input/output convenience
- All quantities carry explicit units; dimensionless quantities are
  explicitly marked as such