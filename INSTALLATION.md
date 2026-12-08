# Installation Guide

## System Requirements

- **Python**: 3.12 or higher
- **Gmsh**: 4.15.2+ (Python package + executable)
- **SU2**: 8.6.0 Harrier (executable)
- **ANSYS Fluent**: Optional (for Fluent backend only)

## Quick Installation

```bash
# 1. Create and activate a Python 3.12+ virtual environment
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

# 2. Install AeroForge package
pip install -e .

# 3. Install Gmsh 4.15.2+ (Python package + executable)
pip install gmsh>=4.15.2

# 4. Install SU2 8.6.0 (Harrier) executable
# Download from: https://su2code.github.io/downloads/
# Add to PATH

# 5. Verify installation
python -c "from aeroforge.geometry.naca4 import naca4_coordinates; print('OK')"
python -m pytest
```

## External Dependencies

### Gmsh 4.15.2+
Required for mesh generation. AeroForge uses the Gmsh Python package and executable.

**Windows:**
```bash
# Using pip (includes executable)
pip install gmsh>=4.15.2

# Or download from https://gmsh.info/download/
```

**Linux/macOS:**
```bash
# Using package manager
sudo apt-get install gmsh  # Ubuntu/Debian
brew install gmsh          # macOS

# Or pip install (includes executable)
pip install gmsh>=4.15.2
```

### SU2 8.6.0 Harrier
Required for CFD simulations.

**Download:** https://su2code.github.io/downloads/

**Windows:**
1. Download SU2 8.6.0 Harrier for Windows
2. Extract and add `SU2_CFD.exe` to PATH
4. Verify: `SU2_CFD.exe --version` should show `8.6.0`

**Linux/macOS:**
```bash
# From package manager
sudo apt-get install su2  # Ubuntu/Debian
brew install su2           # macOS

# Or build from source
git clone https://github.com/su2code/SU2.git
cd SU2
./bootstrap
./configure --enable-mpi --with-cc=mpicc --with-cxx=mpicxx
make -j$(nproc)
sudo make install
```

### ANSYS Fluent (Optional)
Only required if using the Fluent backend for CFD.

```bash
# Ensure ANSYS Fluent is installed and licensed
# Configure path in AeroForge settings
```

## Python Environment

```bash
# Create virtual environment (Python 3.12+)
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

# Install AeroForge in development mode
pip install -e .

# Or install from built package
pip install dist/aeroforge-1.0.0-py3-none-any.whl
```

## Development Installation

```bash
# Clone repository
git clone https://github.com/RehashVR/AeroForge.git
cd AeroForge

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
.venv\Scripts\activate     # Windows

# Install in development mode with dev dependencies
pip install -e .[dev]

# Install test dependencies
pip install pytest pytest-cov
```

## Verification

```bash
# Verify core imports
python -c "from aeroforge.geometry.naca4 import naca4_coordinates; print('OK')"

# Run tests
python -m pytest tests/ -v

# Verify external tools
python -c "import gmsh; print('Gmsh:', gmsh.__version__)"
```

## Troubleshooting

### Gmsh not found
```bash
# Ensure gmsh executable is in PATH
which gmsh  # Linux/macOS
where gmsh  # Windows

# Reinstall with pip
pip install --force-reinstall gmsh>=4.15.2
```

### SU2 not found
```bash
# Check SU2_CFD in PATH
which SU2_CFD     # Linux/macOS
where SU2_CFD     # Windows

# Add to PATH if needed
export PATH=$PATH:/path/to/su2/bin  # Linux/macOS
set PATH=%PATH%;C:\path\to\su2\bin  # Windows
```

### Python import errors
```bash
# Reinstall in development mode
pip install -e .

# Check Python path
python -c "import sys; print('\n'.join(sys.path))"
```

## Platform-Specific Notes

### Windows
- Use `python -m venv .venv` and `.venv\Scripts\activate`
- Use `where` command to check executables in PATH
- SU2 executable: `SU2_CFD.exe`
- Gmsh: `gmsh.exe`

### Linux
```bash
sudo apt-get update
sudo apt-get install python3.12-venv gmsh
# SU2 from source or package manager
```

### macOS
```bash
brew install python@3.12 gmsh
# SU2 from source or package manager
```

## Verification Checklist

After installation, verify:

- [ ] `python -c "import aeroforge; print('OK')"`
- [ ] `python -c "from aeroforge.geometry.naca4 import naca4_coordinates; print('OK')"`
- [ ] `python -c "import gmsh; print(gmsh.__version__)"`
- [ ] `SU2_CFD --version` shows `8.6.0`
- [ ] `python -m pytest tests/ -v` passes
- [ ] `aeroforge-mcp --help` works (if MCP installed)