# AeroForge

**AeroForge** is an AI-powered aerodynamic design, CFD automation, analysis, and optimization platform.

## Purpose
The platform automates the aerodynamic engineering workflow from geometry creation/import through geometry validation, meshing, CFD setup, simulation, post-processing, verification and validation, and aerodynamic optimization.

## Initial Focus
- **2D external aerodynamic analysis of airfoils**
- **ANSYS Fluent** as the initial CFD backend
- AI-powered design space exploration and optimization

## Quick Start
Currently in Phase 0: project setup and environment verification.

See `ROADMAP.md` for the development roadmap and milestones.

## Requirements
- Python 3.12+
- ANSYS Fluent 26.1 (Student edition verified)
- Scientific Python libraries: numpy, pandas

## Installation
```bash
# Clone the repository
git clone https://github.com/yourusername/aeroforge.git
cd aeroforge

# Install dependencies
pip install -r requirements.txt

# Verify Fluent automation
python -c "import ansys.fluent.mcp; print('Fluent MCP available')"
```

## Repository Structure
```
aeroforge/
├── PROJECT_CHARTER.md
├── ARCHITECTURE.md
├── ROADMAP.md
├── ENVIRONMENT_AUDIT.md
├── README.md
├ aeroforge/
│   ├── __init__.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── physics.py
│   │   └── utils.py
│   ├── geometry/
│   │   ├── __init__.py
│   │   import_airfoil.py
│   │   └── validation.py
│   ├── meshing/
│   │   ├── __init__.py
│   │   └── generator.py
│   ├── cfd/
│   │   ├── __init__.py
│   │   └── fluent.py
│   ├── optimization/
│   │   ├── __init__.py
│   │   └── doe.py
│   └── ai/
│       ├── __init__.py
│       └── agent.py
└── tests/
    ├── test_physics.py
    ├── test_geometry.py
    ├── test_mesh.py
    └── test_fluent.py
```

## Development Status
- Phase 0: ✅ Complete (charter, architecture, roadmap, environment audit, README)
- Phase 1-7: Planned (see ROADMAP.md)

## License
TBD - will be specified upon initial release.