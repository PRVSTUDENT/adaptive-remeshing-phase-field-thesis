# Agent 5 v5 — authentic per-element state ABI and concrete Case 3 backend (offline, 0 PBS)

Operation: `A5_CASE3_AUTHENTIC_STATE_ABI_AND_CONCRETE_BACKEND_V5` (P1)
Reviews consumed:
- `HND-C22R-ORCH44-20261215-001` (findings ORCH44-A5-11..A5-17; dispatch AGENT_05; completion_checks.agent5)
- `HND-C22R-ORCH43-20261215-001` (finding ORCH43-A6-05; architecture_decision)

Scope: offline only, 0 PBS, no SSH, no solver launch, no production/HPC script change, no commit.
No Agent 3 / Agent 6 / Agent 1 / Agent 4 file was modified (Agent 6 `329_*` files read only).

## 1. Outcome

1. **Concrete per-element state ABI** (`state_abi.py`, `A5_STATE_ABI_V1.json`) for the frozen
   UEL `f42_mixed_uel.for` (sha256 `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`,
   29,722 bytes, 907 lines; 23/23 source checks pass). Explicit tables for JTYPE 1, 2, 3, 4 covering
   fresh-initialization slots, runtime state slots, terminal extraction slots, restart restoration slots
   and visualization UMAT slots. Triangle asymmetry is encoded explicitly and verified.
2. **Authenticated terminal-to-receiver propagation** (`case3_backend.py`, `donor_to_receiver_trace.py`,
   `A5_DONOR_TO_RECEIVER_TRACE_V1.json`, `A5_TERMINAL_TO_INIT_SAMPLES_V1.json`): the authenticated C06
   terminal state (sha `F89A7FA1...`) is extracted through the companion-UMAT STATEV channel, transferred
   with the qualified Case 3 functions (code sha `18491F56...`), mapped to 18-value initialization
   records through the ABI (triangles handled), and reproduces the committed C07 deck
   `*INITIAL CONDITIONS` block for all 16,335 elements (15,938 quads + 397 triangles) with max difference
   5.0e-6 (deck print precision) and bitwise-identical transfer digests across independent runs.
3. **Concrete Case 3 backend** (`case3_backend.py`): production-equivalent `prepare` / `submit` / `poll` /
   `harvest` with exact `Invoke-Mode1Execution.ps1 -ManifestPath` command construction, production-rule
   manifest validation (scope, exact artifact hashes, Decision A identity, frozen UEL identity, command
   hash, self-hash, SOLVE preconditions, forward restart linkage) and real state-transfer interface calls.
   The bounded offline scenario mocks **only** the scheduler/subprocess boundaries (runner, poller,
   harvester), clearly labelled.
4. **Mandatory hold rejection + architecture feasibility gate**: the separate hold/restart route is
   **not** assumed admissible under frozen CE8D5EDC (Agent 6 BLK-A6-01). `evaluate_architecture_feasibility`
   blocks full-cycle production preparation before any manifest; the hold-only phase (Agent 6 A6R-05)
   is the only feasible phase and was prepared for demonstration.

## 2. State ABI table (summary; full table in `A5_STATE_ABI_V1.json`)

| JTYPE | Element | Fresh-init read (KSTEP==1 & KINC<=1) | Runtime state (COMMON /CB_STATE_TRANS/) | Terminal extraction (UEL SVARS write) | Restart restoration (frozen CE8D5EDC) | Visualizer UMAT STATEV |
|---|---|---|---|---|---|---|
| 1 | quad phase (U1, DOF 3) | `SV_H(:,KPT=1..4) <- SVARS(9..12)`; d never read from SVARS (rebuilt from U) | `SV_PHASE_TRIAL`, `SV_H_TRIAL(KPT)`, energies; LOP1 trial<-committed, LOP2 committed<-trial | 1-4 d_gp; 5-8 H_gp; 9-12 H_gp; 13/14 d_avg; 15 g(d); 16 H_pt1; 17 E_frac; 18 psi_f | NONE (LOP=0 zeroes COMMON; LRESTART unused; KSTEP==1 gate) | 1 d, 2 H, 14 d, 15 g, 16 H, 17 E_frac, 18 E_elas, 19 psi_f, 20 psi_e |
| 2 | quad mech (U2, DOFs 1,2) | none (never reads SVARS) | reads `SV_PHASE_TRIAL`; writes H by max rule | 1-4 eps11; 5-8 sig11; 9 d; 10 g; 11/12 copies; 13 H; 14 d; 15 g; 16 H; 17 E_elas; 18 psi_e | NONE | same uniform phase-state UMAT output |
| 3 | tri phase (U3, DOF 3) | `SV_H(:,KPT=1..3) <- SVARS(7..9)`; only slot 7 used; d from U | `SV_PHASE_TRIAL`; `SV_H_TRIAL(1)` only | 1 d_avg; 2 H; **7 D_AVG**; 8 H; 9 H; 13/14 d_avg; 15 g; 16 H; 17 E_frac; 18 psi_f | NONE | 1 d, 2 H (NPT=1), 14 d, 15 g, 16 H, ... |
| 4 | tri mech (U4, DOFs 1,2) | none | reads `SV_PHASE_TRIAL`; writes H by max rule | 1 eps11; 4 sig11; 9 d; 10 g; 11/12; 13 H; 14 d; 15 g; 16 H; 17 E_elas; 18 psi_e | NONE | same uniform phase-state UMAT output |

Triangle asymmetry (ORCH43-A6-05 / BLK-A6-03):
- terminal WRITE layout: `SVARS(7)=D_AVG`, H in `SVARS(8)`, `SVARS(9)`, `SVARS(16)`;
- frozen INIT reads `SVARS(7..9)` as H; slot 7 MUST be H, never d_avg;
- `terminal_state_from_uel_svars(3, ...)` reads H from slot 8 (never slot 7);
  `init_record_from_terminal(3, ...)` writes H into init slots 7, 8, 9 (and 5..6 for C07 convention);
- the companion UMAT STATEV channel (STATEV(1)=d, STATEV(2)=H) is type-uniform and triangle-safe and is
  the channel used by the authenticated C06 terminal state artifact.

## 3. Verification evidence

| Check | Result |
|---|---|
| Frozen UEL source hash | `CE8D5EDC...`, 29,722 bytes, 907 lines (Agent 6 record cites 785 lines for the same hash; the A6 line references match the actual source) |
| UEL ABI source checks | 23/23 pass (`verify_frozen_uel_source`); `LRESTART` appears only at lines 63 and 81; no restart branch; triangle asymmetry confirmed (write L662-670 vs init L248-262) |
| C07 deck `*INITIAL CONDITIONS` | sha `68489522...`; 16,335 records × 18 values (15,938 quad, 397 tri); 0 layout issues; all 397 tri records have init slot 7 == slot 8 (H); 21 tri records coincidentally slot7≈d_avg (coincidence where H≈d, all three slots equal) |
| Qualified transfer code | `case3_single_job_orchestrator.py` sha `18491F56...` equals the recorded C07 generator code hash |
| C06 terminal state authentication | sha `F89A7FA1...` equals `donor_terminal_state_sha256` in the committed `C3_PROSP_C07_PREPARATION_MANIFEST.json` and the generation record |
| Transfer determinism | independent reproduction digests equal: `recip_u B9C56EFC...`, `recip_d C537A367...`, `recip_h_gp B5024BD1...` |
| Transfer coverage | 16,364 receiver nodes; `recip_d_max = 0.9999506240618652`; `recip_h_max = 229.89976501464844` |
| Generated init vs committed C07 deck | 16,335 / 16,335 within tolerance (atol 1e-4); 0 mismatched; max per-slot abs diff ≤ 5.0e-6 (deck `%14.7e` print precision); hand samples max diff ~5e-9 |
| Triangle asymmetry on real data | 397 triangles; 376 (94.7 %) have |d_avg − H| > 1e-4; median 0.0322; max 62.02 (element 16293: d_avg 0.9339, H 62.9527). A naive terminal-SVARS copy would load d_avg as H for those triangles |
| Hold-only deck derivative | reproduces Agent 6 recorded preview sha `7CB9E80D...` exactly (7,163,153 bytes, 114,497 lines) |
| Architecture gate | `prepare_cycle` and `prepare_phase_slot(FORWARD*)` refuse with `ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL` (BLK-A6-01); only HOLD_DC/HOLD_SOLVE prepared |
| Bounded offline boundaries | runner/poller/harvester mocked only; mock PBS id `OFFLINE-BOUNDED-MOCK-PBS-0001`; `pbs_consumed = 0`; manifests marked submission/solve/datacheck unauthorized |

## 4. Backend integration evidence (bounded offline scenario)

- `prepare`: authenticates UEL identity, parses donor/receiver meshes, authenticates the C06 terminal
  state hash against the committed preparation manifest, calls `transfer_nodal_fields` and
  `transfer_gp_history` (qualified module, hash pinned), builds 18-value init records through the ABI,
  writes an init block and the deterministic hold-only deck, stages artifacts into the manifest directory
  and writes a manifest with actual post-staging hashes.
- `submit`: validates the manifest (same rules as `Invoke-Mode1Execution.ps1` lines 10-15 plus Agent 5
  authorization / frozen-UEL / command-hash / SOLVE-precondition bindings), then invokes exactly
  `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/hpc/Invoke-Mode1Execution.ps1 -ManifestPath <manifest>`.
  Ambiguous receipts (`UNKNOWN` / empty) are rejected; no retry.
- `poll`: identity-checked scheduler state; `UNKNOWN`/`U` rejected.
- `harvest`: verifies declared artifact hashes against actual bytes (fail-closed on mismatch/missing);
  boundary result is explicitly labelled as mocked.

Manifest hash conventions were verified against the real committed `C3_PROSP_C07_AUTHORIZATION_R2.json`
(`manifest_self_sha256` policy and `command_sha256 = sha256(command)`).

## 5. Tests

`python -m unittest models.pandey_kumar_mode1.328_agent5_case3_e2e_campaign.test_state_abi_and_backend models.pandey_kumar_mode1.328_agent5_case3_e2e_campaign.test_campaign_orchestrator_offline -v`
→ **71 tests OK** (26 new v5 tests + 45 existing v3 tests), 0 failures, 0 errors, 0 skipped. Log: `TEST_LOG_v5.txt`.
Bounded backend tests use a clearly labelled synthetic 2-element fixture; the trace-record tests check the
real-artifact trace record. Tests are software/ABI evidence, not physical numerical qualification; 0 PBS.

## 6. Blockers / limitations

- **BLK-A6-01 (unchanged, hard):** frozen CE8D5EDC cannot preserve committed history across an
  Abaqus `*RESTART, READ` forward job. No forward continuation is admissible; separate hold+restart
  architecture gate rejects; combined route lacks a qualified pre-Step-2 enforcement predicate.
- **BLK-A6-02 (Agent 3, unchanged):** production controller manifest/binding for a 4-launch chain
  (oldjob linkage + hold-gate receipt) is not yet provided. Our manifests define the required fields
  and fail closed if missing; the offline scenario uses a labelled synthetic predecessor binding.
- Production manifests were not executed; no HPC/subprocess was invoked; bounded artifacts live in the
  session scratchpad; nothing is deployed or authorized.
- Agent 3's qualified standalone SOLVE external-predecessor binding remains an execution dependency.

## 7. Files (sha256 uppercase)

| File | sha256 |
|---|---|
| `state_abi.py` | `2CB6D0319A3669D84163BD18699CE31E1D0EFFDE182333DBE942190A37DDF063` |
| `case3_backend.py` | `7F2809428636FD42E24A5FFB6DEB59536D6296F0828C7973B4D75A41B0B164B9` |
| `donor_to_receiver_trace.py` | `085BC02E1DC2BD02A5FFD2776FE18DBC8FE1EFEA396679B203A6D93EBFCF3D90` |
| `test_state_abi_and_backend.py` | `A8289F9DAF018BEDBA484DD08469F516EE75C627E70D8A56AA0108FABA1E7ACD` |
| `campaign_engine.py` (updated: architecture feasibility gate) | `D074B6D4C6E60F95F05C849045305A61C4D10C1BBC28185DAA5749FECFA06E8E` |
| `CAMPAIGN_ENVELOPE_V1.json` (updated) | `6B300512979ADD5E10FEEC8FC7A87B383FA2682EED32771997543300794D3AB7` |
| `FINITE_EXECUTION_ENVELOPE_PROPOSAL.json` (updated) | `92EAD19A28932FC328F3541DCB2BD9A9CECFEBC7DDB0BDCB4A31BA85365915AD` |
| `A5_STATE_ABI_V1.json` | `3B8E73F7FE2FA583E12F85A5C3CA714B40DCDF9ACEF92F8EF362C86DAB5D150F` |
| `A5_ARCHITECTURE_FEASIBILITY_GATE_V1.json` | `D7120E826E33E540A69719A951EA7D4E1509C12E3D9E21E593D31E6E713868B1` |
| `A5_DONOR_TO_RECEIVER_TRACE_V1.json` | `0738BBCD901BFB4B5F9E3FE7089F893FA96AEAB19EA94D0C324C5F02107194C3` |
| `A5_TERMINAL_TO_INIT_SAMPLES_V1.json` | `6D5B9979CEA587ED4A11184CEBB3E5E00C3F1E3326FAB19E33F562AF987AFB6F` |
| `TEST_LOG_v5.txt` | `8652A7D7BFD1CF218C356E01CCBBAEC05676B575136A5C6705E161A8EA82B1AF` |

Agent 6 records consumed read-only: `A6_C07_RESTART_FEASIBILITY_EVIDENCE.json`
(sha `8C31BDD55CDB77434F7AFEC15DD1594720F479F2C1BE857C9FF47FC0E75F75B9`),
`A6_HOLD_FORWARD_DECOMPOSITION_PROPOSAL.json` (`FB4E9BC1B1FF6580DD5BA908BB2DC693AF09CA8D541A76D847B93009FC293FEC`).
ABI alignment for Agent 6 is embedded in `A5_STATE_ABI_V1.json` (`agent6_alignment`).

## 8. Next step

Coordinator decision on BLK-A6-01 (restart-aware UEL revision option A) and Agent 3's production
manifest/binding correction. Until then no production campaign can be prepared/executed; the engine and
backend fail closed and retain the architecture feasibility gate. Master goal remains OPEN.
