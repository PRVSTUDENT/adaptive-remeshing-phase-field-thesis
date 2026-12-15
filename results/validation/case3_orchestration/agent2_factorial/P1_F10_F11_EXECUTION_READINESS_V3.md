# P1_F10_F11_MATCHED_CONTRAST_EXECUTION_READINESS_V3 — Agent 2 report

Operation `P1_F10_F11_MATCHED_CONTRAST_EXECUTION_READINESS_V3` (P1), dispatch `HND-C22R-ORCH45-20261215-001` AGENT_02 + the added requirement of `HND-C22R-ORCH46-20261215-001` AGENT_02.
Scope: **offline only — 0 PBS, 0 datachecks, 0 solves, 0 SSH, 0 Abaqus, no PAD publication, no commit, no production edits.** Read-only on every other agent's files. New files only: this report + its machine-readable companion
`P1_F10_F11_EXECUTION_READINESS_V3.json` (68,413 B, sha256 `3A67E9EABD256CD058FEB76AD86FAAE22221EBFA710435E21A90ED4860A2F1B6`).

**Nothing here is an authorization.** ORCH45 `decision_A`: `new_pbs_authorization = NONE_REQUESTED_NONE_GRANTED`, `factorial_execution = NOT_AUTHORIZED`, `additional_datachecks = 0`, `automatic_retries = 0`. ORCH46 repeats `new_pbs_authorization = NONE_REQUESTED_NONE_GRANTED`, `additional_datachecks_authorized = 0`.

---

## 1. Identities re-authenticated on disk this operation

| Artefact | Bytes | SHA-256 |
|---|---:|---|
| F11 deck `prep_p1_f11/PK_METHOD_C_CASE3_P1_F11.inp` | 9,719,599 | `13750172C8C811D71170B68AB70EF5EC72CC2B3F869F01EE4A6D5EB6D5A60B18` |
| F10 deck `f10_PK_METHOD_C_CASE3_P1_F10.inp` | 9,719,599 | `5BDD4AF7B652AEC88628086ECA33FE1A23CBE0807D9A51A22D2D22FE3EC2876E` |
| Frozen UEL `f42_mixed_uel.for` (290/, prep, final_runtime_v2) | 29,722 | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` |
| F11 DC manifest V3 | 2,851 | `5D83B37BE6C01C883A425064619E50CD9EF7D8DDFEE578C3718E59A4DA840E14` |
| F11 DC receipt `N2_DATACHECK_RECEIPT_P1_F11.json` | 2,081 | `50047BADC5C4740D4E960F30FD82550D0EA0911DB3995FE855EB1184CAAA02D6` |
| F11 DC PBS `submit_P1_F11_DC.pbs` | 2,135 | `769B28EF32C12548BEB2384B3D3B09B8B5B1FE0B17D1E721D1BAD6D14E465939` |
| **F11 SOLVE V2 manifest `P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json`** | 13,201 | **`C0FA67C607577104EF401C67A2ED943BC05B2C8BB726CB256498C7BC8D27B1F0`** |
| F11 SOLVE PBS (substituted, embeds `C0FA67C6…`) | 7,408 | `1F0C13CAEBE05FB2420FAC5E76256A1FD9614436DC956B61E5CC6782000206A9` |
| F11 SOLVE PBS template pinned in manifest `files{}` | — | `BD25E6CCBA56A328F2B5756A4644801F173A7E495E43F9AC43975E497EAF660D` |
| **production** `scripts/hpc/mode1_execution_gate.py` | 45,193 | `C7387DFF…7825` — **no** standalone pin mechanism |
| **production** `scripts/hpc/Submit-Mode1Batch.ps1` | 7,841 | `90BDB249…B4` — **no** V2 SOLVE binding branch |
| **production** `scripts/hpc/preflight_package49_authorization.py` | 20,612 | `ADC8F2B2…EB3` — no standalone pin mechanism |
| `scripts/hpc/case3_standalone_solve_binding.py` | — | **absent** from production (Agent-3 candidate NEW_FILE) |
| Prior proposal `P1_F10_F11_MINIMAL_MATCHED_CONTRAST_PROPOSAL.json` | 38,324 | `44E1D6FCE1051F45DB297964BAB04591A121285C05EA111A68924B2CA155753D` |

Deck difference re-verified from bytes: equal length 9,719,599; 154,455 LF tokens each; `*INITIAL CONDITIONS, TYPE=SOLUTION` keyword at 0-based line 88,248; card block ends at line 154,365; **63,230 differing lines, 0 outside the SOLUTION block**; HEAD sha `657056E7…` and TAIL sha `E25DD492…` identical in both. So F10 vs F11 differ **only** in the GP-history H tokens.

---

## 2. Launch 1 — `P1_F11_SOLVE` (cell F11 = A1 + B1)

- Deck `13750172…`, UEL `CE8D5EDC…`, private remote root `/scratchtemp/pr21vyci/runs/mode1_325_prosp/p1_final_runtime`.
- **Reuses the completed F11 datacheck `1428701.mmaster02` PASS** (`.dat` `ANALYSIS DATACHECK COMPLETE`, 0 ERROR lines, rc 0, 16.0057 s, 0 accepted increments; ledger class `STANDING_MODE1_V2_ACCEPTED_ONCE`, named identity `CASE3_FACTORIAL_P1_F11::P1_F11::DATACHECK`; reservation `RES-M1C3-N2-5D83B37BE6C0-P1_F11_DC`; receipt `50047BAD…`; dat `12358124…`, msg `04EB3F0D…`, stdout `2185F9C3…`, exec `D052E610…`). **No new F11 datacheck is requested.**
- **Fresh Decision A required**: the V2 manifest declares `submission_authorized=false`, `datacheck_authorized=false`, `solve_authorized=false` and states it must not be submitted under FACT33/FACT34. A new Decision A supplies `authorization_correlation_id`, `authorization_review_sha256`, grant key/value, status key/value, `allowance_id`, `allowance_max_submissions=1`. **Consequence:** the manifest bytes change → a **superseding V3 manifest** and a **new reservation** `RES-M1C3-N2-<first12 of new manifest sha>-P1_F11_SOLVE`. `C0FA67C6…` and PBS `1F0C13CA…` cannot be the executed transaction.

### Does P1_F11 need the standalone-SOLVE external-predecessor mechanism?

**Verdict: not required by the current contract text — but the deployed route is non-executable, and the released mechanism will accept only registered pins, so a `P1_F11` pin entry is the minimum qualifying step.**

Evidence (read from disk, no inference):
1. `case3_standalone_solve_pin()` opts in only when the manifest carries `standalone_solve_contract`, `external_predecessor_required=true`, `external_predecessor_pbs_job_id` or `external_predecessor_reservation`. `C0FA67C6…` carries **none** of these → treated as a generic v2 batch.
2. `CASE3_STANDALONE_SOLVE_PINS` holds exactly one key, **`C07`**; an opt-in manifest with an unregistered key fails closed (`Unknown standalone SOLVE contract identity`).
3. The F11 V2 route instead relies on a **proposed, non-deployed** producer (`Submit-Mode1Batch.ps1` V2 generic-v2 SOLVE branch). Production `Submit-Mode1Batch.ps1` (`90BDB249…`) has no such branch and production gate (`C7387DFF…`) has no standalone predicate → **neither route is executable by the deployed controller today**.
4. The V2 manifest itself concedes the gap: gate `validate_manifest` requires `depends_on` predecessors to be in-manifest, so the cross-manifest DC dependency is bound in `predecessor_datacheck` and enforced only at runtime by `guard verify-solve-precondition` — exactly the missing gate-level predecessor validation the standalone mechanism was built to supply (validate the external predecessor before any empty-dependency early return).

**Exact pin entry to register (field names of `CASE3_STANDALONE_SOLVE_PINS`):**

| Field | Value |
|---|---|
| `adapter` / `job_kind` | `mode1-qualified-batch-v2` / `SOLVE` |
| `external_predecessor_pbs_job_id` | `1428701.mmaster02` |
| `external_predecessor_reservation` | `RES-M1C3-N2-5D83B37BE6C0-P1_F11_DC` |
| `external_predecessor_executed_manifest_prefix` / `_sha256` | `5D83B37B` / `5D83B37BE6C01C883A425064619E50CD9EF7D8DDFEE578C3718E59A4DA840E14` |
| `external_predecessor_compliance_classification` | `STANDING_MODE1_V2_ACCEPTED_ONCE` (to be confirmed by Agent 3 as the pin value) |
| `predecessor_receipt_file` / `_sha256` | `N2_DATACHECK_RECEIPT_P1_F11.json` / `50047BAD…02D6` |
| `predecessor_dat_sha256` / `predecessor_msg_sha256` | `12358124…1C00` / `04EB3F0D…F7CA` |
| `predecessor_named_job_identity` | `CASE3_FACTORIAL_P1_F11::P1_F11::DATACHECK` |
| `input_sha256` / `uel_sha256` | `13750172…0B18` / `CE8D5EDC…CDD6` |
| `authorization_correlation_id`, `authorization_review_relpath`, `authorization_review_sha256`, `authorization_grant_key/value`, `authorization_status_key/value`, `allowance_id` | **PENDING_DECISION_A** |

**Manifest fields the opt-in route adds:** `standalone_solve_contract = CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1`, `standalone_solve_contract_key = P1_F11`, `external_predecessor_required = true`, the six `external_predecessor_*` fields above, `authorization_*`/`allowance_*`, one job with `depends_on=[]`, `max_submissions=1` (batch and job), `automatic_retry=false`, `cpus=1 / memory_gb=16 / walltime_hours=2 / queue=entry_imfdfkmq / execution="single-rank serial"`, plus `files{}` entries for `case3_standalone_solve_binding.py`, the predecessor receipt and the regenerated PBS. `dependency_review_path` / `expected_scientific_review_sha256` need a **genuine** P1_F11 SOLVE scientific-review record — none exists today (same gap as ORCH45-C07-15 for C07); it must be authored, never synthesized.

**PBS fields the opt-in route needs:** `#PBS -N P1_F11_SOLVE`, `select=1:ncpus=1:mem=16gb`, `walltime=02:00:00`, `-q entry_imfdfkmq`, `-j oe`, `-r n`, private-root `-o`, `-m abe`, `-M pr21vyci@mailserver.tu-freiberg.de`; `/home` guard (exit 88); exclusive `STAGE_DIR` check (exit 89); copy the staged set then run `case3_standalone_solve_binding.py --attempt-dir … --manifest … --binding M1_MC_C3_SOLVE_BINDING.json --inp … --uel … --review … --receipt …` **before** the guard and **before** Abaqus; read `solve_reservation_id` from the binding; single `n2_execution_guard.py run-watchdog --reservation-id …` launch of `abaqus job=P1_F11_SOLVE … cpus=1 memory="16 gb"` (no datacheck, no retry). The verifier checks binding fields `standalone_contract`, `manifest_sha256`, `job_id`, `solve_reservation_id`, `inp_sha256`, `uel_sha256`, `external_predecessor_receipt_sha256`, `external_predecessor_pbs_job_id`, `external_predecessor_reservation`, `external_predecessor_executed_manifest`, `expected_scientific_review_sha256`, `authorization_correlation_id`, `allowance_id`. If the V2 anchor convention is kept, `EXPECTED_SOLVE_MANIFEST_SHA256` must be regenerated and the manifest `files{}` must pin the **template** PBS hash (never the substituted one), with the template→substituted derivation asserted at deployment (ORCH45-A3-08 additionally requires binding the verifier source hash and exercising the real launch script).

---

## 3. Launch 2 — `P1_F10_DC` (cell F10 = A1 + B0)

**Status: DRAFT ONLY — not written, not staged, not authorized.** Only the deck (`5BDD4AF7…`) and `f10_transferred_fields.npz` (`5AE0635A…`) exist; there is no F10 manifest, PBS or `prep_p1_f10/` directory. The F11 datacheck is **not** substitutable (63,230 differing deck lines), and the current `additional_datachecks` allowance is **0**.

Draft manifest (proposed path `prep_p1_f10/P1_F10_DC_AUTHORIZATION_V1.json`, mirror of `P1_F11_DC_AUTHORIZATION_V3`): `batch_name M1_C3_P1_F10_DC_BATCH`, `campaign_id CASE3_FACTORIAL_P1_F10`, `adapter mode1-qualified-batch-v2`, `execution_entrypoint scripts/hpc/Invoke-Mode1Execution.ps1`, `execution_boundary_classification BOUNDED_P1_F10_DATACHECK_ONLY`, `automatic_retry false`, `max_submissions 1`, `remote_run_dir /scratchtemp/pr21vyci/runs/mode1_325_prosp`, `files{ f10_PK_METHOD_C_CASE3_P1_F10.inp: 5bdd4af7…876e, f42_mixed_uel.for: ce8d5edc…cdd6, job_notifications.sh: 41a1d403…1f11, n2_execution_guard.py: e862c18e…de21, submit_P1_F10_DC.pbs: <computed after generation> }`, one job `P1_F10_DC` / `DATACHECK_BOOTSTRAP` / `depends_on []` / 1 CPU / 16 GB / 2 h / `entry_imfdfkmq` / single-rank serial / `max_submissions 1`, `command_sha256 <to be computed>`, `submission_authorized=false`, `datacheck_authorized=false`, `solve_authorized=false`, `<PENDING>` review correlation id.

Draft PBS: byte-for-byte structural mirror of `submit_P1_F11_DC.pbs` (`769B28EF…`) with `P1_F10_DC`, `f10_PK_METHOD_C_CASE3_P1_F10.inp`, `ATTEMPT_ID=p1_f10_dc_${PBS_JOBID}`, the same module stack, and the same fail-closed consumption of the engine-deployed `M1_MC_C3_DC_BINDING.json` (`job_id`/`dc_job` must equal `P1_F10_DC`) followed by `n2_execution_guard.py run-watchdog … abaqus job=P1_F10_DC input=… user=f42_mixed_uel.for cpus=1 memory="16 gb" datacheck interactive`. No PBS hash can be stated until the file exists.

## 4. Launch 3 — `P1_F10_SOLVE` (cell F10, forward solve)

Predecessor binding: the genuine `P1_F10_DC` PASS (its PBS job id, reservation `RES-M1C3-N2-<first12 of the F10 DC manifest sha>-P1_F10_DC`, attempt `.dat/.msg/stdout/exec_record` rehashed, named ledger identity `CASE3_FACTORIAL_P1_F10::P1_F10::DATACHECK`) pinning the **identical** deck `5BDD4AF7…` and UEL `CE8D5EDC…`. Then a **second fresh Decision A** with its own `allowance_id`, and its own binding route — recommended as a `P1_F10` exact pin added by Agent 3 alongside `P1_F11` (same external-predecessor class), otherwise an independently accepted generic-v2 SOLVE producer. `depends_on=[]`, one-shot, zero retries, private operation directory so a queued job's binding/review/manifest cannot be overwritten. Acceptance criteria identical to the F11 solve.

## 5. Envelope (ESTIMATE, not an authorization)

1 CPU · 16 GB · ≤2 h · queue `entry_imfdfkmq` · single-rank serial · **1 submission per job** · **0 retries** · detector OBSERVATION_ONLY. Total: **3 launches = 1 datacheck + 2 forward solves.** Observed peers: F11 DC 16.0 s, C07 DC ~21 s, B45K DC ~23 s. **No P1 forward solve has ever run**, so the 2 h cap is an envelope parameter, not a measured runtime.

Preconditions and stop conditions (full lists in JSON sections 2/3/4/6/7): each launch needs its own Decision A naming exact job/deck/UEL/allowance; every staged byte rehashed before qsub and at PBS launch; once-only accounting; isolated operation directories; no direct qsub. Global stops: hash mismatch → cell INVALID; datacheck FAIL → no solve, no cross-cell substitution; solver failure/cutback exhaustion/DOF3 divergence/walltime → `INCOMPLETE_DIAGNOSTIC`, never physical evidence; after three terminal states the experiment is COMPLETE (no F01/F01b/F10b/F11b); a gate fail on F11 still completes the pair; any fail-closed mismatch → stop, no bypass, no retry; if the section 7 wording constraints cannot be honoured → stop the analysis.

## 6. Pre-registered discriminating result

Primary endpoint: **Step-1-Hold terminal RF2 (kN)** at matched u2 = 0.2718 mm. Gate: donor `0.4573776125907898` kN ±5 % → **[0.434509, 0.480247] kN** (half-width 0.0459 kN, unchanged from `FACTORIAL_DEFINITIONS.json`). Reference: Y00 (F00) = `0.036443` kN, −92.03 %, deficit 0.4209 kN. **Estimand: EB_at_A1 = Y11 − Y10.** Y10 and Y11 are **both unavailable today**. Expected sign from the inputs (B1 > B0 at 85.9 % of GP slots; quad H-sum ratio 0.8215, tri 0.6613): **EB_at_A1 ≥ 0** under `(E_GC/E_L0 + 2·HIST)N⊗N` stiffening; a practical-size negative value is a **falsification** and must be reported as such.

| Y10 = F10 (A1B0) | Y11 = F11 (A1B1) | EB_at_A1 | Admissible reading |
|---|---|---|---|
| collapsed (≈0.036–0.10) | inside gate | large positive ≈ +0.33…+0.44 kN | The two GP-history **reconstruction operators** give materially different hold outcomes on the same mesh and same provenance; B0's field reproduces the collapse. Not committed-history loss; not proof of the A0 limiter effect. |
| inside gate | inside gate | ≤ 0.046 kN (non-discriminating) | Neither operator collapses at A1; the F00 collapse is an A0-configuration or shared-mechanism property; `EA_at_B0` large positive. |
| collapsed | collapsed | small vs 0.42 kN | No attribution to B; shared/operator-independent mechanism. |
| inside gate | collapsed | large negative | Falsifies the pre-registered sign; report as-is. |

Secondary: hold/advance accepted increments, terminal RF2/U2/LPF, cutbacks, UEL energy balance (`E_fr` ≈ 4.6 kNmm FAIL signature, else label PROXY), within-cell healing and crack-front metrics, mandatory quad/tri split, tri-host defect accounting (10/430 tri keys with B0 = B1/3, both ht and ht/3 columns).

## 7. ORCH46 — history projection vs authentic committed-history loss, and what it forbids

- **History projection** is a *reconstruction operator*: B0 = `transfer_gp_history(limiter_mode='convex_clamp')` — a **bounded** operator (ORCH46-A1-08: lowers 6460 points by up to ~39.80 MPa, raises 6551, every value inside the containing donor element's GP history range); B1 = `transfer_gp_B1` (parent-max). **Authentic committed history** is the path-maximum the solver actually committed at the donor's material points.
- ORCH46-A1-10: raw GP reconstruction can **extrapolate** beyond the donor hull, so a reduction relative to an overshooting raw reconstruction is not automatically a loss of an authentically measured committed value. ORCH46-A1-08: range preservation proves **operator boundedness**, not preservation of the physical path-maximum. ORCH46-A1-11: provenance stays **TRIAL_PROXY** — neither the clamp result nor byte-identical initial-condition reconstruction establishes committed-history equivalence.
- **Frozen-UEL restart state (Agent 5 ABI, `A5_V5_STATE_ABI_AND_CONCRETE_BACKEND_SUMMARY.md`, `A5_STATE_ABI_V1.json`):** frozen `CE8D5EDC` reads history only at `KSTEP==1, KINC<=1` — quad `SVARS(9..12)`, tri `SVARS(7..9)` using slot 7 only; `LOP=0` zeroes the COMMON block, `LRESTART` is unused (lines 63, 81 only), **no restart branch**. **BLK-A6-01 stands**: committed history cannot be preserved across an Abaqus `*RESTART, READ` forward job. Therefore the only channel by which history enters these two cells is the deck's `*INITIAL CONDITIONS, TYPE=SOLUTION` SVARS block — a reconstructed field, never a solver-committed state hand-off — and no restart-equivalence argument can be used to reinterpret the contrast.
- **How this constrains the contrast:** the B factor is the **history-reconstruction operator**; the A factor (limiter) is **not exercised by this pair** (F00→F01 stays confounded, ORCH44-A2-01/A2-04, ORCH45-A2-14). EB_at_A1 is an **operator-sensitivity** estimate on a `TRIAL_PROXY` field. The 10/430 tri keys with `B0 = B1/3` are a **B0 operator defect** (single-GP dict averaged with missing GP2/GP3 → 0), the same defect class as the F00→F01 factor-3 tri change — it is not physical history loss and must be reported separately. ORCH46-A1-09: the dimensionless 1e-7 damage tolerance is **not** interchangeable with MPa history differences; this proposal registers no new history threshold and relaxes none. ORCH46-A1-12: the rejected zero-history initialization of triangle 16256 belongs to the C07 receiver mesh (16,335 elements), not to the F10/F11 mesh (22,039 elements); no claim is made about F10/F11 unmapped points here, but the standard is fixed — no seeding, zero-filling or max-injection without an authenticated donor mapping, and any change to F10/F11 h tokens changes `5BDD4AF7…`/`13750172…` and invalidates this proposal.
- **Forbidden wording:** that the contrast proves/measures/quantifies committed-history loss, healing or preservation; relabelling reconstructed history as committed history; attributing EB_at_A1 to the limiter; using EB_at_A0 as limiter evidence; any restart-equivalence claim for the frozen UEL.

## 8. Remaining qualification dependencies

1. **B45K critical release correction (D1, Agent 3/4)** — the C07-only pin registry must first gain the exact B45K pin and be independently accepted (ORCH45 `B45K_STANDALONE_SOLVE_PIN_AND_DEPLOYMENT_CLOSURE_V3`). The P1_F11 pin request is sequenced **strictly after** this.
2. **Fresh Decision A for P1_F11_SOLVE (D2)** — not granted.
3. **Scoped SOLVE binding for P1_F11 (D3)** — either the exact `P1_F11` pin (recommended) or an accepted generic-v2 producer; not requested yet.
4. **New datacheck authorization + F10 envelope (D4)** — allowance is 0; nothing exists for F10.
5. **F10 SOLVE binding + second Decision A (D5)** — after launch 2 PASS.
6. **Genuine P1_F11 SOLVE scientific-review record (D6)** — required by the standalone-route fields; must be authored, never synthesized.
7. **Post-solve extraction qualification (D7)** — affects secondary endpoints only, not the primary hold-RF2 endpoint.
8. **History-provenance adjudication (D8)** — blocks any interpretation upgrade beyond operator sensitivity.

## 9. Exact next step

Do **not** contact Agent 3 about P1 yet. Sequence: (1) reviewer decides whether the F10 datacheck is granted; (2) Agent 3 + Agent 4 finish and get independent acceptance for the B45K pin extension; (3) only then Agent 2 → Agent 3 requests the scoped `P1_F11` pin using the table in §2, with positive/negative/regression cases added to the existing 223-check harness; (4) reviewer issues the fresh P1_F11_SOLVE Decision A, whose manifest sha defines the new solve reservation; (5) the authorized preparation step generates the F10 DC manifest/PBS (§3), hashes and stages them, runs launch 2, and after PASS launch 3 under its own Decision A; (6) once Y10 and Y11 exist, Agent 2 computes `EB_at_A1 = Y11 − Y10` and applies the §6 table under the §7 wording constraints.

**PBS consumed by this operation: 0.** Production files, other agents' files and prior agent2 records: unmodified. No commit. No PAD publication.
