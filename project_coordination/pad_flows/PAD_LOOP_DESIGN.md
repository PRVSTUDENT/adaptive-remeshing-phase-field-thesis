# PAD Controller Runbook — Persistent Research Loop (apply in PAD Designer)

PAD is the sole loop controller. AGY/Codex executes bounded turns underneath;
ChatGPT/Muse reviews via the existing bridge. This runbook is the exact
action sequence to build/verify in the live flow `Antigravity_ChatGPT_Bridge`
(flow id `ddf92fce-748d-4446-83b5-d406c4d0f782`). The flow definition cannot be
edited headlessly from this repo; apply these steps in PAD Designer, run the
flow once trigger-only, and keep this file + `PHASE0_INVENTORY.md` as the
versioned record. Publisher contract is unchanged and hash-verified.

## Flow structure (top → bottom; loop back edge only at step 8)

0. **Trigger:** manual/AutomationServer start. Immediately run PowerShell:
   `Invoke-MasterLoopState.ps1 -Action Get`. If `owner_stop=true` → Write
   checkpoint note → Stop flow (exit 0). If `bridge_txn_status` is
   non-terminal (`DISPATCHED/REVIEW_PENDING/RESPONSE_RECEIVED/VALIDATED/BLOCKED_RECONCILIATION`)
   → jump to step 5 (resume same correlation; never republish `.ready`).
   If `BLOCKED_WAIT` → evaluate `resume_condition`; unmet → wait action
   (bounded, e.g. 10 min) + loop to 0; met → step 1.
1. **Bounded AGY/Codex turn (PowerShell action):**
   `Invoke-ControllerTurn.ps1 -Stage Bootstrap|Scientific|Preparation|Complete`
   (single-stage invocations; AGY turn itself via existing bounded runner).
   On turn failure → `Checkpoint` action + `Transition -Status BLOCKED`
   with `-Blocker`, then step 0 (suspend safely; no request generation).
2. **Evidence seal (PowerShell):** build/refresh the operation packet via
   `review_dispatcher.py` packet logic (`packet()` hashes=fingerprint).
   Write checkpoint (`-Action Checkpoint -CheckpointPath <record>`).
3. **Reserve (PowerShell, persist BEFORE transport):**
   `Invoke-MasterLoopState.ps1 -Action Transition -Status DISPATCHED
   -CorrelationId <corr> -Fingerprint <fp> -Operation <op>`.
   Duplicate-dispatch error → raise alert text file, loop to 0-state read
   (existing txn still pending; do not overwrite signals).
4. **Publish + paste (existing core, unchanged):** run
   `.agents/scripts/Invoke-ChatGPTBridge.ps1` publish path (atomic
   `bridge_request.tmp → .ready`, archive request,
   `Assert-FinalBridgeFile` single `[BRIDGE_HANDOFF_ID=…]` header) →
   **real clipboard paste** of the complete canonical prompt into the live
   ChatGPT composer (no attachment-only, no typing-only, no extra Enter)
   → Tampermonkey v1.6.0 auto-sends once. Transition `REVIEW_PENDING`.
   Wait bounded for `bridge_response.ready` (publisher polls 2 s; PAD waits
   on file existence with timeout → on timeout `BLOCKED` + resume condition).
5. **Receive (resume-safe):** on `bridge_response.ready` appearance →
   `Transition -Status RESPONSE_RECEIVED`. Archive response bytes verbatim
   (timestamped name in bridge `archive/`) **before** validation.
   If inner JSON carries `complete_review_artifact` pointer → transition
   `BLOCKED_RECONCILIATION`, notify operator to place the complete file at
   `archive/*<corr>*complete*.json` (+ optional `*<corr>*dom*.json`
   sidecar), then re-enter step 6 on the same correlation.
6. **Validate + attest (PowerShell):**
   `Invoke-IndependentReviewBridge.ps1 -RequestPath <req> -ResponsePath <resp>`
   (archive-recovery attest path; forwards complete-artifact mirror).
   Failures (truncated JSON, hash/DOM/signature mismatch, missing artifact)
   → `BLOCKED_RECONCILIATION` + blocker text; archives preserved; loop to 0
   without new dispatch. Success → `Transition -Status VALIDATED` +
   `RecordDecision`.
7. **Branch (PowerShell):** dot-source `MasterLoop-Decision.ps1`,
   `Resolve-MasterLoopDecision`. Map:
   `CONTINUE_APPROVED→CLOSED then goto 1` (next op from validated
   `next_operation`; subtask done never exits while OPEN);
   `PARK_REJECTED→REJECTED, goto 0`;
   `COLLECT_EVIDENCE→BLOCKED_WAIT, goto 1` (evidence op only);
   `SUSPEND_WAIT→BLOCKED_WAIT, goto 0`;
   `FINAL_ACHIEVED_CANDIDATE`→ step 8;
   `BLOCKED_INVALID→BLOCKED_RECONCILIATION, goto 0`.
   Transition `ARCHIVED` after branch record.
8. **Final confirmation (terminal):** require
   `Test-MasterLoopFinalConfirmation` (APPROVE+COMPLETE+evidence+task/corr/
   fingerprint+reviewed_hashes+DOM receipt already Ed25519-validated in
   step 6). Pass → `Transition` system state `master_goal_status=ACHIEVED`
   requires a dedicated audited update (state CLI `RecordDecision` +
   manual `final_confirmation.status=CONFIRMED` via reviewed edit), archive
   final transaction, Stop flow exit 0. Fail → treat as `BLOCKED_INVALID`.

## Safety rails in-flow
- Single RobotV2 runtime (existing guard counts before launch; refuse dup).
- Never overwrite `bridge_request.ready` while workflow state non-terminal;
  PAD “If file exists” gate before step 4 publish.
- Every wait bounded; every failure path writes blocker + resume condition
  via state CLI and suspends — never spins request generation.
- Kill switch: set `owner_stop` (state CLI `-OwnerStop`) → step 0 exits at
  next cycle boundary after checkpointing.

## Qualification mapping (offline evidence)
State/decision cycles: `tests/unit/test_master_loop_state.ps1` (22/22),
`test_master_loop_cycles.ps1` (19/19: 3 cycles, reject/wait/evidence,
crash-resume, final predicates). Transport: `test_master_loop_offline.py`
(pointer positive/negatives, DOM sidecar, B7-shaped 370-hash). Live PAD
enablement still requires: Designer application of steps 0–8, one
trigger-only smoke run with a fixture operation, then B7 closure (O1/O2)
before V3.6 dispatch. Until then: OP053 frozen, bridge occupied by B7.
