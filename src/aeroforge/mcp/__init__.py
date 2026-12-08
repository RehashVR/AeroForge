"""AeroForge MCP Server - Model Context Protocol integration for AeroForge.

Provides structured tool access to AeroForge's deterministic engineering capabilities:
- Project status and configuration
- Airfoil geometry generation and validation
- Mesh generation and validation
- CFD case preparation, execution, and result retrieval
- Optimization study inspection
- Engineering report generation

All engineering calculations remain in the core AeroForge modules.
The MCP server provides protocol layer, input validation, and workflow orchestration.
"""

from .server import AeroForgeMCPServer, create_server

__all__ = ["AeroForgeMCPServer", "create_server"]
