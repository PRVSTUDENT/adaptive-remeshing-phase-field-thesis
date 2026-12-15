# Agent 6 - A6 RC-03 V4 stage-1 exact binding and controller-integration closure (V3)

Operation: `A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V3`
Review consumed: `HND-C22R-ORCH56-20261215-001` (iteration 56, decision APPROVE)
Executor: AGENT_06 (scientific-package owner)
Date: 2026-12-15
Boundary: **OFFLINE ONLY** - 0 PBS, 0 datachecks, 0 native jobs, 0 retries, 0 deployments,
0 production UEL changes, 0 experimental UEL source changes, 0 canonical ledger writes,
0 additional PAD consumers, 0 commits, no SSH/solver/controller execution, PAD not called.

All new artefacts are under `A6_STAGE1_INTEGRATION_V3/`. No file of the scientific manifest V2
package (`A6_STAGE1_CLOSURE_V2/`), of `A6_V4_READINESS/`, of `scripts/hpc/`, of the V4 source,
of the decks or of Agent 3 was edited. Agent 3 owns the controller-facing launch manifest and
the package under `results/validation/case3_orchestration/agent3_stage1_integration_v3/`.

## Deliverables

| # | file | purpose |
|---|---|---|
| 1 | `A6_S1I3_BINDING_MAP_SCIENTIFIC_TO_CONTROLLER_V1.json` | machine-readable mapping scientific manifest V2 -> every controller-facing required field (ORCH56-INT-01..05), with V2 source paths, resource-alias reconciliation, single DATACHECK job, notification helper, offline PBS script requirement, guarded command binding and 13 recorded discrepancies |
| 2 | `A6_S1I3_ORCH56_GAP_CONFIRMATION_CHECKLIST_V1.json` | Agent 6 confirmation of ORCH56-INT-01, INT-02, INT-03, INT-04, INT-05, INT-08 (plus INT-06/INT-07 inputs), the exact controller-facing field adjustments, the A6 fields that must not change, and the explicit statement that Agent 3 owns the controller-facing launch manifest |
| 3 | `A6_S1I3_ACCEPTANCE_AND_OBSERVABILITY_HANDOFF_V1.json` | AC1-1..AC1-5 and AC3-6 semantics, the three-valued AC1-2, the datacheck-observable artifacts, and the marker_bytes=4 provisional decision |
| 4 | `A6_S1I3_ORCH56_NUM_01_FORCE_WINDOW_PROVENANCE_V1.json` | ORCH56-NUM-01: provenance and authentication of the 0.4573776125907898 kN donor value and the historical C06 1.7557352 kN value; equivalence NOT ESTABLISHED |
| 5 | `A6_S1I3_PRESERVATION_VERIFICATION_V1.json` | baseline-vs-after SHA-256 of every immutable identity, recomputation of the anchor and the canonical mesh digest, git HEAD/status delta |
| 6 | `A6_S1I3_REPORT.md` | this report |
| 7 | `A6_S1I3_ARTIFACT_MANIFEST_V1.json` | byte size and SHA-256 of every deliverable of this directory |
| 8 | `A6_S1I3_PACKAGE_HASH_V1.txt` | package hash = sha256 of the artifact manifest |

## Immutable identities (recomputed from bytes, unchanged)

* scientific manifest V2 `4DCD3DBDA87019DBF8DB01CCF02ED5785F5DDD1F4A337B0C250C84E2A62E493E`
* scientific package `62E85D5639CB4233DF9129400474DFCF9D93DFBF736DA232DE344D5DE3ACBB2C`
* RC03 V4 source `92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F` (115,132 B)
* V4 content anchor `05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA`
* launched hold-only deck `64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E` (7,163,153 B)
* source-model C07 deck `684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366` (7,163,492 B)
* canonical mesh inventory `A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97` (1,030,612 B, recomputed)
* frozen production UEL `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`
* accepted V3 `735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1`; rejected V1 `C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D`

## Scientific-to-controller mapping (summary)

Requirements are all satisfied by values that already exist in the V2 package, except that the
controller-facing manifest must FLATTEN them; the V2 manifest itself is not modified.

| controller-facing field | value | V2 source |
|---|---|---|
| adapter | `mode1-rc03v4-stage1-qualification-v1` | absent in V2; Agent 3 adopted identity (A6's earlier `mode1-case3-rc03v4-hold-datacheck-v1` withdrawn) |
| technical_stage | `RC03_V4_STAGE1_HOLD_DATACHECK` | A6 binding record `proposed_technical_stage` |
| stage1_qualification_contract | `RC03_V4_STAGE1_EXACT_BINDING_V1` | absent in V2; Agent 3 adapter contract id |
| scientific_scope | `MODE1` | absent in V2 top level; A6 binding record |
| campaign_id | `C3_C07_HOLD_GATE_QUALIFICATION_V1` | V2 top-level `operation_id` (misnamed) and `descriptor_content_fresh[6]` |
| operation_id | `A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4` | V2 `descriptor_content_fresh[7]` only (never parsed by the resolver) |
| prepared_by_operation | `A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V3` | V2 stores `..._V2` |
| stage / stage_kind | `1` / `HOLD_DATACHECK` | V2 top level (copy) |
| stage_job_name | `c3_c07q_a1_s1_hold_dc` | V2 `job_name` (alias) |
| uel_sha256 | `92D1A3EC...` | V2 `experimental_identity.sha256` (also `input_identity.hold_uel.sha256`, descriptor line 9) |
| uel_content_anchor_sha256 | `05301E72...` | V2 `experimental_identity.uel_anchor_sha256` (descriptor line 10) |
| launched_deck_sha256 | `64450983...` | V2 `input_identity.launched_input_deck.sha256` (the resolver alias `input_identity.hold_only_deck.sha256` is absent -> flat field required) |
| source_model_deck_sha256 | `68489522...` | V2 `input_identity.source_model_deck.sha256` (lineage only; `c07_receiver_mesh.deck_sha256` deliberately removed and not to be reintroduced) |
| canonical_mesh_inventory_sha256 | `A53C80B5...` | V2 `c07_receiver_mesh.canonical_inventory_sha256` (alias resolves) |
| nphys | `16335` | V2 `c07_receiver_mesh.physical_element_count` (top level required) |
| schema | `A6CBSTATE_v2` | V2 `descriptor_content_fresh[17]` (top level required) |
| marker_bytes | `4` (integer) | V2 has only the placeholder token `marker_bytes=${MARKER_BYTES}` (proposed 4) |
| max_submissions / automatic_retry / external_predecessor_required | `1` / `false` / `false` | V2 `zero_retries`, release package resource limits; absent as top-level fields |
| resources.ncpus / cpus_abaqus_arg / memory_gb_max / walltime / mpi | `1` / `1` / `16` / `00:30:00` / `false` | V2 `resources` verbatim (all validator keys already exact) |
| resources.cpus / memory_gb / walltime_hours / max_submissions / automatic_retry | `1` / `16` / `0.5` / `1` / `false` | documented aliases, additive; validation not weakened |
| execution_mode_contract.required_files | `["cb_exec_mode_v3.txt","cb_exec_mode_v3.sha256","cb_attempt_auth_v1.txt","cb_attempt_auth_v1.sha256"]` | V2 `execution_mode_contract.required_files_four` (identical ordered list; only the key name differs) |
| acceptance_criteria | AC1-1..AC1-5 | V2 top level (copy) |

Single DATACHECK job / files / PBS / guarded command (Agent 3 assembles, A6 fixes the
scientific content): job id `c3_c07q_a1_s1_hold_dc`, kind `DATACHECK`, input
`PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp` (64450983), user subroutine
`f42_mixed_uel_restart_aware_rc03_v4.for` (92D1A3EC), cpus 1, memory_gb 16,
walltime_hours 0.5, execution `single-rank serial`, queue `entry_imfdfkmq`, mpi/smp false,
max_submissions 1, depends_on `[]`, purpose non-empty; files{} must also bind
`job_notifications.sh` and the offline PBS script (hash from Agent 3) and must not list the
four controller-written contract files; PBS directives `#PBS -q entry_imfdfkmq`,
`#PBS -l select=1:ncpus=1:mem=16gb`, `#PBS -l walltime=00:30:00`, `#PBS -r n`; the Abaqus
invocation MUST include `datacheck`:

    abaqus job=c3_c07q_a1_s1_hold_dc input=PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp user=f42_mixed_uel_restart_aware_rc03_v4.for cpus=1 memory='16 gb' datacheck interactive

(the V2 `launch_form_proposal_only` string omits `datacheck` and must not be executed; the
superseded V4_ALT_A1/V3_ALT_A1 manifests carried it). Guarded command: `powershell -NoProfile
-ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand
"qsub -q entry_imfdfkmq <remote_run_dir>/submit_M1_C3_C07_A1_S1_HOLD_DC.pbs"`, with
`command_sha256 = sha256(' '.join(command.strip().split()))` lowercase and `remote_run_dir`
matching `^/scratch(?:9|temp)/pr21vyci/runs/mode1_[a-z0-9_/]+$`.

## Discrepancies between V2 scientific fields and the controller-required fields

13 are enumerated with ids D-01..D-13 in deliverable 1. In short: three adapter fields absent
(INT-01); campaign/operation/preparation collision and `..._V2` provenance (INT-02); flat
identities required for launched and source decks, and the V2 nested key names do not match
the resolver aliases (INT-03); `required_files_four` vs `required_files` (INT-04); seven
top-level fields absent or nested only, a complete jobs/files/command block required, and the
resources ncpus/memory_gb_max vs cpus/memory_gb reconciliation (INT-05); the V2 launch form
lacks `datacheck` (INT-06); the uppercase historical job id; the withdrawn adapter name; the
missing PBS/notification hashes; no jobs block at all. **None requires a change to the
scientific manifest, the source, the decks or any threshold.**

## Acceptance and observability

AC1-1..AC1-5 and the clarified AC3-6 are restated with their exact observable artifacts. AC1-2
is three-valued: `PASS_OBSERVED` / `NOT_OBSERVABLE_UEXTERNALDB_NOT_INVOKED` / `FAIL`; an
unobserved callback is never a pass (mode authentication becomes mandatory at stage 2).
No stage-1 criterion depends on a callback, an accepted increment, a snapshot or a receipt.
`marker_bytes = 4` is a reviewer-approved provisional hypothesis, NOT native verified; the
native probe and fail-closed code 66 are preserved; there is no automatic switch to 8, no
regeneration of authorization files after reservation and no retry under the same
authorization.

## ORCH56-NUM-01 clarification

* `0.4573776125907898` kN is the RF2 (DOF 2, node N_RP = 999999, global frame, kN, raw
  unnormalised reaction/Lagrange-multiplier resultant) of the **cycle-21 donor**
  (job 1425070.mmaster02, Step-2-Advance inc 7, frame value 0.043562501668930054) at
  u2 = 0.27179256081581116 mm, with the 26,611-element cycle-22 factorial mesh. It is the
  constant `DONOR_RF2` of `agent2_factorial/comparison_analysis.py` L68-71 and the
  `hold_force_gate` of the agent-2 factorial definitions; the ±5% window
  `[0.4345087322112503, 0.4802464932203293]` kN is its 0.95/1.05 band.
* The historical Case 3 **C06 terminal** RF2 `1.7557352` kN is the same named quantity RF2 at
  N_RP, DOF 2, global frame, kN, unnormalised, but from job 1428721.mmaster02
  (Step-2-Advance inc 269, LPF 1.0) at u2 = 0.11001029 mm on the fresh C06 receiver mesh; its
  ±5% band is `[1.66794844, 1.84352196]` kN (Agent 1 `C07_HOLD_OBSERVABLES_FOR_AGENT6.json`).
* **Equivalence: NOT ESTABLISHED.** Different job, cycle, deck, mesh and displacement level
  (ratio 3.839, not a unit or normalisation factor).
* The C07 hold-only deck prescribes u2 = 0.1100 mm (line 114484), which matches the C06
  terminal u2 = 0.11001029 mm, not the C21 donor u2 = 0.27179256 mm. The C22 window is
  therefore not a matched-displacement reference for the C07 hold.
* Registered thresholds/windows are unchanged and the historical C06 value is not substituted.
  This is **not** a stage-1 blocker (a datacheck has no mechanical increment and AC1-1..AC1-5
  evaluate no force window); it must be resolved before stage-2 physical acceptance.

## What this package is not

It is not a scientific manifest revision, not a V5, not native evidence, not a controller
implementation and not an authorisation: it launches nothing, submits nothing, writes no ledger
and makes no commit. The controller-facing launch manifest remains Agent 3's deliverable.
