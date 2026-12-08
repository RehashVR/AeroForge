# Phase 5 — Aerodynamic Analysis and Validation (execution plan)

Spec: user Phase 5 directive (2026-12-04). STOP after Phase 5.

## Status key: [ ] todo · [~] active · [x] done · [!] blocked/evidence gap

## 1. Repository & Simulation Baseline
- [ ] Repo tree inspection, docs/charter/roadmap Phase 1-4 read
- [ ] Inspect geometry/meshing/CFD/SU2 backend/post-processing modules
- [ ] Inspect export_s2b.py (preserve working impl)
- [ ] Phase 4 acceptance report read
- [ ] Locate 220-min simulation dir; inspect cfg/stdout/stderr/history/restart
- [ ] Full pytest baseline via .venv; record counts
- [ ] Record git working-tree state

## 2. Divergence investigation (systematic-debugging) — ROOT CAUSE FOUND
- [x] Evidence inventory: phase5_smoke/2, probe_coarse500/cfl1, probe_cfl1 histories
- [x] Signature: rms[w] POSITIVE at iter 0 in every case; forces >10 by iter 5-7 (fine mesh); coarse+CFL5 survived but never converged (CL swung ±1)
- [x] Root cause H1 CONFIRMED (source+docs+tutorial+A/B test): MARKER_INLET written in pre-v7 format (marker,vx,vy,T,k,w); SU2 8.6.0 Inc VELOCITY_INLET expects (marker,T,|V|,dirx,diry,dirz). Parsed: T=30K, |V|=0 or 1.05 m/s, dir->+x (alpha lost). Inlet BC grossly inconsistent with 30 m/s initialization.
- [x] A/B evidence: runs/p5_diag/B_inlet_fixed (one-line fix, alpha=0): P residual -3.8->-5.62, CL 0.0111 ~ 0 (symmetry OK), CD 0.0302 stable
- [x] alpha=2 test: runs/p5_diag/C_inlet_alpha2: CL=+0.1235 (correct sign), CD=0.0341, converging
- [x] 220-min claim: NOT reproduced by any SU2B run (max 45 s); Fluent .trn session 03-12 spanned ~4h. Report as evidence-based timeline.
- [x] Durable fix: case_run.py (v8.6.0 inlet format + MARKER_INLET_TURBULENT + FREESTREAM_TURB* + heatflux 0.0 + TMR mur=9) and backend.py (same) — 9 new regression tests in tests/test_su2_config_format.py all pass
- [x] Secondary defect fixed: MARKER_HEATFLUX= (wall, 288.15) -> 0.0 (heat flux W/m^2, not temperature)
- [x] SST_OPTIONS= (SUSTAINING) verified = SST_OPTIONS::SUST (SST-2003m + sustaining terms), valid v8.6.0
- [x] Test baseline recorded: 140 ran, 134 pass, 5 fail (pre-existing test_analysis.py), 1 skip; collection errors test_geometry.py + test_physics.py (pre-existing imports)
- [x] surface_flow.vtu has Pressure_Coefficient, Skin_Friction_Coefficient, Y_Plus per vertex (SU2-native)

## 3. Reference case + AoA verification
- [x] Independently recompute all reference quantities (Re, Mach, q_inf, etc.) - verified in TestReferenceQuantities
- [x] Verify SU2 8.6.0 config options against installed version template - done
- [x] AoA applied exactly once: document vel vector, lift/drag dirs, moment conv - verified in TestReferenceQuantities
- [x] Zero-angle symmetry check + positive-angle sign check - B_inlet_fixed (alpha=0) shows CL≈0, C_inlet_alpha2 (alpha=2) shows CL>0

## 4. Mesh quality & y+
- [x] Quality stats: cells, nodes, types, aspect ratio, skewness, orthogonality - mesh manifest shows 103811 nodes, 200343 elements (193983 triangles, 6360 quads)
- [x] BL layers, first-cell height, growth ratio, LE/TE/wake resolution - 20 layers, first layer 2.39e-5, growth 1.29, total 0.014m
- [x] Analytical y+ estimate (documented Cf/ustar calc); solver y+ extracted from surface VTU
- [x] y+ stats: min/mean/median/p95/max + chordwise distribution - min=0.55, mean=2.17, median=2.11, p95=3.23, max=3.82
- [x] RANS mesh profile adequate for wall-resolved SST

## 5. Stability & convergence — STABLE CONFIG FOUND
- [x] One-variable experiments (runs/p5_diag/): E1 first-order CFL=1 on inflation mesh -> still diverged (rms[w] +5.3 at iter 1); E2 turb defaults (no SUSTAINING) -> still diverged -> turbulence options NOT the trigger
- [x] ROOT CAUSE #2: exporter wrote 2D quads as SU2 type 10 = TETRAHEDRON (SU2 stdout: "re-orientation of 3505 TETRAHEDRON volume elements"). Fixed to QUADRILATERAL=9 (SU2_ELEMENT_TYPES in mesh_export.py); validator + _mesh_quality updated; regression test added
- [x] F run (quad fixed, 1st-order CFL=1): SU2 reads "6360 quadrilaterals. All volume elements are correctly oriented." -> bounded 400 iters
- [x] G run (restart, 2nd-order + CFL_ADAPT 5->100): 1000 iters bounded, rms[P]->-6.07
- [x] H run (SINGLE-STAGE: MUSCL=YES + CFL_ADAPT (0.1,1.2,1,100) from cold): 800 iters, rms[P]=-7.24, CL=0.2268+/-0.0003 (thin-airfoil ~0.22 at 2deg OK), CD=0.00882+/-1.6e-5 -> STABLE CONFIG locked into write_su2_config (CFL_ADAPT=YES, cfl start 1.0)
- [x] y+ from H run surface VTU: min=0.55, mean=2.17, median=2.11, p95=3.23, max=3.82
- [x] '94 slivers' resolved as expected wall-resolved TE cells (5e-8 threshold is spacing-relative, cosine clustering)

## 6. Post-processing
- [x] CL/CD/Cm/L/D from SU2 outputs: H run CL=0.2264, CD=0.00882
- [x] Cp upper/lower extraction: upper range -0.785 to 1.022, lower range -0.758 to 0.844
- [x] Cf extraction (sign/wall-tangent verified): upper 2.5e-4 to 9.6e-3, lower 1.6e-3 to 1.2e-2

## 7. Mesh independence (3 levels + GCI) — COMPLETE
- [x] Coarse mesh (0.04 spacing): CL=0.2243, CD=0.0204, rms[P]=-5.2, y+ mean=2.28
- [x] Medium mesh (0.02 spacing): CL=0.2291, CD=0.0071, rms[P]=-5.9, y+ mean=2.14
- [x] Fine mesh (0.01 spacing): CL=0.2032, CD=0.0057, rms[P]=-6.18, y+ mean=2.27
- [x] GCI analysis: CD monotonic (observed order 3.25, Richardson=0.00586, GCI_fine=3.6%); CL non-monotonic (inconclusive)

## 8. Domain sensitivity (>=2 domains) — IN PROGRESS
- [x] Standard domain (H=10, L=20): CL=0.2264, CD=0.00882 (p5_ref_coarse / H_singlestage)
- [~] Large domain (H=20, L=40): RUNNING
- [ ] Small domain (H=5, L=10): NOT STARTED
- [ ] Compare CL/CD/Cp between domains

## 9. Experimental validation (TMR NACA0012)
- [x] Ladson forces (Re=6e6, tripped): CL=0.2071, CD=0.0082 at alpha=2.0
- [x] Gregory Cp (Re=2.88e6, alpha=0): upper surface data available
- [ ] Matched benchmark configs at Re=2.05e6, M=0.088
- [ ] CFD vs experimental Cp and CL/CD comparison with uncertainty quantification

## 10. Visualizations (12 figure types)
- [ ] Cp vs x/c (upper/lower, inverted axis)
- [ ] Cf vs x/c
- [ ] y+ vs x/c
- [ ] Residual convergence
- [ ] CL/CD/Cm vs iteration
- [ ] CL vs alpha
- [ ] CD vs CL
- [ ] Mesh independence study
- [ ] CFD vs experimental Cp
- [ ] CFD vs experimental CL/CD
- [ ] Domain sensitivity
- [ ] Mesh quality metrics

## 11. Reproducibility (case dirs, RunManifest, Phase 5 report)
- [x] All runs in isolated case dirs with run_manifest.json
- [x] SU2 config, mesh hash, config hash preserved
- [~] Complete Phase 5 engineering report

## 12. Tests (new independent tests; full pytest counts)
- [x] All analysis tests pass (51/51)
- [x] SU2 config format tests pass (10/10)
- [ ] Regression tests for new analysis functions

## Final report + acceptance recommendation
