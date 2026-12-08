#!/usr/bin/env python
"""Phase 5 study orchestration: run matrix, analysis and artifacts.

Run matrix (all through aeroforge.cfd.su2.case_run.run_case):

  ref_a2       reference case, medium mesh, alpha=+2 deg, Re=2.054e6
  sym_a0       zero-angle symmetry check, medium mesh, alpha=0, Re=2.054e6
  grid_coarse  coarse mesh, alpha=+2 deg (grid-independence level 1)
  grid_fine    fine mesh, alpha=+2 deg (grid-independence level 3)
  dom_large    large domain (2x extent), medium mesh, alpha=+2 deg
  tmr6_a0      TMR conditions (Re=6e6), alpha=0   (Cp vs Gregory & O'Reilly)
  tmr6_a2      TMR conditions (Re=6e6), alpha=+2 (forces vs Ladson)

GEOMETRY DECISION (documented): all Phase 5 simulations use the NASA TMR
2DN00 sharp-trailing-edge NACA 0012 definition.  The classic 4-digit
blunt-TE geometry produces boundary-layer collision slivers at the
trailing edge (Gmsh squeezes the two 1.4%-chord inflation stacks into
the 0.25%-chord TE gap, creating 100+ degenerate cells that destabilise
the solver), whereas the sharp TE lets the layers converge cleanly and
is the community-standard RANS validation geometry.

Each run writes an isolated case directory under
``C:\\AeroForge\\phase5_runs\\<case_id>\\`` with mesh, config, logs,
history, surface solution and a run_manifest.json.

This script is idempotent: completed cases (return code 0 + history)
are skipped unless ``--force`` is given.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, r"C:\AeroForge\src")

from aeroforge.cfd.su2.case_run import (
    run_case, FlowConditions, design_inflation,
)
from aeroforge.meshing.rans_profile import build_mesh_levels

RUNS_ROOT = Path(r"C:\AeroForge\phase5_runs")
GEOMETRY = "tmr_naca0012"


def tmr_conditions(alpha_deg: float) -> FlowConditions:
    """TMR validation conditions: Re = 6e6 at unit chord."""
    base = FlowConditions(alpha_deg=alpha_deg)
    velocity = 6.0e6 * base.dynamic_viscosity / (base.density * base.chord)
    return FlowConditions(
        chord=base.chord, velocity=velocity, density=base.density,
        dynamic_viscosity=base.dynamic_viscosity,
        temperature=base.temperature, alpha_deg=alpha_deg)


def case_definitions():
    """Return the ordered run matrix: (case_id, kwargs)."""
    cond_a2 = FlowConditions(alpha_deg=2.0)
    cond_a0 = FlowConditions(alpha_deg=0.0)
    cond_tmr0 = tmr_conditions(0.0)
    cond_tmr2 = tmr_conditions(2.0)

    layer_a2 = design_inflation(cond_a2, y_plus_target=1.0, n_layers=25)
    layer_a0 = design_inflation(cond_a0, y_plus_target=1.0, n_layers=25)
    layer_t0 = design_inflation(cond_tmr0, y_plus_target=1.0, n_layers=25)
    layer_t2 = design_inflation(cond_tmr2, y_plus_target=1.0, n_layers=25)

    levels = build_mesh_levels(cond_a2)
    lv = {l.name: l for l in levels}

    def level_kwargs(level, cond, layer, iterations=4000, cfl=5.0, **over):
        d = dict(
            cond=cond, layer=layer, geometry=GEOMETRY,
            surface_spacing=level.surface_spacing,
            farfield_spacing=level.farfield_spacing,
            mesh_size_max=level.mesh_size_max,
            farfield_height=10.0, farfield_length=20.0,
            max_iterations=iterations, cfl=cfl,
        )
        d.update(over)
        return d

    return [
        ("ref_a2", level_kwargs(lv["medium"], cond_a2, layer_a2)),
        ("sym_a0", level_kwargs(lv["medium"], cond_a0, layer_a0)),
        ("grid_coarse", level_kwargs(lv["coarse"], cond_a2, layer_a2)),
        ("grid_fine", level_kwargs(lv["fine"], cond_a2, layer_a2)),
        ("dom_large", level_kwargs(lv["medium"], cond_a2, layer_a2,
                                   farfield_height=25.0, farfield_length=50.0)),
        ("tmr6_a0", level_kwargs(lv["medium"], cond_tmr0, layer_t0)),
        ("tmr6_a2", level_kwargs(lv["medium"], cond_tmr2, layer_t2)),
    ]


def main(force: bool = False, only: str = None):
    RUNS_ROOT.mkdir(parents=True, exist_ok=True)
    results = {}

    for case_id, kwargs in case_definitions():
        if only and case_id != only:
            continue
        case_dir = RUNS_ROOT / case_id
        done_marker = case_dir / ".complete"
        if done_marker.exists() and not force:
            print(f"[skip] {case_id} already complete")
            continue

        print(f"\n{'=' * 70}\nRUN: {case_id}")
        print(f"  alpha={kwargs['cond'].alpha_deg} deg, "
              f"V={kwargs['cond'].velocity:.2f} m/s, "
              f"Re={kwargs['cond'].reynolds_number:.3e}, "
              f"domain=({kwargs.get('farfield_height')}c, {kwargs.get('farfield_length')}c)")
        t0 = time.time()
        try:
            result = run_case(str(case_dir), **kwargs)
        except Exception as exc:
            print(f"[FAIL] {case_id}: {exc}")
            results[case_id] = {"error": str(exc)}
            continue

        elapsed = time.time() - t0
        print(f"  return code: {result.return_code}  ({elapsed:.0f}s)")
        print(f"  nodes: {result.mesh_stats['n_nodes']}, "
              f"tri: {result.mesh_stats['n_triangles']}, "
              f"quad: {result.mesh_stats['n_quads']}, "
              f"slivers: {result.mesh_stats['quality'].get('n_sliver_elements')}")

        if result.return_code == 0 and result.history_path and result.history_path.exists():
            done_marker.write_text("ok")
            results[case_id] = {"return_code": 0, "runtime_s": elapsed}
        else:
            results[case_id] = {"return_code": result.return_code,
                                "runtime_s": elapsed}
            print("  --- stdout tail ---")
            print(result.stdout[-2000:])

    RUNS_ROOT.joinpath("study_status.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8")
    print("\nStudy execution finished.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", type=str, default=None)
    args = ap.parse_args()
    main(force=args.force, only=args.only)
