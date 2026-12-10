"""Regression tests for MCP server version reporting and tool registration."""

import sys
import os
from unittest.mock import patch, AsyncMock, MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from importlib.metadata import version as metadata_version


class TestMCPVersionReporting:
    """Test that MCP project-status reports the correct version."""

    def test_mcp_version_matches_distribution_metadata(self):
        """MCP project-status version must match importlib.metadata.version('aeroforge')."""
        from aeroforge.mcp.server import AeroForgeMCPServer
        
        server = AeroForgeMCPServer()
        
        # The handler is an async method; we need to call it properly
        import asyncio
        
        async def get_status():
            return await server._handle_aeroforge_project_status({})
        
        result = asyncio.run(get_status())
        
        # Get the authoritative version from distribution metadata
        expected_version = metadata_version("aeroforge")
        
        assert result["version"] == expected_version, \
            f"MCP version ({result['version']}) != distribution version ({expected_version})"

    def test_mcp_version_not_stale_constant(self):
        """MCP version must not be the stale 0.1.0 constant."""
        from aeroforge.mcp.server import AeroForgeMCPServer
        
        server = AeroForgeMCPServer()
        
        import asyncio
        
        async def get_status():
            return await server._handle_aeroforge_project_status({})
        
        result = asyncio.run(get_status())
        
        assert result["version"] != "0.1.0", "MCP version is still the stale 0.1.0 constant"


class TestMCPToolRegistration:
    """Test that all 14 MCP tools remain registered."""

    def test_all_14_tools_registered(self):
        """All 14 MCP tools must be registered."""
        from aeroforge.mcp.server import get_tool_definitions
        
        tools = get_tool_definitions()
        
        expected_tools = [
            "aeroforge_project_status",
            "aeroforge_generate_airfoil",
            "aeroforge_validate_geometry",
            "aeroforge_generate_mesh",
            "aeroforge_validate_mesh",
            "aeroforge_prepare_cfd_case",
            "aeroforge_run_cfd_case",
            "aeroforge_get_cfd_status",
            "aeroforge_get_cfd_results",
            "aeroforge_assess_convergence",
            "aeroforge_get_optimization_status",
            "aeroforge_inspect_candidate",
            "aeroforge_compare_candidates",
            "aeroforge_generate_report",
        ]
        
        tool_names = [tool.name for tool in tools]
        
        assert len(tools) == 14, f"Expected 14 tools, got {len(tools)}: {tool_names}"
        
        for expected in expected_tools:
            assert expected in tool_names, f"Missing tool: {expected}"

    def test_tool_schemas_preserved(self):
        """Tool schemas must be preserved (not empty, have proper structure)."""
        from aeroforge.mcp.server import get_tool_definitions
        
        tools = get_tool_definitions()
        
        for tool in tools:
            assert tool.name, "Tool must have a name"
            assert tool.description, f"Tool {tool.name} must have a description"
            assert tool.input_schema, f"Tool {tool.name} must have an input schema"
            assert tool.input_schema.get("type") == "object", f"Tool {tool.name} schema must be object type"
            assert "properties" in tool.input_schema, f"Tool {tool.name} schema must have properties"
            assert "additionalProperties" in tool.input_schema, f"Tool {tool.name} schema must have additionalProperties"


class TestMCPProjectStatusStructure:
    """Test that project-status response structure is preserved."""

    def test_project_status_has_required_fields(self):
        """project-status must have all required fields."""
        from aeroforge.mcp.server import AeroForgeMCPServer
        
        server = AeroForgeMCPServer()
        
        import asyncio
        
        async def get_status():
            return await server._handle_aeroforge_project_status({})
        
        result = asyncio.run(get_status())
        
        required_fields = [
            "project",
            "version",
            "phase",
            "python_version",
            "project_root",
            "modules",
            "backends",
            "execution_policy",
            "artifact_directories",
            "security",
            "known_limitations",
        ]
        
        for field in required_fields:
            assert field in result, f"Missing required field: {field}"

    def test_project_status_modules_structure(self):
        """modules field must have expected structure."""
        from aeroforge.mcp.server import AeroForgeMCPServer
        
        server = AeroForgeMCPServer()
        
        import asyncio
        
        async def get_status():
            return await server._handle_aeroforge_project_status({})
        
        result = asyncio.run(get_status())
        
        expected_modules = [
            "geometry",
            "meshing",
            "cfd_su2",
            "cfd_fluent",
            "postprocessing",
            "optimization",
            "mcp",
        ]
        
        for module in expected_modules:
            assert module in result["modules"], f"Missing module: {module}"
            assert isinstance(result["modules"][module], bool), f"Module {module} must be boolean"

    def test_project_status_backends_structure(self):
        """backends field must have expected structure."""
        from aeroforge.mcp.server import AeroForgeMCPServer
        
        server = AeroForgeMCPServer()
        
        import asyncio
        
        async def get_status():
            return await server._handle_aeroforge_project_status({})
        
        result = asyncio.run(get_status())
        
        assert "gmsh" in result["backends"]
        assert "su2" in result["backends"]
        assert "available" in result["backends"]["gmsh"]
        assert "available" in result["backends"]["su2"]
        assert "path" in result["backends"]["su2"]

    def test_project_status_execution_policy_structure(self):
        """execution_policy field must have expected structure."""
        from aeroforge.mcp.server import AeroForgeMCPServer
        
        server = AeroForgeMCPServer()
        
        import asyncio
        
        async def get_status():
            return await server._handle_aeroforge_project_status({})
        
        result = asyncio.run(get_status())
        
        expected_policy = [
            "cfd_execution_enabled",
            "max_cfd_iterations",
            "max_cfd_runtime_seconds",
            "max_concurrent_cfd",
            "max_mesh_elements",
        ]
        
        for key in expected_policy:
            assert key in result["execution_policy"], f"Missing execution policy key: {key}"


class TestMCPFallbackVersion:
    """Test fallback version behavior for uninstalled source checkouts."""

    def test_fallback_reads_pyproject_toml(self, tmp_path):
        """Fallback should read version from pyproject.toml when available."""
        from aeroforge.mcp.server import AeroForgeMCPServer, MCPServerConfig
        
        # Create a temporary pyproject.toml with a known version
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text('[project]\nversion = "9.9.9"\n')
        
        config = MCPServerConfig(project_root=tmp_path)
        server = AeroForgeMCPServer(config=config)
        
        # Mock importlib.metadata.version to raise an exception (simulating uninstalled)
        with patch("importlib.metadata.version", side_effect=Exception("not installed")):
            version = server._get_version_from_pyproject()
            assert version == "9.9.9"

    def test_fallback_returns_unknown_when_no_pyproject(self, tmp_path):
        """Fallback should return 'unknown' when no pyproject.toml exists."""
        from aeroforge.mcp.server import AeroForgeMCPServer, MCPServerConfig
        
        config = MCPServerConfig(project_root=tmp_path)
        server = AeroForgeMCPServer(config=config)
        
        version = server._get_version_from_pyproject()
        assert "unknown" in version.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
