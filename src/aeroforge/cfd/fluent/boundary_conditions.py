"""Boundary-condition configuration for Fluent.

Maps AeroForge Phase 3 physical groups to Fluent boundary zones:

- airfoil_wall   -> stationary no-slip wall
- inlet          -> velocity inlet (with AoA-corrected components)
- outlet         -> pressure outlet (gauge pressure = 0)
- farfield_upper -> symmetry
- farfield_lower -> symmetry
- fluid          -> fluid cell zone with configured material

Zone names are verified against the actual imported Fluent zones before
assignment. Zone names may not survive NASTRAN import unchanged, so a
fuzzy-matching strategy is used.
"""

from __future__ import annotations

import math
from typing import Any, Optional

from aeroforge.cfd.config import CFDConfiguration
from aeroforge.cfd.exceptions import ConfigurationError


# Mapping from AeroForge physical group to expected Fluent zone type
BOUNDARY_MAP = {
    "airfoil_wall": "wall",
    "inlet": "velocity-inlet",
    "outlet": "pressure-outlet",
    "farfield_upper": "symmetry",
    "farfield_lower": "symmetry",
}


def _find_zone(boundary_conditions: Any, group_name: str) -> Optional[str]:
    """Find a Fluent boundary zone matching an AeroForge physical group.

    Strategy:
    1. Exact match on group name.
    2. Case-insensitive match.
    3. Contains match (zone name contains group name or vice versa).
    4. First zone of the expected type as a last resort.

    Returns the matched zone name, or None if not found.
    """
    try:
        zones = list(boundary_conditions.keys())
    except Exception:
        return None

    expected_type = BOUNDARY_MAP.get(group_name)

    # 1. Exact match
    if group_name in zones:
        return group_name

    # 2. Case-insensitive exact match
    for z in zones:
        if z.lower() == group_name.lower():
            return z

    # 3. Contains match
    for z in zones:
        if group_name.lower() in z.lower() or z.lower() in group_name.lower():
            return z

    # 4. First zone of expected type
    if expected_type is not None:
        for z in zones:
            try:
                ztype = str(boundary_conditions[z].type).lower()
                if expected_type in ztype:
                    return z
            except Exception:
                continue

    return None


def configure_boundary_conditions(
    session: Any, config: CFDConfiguration
) -> dict[str, str]:
    """Assign boundary conditions to imported Fluent zones.

    Parameters
    ----------
    session : Any
        PyFluent solver session with mesh imported.
    config : CFDConfiguration
        The CFD case configuration.

    Returns
    -------
    dict
        Mapping from AeroForge group name to assigned Fluent zone name.

    Raises
    ------
    ConfigurationError
        If a required zone cannot be found or a condition cannot be set.
    """
    op = config.operating
    bc = session.setup.boundary_conditions

    assignments: dict[str, str] = {}
    warnings: list[str] = []

    ux, uy = config.freestream_velocity_components()

    # ---- airfoil_wall: stationary no-slip wall ----
    wall_zone = _find_zone(bc, "airfoil_wall")
    if wall_zone is None:
        raise ConfigurationError(
            "Could not find 'airfoil_wall' boundary zone in imported mesh. "
            "Boundary-condition assignment cannot proceed."
        )
    try:
        bc[wall_zone].type = "wall"
        bc[wall_zone].wall.motion = "stationary_wall"
        bc[wall_zone].wall.thermal.condition = "temperature"
        bc[wall_zone].wall.thermal.temperature = op.temperature
        assignments["airfoil_wall"] = wall_zone
    except Exception as exc:
        raise ConfigurationError(
            f"Failed to set airfoil_wall boundary on zone '{wall_zone}': {exc}"
        ) from exc

    # ---- inlet: velocity inlet ----
    inlet_zone = _find_zone(bc, "inlet")
    if inlet_zone is None:
        raise ConfigurationError(
            "Could not find 'inlet' boundary zone in imported mesh."
        )
    try:
        bc[inlet_zone].type = "velocity-inlet"
        bc[inlet_zone].velocity_inlet.velocity.magnitude = op.freestream_velocity
        # Set direction components for AoA
        bc[inlet_zone].velocity_inlet.velocity.direction_specification = "components"
        bc[inlet_zone].velocity_inlet.velocity.x_component = ux
        bc[inlet_zone].velocity_inlet.velocity.y_component = uy
        bc[inlet_zone].velocity_inlet.temperature = op.temperature
        assignments["inlet"] = inlet_zone
    except Exception as exc:
        raise ConfigurationError(
            f"Failed to set inlet boundary on zone '{inlet_zone}': {exc}"
        ) from exc

    # ---- outlet: pressure outlet ----
    outlet_zone = _find_zone(bc, "outlet")
    if outlet_zone is None:
        raise ConfigurationError(
            "Could not find 'outlet' boundary zone in imported mesh."
        )
    try:
        bc[outlet_zone].type = "pressure-outlet"
        bc[outlet_zone].pressure_outlet.operating_pressure = op.operating_pressure
        bc[outlet_zone].pressure_outlet.backpressure = op.operating_pressure
        bc[outlet_zone].pressure_outlet.temperature = op.temperature
        assignments["outlet"] = outlet_zone
    except Exception as exc:
        raise ConfigurationError(
            f"Failed to set outlet boundary on zone '{outlet_zone}': {exc}"
        ) from exc

    # ---- farfield_upper / farfield_lower: symmetry ----
    for group in ("farfield_upper", "farfield_lower"):
        zone = _find_zone(bc, group)
        if zone is None:
            warnings.append(
                f"Could not find '{group}' boundary zone; symmetry not applied"
            )
            continue
        try:
            bc[zone].type = "symmetry"
            assignments[group] = zone
        except Exception as exc:
            warnings.append(
                f"Could not set symmetry on zone '{zone}' for '{group}': {exc}"
            )

    # ---- fluid: cell zone material ----
    try:
        cell_zones = session.setup.cell_zone_conditions
        if "fluid" in cell_zones:
            cell_zones["fluid"].material = "air_aeroforge"
    except Exception:
        pass  # material already set in materials.py

    config._boundary_assignments = assignments  # type: ignore[attr-defined]
    config._boundary_warnings = warnings  # type: ignore[attr-defined]

    return assignments


__all__ = ["configure_boundary_conditions", "BOUNDARY_MAP", "_find_zone"]
