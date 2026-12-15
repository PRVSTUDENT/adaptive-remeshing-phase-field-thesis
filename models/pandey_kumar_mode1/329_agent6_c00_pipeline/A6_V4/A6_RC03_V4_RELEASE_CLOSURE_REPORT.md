# A6 RC-03 V4 -- CALLBACK / PUBLICATION / CONTROLLER-BINDING CLOSURE

Operation: `A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4`
Review consumed: `HND-C22R-ORCH51-20261215-001` (ORCH51-A6-03, -05, -06, -07, -11)
Executor: AGENT_06   Date: 2026-12-15   Boundary: OFFLINE ONLY (0 PBS, 0 solver runs, no staging, no deployment)

## Outcome

* NEW experimental identity created (the accepted 735722C8 file is preserved byte-for-byte and is NOT overwritten):
  * `restart_variant_rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for` sha256 `92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F`
  * UEL anchor (content hash) `05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA`
  * supersedes 735722C8 (must-not-run as V4); superseded history C1364CE1 remains must-not-run
* Offline matrix: 13 tests, 12 PASS, 0 FAIL, 1 DECLARED
* Frozen production UEL CE8D5EDC verified byte-identical before and after.

## Why a new identity was required

Four offline defects in 735722C8 were found and are fixed only in V4:

| id | finding | defect | fix |
|---|---|---|---|
| V4-DEFECT-01 | ORCH51-A6-03 | a second LOP=0 in an initialised process called IZERO_STATE, reset RL_STAGE/RL_NREC/RL_MAXIDX/RL_WSTEP/RL_WINC/RL_SNAPDONE and re-opened the energy CSV: silent fresh zero state | V4-C2 |
| V4-DEFECT-02 | ORCH51-A6-07 | the four energy arrays had no accepted-increment commit, so a rejected-increment value could be published as committed state | V4-C3/C4/C6/C9/C10/C14-C16 |
| V4-DEFECT-03 | ORCH51-A6-05 | the v2 descriptor carried no controller binding: a copied or edited descriptor permitted restart | V4-C20 |
| V4-DEFECT-04 | ORCH51-A6-06 | the receipt was published to its final name with no pre-publication self-authentication and no guard against an existing receipt | V4-C8/C11/C12 |

## V4 deliverable map

1. identity and source diff -> `A6_RC03_V4_CANDIDATE_IDENTITY_AND_SOURCE_DIFF.json`, `A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V4_V1.diff`, `A6_UELL_SOURCE_DIFF_RC03_V3_TO_RC03_V4_V1.diff`
2. callback-sequence matrix -> `A6_RC03_V4_CALLBACK_SEQUENCE_MATRIX.json`
3. failure-latch persistence -> `A6_RC03_V4_FAILURE_LATCH_PERSISTENCE.json`
4. descriptor authentication and controller binding -> `A6_RC03_V4_DESCRIPTOR_AUTHENTICATION_AND_CONTROLLER_BINDING.json`
5. snapshot/receipt publication and crash consistency -> `A6_RC03_V4_SNAPSHOT_RECEIPT_PUBLICATION_TESTS.json`
6. committed-state inventory and provenance -> `A6_RC03_V4_COMMITTED_STATE_INVENTORY_AND_PROVENANCE.json`, `A6_RC03_V4_C07_RECEIVER_MESH_INVENTORY.json`
7. equivalence and rollback regression -> `A6_RC03_V4_FOCUSED_EQUIVALENCE_AND_ROLLBACK_REGRESSION.json`
8. native Abaqus open questions -> `A6_RC03_V4_NATIVE_ABAQUS_OPEN_QUESTIONS.json`
9. stage qualification plan -> `A6_RC03_V4_STAGE_QUALIFICATION_PLAN.json` and `A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/`
10. updated immutable artifact identities -> `A6_RC03_V4_CANDIDATE_IDENTITY_AND_SOURCE_DIFF.json` + `A6_RC03_V4_ARTIFACT_MANIFEST.json`
11. physical release checklist -> `A6_RC03_V4_PHYSICAL_RELEASE_CHECKLIST.json`

## Test results

* `T01_identity_and_scope` -- PASS
* `T02_compile` -- PASS
* `T03_sha256_engine` -- PASS
* `T04_fresh_contract_and_initialisation` -- PASS
* `T05_descriptor_authentication_and_controller_binding` -- PASS
* `T06_callback_sequence_acceptance_matrix` -- PASS
* `T07_failure_latch_persistence` -- PASS
* `T08_committed_state_inventory_and_provenance` -- PASS
* `T09_snapshot_receipt_publication_and_crash_consistency` -- PASS
* `T10_equivalence_and_rollback_regression` -- PASS
* `T11_restoration_roundtrip` -- PASS
* `T12_hold_gate_candidate_unchanged` -- PASS
* `T13_offline_boundary_declaration` -- DECLARED

## Declared (not passed tests)

* uel_sha256 in the descriptor is controller-enforced: the UEL cannot read its own source; it enforces uel_anchor_sha256 instead
* campaign / operation / deck / mesh / reservation / attempt authorisation authenticity is controller-enforced
* a fully self-consistent forged bundle satisfies the UEL consistency checks (no secret exists inside the UEL)
* IWRITE_SNAPSHOT code 57 is defence in depth (a single-process test cannot reach it)
* the offline model has 6 physical elements; 16335 is bound in the manifests and in the inventory record
* every native Abaqus question of deliverable 8

## Blockers

* ORCH48-C07-01 (Agent 1) still gates any physical release of a C07 executable package
* no execution is authorized: each stage needs a new finite once-only authorization bound to its manifest sha256
* the V4 identity is offline-qualified only and is NOT qualified for execution

## Self-hash rule

The sha256 of this report's exact UTF-8 bytes is reported in the artifact manifest; any change requires a new record.
