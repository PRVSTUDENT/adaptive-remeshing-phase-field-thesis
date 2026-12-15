# A6 RC-03 V4 - STAGE-1 EXACT BINDING AND CONTROLLER-INTEGRATION CLOSURE (V2)

Operation: `A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V2`
Review consumed: `HND-C22R-ORCH55-20261215-001` (iteration 55, decision APPROVE, action CONTINUE)
Executor: AGENT_06   Date: 2026-12-15
Boundary: **OFFLINE ONLY** - 0 PBS, 0 datachecks, 0 native jobs, 0 retries, 0 deployments,
0 production UEL changes, 0 experimental UEL source modifications, 0 canonical ledger writes,
0 additional PAD consumers, **0 commits**, no SSH, no solver or controller execution, **PAD not called**.

All new artefacts are under `A6_STAGE1_CLOSURE_V2/`. No prior record, no historical manifest,
no `scripts/hpc` file, neither the experimental V4 source nor the frozen production UEL was modified.

---

## Outcome

| ORCH55 item | Result | Evidence |
|---|---|---|
| W01 launched-deck binding (V4-R-MC-01) | **CLOSED** - versioned stage-1 manifest distinguishes `source_model_deck_sha256` from the bound `deck_sha256`; all hashes recomputed from immutable bytes; historical manifests preserved | `A6_S1V2_LAUNCHED_DECK_BINDING_INVENTORY_V1.json` `6F94F00AF07B3054B3EBE6A03A78E3C6792AF6F04500AD355CE5E48BC6FA6F8B` |
| W02 canonical mesh identity (V4-R-MC-02) | **CLOSED** - `mesh_sha256 = A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97` recomputed from the exact launched deck (1,030,612 B); correspondence with the recorded inventory demonstrated | `A6_S1V2_CANONICAL_MESH_IDENTITY_V1.json` `92DE2F8A93684DAD58348F38F4F8BA1F6F636B29711275B5BD4C089A19DB49A4` |
| W03 full-mesh element-index closure | **CLOSED OFFLINE** - 16,335 physical state records, 32,670 UEL element evaluations, 49,005 Abaqus elements; PHYSIDX covers 1..16335 exactly; code 45 is **not** implied | `A6_S1V2_FULL_MESH_ELEMENT_INDEX_AND_STATE_ABI_CLOSURE_V1.json` `864B247998C92B6B36B23DB6A79E74AA24C72BF6DBA9E6B82C9853E5E632054E` |
| W04 acceptance definitions (V4-R-MC-03) | **CLOSED AS MEASURABLE DEFINITION** - four contract files + two staged files; AC1-1..AC1-5 instantiated, AC3-6 clarified; datacheck-observable separated from accepted-increment-only | `A6_S1V2_STAGE_ACCEPTANCE_CONTRACT_V2.json` `C34BA22C4383D16A540033F081A81EA9A5CD44DB358F79E6C7DC3B7542CFAD6C` |
| W09 corrected stage-1 release package | **PREPARED - UNSUBMITTED** | `A6_S1V2_STAGE1_RELEASE_PACKAGE_V1.json` `370D9D5813A811599CFE629BE899A2329EE5C732E0042DC5B08985437033ECC9` |
| V4-R-MC-04 | **PRESERVED DOCUMENTARY-ONLY** - V4 source byte-unchanged, no V5 created | `A6_V4_READINESS_SOURCE_DIFF_VERIFICATION_V1.json` |
| Controller fields for Agent 3 | **SUPPLIED** - exact descriptor/authorisation layouts, gate fields, reservation contract, 20 rejection predicates | `A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json` `8067BED937F67E95DDC86FFCD195FDF992A8C057673220066CA07776404FCC40` |

Exact identities recomputed in this operation (28/28 expectations matched, `A6_S1V2_IDENTITY_RECOMPUTATION_V1.json` `B310E3E76F69533D60FF84ECDAC0758419966B4378E37C140E9A85B9A5C30AF3`):

* launched hold-only deck `64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E` (7,163,153 B, 114,497 lines)
* source-model C07 deck `684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366` (7,163,492 B) - **lineage only**
* shared model-data region (lines 1-114475) `4AC5FE368FC0B92B6E3A166CCFAB2EE1E19558E71E032B1FACD477AE640AA984`
* canonical receiver mesh inventory `A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97` (1,030,612 B)
* experimental RC03 V4 source `92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F` (115,132 B) and content anchor `05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA`
* frozen production UEL `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` - byte-preserved, must not be substituted

---

## W01 - launched-deck binding

The defect: every manifest declared `deck_sha256 = 68489522...` (the **source** C07 deck) while the
launch line uses `PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp` (`64450983...`). Identical model regions do
not make the two files interchangeable: the hold-only deck is a 339-byte step-block derivation
(17 removed lines, 1 added line: `*RESTART, WRITE, FREQUENCY=1` inserted, the whole
`*STEP, NAME=Step-2-Advance` block deleted).

Correction: `A6_S1V2_STAGE1_MANIFEST_V2.json` (sha `4DCD3DBDA87019DBF8DB01CCF02ED5785F5DDD1F4A337B0C250C84E2A62E493E`) binds

* `descriptor line 11`: `deck_sha256=64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E` - the exact launched bytes
* `source_model_deck_sha256 = 684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366` - lineage only, recorded in the controller ledger and the
  manifest, **never** written into `cb_exec_mode_v3.txt` or `cb_attempt_auth_v1.txt`

Six refusal predicates (RC1-RC6) fix the behaviour for source-deck substitution, a one-byte change,
a modified hold-only step definition, the old source digest in a descriptor, an altered model region
and a wrong staged basename. The historical manifest (`92C1B3596AEBE2711DD43346B8B5CA1E055826EDD65491BEE4D35D70F7D5BB9E`)
and the V4 manifest index (`8DC4BB64BBEDEB50513A25F117672A8EDEEAB0D13155E8FE3591F03326DF9798`) are unmodified.

## W02 - canonical mesh identity

`mesh_sha256` was the literal string `<canonical mesh inventory sha256>` in every manifest, and the
offline matrix used the synthetic value `'AB'*32`. The canonical inventory is now **independently
recomputed from the exact launched deck bytes**:

```
for i in 1..16335:
    if i <= 15938:  phase = (JTYPE 1, element i)        mechanical = (JTYPE 2, element i+16335)
    else:           phase = (JTYPE 3, element i)        mechanical = (JTYPE 4, element i+16335)
    line = "<i>;<JTYPE_phase>;<phase id>,<nodes>|<JTYPE_mech>;<mech id>,<same nodes>"
join with LF, append a final LF
```

The result is exactly 1,030,612 bytes with sha256
**`A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97`** - matching the previously recorded digest. The recorded inventory's first and last
records, its layer counts, its physical-element count and its type-mask histogram (`3`: 15938,
`12`: 397) are all reproduced exactly, as is its 16335-record / 16,335-element structure.

Two honest limitations are recorded: (a) the inventory digest is a function of the model-data region
only, so it is **identical** for the source and the hold-only deck and cannot detect deck
substitution - that binding is carried by `deck_sha256`; (b) the real 16,335-element mesh-digest
binding has never run natively (the offline fixture has 6 elements) and is first exercised at
stage 3.

## W03 - layered-element indexing (the question is closed)

Direct audit of the launched deck's six element blocks:

| block | element type | elset | element ids | count | calls | JTYPE | PHYSIDX |
|---|---|---|---|---|---|---|---|
| 1 | U1 | PHASE_QUAD | 1-15938 | 15938 | UEL | 1 | 1-15938 |
| 2 | U3 | PHASE_TRI | 15939-16335 | 397 | UEL | 3 | 15939-16335 |
| 3 | U2 | DISP_QUAD | 16336-32273 | 15938 | UEL | 2 | 1-15938 |
| 4 | U4 | DISP_TRI | 32274-32670 | 397 | UEL | 4 | 15939-16335 |
| 5 | CPE4 | umatelem_quad | 32671-48608 | 15938 | UMAT | - | not UEL state |
| 6 | CPE3 | umatelem_tri | 48609-49005 | 397 | UMAT | - | not UEL state |

All 49,005 element ids are contiguous 1..49005 with **no duplicates**. The deck's own header says
`** Total layered elements: 49005 (3 Layers: Phase UEL, Disp UEL, UMAT)` - the three layers exist,
but only two of them are UEL layers. Therefore:

* **physical state records = 16,335** (one per PHYSIDX; 88 payload bytes each)
* UEL element evaluations per increment = **32,670**
* total Abaqus elements = **49,005** (`= 3 x 16,335`), of which 16,335 are `CPE4/CPE3` host elements
  that call `UMAT`, not `UEL`
* independently, the `*INITIAL CONDITIONS, TYPE=SOLUTION` block has **49,005 data lines = 16,335
  records x 3 lines** (19 free-format fields per record, element ids 1..16335 = exactly the phase
  layer). Neither 49,005 nor 32,670 is a state-record count.

**Code-45 implication.** `PHYSIDX = JELEM` for JTYPE 1/3 and `JELEM - N_PHYS` for JTYPE 2/4
(V4 lines 557-567) maps both UEL layers onto exactly `1..16335`, twice per index with identical node
lists. `RL_MAXIDX` is updated only inside `UEL` (line 622); the `UMAT` host layer computes
`PHYSIDX = NOEL - 2*N_PHYS` (line 1304) but never touches `RL_MAXIDX`, `RL_SEEN`, `RL_ETYPE` or
`RL_CDIG`. Hence `RL_MAXIDX <= 16335 = nphys` and the code-45 refusal
(`MAXI .NE. RL_NPHYSD`, lines 2170-2178) is **not** implied by the three-layer reading; the code-46
`NEVAL` check is likewise structurally satisfied. The one thing that can still fail is a partial
element loop, which is precisely what codes 45/46 exist to detect - a **native stage-2** question.

**Datacheck observability.** `IWRITE_SNAPSHOT` requires an accepted increment (`RL_WSTEP>=1`,
`RL_WINC>=1`, else code 44; the committed image is built at `LOP=2`), so the publication path and
codes 45/46 **cannot** be exercised by a datacheck. The earliest native stage that genuinely invokes
them is stage 2. Five remaining native-only uncertainties (N1-N5) are listed with the stage that
closes each.

## W04 - measurable stage acceptance contract

* **four versus five contract files**: the UEL opens exactly four files in GETOUTDIR
  (`cb_exec_mode_v3.txt` + digest file, codes 64; `cb_attempt_auth_v1.txt` + digest file, code 68).
  No fifth contract file exists. Canonical definition: **4 contract files + 2 staged files**
  (the `.for` and the launched `.inp`) = **6 recorded digests** at stage 1; stages 3/4 add the two
  predecessor artefacts = **8 digests**. All six documents that say "five" are listed and mapped.
* **AC1-1..AC1-5** are instantiated with artefact, observed quantity, expected condition, evaluation
  procedure and fail-closed result; **AC3-6** is clarified the same way.
* **AC1-2 becomes three-valued** (`PASS_OBSERVED` / `NOT_OBSERVABLE_UEXTERNALDB_NOT_INVOKED` /
  `FAIL`): the historical wording is unmeasurable if a datacheck never calls UEXTERNALDB. No value is
  relaxed - if the lines appear they must match exactly - and an unobservable line is recorded as
  **mode authentication NOT verified at stage 1**, never as a pass. It becomes mandatory at stage 2.
* **genuinely testable in a datacheck**: clean datacheck and clean compile/link (AC1-1),
  whether UEXTERNALDB is invoked at all (AC1-3), absence of any snapshot/receipt (AC1-4),
  controller contract/environment accounting (AC1-5), compile acceptance of the 132-column source and
  of `ISHA256_FILE` (S4/S5), and - only if UEXTERNALDB is invoked - descriptor-path resolution inside
  GETOUTDIR, nphys/PROPS(6) agreement, the marker probe and the live `uel=`/`anchor=` values.
* **requires an accepted increment**: codes 44/45/46 and NREC=MAXIDX=NEVAL=16335, the snapshot size
  formula, the receipt manifest, the RF2/energy/irreversibility hold criteria, restoration and
  restored digest equality, the SVARS load path, and the RIKS restart quantities.
* **no stage-1 criterion depends on a callback or an accepted increment that a datacheck cannot
  establish**; no threshold, window or tolerance was changed.

## W09 - corrected stage-1 release package (UNSUBMITTED)

`A6_S1V2_STAGE1_RELEASE_PACKAGE_V1.json` (sha `370D9D5813A811599CFE629BE899A2329EE5C732E0042DC5B08985437033ECC9`) requests **one** finite, once-only
authorization for **stage 1 only** (`c3_c07q_a1_s1_hold_dc`, HOLD datacheck): 1 CPU single-rank
serial, no MPI/SMP, 16 GB, walltime 00:30:00, queue `entry_imfdfkmq`, through
`scripts/hpc/Invoke-Mode1Execution.ps1` only, 1 submission, 0 retries. It carries the exact corrected
manifest identity, the source / launched-deck / mesh hashes, the reservation contract, the 22 preflight
expectations, the stage-specific acceptance contract, the rollback procedure and PRE-1..PRE-8 with
honest satisfied/not-satisfied status. `submitted: false`, `pbs_authorized_by_this_record: 0`.

The **package hash** is the sha256 of `A6_S1V2_ARTIFACT_MANIFEST_V1.json`, the machine-readable
manifest that digests every component; its value is recorded in `A6_S1V2_PACKAGE_HASH_V1.txt`.

### Controller fields for Agent 3

`A6_S1V2_CONTROLLER_BINDING_FIELDS_FOR_AGENT3_V1.json` (sha `8067BED937F67E95DDC86FFCD195FDF992A8C057673220066CA07776404FCC40`) fixes, without
duplicating any controller work: the exact 22-line descriptor and 19-line attempt-authorisation
layouts with their three runtime tokens, the four contract files and their digest files, the batch
manifest fields `scripts/hpc/mode1_execution_gate.py::validate_manifest` requires (including the
proposed adapter id `mode1-case3-rc03v4-hold-datacheck-v1` and technical stage
`RC03_V4_STAGE1_HOLD_DATACHECK` that the current gate does not admit), the reservation and ledger
binding, and 20 accept/refuse predicates.

## Remaining blockers

| id | blocker | owner | severity |
|---|---|---|---|
| BLK-S1V2-01 | no admitting adapter for the V4 identity in the qualified controller | Agent 3 (ORCH55 W05) | CRITICAL |
| BLK-S1V2-02 | trust-root / once-only reservation implementation and integration tests | Agent 3 (ORCH55 W06/W07) | CRITICAL |
| BLK-S1V2-03 | no executable authorization for stage 1 yet (by design) | independent reviewer | governance |
| BLK-S1V2-04 | declared `marker_bytes` must be pinned before launch (proposed 4); mismatch is fail-closed code 66 | Agent 3 / reviewer | preflight decision |
| BLK-S1V2-05 | Agent 1 physical transfer gate ORCH48-C07-01 - does **not** block this software-only datacheck | Agent 1 | physical only |

## What this package is not

It is not native evidence: every statement here is derived offline from input bytes and source text.
It establishes nothing about native callback ordering, restoration, publication, full-scale indexing
behaviour at run time, mechanical equivalence or physical admissibility. It creates no PBS
consumption, no datacheck, no deployment, no ledger write, no commit and no PAD call.

## Self-hash rule

The sha256 of every deliverable is reported in `A6_S1V2_ARTIFACT_MANIFEST_V1.json`; any change to a
deliverable requires a new record.
