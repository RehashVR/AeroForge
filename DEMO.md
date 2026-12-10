# Reproducible Engineering Demonstration

Complete guide to running the AeroForge NACA 0012 baseline analysis.

## Prerequisites

### Required Software

| Software | Version | Purpose |
|----------|---------|---------|
| Python | 3.12+ | Runtime |
| Gmsh | 4.15.2+ | Mesh generation |
| SU2 | 8.6.0 Harrier | CFD solver |

### Installation

```bash
# 1. Clone repository
git clone https://github.com/RehashVR/AeroForge.git
cd AeroForge

# 2. Create virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# 3. Install AeroForge in development mode
pip install -e .

# 4. Install Gmsh (includes Python package + executable)
pip install gmsh>=4.15.2

# 5. Install SU2 8.6.0
# Download from: https://su2code.github.io/downloads/
# Windows: Extract and add SU2_CFD.exe to PATH
# Linux/macOS: Build from source or use package manager
```

### Verify Installation

```bash
# Check Python
python --version  # 3.12+

# Check Gmsh
python -c "import gmsh; print('Gmsh:', gmsh.__version__)"

# Check SU2
SU2_CFD --version  # Should show 8.6.0

# Check AeroForge
python -c "from importlib.metadata import version; print('AeroForge:', version('aeroforge'))"
```

## Running the Demonstration

### Quick Run (No CFD - Geometry + Mesh Only)

```bash
cd examples
python naca0012_baseline.py
```

This will:
1. Generate NACA 0012 airfoil
2. Validate geometry
3. Generate Gmsh mesh with boundary layer
4. Validate mesh quality
5. Prepare SU2 case directory
6. **Skip CFD** (shows "SU2_CFD not found" message)
7. Exit successfully

### Full Run (With CFD)

Requires SU2 8.6.0 installed and in PATH.

```bash
# Ensure SU2 is in PATH
export PATH=$PATH:/path/to/su2/bin  # Linux/macOS
set PATH=%PATH%;C:\path\to\su2\bin  # Windows

# Run demonstration
cd examples
python naca0012_baseline.py
```

Expected runtime: 5-15 minutes depending on hardware.

## Expected Output

### Geometry + Mesh Only

```
============================================================
AeroForge v1.0.0 - NACA 0012 Baseline Demonstration
============================================================

1. Generating NACA 0012 airfoil...
   Points: 201
   Chord: 1.000 m

2. Validating geometry...
   Valid: True
   Chord: 1.000000 m
   Max thickness: 0.120000 (12.00%)
   Max camber: 0.000000
   LE radius: 0.015800
   TE angle: 16.00°

3. Generating Gmsh mesh...
   Nodes: 15234
   Elements: 30128
   Boundary nodes: 456

4. Validating mesh...
   Valid: True
   Quality - Min angle: 22.5°
   Quality - Max aspect ratio: 125.3
   BL - First cell height: 1.00e-05
   BL - Layers: 20

5. Preparing SU2 CFD case...
   Case directory: runs/naca0012_baseline_demo

6. Running SU2 CFD simulation...
   Re = 2.05e+06
   M = 0.088
   α = 2.0°
   Max iterations: 800
   (This requires SU2 8.6.0 executable in PATH)

   SKIPPED: SU2_CFD not found in PATH
   Install SU2 8.6.0 from https://su2code.github.io/downloads/
   Add SU2_CFD.exe to PATH and re-run
```

### With CFD (Full Results)

```
7. Reading CFD results...
   CL = 0.108734
   CD = 0.008858
   CM = -0.002012
   L/D = 12.28
   Iterations: 800
   Converged: True

8. Assessing convergence...
   Converged: True
   density residual reduction: 4.2 orders
   momentum residual reduction: 4.5 orders
   energy residual reduction: 4.1 orders
   cl stability: PASS
   cd stability: PASS
   cm stability: PASS

9. Reference quantities...
   Dynamic pressure: 1254.32 Pa
   Freestream velocity: 45.21 m/s
   Freestream vector: (0.997, 0.035)

============================================================
SUMMARY
============================================================
CL = 0.108734
CD = 0.008858
CM = -0.002012
L/D = 12.28
Converged: True

Reference values (Phase 5, fine mesh):
  CL ≈ 0.1087
  CD ≈ 0.00886
  CM ≈ -0.0020
  L/D ≈ 12.2

**Experimental comparison qualified** — CFD at Re=2.05e6, M=0.088 vs NASA TMR Ladson at Re=6M. Flow physics differ (laminar separation bubble behavior at lower Re). All comparisons qualified due to Reynolds number mismatch.
```

## Output Files

After full run, results are in `runs/naca0012_baseline_demo/`:

```
runs/naca0012_baseline_demo/
├── mesh.su2              # SU2 mesh file
├── config.cfg            # SU2 configuration
├── surface_flow.dat      # Surface Cp, Cf, y+
├── history.csv           # Residuals & forces per iteration
├── convergence.json      # Convergence assessment
└── results.json          # Aerodynamic coefficients
```

## Verification Checklist

After running, verify:

- [ ] Geometry validation passes
- [ ] Mesh validation passes (y+ < 1, 30+ BL layers)
- [ ] SU2 runs without errors
- [ ] Residuals drop ≥ 4 orders of magnitude
- [ ] CL, CD, CM stable in trailing 20% of iterations
- [ ] Results match reference within 2%

## Troubleshooting

### SU2 not found
```bash
# Check PATH
echo $PATH  # Linux/macOS
echo %PATH%  # Windows

# Verify SU2 executable
which SU2_CFD  # Linux/macOS
where SU2_CFD  # Windows

# Add to PATH if needed
export PATH=$PATH:/opt/su2/bin  # Linux/macOS
```

### Gmsh not found
```bash
pip install --force-reinstall gmsh>=4.15.2
```

### Mesh generation fails
```bash
# Check Gmsh version
gmsh --version

# Try with simpler mesh
# Edit naca0012_baseline.py: reduce n_layers or increase first_cell_height
```

### CFD fails to converge
```bash
# Increase max_iter in script (default 800)
# Check SU2 config in runs/naca0012_baseline_demo/config.cfg
# Verify boundary conditions match reference
```

## Customization

Modify `naca0012_baseline.py` to test different conditions:

```python
# Different airfoil
coords = naca4_coordinates("2412", n_points=201, spacing="cosine")

# Different Re, M, α
reynolds = 6.0e6
mach = 0.15
alpha_deg = 1.25

# Different mesh density
bl_config = {"first_cell_height": 5e-6, "growth_rate": 1.15, "n_layers": 40}
```

## CI/CD Integration

This demonstration is run in GitHub Actions CI:

```yaml
# .github/workflows/ci.yml
- name: Run demonstration (no CFD)
  run: |
    cd examples
    python naca0012_baseline.py
  env:
    AEROFORGE_SKIP_CFD: "1"
```

## Reference

- **Phase 5 Report**: `PHASE5_ENGINEERING_REPORT.md`
- **Validation Guide**: `VALIDATION.md`
- **API Reference**: `API_REFERENCE.md`
- **Installation**: `INSTALLATION.md`