# Supervisor Software Release Inventory (`SUPERVISOR_RELEASE_01`) — `Adaptive_Remeshing_PFF`

- **Prepared For:** Prof. Stephan Roth (TU Bergakademie Freiberg) — Supervisor Review Candidate (`SUPERVISOR_REVIEW_CANDIDATE`)
- **Source Revision:** `cb19de4ceccb8f2930fc9bddfb006541f36e65b5` (main; updated upon final code freeze target `2026-12-13`)
- **Delivery Policy:** Offline preparation only (`0` PBS submissions; no email or external publication without explicit user authorization).
- **Portability Guarantee:** Zero dependencies on Antigravity, ChatGPT, PAD, Tampermonkey, personal Windows paths, personal HPC scratch directories, SSH keys, or notification tokens.

---

## 1. Minimum Complete Portable Dependency Set

| Release Target Path (`Adaptive_Remeshing_PFF/`) | Authoritative Repository Source(s) | Verification / Status Classification |
| --- | --- | --- |
| `uel/f42_mixed_uel_v1_frozen.for` | `models/pandey_kumar_mode1/289_method_c_demo_case/f42_mixed_uel.for` (`CE8D5EDC...`) | **VALIDATED (Historical Case 1 / Method C Cost Suite)** |
| `uel/f42_mixed_uel_v3_r2_constrained.for` | `models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for` (`DF936C9F...`) | **VALIDATED (Case 3 Coupled Constrained PDAS Serial)** |
| `uel/f42_mixed_uel_v3_r2_incr_u.for` | `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/f42_mixed_uel_v3_r2_incr_u.for` (`244B5A2C...`) | **EXPERIMENTAL (In Live Control-A Qualification `1426917`)** |
| `src/conformal_f1852_remesher.py` | `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/conformal_f1852_remesher.py` | Conformal Q4/T3 `F1852_MEASURED_DRIVER` remeshing |
| `src/isoparametric_gp_transfer.py` | `scripts/state_transfer/isoparametric_gp_transfer.py` (`6B421EB1...`) | Verified shared isoparametric Gauss-point history transfer |
| `src/state_transfer_and_deck.py` | `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/state_transfer_and_deck.py` | High-precision deck serializer (`INCR_U` + standard modes) |
| `src/scientific_evaluator.py` | `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/hpc_controller.py` + `stage_l_full_scale.py` residual auditor | Independent mechanical/phase/PDAS/irreversibility/energy auditor |
| `src/case1_driver.py` | `models/pandey_kumar_mode1/291_method_c_case1/case1_single_job_orchestrator.py` + `generate_case1_adaptive_corridor_mesh.py` | Portable Case 1 Mode-I benchmark driver (strip personal paths) |
| `benchmarks/Case_1/` | `models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_*.inp` + `results/validation/cost_analysis_extended/case1_*` | **PRIMARY COMPLETE BENCHMARK** (Normal `1425082` vs Adaptive `1425061`, `3.83x` speedup, `71.56%` elem reduction) |
| `benchmarks/Case_3/` | `results/validation/evidence_stage_n1_imfd026_r1/PK_C3_STAGE_N1_C0_CONSTR.inp` (`1401D358...`) + `c3_controls_summary.json` + Control-A / resolved-donor outputs | **SUPPLEMENTARY ADVANCED BENCHMARK** (explicitly labels experimental `INCR_U` & open `CASE3-ENERGY-01`) |
| `reference_results/` | `results/validation/cost_analysis_extended/case1_*`, `case3_*`, `results/figures/method_c_case3_n2/*` | Authentic CSV/JSON/PNG data pinned to source revisions |
| `tests/` | Portable subset of `tests/unit/test_case3_package312_n2_n3_hpc.py` + smoke test script | Offline numerical + residual + state-transfer regression checks |
| `manuals/` | New clean LaTeX/Markdown -> PDF builds: `Installation_Manual.pdf`, `User_Manual.pdf`, `Technical_Manual.pdf` | Pending `SUPERVISOR_RELEASE_03` (built from actual verified code) |

---

## 2. Missing / Portability-Cleanup Checklist (For `SUPERVISOR_RELEASE_02`..`04`)

1. **Strip Hardcoded Paths:** Replace `/scratchtemp/pr21vyci/...` and `D:\Master thesis\Adaptive remeshing\...` in `case1_single_job_orchestrator.py` and `state_transfer_and_deck.py` with relative `--workdir` / `--abaqus-cmd` CLI arguments and `config/*.json`.
2. **Unified CLI Entrypoint (`run_benchmark.py`):** Support `--benchmark Case_1|Case_3`, `--mode conventional|adaptive|verify-offline`, `--workdir <dir>`, `--abaqus-cmd abaqus`, `--cpus 1` (serial default; note `CASE3-PARALLEL-01` OPEN).
3. **Requirements & Environment Check:** Pin tested `numpy`, `scipy`, `matplotlib`, `pytest` versions in `requirements.txt` and provide a `--check-env` command verifying Python, Abaqus, and Fortran compiler (`ifort`/`ifx`) availability.
4. **Honest Capability Matrix (`KNOWN_LIMITATIONS.md`):** Clearly separate validated Method A (Cases 1/2/3/5), historical Method C cost suite (Case 1 `1425061` vs `1425082`), Case 3 constrained PDAS N1 (`imfd026`), experimental `INCR_U` Control-A (`1426917`) and resolved-donor development, open `CASE3-ENERGY-01`, and open `CASE3-PARALLEL-01`.
5. **Manuals (`SUPERVISOR_RELEASE_03`):** Compile `Installation_Manual.pdf`, `User_Manual.pdf`, and `Technical_Manual.pdf` cleanly from versioned editable sources.
6. **Final Freeze Integration (`SUPERVISOR_RELEASE_05`):** Integrate final validated Dec 13 numerical code & Case 3 results, run clean-directory smoke tests, generate `RELEASE_MANIFEST.json` with SHA-256 digests, and archive versioned ZIP for user inspection.
