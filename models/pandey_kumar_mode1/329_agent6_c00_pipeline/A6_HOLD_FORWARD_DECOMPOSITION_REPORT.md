# AGENT 6 — Case 3 C00/C07 numerical pipeline: restart-compatible hold/forward decomposition

Operation: `A6_CASE3_C00_NUMERICAL_PIPELINE_INTEGRATION_V1` (P1) — offline, **0 PBS**, no SSH, no solver launch, no production/hpc changes, no commit, no PAD.
Review consumed: `project_coordination/bridge_thesis_review/HND-C22R-C07RECON-20261215-001.validated-response.json`
(sha256 `7AE57F6142734509148D4E1245BB7B1C870434EC0AB4F545DF19DC896F2F293C`), clarification 2 `important_requirement`.

Companion records (new files only, this directory):
- `A6_C07_RESTART_FEASIBILITY_EVIDENCE.json` — source-level evidence
- `A6_HOLD_FORWARD_DECOMPOSITION_PROPOSAL.json` — deck diffs, retention, accounting, interfaces

## 1. Outcome

**Restart feasibility under frozen CE8D5EDC UEL: NO** (for an authentic forward continuation).
The hold-only phase is feasible; the *forward* `*RESTART, READ` continuation is **not** history-preserving
with the frozen UEL, so **phase 4 of `C07_SEPARATE_HOLD_AND_AUTHENTICATED_RESTART_V1` is BLOCKED** until either
the coordinator approves a minimal, separately reviewed restart-awareness UEL revision, or an admissible
alternative argument is produced (none exists today).

## 2. Evidence (frozen UEL `f42_mixed_uel.for`, sha256 CE8D5EDC…, 29 722 B, 785 lines; hash verified)

| # | Fact | Source |
|---|---|---|
| R1 | All irreversibility state (`SV_H_COMMITTED/TRIAL`, `SV_PHASE_*`, energies) lives in `COMMON /CB_STATE_TRANS/` = process memory, never serialized by Abaqus restart | L76‑79, L189‑192 |
| R2 | `UEXTERNALDB(LOP=0)` **zeroes all COMMON arrays** at start of every analysis. `LRESTART` is passed in but **never used anywhere** in the file | L63/L81, L88‑101 |
| R3 | The only SVARS→H reload is gated `IF (KSTEP .EQ. 1 .AND. KINC .LE. 1)` (quad H from SVARS 9‑12, tri from 7‑9) | L248‑262 |
| R4 | An Abaqus `*RESTART, READ` continuation runs its first new step as Step 2 → `KSTEP=2` → gate false → H stays 0. With H=0 the phase-field driving term disappears; mechanical elements rebuild only `H = max(0, POS_M(u_restored))`, so any path-maximum excess is lost → **local healing permitted at the hold→forward boundary** | L335‑346, L527‑531, L623‑634, L798‑802 |
| R5 | Nodal u and d *are* carried by the restart database (solver unknowns); only the UEL-private H is lost. This is why the PC driver's "restart carries the full state" claim is only conditionally true | `method_c_all_benchmarks_pc/run_all_benchmarks.py` L149/177 + uel sha CE8D5EDC |
| R6 | Hold-only (fresh Step-1 job) is fully supported: it is the same `KSTEP=1` problem the combined deck already solves | C07 deck L114476‑114496 |
| R7 | Triangle SDV layout asymmetry: init reads H from SVARS 7‑9, but the write path stores `SVARS(7)=d_avg`, H in 8/9/16 → a naive restart patch (or a re-transfer from a C07 ODB in the C06→C07 convention) corrupts H for the 397 triangles | L255‑259 vs L662‑670 |
| R8 | Independent corroboration of R2‑R4 on the same frozen hash: `docs/validation/F1752_CASE2_CONTINUATION_PREFLIGHT_REPORT.md` §2 ("Step 2 restart is structurally impossible with the frozen subroutine"). Only restart-aware UEL variant in repo (`f44_mixed_uel_restart_stateinit.for`, Mode II, different formulation) also does **not** use Abaqus restart state — it loads a local binary snapshot at LOP=0 | report sha 694553EE…; f44 sha 62E35F74… |

Transferred-state convention in the C07 deck was checked and is **consistent** with R3 for the initialization read
(16335 records × 18 SDV: quad H duplicated in cols 5‑8 and 9‑12; tri H in cols 5‑9), i.e. the concepted
initialization is sound — the failure is strictly in the restart path.

## 3. Concrete decomposition (C07; generalises to C00 cycles)

Source: `PK_METHOD_C_CASE3_CYCLE7.inp` sha `684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366`, 114 513 lines, CRLF.
Structure: model data L1‑114475 · Step‑1‑Hold L114476‑114496 · Step‑2‑Advance L114497‑114513. No `*RESTART` keyword anywhere.

**Hold-only deck** (phase 1/2; admissible):
- KEEP L1‑114495 verbatim (mesh, all 4 UEL blocks, `*INITIAL CONDITIONS`, frozen UEL, Step‑1 loading and outputs);
- INSERT after L114495: `*RESTART, WRITE, FREQUENCY=0` (end-of-step record; `FREQUENCY=1` only if the hold converges in one increment);
- KEEP L114496 `*END STEP`; DELETE L114497‑114513.
- Result 114 497 lines; deterministic preview sha256 `7CB9E80DDBAE1BB0D732D0AACD7E0825E5E91F02386A2E1EC08EA664986F7C12` (preview kept in session scratchpad only, not in the repo).

**Forward restart deck** (phase 4; currently BLOCKED, prepared only to make the blocker concrete):
`*HEADING` + title + `*RESTART, READ, STEP=1`, then C07 L114497‑114513 verbatim **with L114510 changed** from
`S, MISESERI, MISESAVG, EVOL, SDV` to `S, EVOL, SDV` (recovered-stress error indicators are illegal in restart inputs).
Preview sha256 `36E368EB27D68DDEB47BF33EE010DB0A43B12F0F8D598112F957A6AF6004CC21` (20 lines). Launch: `abaqus job=<fwd> input=<fwd>.inp oldjob=<hold> user=f42_mixed_uel.for cpus=1`.

**Files to retain from the hold job:** `.res .mdl .stt .prt` (mandatory restart set) + `.inp .odb .dat .sta .msg`
+ `uel_energy_balance.csv` + the hash-pinned UEL/object; hash all into the hold receipt. (Exact mandatory set is
Abaqus-version dependent — confirm from the first real hold job; not live-tested here.)

**Job accounting (derived, none authorised):**
- C07 under frozen UEL: hold DC + hold SOLVE only (2 launches, 1 solve) and the forward phase cannot exist → C07 unresolved.
- C07 if the blocker is resolved: hold DC, hold SOLVE, forward DC, forward SOLVE = **4 launches / 2 numerical solves**.
- Generalised C00 cycle: existing 2‑launch/cycle (in-solve hold+advance) model is *not* a qualified envelope (ORCH42‑09); a genuinely enforced split would be 4 launches/cycle → 8 cycles = 32 + C00 init 4 = 36. **Do not quote 18 or 36 as qualified** while BLK‑A6‑01 is open.

## 4. Blockers / requirements

- **BLK‑A6‑01 (hard):** frozen CE8D5EDC zeroes COMMON state at LOP=0 and reloads SVARS only when `KSTEP==1`; `LRESTART` unused. Fix requires a *new* reviewed UEL revision (patch spec in the proposal: LRESTART branch in UEXTERNALDB; one-shot restart reload in UEL using the **write** layout — quad SVARS 9‑12, tri SVARS 8/9/16, never 7‑9). Frozen UEL untouched.
- **BLK‑A6‑02 (Agent 3):** controller needs a hold DC → hold SOLVE → authenticated hold-acceptance receipt → forward DC → forward SOLVE chain with `oldjob` linkage and fail-closed forward binding; current two-job Case 3 adapters and generic v2 standalone route do not cover it.
- **BLK‑A6‑03 (Agent 5):** triangle SDV layout map must be carried in extractor/injector.

## 5. Interface summary

- **Agent 1 / coordinator:** hold-gate criteria evaluated on the hold terminal state; optional measurement of `max(H − POS_M)` if any equivalence claim is ever attempted (not admissible as a silent default).
- **Agent 3:** manifest/binding contract for the 4-launch chain, pinning both input hashes, UEL hash, oldjob id, hold receipt hash, max_submissions 1, no retry.
- **Agent 5:** phase machine `HOLD_PREP → HOLD_DC → HOLD_SOLVE → HOLD_GATE → FWD_DC → FWD_SOLVE`, persist + hash restart/evidence artifacts, never treat post-run inspection of a combined job as hold acceptance.

## 6. What was not established

No solver/datacheck was launched; Abaqus's restoration of UEL SVARS on `*RESTART, READ` is documented behaviour but unverified here
(would need one datacheck-class experiment, not authorised). The exact restart file set for Abaqus 2024 is likewise unverified from a live run.
The pointwise `H − POS_M` gap at the C07 accepted hold state was not measured.

## 7. Recommended next step

Coordinator decision on **BLK‑A6‑01**: authorise offline preparation (and independent review) of a minimally restart-aware UEL revision derived from CE8D5EDC (option A), with its own hash freeze and datacheck plan. Until then keep the existing C07 combined allowance conditional and unconsumed and submit nothing.
