#!/usr/bin/env python
"""Phase 5 analysis driver: post-process the study run matrix.

Reads completed case directories under ``phase5_runs/``, extracts
coefficients / Cp / Cf / y+, performs the convergence, grid-independence,
domain-sensitivity and experimental-validation analyses, writes a
results JSON, and generates all engineering plots.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, r"C:\AeroForge\src")

from aeroforge.analysis.history import (
    parse_su2_history, history_column, assess_convergence,
)
from aeroforge.analysis.surface import extract_surface
from aeroforge.analysis.forces import (
    ReferenceQuantities, coefficients_from_forces, independent_wall_force,
)
from aeroforge.analysis.grid_convergence import richardson_gci, gci_table
from aeroforge.analysis.metrics import error_metrics
from aeroforge.analysis.experimental import (
    ladson_pre_stall, gregory_cp, interpolate_ladson_cl,
    interpolate_ladson_cd, PROVENANCE, tmr_geometry_note,
)
from aeroforge.analysis import plots

RUNS = Path(r"C:\AeroForge\phase5_runs")
OUT = Path(r"C:\AeroForge\phase5_results")


def last_steady_coeffs(records, window=200):
    """Mean of CL/CD/CM over the trailing window."""
    out = {}
    for col in ("CL", "CD", "CM"):
        vals = [v for v in history_column(records, col) if np.isfinite(v)]
        win = vals[-window:] if len(vals) > window else vals
        out[col] = float(np.mean(win)) if win else float("nan")
        out[col + "_range"] = (float(max(win) - min(win)) if win else float("nan"))
    return out


def process_case(case_id: str):
    d = RUNS / case_id
    if not d.exists():
        return None
    manifest = json.loads((d / "run_manifest.json").read_text(encoding="utf-8"))
    history = d / "history.csv"
    surface = d / "surface_flow.vtu"

    recs = parse_su2_history(str(history)) if history.exists() else []
    conv = assess_convergence(recs, max_iterations_configured=manifest["config"]["max_iterations"])

    coeffs = last_steady_coeffs(recs)

    # Reference quantities for this case (from manifest conditions)
    c = manifest["conditions"]
    ref = ReferenceQuantities(
        chord=c["chord_m"], velocity=c["velocity_ms"], density=c["density_kgm3"],
        dynamic_viscosity=c["viscosity_Pas"], temperature=c["temperature_K"],
        alpha_deg=c["alpha_deg"])

    surf = extract_surface(str(surface)) if surface.exists() else None

    return {
        "case_id": case_id,
        "manifest": manifest,
        "n_records": len(recs),
        "convergence": {
            "converged": conv.converged,
            "hit_iteration_limit": conv.hit_iteration_limit,
            "min_residual_orders": conv.min_residual_orders,
            "residuals": [
                {"column": r.column, "orders": r.orders,
                 "drop_achieved": r.drop_achieved}
                for r in conv.residual_summaries],
            "forces": [
                {"coefficient": f.coefficient, "mean": f.mean,
                 "relative_range": f.relative_range,
                 "sign_changes": f.sign_changes, "stable": f.stable}
                for f in conv.force_stabilities],
            "reasons": conv.reasons,
        },
        "coefficients": coeffs,
        "surface_yplus": surf.yplus_stats if surf else None,
        "reference_verification": {k: {"computed": v[0], "expected": v[1],
                                       "ok": v[2]}
                                   for k, v in ref.verify().items()},
        "surface_path": str(surface) if surface.exists() else None,
        "history_path": str(history) if history.exists() else None,
        "_records": recs,
        "_surf": surf,
        "_ref": ref,
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    plots_dir = OUT / "plots"
    results = {}

    for case_id in sorted(p.name for p in RUNS.iterdir() if p.is_dir()):
        r = process_case(case_id)
        if r is None:
            continue
        results[case_id] = r
        conv = r["convergence"]
        print(f"{case_id}: iters={r['n_records']} converged={conv['converged']} "
              f"min_orders={conv['min_residual_orders']:.2f} "
              f"CL={r['coefficients'].get('CL', float('nan')):.4f} "
              f"CD={r['coefficients'].get('CD', float('nan')):.5f}")

    # ------------------------------------------------------------------
    # Reference case detail
    # ------------------------------------------------------------------
    ref_case = results.get("ref_a2")
    if ref_case and ref_case["_surf"] is not None:
        surf = ref_case["_surf"]
        case_id = "ref_a2"
        plots.plot_cp_comparison(surf, case_id, plots_dir / "cp_reference")
        plots.plot_cf(surf, case_id, plots_dir / "cf_reference")
        plots.plot_yplus(surf, case_id, plots_dir / "yplus_reference")
        plots.plot_convergence(ref_case["_records"], case_id,
                               plots_dir / "residuals_reference")
        plots.plot_force_history(ref_case["_records"], case_id,
                                 plots_dir / "forces_reference")

        # Independent surface-force integration check
        pts, arrays = __import__(
            "aeroforge.analysis.surface", fromlist=["read_vtu_appended"]
        ).read_vtu_appended(ref_case["surface_path"])
        p = np.ravel(arrays["Pressure"])
        cf = np.ravel(arrays["Skin_Friction_Coefficient"])
        q_inf = ref_case["_ref"].dynamic_pressure
        tau_wall = cf * q_inf  # Cf = tau_w / q_inf
        labels = __import__(
            "aeroforge.analysis.surface", fromlist=["classify_surfaces"]
        ).classify_surfaces(pts)
        # Wall nodes are those on the airfoil surface: the VTU contains only
        # the plotted marker (airfoil_wall), so all points are wall nodes.
        fx, fy, mz = independent_wall_force(pts[:, :2], p, tau_wall,
                                            ref_case["_ref"].alpha_deg)
        indep = coefficients_from_forces(
            *__import__("aeroforge.analysis.forces", fromlist=["project_forces"])
            .project_forces(fx, fy, ref_case["_ref"].alpha_deg),
            q_inf, 1.0, 1.0)
        results[case_id]["independent_integration"] = indep
        print(f"Independent wall integration: CL={indep['CL']:.4f} "
              f"CD={indep['CD']:.5f} CM={indep['CM']:.4f} "
              f"(SU2: CL={ref_case['coefficients']['CL']:.4f} "
              f"CD={ref_case['coefficients']['CD']:.5f})")

    # ------------------------------------------------------------------
    # Grid independence (coarse/medium/fine at alpha=2)
    # ------------------------------------------------------------------
    grid = {}
    for name in ("grid_coarse", "ref_a2", "grid_fine"):
        key = {"ref_a2": "medium"}.get(name, name.replace("grid_", ""))
        if name in results and "CL" in results[name]["coefficients"]:
            h_est = _effective_h(results[name])
            grid[key] = {"CL": results[name]["coefficients"]["CL"],
                         "CD": results[name]["coefficients"]["CD"],
                         "CM": results[name]["coefficients"]["CM"],
                         "h": h_est,
                         "n_cells": results[name]["manifest"]["mesh"]["stats"]["n_volume_elements"],
                         "converged": results[name]["convergence"]["converged"]}
    if len(grid) == 3:
        r = 1.4  # refinement ratio between levels
        gci = {}
        for coeff in ("CL", "CD", "CM"):
            gci[coeff] = richardson_gci(
                grid["fine"][coeff], grid["medium"][coeff],
                grid["coarse"][coeff], r, coeff)
        results["grid_study"] = {
            "levels": grid,
            "refinement_ratio": r,
            "gci": {k: {"fine": v.fine, "medium": v.medium, "coarse": v.coarse,
                        "monotonic": v.monotonic,
                        "observed_order": v.observed_order,
                        "richardson_estimate": v.richardson_estimate,
                        "gci_fine": v.gci_fine,
                        "gci_medium": v.gci_medium,
                        "note": v.monotonicity_note}
                    for k, v in gci.items()},
            "table": gci_table(gci),
        }
        print("\n=== Grid independence ===")
        print(gci_table(gci))
        plots.plot_grid_convergence(
            {"coarse": grid["coarse"], "medium": grid["medium"],
             "fine": grid["fine"]},
            {"coarse": grid["coarse"]["h"], "medium": grid["medium"]["h"],
             "fine": grid["fine"]["h"]},
            "NACA0012 SST Re=2.05e6", plots_dir / "grid_convergence")

    # ------------------------------------------------------------------
    # Domain sensitivity
    # ------------------------------------------------------------------
    domains = {}
    if "ref_a2" in results and "CL" in results["ref_a2"]["coefficients"]:
        domains["H10_L20"] = {k: results["ref_a2"]["coefficients"][k]
                              for k in ("CL", "CD", "CM")}
    if "dom_large" in results and "CL" in results["dom_large"]["coefficients"]:
        domains["H25_L50"] = {k: results["dom_large"]["coefficients"][k]
                              for k in ("CL", "CD", "CM")}
    if len(domains) == 2:
        # Relative influence of the domain on each coefficient
        (n1, d1), (n2, d2) = list(domains.items())
        rel = {k: abs(d2[k] - d1[k]) / max(abs(d1[k]), 1e-12)
               for k in ("CL", "CD", "CM")}
        results["domain_sensitivity"] = {
            "domains": domains,
            "relative_change": rel,
            "note": ("Farfield at H=10c/L=20c vs H=25c/L=50c. "
                     "Per the TMR, a 500c farfield (or point-vortex "
                     "correction) is required for benchmark-grade force "
                     "levels; these values quantify the near-domain "
                     "sensitivity only."),
        }
        print("\n=== Domain sensitivity ===")
        print(f"  relative change: "
              + ", ".join(f"{k}={v * 100:.2f}%" for k, v in rel.items()))
        plots.plot_domain_sensitivity(domains, plots_dir / "domain_sensitivity")

    # ------------------------------------------------------------------
    # Symmetry check
    # ------------------------------------------------------------------
    if "sym_a0" in results and "CL" in results["sym_a0"]["coefficients"]:
        cl0 = results["sym_a0"]["coefficients"]["CL"]
        results["symmetry_check"] = {
            "alpha": 0.0, "CL": cl0,
            "abs_CL": abs(cl0),
            "pass": abs(cl0) < 0.005,
            "note": ("Symmetric NACA 0012 at alpha=0: |CL| must be ~0 "
                     "(tolerance 0.005 covers numerical asymmetry)."),
        }

    # ------------------------------------------------------------------
    # Angle-of-attack / force-sign verification
    # ------------------------------------------------------------------
    if "ref_a2" in results and "CL" in results["ref_a2"]["coefficients"]:
        results["alpha_sign_check"] = {
            "alpha": 2.0,
            "CL": results["ref_a2"]["coefficients"]["CL"],
            "pass": results["ref_a2"]["coefficients"]["CL"] > 0,
            "note": "At +2 deg, physically correct lift is positive.",
        }

    # ------------------------------------------------------------------
    # Experimental validation (TMR geometry runs)
    # ------------------------------------------------------------------
    validation = {
        "data_sources": PROVENANCE,
        "geometry_matching": tmr_geometry_note(),
    }
    ladson_a, ladson_cl, ladson_cd = ladson_pre_stall()

    # Forces: tmr_a2 vs Ladson (Re=6e6, tripped)
    if "tmr_a2" in results and "CL" in results["tmr_a2"]["coefficients"]:
        cl_cfd = results["tmr_a2"]["coefficients"]["CL"]
        cd_cfd = results["tmr_a2"]["coefficients"]["CD"]
        cl_exp = interpolate_ladson_cl(2.0)
        cd_exp = interpolate_ladson_cd(2.0)
        metrics = error_metrics([cl_cfd, cd_cfd], [cl_exp, cd_exp])
        validation["forces_alpha2"] = {
            "cfd": {"CL": cl_cfd, "CD": cd_cfd},
            "experiment": {"CL": cl_exp, "CD": cd_exp,
                           "source": "Ladson (Re=6e6, tripped, interpolated)"},
            "metrics": metrics,
            "conditions": {
                "reynolds": 6.0e6, "tripped": True,
                "note": ("Fully turbulent CFD compared with tripped "
                         "experimental data per TMR guidance."),
            },
        }

    # Cp: tmr_a0 vs Gregory & O'Reilly (alpha=0, Re=2.88e6)
    if "tmr_a0" in results and results["tmr_a0"]["_surf"] is not None:
        surf = results["tmr_a0"]["_surf"]
        exp_x, exp_cp = gregory_cp(0.0)
        metrics_cp = error_metrics(surf.cp_upper, exp_cp, surf.x_upper, exp_x)
        validation["cp_alpha0"] = {
            "cfd": "tmr_a0 upper-surface Cp (SU2 Pressure_Coefficient)",
            "experiment": "Gregory & O'Reilly upper-surface Cp",
            "metrics": metrics_cp,
            "conditions": {
                "cfd_reynolds": 6.0e6,
                "experiment_reynolds": 2.88e6,
                "note": ("Cp comparison spans Reynolds numbers: pressure "
                         "distributions are weakly Reynolds-dependent at "
                         "low Mach, but this is a qualification, not an "
                         "exact match."),
            },
        }
        plots.plot_cp_exp_overlay(
            surf, "tmr_a0", exp_x, exp_cp,
            plots_dir / "cp_validation_tmr_a0",
            "Gregory & O'Reilly (Re=2.88e6, digitized)")
        plots.plot_cp_comparison(surf, "tmr_a0", plots_dir / "cp_tmr_a0")
        plots.plot_yplus(surf, "tmr_a0", plots_dir / "yplus_tmr_a0")
        plots.plot_cf(surf, "tmr_a0", plots_dir / "cf_tmr_a0")

    # Polar plot from all available alpha points at Re=2.05e6 (standard
    # geometry, engineering reference) plus TMR points
    polar_cases = {}
    if "ref_a2" in results and "CL" in results["ref_a2"]["coefficients"]:
        polar_cases[2.0] = (results["ref_a2"]["coefficients"]["CL"],
                            results["ref_a2"]["coefficients"]["CD"])
    if "sym_a0" in results and "CL" in results["sym_a0"]["coefficients"]:
        polar_cases[0.0] = (results["sym_a0"]["coefficients"]["CL"],
                            results["sym_a0"]["coefficients"]["CD"])
    if polar_cases:
        plots.plot_polar(polar_cases, ladson_a, ladson_cl, ladson_cd,
                         plots_dir / "polar_comparison",
                         "AeroForge SST (standard 0012, Re=2.05e6)")
        validation["polar_cfd_points"] = {str(a): {"CL": v[0], "CD": v[1]}
                                          for a, v in polar_cases.items()}

    results["validation"] = validation
    print("\n=== Validation ===")
    print(json.dumps({k: v for k, v in validation.items()
                      if k != "data_sources"}, indent=2, default=str)[:3000])

    # ------------------------------------------------------------------
    # Serialize (drop non-serialisable internals)
    # ------------------------------------------------------------------
    def clean(obj):
        if isinstance(obj, dict):
            return {k: clean(v) for k, v in obj.items()
                    if not k.startswith("_")}
        if isinstance(obj, list):
            return [clean(v) for v in obj]
        if isinstance(obj, (np.floating, np.integer)):
            return obj.item()
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return obj

    (OUT / "phase5_results.json").write_text(
        json.dumps(clean(results), indent=2, default=str), encoding="utf-8")
    print(f"\nResults written to {OUT / 'phase5_results.json'}")
    print(f"Plots written to {plots_dir}")


def _effective_h(case_result) -> float:
    """Effective grid spacing from the mesh stats (2D: sqrt(A/N_cells))."""
    stats = case_result["manifest"]["mesh"]["stats"]
    n_cells = stats["n_volume_elements"]
    # Domain area from the manifest conditions: (2*H) x (2*L)
    # (exact area minus airfoil area; difference negligible for h estimate)
    # H/L are not in the manifest stats; reconstruct from case id is fragile.
    # Use the node-count-based estimate instead: h ~ sqrt(2 * A / N_nodes),
    # where A is domain area. Store domain extents in the manifest via
    # mesh stats when available.
    dom = stats.get("domain_area_m2")
    if dom:
        return math.sqrt(dom / n_cells)
    # Fallback: use triangle count and a nominal area ratio per case id
    return math.sqrt(_nominal_area(case_result) / n_cells)


def _nominal_area(case_result) -> float:
    c = case_result["manifest"]["conditions"]["chord_m"]
    # Default domain H=10c, L=20c => 40c x 20c = 800 c^2
    return 800.0 * c * c


if __name__ == "__main__":
    main()
