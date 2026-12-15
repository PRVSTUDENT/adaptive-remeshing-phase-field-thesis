# A6 — C07 Restart Compatibility and Staged Qualification Package (V2)

**Operation:** `A6_C07_RESTART_COMPATIBILITY_AND_STAGED_QUALIFICATION_PACKAGE_V2` (P0)
**Agent:** AGENT_06 · **Date:** 2026-12-15 · **Review consumed:** `HND-C22R-ORCH47-20261215-001` (APPROVE)
**Boundary:** OFFLINE ONLY — 0 PBS, 0 solver runs, 0 SSH, no staging, no commit, no PAD, no production edits. Frozen production UEL untouched.

## 1. Verdicts

| Question | Verdict |
|---|---|
| Can frozen CE8D5EDC hold output supply every state required by experimental C1364CE1? | **NO — 0 of 11 required state items available.** Decisive gap: the accepted-committed snapshot `cb_committed_state_v1.bin` does not exist and cannot be produced by the frozen UEL (A6-C07-RC-01). |
| Is the ORCH47-ordered four-stage package (frozen hold → C1364CE1 restart) compatible? | **NO — rejected as presently packaged.** Stage 3/4 are permanently blocked; stage 1/2 remain structurally valid offline proposals for the frozen hold gate. |
| Is an isolated alternative available for review? | **YES — ALT-A1** (single experimental identity C1364CE1 for hold and forward) closes RC-01 by construction; proposal only, NOT AUTHORIZED / NOT STAGED, conditional on independent re-review/re-freeze of C1364CE1 for hold use and resolution of A6-C07-RC-03. |
| Native Abaqus restart + RIKS audit | Specification valid; RIKS semantics consistent with continuation from the hold state; input-processing behaviour locally corroborated by one preserved Abaqus 2024 exemplar; solver-level restart equivalence NOT proven (0 PBS). |
| Frozen production UEL modified? | **NO** — `CE8D5EDC…` (29,722 B) unchanged; 333 workspace copies identical. |

## 2. Identities and hashes (re-computed from disk)

| Artifact | SHA256 | Bytes | Notes |
|---|---|---|---|
| Frozen production UEL (canonical `prospective_prep/f42_mixed_uel.for`) | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` | 29,722 | 907 lines; unmodified |
| Sibling CE8D5EDC copies in `325_c22_restart_investigation/` | same hash ×4 (`c3_fixed_riks_prep`, `det1_prep`, `det2_prep`, `det3_prep`) | 29,722 each | 5 copies total in the 325 investigation; 333 identical copies workspace-wide (560 `f42_mixed_uel*.for` scanned) |
| Experimental restart-aware UEL `restart_variant/f42_mixed_uel_restart_aware_v1.for` | `C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D` | 52,329 | 1,465 lines; candidate identity, NOT production |
| Source C07 deck | `684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366` | 7,163,492 | 114,513 lines |
| Hold-only deck | `64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E` | 7,163,153 | 114,497 lines; exact reconstruction from declared operations = true |
| Complete source diff | `5521C9C0C323FF27E7E09FC35FB5AEE651CA6BE846AE6953646130AFBEF9509E` | 26,549 | 690 lines; `A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_C1364CE1_V1.diff` |
| Forward restart input **spec** (not materialised) | `818103B3CBC9FA436AB1656C34011CB607D68D267EDC1EA27C9CDDE2F174D224` | 474 | 20 lines; construction rule frozen in characterization record |

## 3. Complete source diff (CE8D5EDC → C1364CE1)

Published as `A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_C1364CE1_V1.diff` (sha `5521C9C0…`, 690 lines).

- 21 non-equal opcodes; **16 frozen lines removed/replaced** (lines 89, 103, 110, 113–117, 119, 122, 130, 142, 148–149, 153 in `UEXTERNALDB`, and line 249 the KSTEP==1 SVARS gate); **574 variant lines added/replaced**.
- Removed lines outside the allowed regions (frozen 88–156 and 249): **none** — matches the prior T43-01 audit exactly.
- **All frozen lines 250–907 are byte-identical** (all four JTYPE constitutive blocks + UMAT companion). No change to PROPS, tolerances, irreversibility rule, SVARS write layout, UMAT contract.
- Change categories: provenance header; restart lifecycle COMMON declarations; UEXTERNALDB LOP=0/1/2/3/4/5/6 dispatch with deterministic init, LOP=4 restore, LOP=6/LOP=3 accepted-committed snapshot; UEL lifecycle guard + one-time per-element validation (mesh digest, etype, NREC, trial seeding); helper subroutines `IMIX8`, `IWRITE_SNAPSHOT`, `IRESTORE_STATE`.

## 4. Hold-only deck re-verification

- Exact byte reconstruction from the declared operations: source lines 1–114495 + `*RESTART, WRITE, FREQUENCY=1` + source line 114496 (`*END STEP`), source 114497–114513 deleted → **`64450983…` reproduced byte-identically**; 1 hunk, +1 line, −17 lines; CRLF throughout, single trailing CRLF; source line 114496's Step-1 `*END STEP` preserved.
- Model region lines 1–114475: prior value `4AC5FE36…` is reproduced exactly under the **no-trailing-terminator** convention; including the terminating CRLF the value is `4128A1A3…`. Both source and derivative regions are byte-identical (hash reconciliation, A6-C07-RC-08).
- Structure unchanged: 16,365 node records; U1 15,938; U2 15,938; U3 397; U4 397; companion CPE4 15,938 / CPE3 397; 49,005 `*INITIAL CONDITIONS` data rows; 16 `*EQUATION`; 2→1 steps; 0→1 `*RESTART`.
- `*RESTART, WRITE, FREQUENCY=1` semantics re-verified: restart data written after every increment divisible by N (=1 → every increment) and at end of each step; default FREQUENCY=1; OVERLAY unused; `LRESTART=1` is delivered in this **non-restart** job and is not a restart-analysis indicator. A preserved local Abaqus 2024 `*RESTART, WRITE, FREQUENCY=1` hold job completed in 1 increment and produced `.res/.mdl/.stt/.prt` (with the large-data warning). C07-scale sizes not measured (0 PBS).

## 5. Required-state availability — **0 / 11**

Required by `C1364CE1` `IRESTORE_STATE` at LOP=4 (variant lines 1319–1449) and UEL validation (lines 456–488): R1 snapshot file; R2 header (magic/version/NREC/STEPW/INCW/TW1/TW2); R3 committed H at 4 GPs; R4 committed phase d_avg; R5 E_FRAC/E_ELAS/PSI_F/PSI_E; R6 RL_ETYPE; R7 RL_CDIG_R; R8 IH digest; R9 integrity screen; R10 mesh-identity check; R11 etype check + trial seeding.

Frozen hold output inventory: restart set `.res/.mdl/.stt/.prt`, `uel_energy_balance.csv` (scalar totals), `.dat` (`U2,RF2` at N_RP), `.odb` companion SDV (`TRIAL_PROXY`), SVARS in the restart file (`TRIAL_PROXY`; quad mechanical H only at GP1, triangle SVARS(7)=d_avg). **None is the snapshot, and the frozen UEL has no LOP=5/6 branch and no snapshot writer; the in-memory `SV_*_COMMITTED` state is lost at process exit.** Availability = 0/11.

### Exact incompatibility — A6-C07-RC-01 (BLOCKING)
Stage-4 with C1364CE1 opens `GETOUTDIR/cb_committed_state_v1.bin` (`A6CBSTATE_v1`, NREC = 16335 required, expected 1,372,276 B). Frozen CE8D5EDC cannot produce it. On a forward restart the variant sets **RL_FAIL=11, RL_ARMED=1**, and the first UEL call emits `A6-FATAL: state restoration failed, code= 11` and `CALL XIT` (reproduced offline by T43-06 `missing_snapshot`). No admissible workaround: SVARS/SDV are TRIAL_PROXY and incomplete for mechanical quad H GP2–4; CSV is scalar-only; post-hoc reconstruction is prohibited by ORCH47-A6-05. The frozen production UEL is not defective; the incompatibility is at the hold↔forward identity boundary.

### Isolated alternative ALT-A1 (for review only)
Run stage-2 hold **also** with C1364CE1 (same hold-only deck 64450983). In the fresh hold path (`RL_STAGE=1`) `IWRITE_SNAPSHOT` at LOP=6 KSTEP=1 (fallback LOP=3) writes the accepted-committed snapshot; the stage-4 restart with the same C1364CE1 and `oldjob=` restores it at LOP=4. Producer and consumer are the same reviewed identity; production CE8D5EDC stays untouched and is not substituted anywhere. Release preconditions: independent re-review/re-freeze of C1364CE1 for hold use; resolve **A6-C07-RC-03**; identical Abaqus/compiler environment; new finite once-only authorization; ORCH47-C07-01 still open. Rejected alternatives: post-hoc snapshot from SVARS/SDV (TRIAL_PROXY), zero-state restart, modifying frozen UEL.

## 6. Native Abaqus restart and RIKS audit (summary)

- **Local environment:** Abaqus 2024 installed (`C:\SIMULIA\Commands\abq2024.bat`); local HTML/PDF manuals NOT installed (verified); headers consulted: `SMAuexternaldb.h` (`lrestart` comment = "whether restart file is being written in this increment"), `aba_param.inc` (`implicit real*8`, `nprecd=2`), `SMAAspUserSubroutines.hdr`. HPC C07 PBS loads `intel/2024.2.0 abaqus/2023` — hold and forward must use the same release/build (restart database is release-stamped; observed "GENERATED ON RELEASE 6.24-1").
- **Preserved local Abaqus 2024 exemplar** (`method_c_all_benchmarks_pc/results/preserved_preflight_failures/restart_unsupported_error_indicator_r0/`, hashes recorded in the audit JSON): hold job with `*RESTART, WRITE, FREQUENCY=1` COMPLETED in 1 increment and produced `.stt` 21,354,040 B, `.mdl` 2,307,492 B, `.res` 163,840 B, `.prt` 2,670 B. The `*RESTART, READ, STEP=1` + Step-2-Advance advance job passed input processing to the point of: `READING RESTART DATA GENERATED ON RELEASE 6.24-1`, `STEP 1 INCREMENT 1 HAS BEEN FOUND ON THE RESTART FILE`, `***NOTE: RESTART IS BEING MADE FROM THE END OF A STEP. THE ENDSTEP PARAMETER IS NOW SET…`, then **FATAL `***ERROR: ERROR INDICATOR OUTPUT IS NOT AVAILABLE IN A RESTART ANALYSIS`** due to MISESERI/MISESAVG. The solver was never reached → **no evidence** on LOP=4 delivery, SVARS restoration, or UEXTERNALDB in datacheck.
- **Restart semantics:** history-only restart input (no model data, no `*INITIAL CONDITIONS`); `*RESTART, READ, STEP=1` selects the end-of-Step-1 record; new step is KSTEP=2; Step-1 BCs, 16 `*EQUATION` MPCs and N_RP are restored; `*BOUNDARY, OP=MOD` changes only N_RP u2 to 0.1200; never OP=NEW; no `AMPLITUDE=CONST_HOLD` on Step 2. `MISESERI/MISESAVG` must be removed (fatal); `NLGEOM=NO` RIKS advisory warning and `*ELEMENT OUTPUT` user-element warnings expected.
- **RIKS block `*STATIC, RIKS / 0.002, 1.0, 1.0E-14, 0.05, 1.0`:** initial arc-length increment 0.002; total arc length 1.0; min 1e-14; max 0.05; maximum LPF 1.0. All step loads (the nonzero N_RP u2 boundary modification to 0.1200) are scaled by λ; at restart λ=0 is the accepted hold equilibrium (u2=0.1100, RF2 in [0.4345087322112503, 0.4802464932203293]); the hold is **not** re-solved or re-applied. Step terminates at total arc length 1.0 or max LPF 1.0. Documentation-based (remote-doc source of knowledge, manuals not local; exact arc-length normalization flagged uncertain); observed LPF trace required in stage 4.
- **Open questions:** LOP=0/LOP=4 ordering in a restart; UEXTERNALDB invocation in datacheck; LOP=6 delivery for a one-step job; SVARS restoration; snapshot ABI between gfortran harness and Abaqus Intel Fortran build.

## 7. Four-stage qualification manifests (proposals only — NOT AUTHORIZED / NOT STAGED)

Package `C3_C07_HOLD_GATE_QUALIFICATION_V1`; 4 launches max, 1 CPU, ≤16 GB, zero retries, once-only accounting, entrypoint `scripts/hpc/Invoke-Mode1Execution.ps1`.

**Primary (ORCH47-ordered) — `A6_QUAL_V1_STAGE_MANIFESTS_V2/`**
| Stage | Job | UEL | Walltime | Manifest SHA256 | Release status / assessment |
|---|---|---|---|---|---|
| 1 HOLD_DATACHECK | `c3_c07q_s1_hold_dc` | frozen CE8D5EDC | 00:30:00 | `4B9C4D5F…E89765` | BLOCKED_PENDING_QUALIFICATION (valid proposal) |
| 2 HOLD_SOLVE | `c3_c07q_s2_hold_solve` | frozen CE8D5EDC | 04:00:00 | `9E0DD94E…E5B83E` | BLOCKED_PENDING_AUTHENTIC_DATACHECK_PASS (valid proposal) |
| 3 FORWARD_RESTART_DATACHECK | `c3_c07q_s3_fwd_dc` | C1364CE1 | 00:30:00 | `251D4F6A…454D5D` | **REJECTED as packaged — RC-01 (snapshot missing); NOT RELEASABLE** |
| 4 FORWARD_RESTART_SOLVE | `c3_c07q_s4_fwd_solve` | C1364CE1 | 06:00:00 | `4A08F15B…3B11C58` | **REJECTED as packaged — RC-01; NOT RELEASABLE** |

Index: `A6_QUAL_V1_STAGE_MANIFESTS_V2/MANIFEST_INDEX.json` — sha `ECCDA59E1FD42CCD27CACAC5D5BFA17DFBEFDF435BCAEAC5613B30AE75011433`.

**Isolated alternative ALT-A1 — `A6_QUAL_V1_STAGE_MANIFESTS_V2_ALT_A1/`**
| Stage | Job | UEL | Walltime | Manifest SHA256 |
|---|---|---|---|---|
| 1 HOLD_DATACHECK | `c3_c07q_a1_s1_hold_dc` | C1364CE1 | 00:30:00 | `66D8C649…88C2D` |
| 2 HOLD_SOLVE (writes snapshot) | `c3_c07q_a1_s2_hold_solve` | C1364CE1 | 04:00:00 | `278B6979…48B3` |
| 3 FORWARD_RESTART_DATACHECK | `c3_c07q_a1_s3_fwd_dc` | C1364CE1 | 00:30:00 | `3EDB9A53…EC0C` |
| 4 FORWARD_RESTART_SOLVE | `c3_c07q_a1_s4_fwd_solve` | C1364CE1 | 06:00:00 | `46400197…4BFC8` |

Index: `A6_QUAL_V1_STAGE_MANIFESTS_V2_ALT_A1/ALT_A1_MANIFEST_INDEX.json` — sha `7A10C6E0BFD7C6F8E73CC2DAB3DBA3A15F84DE594F0CFAAB6AE7B0BC3DF41EEB`.

Each manifest binds: exact resources and resource basis; immutable input identities/hashes; predecessor receipt/restart-inventory bindings (runtime sha binding); restart-file inventory (incl. explicit `cb_committed_state_v1.bin` status); acceptance receipt schema and criteria; stop conditions; zero retries; prohibitions against UEL substitution, frozen-Hold/forward identity swapping, allowance reuse, production edits, snapshot fabrication, threshold changes, direct qsub.

**Resource gap still open:** forward walltimes (00:30:00 / 06:00:00 proposed) and restart storage (5 GB/attempt proposed; local 2,906-FE exemplar measured 21.4 MB `.stt`) must be bounded from measured stage-2 data before any forward authorization.

## 8. Additional findings

- **A6-C07-RC-02:** frozen SVARS/SDV cannot substitute for the snapshot (TRIAL_PROXY; quad mechanical H GP2–4 absent; triangle SVARS(7) ambiguity).
- **A6-C07-RC-03 (OPEN):** C1364CE1 has a silent zero-committed-state path if a restart job receives LOP=0 but not LOP=4 (LOP=0 sets `RL_STAGE=1`, UEL guard accepts it, fresh-init SVARS gate needs KSTEP=1 so cannot fire at KSTEP=2). Must be hardened (new hash invalidates these manifests) or controller-guarded before stage-4 release. Not modified here.
- **A6-C07-RC-04:** snapshot must be placed in the forward GETOUTDIR (not part of the oldjob restart set); controller must stage and hash-bind it.
- **A6-C07-RC-05:** snapshot ABI depends on same Abaqus release/precision/compiler build (gfortran offline vs Intel Fortran unmeasured).
- **A6-C07-RC-06:** NREC = RL_MAXIDX must be exactly 16335.
- **A6-C07-RC-07:** datacheck cannot prove restoration; stage-4 A6-RESTORE line is the evidence.
- **A6-C07-RC-08:** hold-only model-region hash reconciled (4AC5FE36… no trailing terminator; 4128A1A3… with trailing CRLF).

## 9. Accounting, untouched artifacts, next step

- **0 PBS consumed, 0 authorized; 0 solver runs; no staging; no commit; no PAD.** No existing allowance modified or reused (job 1428732 referenced as provenance only).
- Frozen CE8D5EDC (all 333 copies), source deck 68489522, hold-only deck 64450983, variant C1364CE1, and all prior Agent 1–6 records untouched.
- **Next step:** independent review of (1) the RC-01 incompatibility proof, (2) the ALT-A1 package and its PRECOND-1..5, (3) the complete source diff, (4) the RC-03 hardening required in C1364CE1. No execution is requested by this operation.
- **Remaining blockers:** RC-01 (primary package), RC-03 (ALT-A1 stage 4), ALT-A1 PRECOND-1/3/4, ORCH47-C07-01 (Agent 1 common-coordinate closure, physical C07 qualification), forward walltime/storage resource gap.

## 10. Deliverables (all under `models/pandey_kumar_mode1/329_agent6_c00_pipeline/`)

`A6_CHARACTERIZATION_V2_IDENTITY_AND_DIFF.json`, `A6_RESTART_STATE_COMPATIBILITY_AND_AVAILABILITY_V2.json`, `A6_NATIVE_ABAQUS_RESTART_AND_RIKS_AUDIT_V2.json`, `A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_C1364CE1_V1.diff`, `A6_QUAL_V1_STAGE_MANIFESTS_V2/` (5 files), `A6_QUAL_V1_STAGE_MANIFESTS_V2_ALT_A1/` (5 files), `A6_C07_RESTART_COMPATIBILITY_AND_STAGED_QUALIFICATION_V2.json`, this report.
