# Method C Final-Stage Full Remaining-Area Refinement: Cases 1 and 2

**Date:** 2026-12-02  
**Goal / Task:** `METHOD_C_POST_MEETING_DEC2_V1` — `TASK-1-FINAL-STAGE-REFINEMENT`  
**Frozen UEL:** `models/pandey_kumar_mode1/f42_mixed_uel.for` (`SHA-256: CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`, bitwise unchanged)  
**HPC Scope:** 1 CPU, 8 GB RAM, `/scratchtemp/pr21vyci`, single running PBS job at a time, plain queueing (`entryq` $\to$ `mediumq`).

---

## 1. Motivation and Scope

During the December 2, 2026 supervisor review (Prof. Dr.-Ing. Björn Kiefer, Dr.-Ing. Stephan Roth), the Method C incremental adaptive remeshing simulations for Cases 1 and 2 were found to complete to load drop, but in the final unstable propagation cycle (Cycle 4) the crack jumped across the remaining coarse background region ahead of the narrow refined band. To evaluate the final dissipated fracture energy cleanly, the phase field must evolve inside a fine-meshed region ($h \le l_0 / 2 = 0.00375\text{ mm}$) all the way to complete specimen severance.

Accordingly, the Method C mesh generators and single-job orchestrators for **Case 1** (Mode-I edge-notched square plate, $1\times 1\text{ mm}$) and **Case 2** (Mode-I edge-notched plate with off-axis hole at $(0.65, 0.65)\text{ mm}$, $r = 0.10\text{ mm}$) were extended with a **final-stage full remaining-area refinement trigger**, while leaving the earlier $d \ge 0.5$ narrow-band criterion unchanged. **Case 3 was intentionally not re-run** here because its second ligament is already covered by the far-side refinement band (Cycle 49 onward) and its terminal stage is already resolved at $h_{\mathrm{ref}} = 0.140\text{ mm}$.

---

## 2. Implementation Summary

Modified canonical files:
- `models/pandey_kumar_mode1/291_method_c_case1/generate_case1_adaptive_corridor_mesh.py`
- `models/pandey_kumar_mode1/291_method_c_case1/case1_single_job_orchestrator.py`
- `models/pandey_kumar_mode1/292_method_c_case2/generate_case2_adaptive_corridor_mesh.py`
- `models/pandey_kumar_mode1/292_method_c_case2/case2_single_job_orchestrator.py`
- Unit test suite: `tests/unit/test_final_stage_refinement_trigger.py` (5/5 tests passing).

Key algorithmic elements:
1. **Forward $90\%$ Domain-Width Trigger (`FINAL_STAGE_X_FRAC = 0.90`):** Whenever the donor crack-tip coordinate satisfies $x_{\mathrm{tip}} \ge 0.90 W$ ($0.90\text{ mm}$ for $W = 1.0\text{ mm}$), the mesh generator refines the entire remaining domain $[x_{\min}, W] \times [0, H]$ at uniform $h_{\mathrm{ref}} = 0.0035\text{ mm}$ instead of only the narrow damage-following band.
2. **Causal Unstable-Jump Rollback Guard (`CAUSAL_UNSTABLE_FINAL_STAGE_ROLLBACK`):** In brittle Mode-I fracture (Cases 1 and 2), unstable snap-back occurs *inside* Cycle 4 from a donor tip still below $0.90 W$ (Case 1 Cycle 3 donor $x_{\mathrm{tip}} = 0.7417\text{ mm}$; Case 2 Cycle 3 donor $x_{\mathrm{tip}} = 0.5859\text{ mm}$). Without a causal post-solve guard, the crack can exit the narrow band and cross the coarse tail within a single cycle before $x_{\mathrm{tip}} \ge 0.90 W$ is observed at a cycle boundary. If a narrow-band cycle exits the refined band ($x_{\mathrm{tip}} > x_{\mathrm{band,max}}$ or $x_{\mathrm{tip}} \ge 0.90 W$), the orchestrator automatically discards that coarse-tail attempt (retaining its `.dat`/`.sta`/`.msg` under `*_pre_final_stage.*` for auditability), rolls back strictly to the prior cycle's donor state, regenerates the mesh with full remaining-area refinement ahead of the narrow band, re-transfers $(u, d, H)$, verifies the Step-1 continuity gate, and re-solves the final cycle cleanly through fine elements. No future solution fields are ever used to size the mesh.
3. **Structured Pure-Quad Remaining-Area Partitioning:** To prevent Abaqus/CAE `FREE` meshing from coarsening the interior of a large face, the remaining strip $[x_{\min}, 1.0] \times [0, 1.0]$ is partitioned into three 4-sided rectangular faces meshed with `STRUCTURED` pure `QUAD` controls at $h_{\mathrm{ref}} = 0.0035\text{ mm}$. Offline Abaqus/CAE verification confirmed 0 negative-area elements, $>98.6\%$ quad elements, and $\max(h) \le 0.00355\text{ mm} < l_0 / 2 = 0.00375\text{ mm}$ across the entire remaining domain.

---

## 3. Quantitative Results: Case 1 (Mode-I Edge-Cracked Plate)

**New PBS Job:** `1425354.mmaster02` (`PK_C1_MC_FINAL`, `mediumq` via `entryq`, Exit 0)  
**Comparison Baselines:** Prior narrow-band Method C (`1425061.mmaster02`) and completed area-refined fixed baseline (`1425082.mmaster02`, $30,056$ physical elements).

| Metric | Area-Refined Normal (`1425082`) | Prior Narrow-Band Method C (`1425061`) | New Final-Stage Method C (`1425354`) |
| --- | ---: | ---: | ---: |
| Cycles completed | 1 (monolithic) | 5 (Cycles 0–4) | 5 (Cycles 0–4) |
| Final-stage full-area trigger | N/A (fixed) | Not implemented | **Triggered at Cycle 4** (`x >= 0.7817 mm`, causal rollback) |
| Physical elements (start $\to$ final) | 30,056 (fixed) | 2,906 $\to$ 8,553 | 2,906 $\to$ 6,513 (Cyc 0–3) $\to$ **31,227** (Cyc 4) |
| Peak reaction force $\mathrm{RF}_2$ (kN) | 0.763347 | 0.824695 | **0.824695** (bitwise unchanged vs `1425061`) |
| Terminal reaction force $\mathrm{RF}_2$ (kN) | 0.000725 | 0.010084 (1.22% peak) | **0.000733** (0.089% peak; **99.91% load drop**) |
| Terminal displacement $u_2$ (mm) | 0.008401 | 0.009951 | **0.009896** |
| Terminal crack tip $(x, y)$ (mm) | Right edge ($x=1.0$) | $(0.8946,\; 0.5001)$ | **$(1.0000,\; 0.4857)$** ($s = 0.5004\text{ mm}$) |
| Final-cycle Step-1 force continuity $\Delta \mathrm{RF}_2$ | N/A | $-4.29\%$ (PASS) | **$-4.32\%$ (PASS)**; zero healing PASS |
| Final-cycle converged RIKS increments | — | 73 (stalled on coarse tail) | **55** (full snap-back to $\mathrm{LPF} = -0.399$, smooth drop) |
| Solver wall time (s) | 3,997 | 1,005 | **1,667** (accepted) / **1,929** (incl. 262 s rollback) |
| End-to-end PBS wall time (s) | 3,997 | 1,045 | **2,091** (incl. 274 s rollback & CAE/transfer) |

**Honest Evaluation (Case 1):**
- **Crack Path:** Identical straight horizontal Mode-I propagation along $y \approx 0.50\text{ mm}$ across Cycles 0–3 (bitwise identical to `1425061`), now cleanly resolved all the way to the right boundary $(1.0000, 0.4857)\text{ mm}$ through uniform $h = 0.0035\text{ mm}$ quads.
- **Material Change in Terminal Force:** Peak $\mathrm{RF}_2$ is completely unchanged (`0.824695 kN`), while terminal $\mathrm{RF}_2$ dropped by a factor of **$13.8\times$** — from the narrow-band coarse-tail residual artifact of `0.010084 kN` down to **`0.000733 kN`**, matching the 30,056-element area-refined fixed reference (`1425082`, `0.000725 kN`) to within `0.000008 kN` (`0.001%` of peak).
- **Resolved Final Stage:** Cycle 4 resolved complete severance across 55 converged RIKS increments (56 total including Step 1), smoothly traversing the elastic snap-back down to $\mathrm{LPF} = -0.399$ ($u_2 = 0.00843\text{ mm}$) before unloading cleanly to zero force at $u_2 = 0.009896\text{ mm}$ with zero single-increment jump through coarse mesh.

**Evidence Figure:** [fig_case1_final_stage_refinement.png](../../results/figures/fig_case1_final_stage_refinement.png)  
**Metrics Files:** [case1_final_stage_metrics.json](../../results/validation/post_meeting_dec2/case1_final_stage_metrics.json), [case1_final_stage_metrics.csv](../../results/validation/post_meeting_dec2/case1_final_stage_metrics.csv)

---

## 4. Quantitative Results: Case 2 (Mode-I Plate with Off-Axis Hole)

**New PBS Job:** `1425355.mmaster02` (`PK_C2_MC_FINAL`, `mediumq` via `entryq`, Exit 0)  
**Comparison Baselines:** Prior narrow-band Method C (`1425064.mmaster02`) and area-refined fixed baseline (`1425097.mmaster02`, $33,085$ physical elements — *incomplete*, locked at $u_2 = 0.00755\text{ mm}$, $\mathrm{RF}_2 = 0.453129\text{ kN}$).

| Metric | Area-Refined Normal (`1425097`) | Prior Narrow-Band Method C (`1425064`) | New Final-Stage Method C (`1425355`) |
| --- | ---: | ---: | ---: |
| Cycles completed | Incomplete (`FAILED`, $dt_{\min}$) | 5 (Cycles 0–4) | 5 (Cycles 0–4) |
| Final-stage full-area trigger | N/A (fixed) | Not implemented | **Triggered at Cycle 4** (`x >= 0.8400 mm`, causal rollback) |
| Physical elements (start $\to$ final) | 33,085 (fixed) | 2,906 $\to$ 9,959 | 2,906 $\to$ 9,959 (Cyc 0–3) $\to$ **27,465** (Cyc 4) |
| Peak reaction force $\mathrm{RF}_2$ (kN) | 0.552822 (incomplete) | 0.619999 | **0.619999** (bitwise unchanged vs `1425064`) |
| Terminal reaction force $\mathrm{RF}_2$ (kN) | 0.453129 (locked) | 0.011462 (1.85% peak) | **0.000956** (0.154% peak; **99.85% load drop**) |
| Terminal displacement $u_2$ (mm) | 0.007550 (locked) | 0.009153 | **0.009115** |
| Terminal crack tip $(x, y)$ (mm) | Did not sever | $(0.9467,\; 0.6323)$ | **$(1.0000,\; 0.6395)$** ($s = 0.5418\text{ mm}$) |
| Final-cycle Step-1 force continuity $\Delta \mathrm{RF}_2$ | N/A | $-0.31\%$ (PASS) | **$-0.39\%$ (PASS)**; zero healing PASS |
| Final-cycle converged RIKS increments | — | 84 (coarse-tail drop at $u_2\approx 0.0082$) | **53** (smooth softening branch across $u_2 \in [0.00811, 0.00911]$) |
| Solver wall time (s) | 2,650 (aborted) | 600 | **934** (accepted) / **1,292** (incl. 358 s rollback) |
| End-to-end PBS wall time (s) | 2,650 (aborted) | 649 | **1,518** (incl. 371 s rollback & CAE/transfer) |

**Honest Evaluation (Case 2):**
- **Crack Path:** Identical curved deflection from the notch $(0.50, 0.50)\text{ mm}$ upward into the off-axis hole $(0.65, 0.65)\text{ mm}$ across Cycles 0–3 (bitwise identical to `1425064`), followed by secondary nucleation on the right edge of the hole and straight horizontal propagation through the uniformly refined $[0.840, 1.000] \times [0, 1.0]\text{ mm}$ region cleanly to $(1.0000, 0.6395)\text{ mm}$.
- **Material Change in Terminal Force & Softening Branch:** Peak $\mathrm{RF}_2$ is completely unchanged (`0.619999 kN`), while terminal $\mathrm{RF}_2$ dropped by a factor of **$12.0\times$** — from the coarse-tail residual of `0.011462 kN` down to **`0.000956 kN`** (99.85% load drop). Moreover, the Cycle 4 load-displacement curve transitions from a nearly vertical coarse-mesh jump at $u_2 \approx 0.0082\text{ mm}$ to a smoothly resolved softening descent spanning $u_2 = 0.00811 \to 0.00885 \to 0.009115\text{ mm}$ over 53 converged RIKS increments (54 total including Step 1), directly capturing the dissipated fracture energy of the final ligament in fine mesh.

**Evidence Figure:** [fig_case2_final_stage_refinement.png](../../results/figures/fig_case2_final_stage_refinement.png)  
**Metrics Files:** [case2_final_stage_metrics.json](../../results/validation/post_meeting_dec2/case2_final_stage_metrics.json), [case2_final_stage_metrics.csv](../../results/validation/post_meeting_dec2/case2_final_stage_metrics.csv)

---

## 5. Scratch Hygiene and Provenance Notes

- All bulky solver binaries (`.odb`, `.res`, `.pac`, `.stt`, `.sim`, `.mdl`, `.abq`, `.sel`) were automatically purged upon completion of both `1425354` and `1425355` (`remaining_bulky_binaries = []`).
- Note on blocked queue: an initial Case 1 submission (`1425353.mmaster02`) routed to `normal_imfdfkmq` and remained stuck in `Q` due to the cluster-side `Placement set is too small` condition; per repository governance (`AGENTS.md`), it was left untouched (awaiting explicit `qdel` authorization) and both production runs (`1425354` and `1425355`) executed cleanly in isolated directories via `entryq` $\to$ `mediumq`.
