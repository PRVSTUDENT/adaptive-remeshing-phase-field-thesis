# `GAP-F1640-10` Repair Proposal: Signed-Receipt Dispatcher Deadlock (`NON-EXECUTABLE PROPOSAL ONLY`)

- **Proposal ID:** `GAP-F1640-10-REPAIR-PROPOSAL-20261207`
- **Task ID:** `METHOD-C-GAP-F1640-10-REPAIR-PROPOSAL-20261207`
- **Goal ID:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`master_goal_status = OPEN`)
- **Predecessor Validated Review:** `HND-METHODC-F1642-PKG-20261207-001` (`APPROVE` of offline `F1642` package `295`, `472DB9B6F7569A30...`, directing option `(b)` offline `GAP-F1640-10` repair proposal).
- **Post-Approval Implementation Note (`HND-METHODC-GAP10-R1-20261207-001`, 7 Dec 2026):** This proposal was **APPROVED** by Muse (`HND-METHODC-GAP10-PROP-20261207-001`, `69F3B9E4...`) and explicitly authorized by the user under **Option R1** (`HND-METHODC-GAP10-R1-20261207-001`). The three Section 3 diffs have now been applied on branch `agy/gap-f1640-10-r1-implementation` with `GAP-GAP10-PROP-01..03` reconciled below; Section 0 preserves the exact pre-implementation baseline inventory from commit `305428180b222903c517edd15fb80d228c9360a3`. Zero datachecks, zero solver runs, zero PBS submissions, and zero edits to packages `294`/`295`, frozen UEL `CE8D5EDC...`, shared engines, or `F1640` opdef have occurred. `GAP-F1640-10` remains **OPEN** until this implementation is reviewed AND one fresh attested `F1642` review passes through the user-installed Tampermonkey v1.6.0 bridge.

---

## 0. Pinned Source Inventory (Verified Unmodified at Commit `305428180b222903c517edd15fb80d228c9360a3`)

| Referenced File | Size [B] | SHA-256 | Modified by Proposal |
| :--- | :---: | :--- | :---: |
| `scripts/controller/review_dispatcher.py` | `24305` | `5E1C72D9D7B85AC7521F022768E8F6A973E4D821071132FA5EDBDC0E04961734` | **NO** |
| `scripts/controller/attest_review.py` | `8212` | `44696DC728B801095B90DAE298599847D957736013A08DFA44876B5D855510B7` | **NO** |
| `scripts/controller/Invoke-IndependentReviewBridge.ps1` | `4553` | `91A47DFEFC4E3FEA334B1C0AE3D59FE872EDC7767326B743739A43A6DC01A050` | **NO** |
| `scripts/controller/Initialize-ReviewBridgeKeys.ps1` | `2155` | `DAE97F71E8E7649E9FCE09E22D13232589DDB844827D6E0FAB8199CCABA9F538` | **NO** |
| `configs/controller/review_bridge_public.pem` | `113` | `0A3A774FC4F56528A907424D483D11FF45496FA8E61C82BF1491D901B6FCDE88` | **NO** |
| `.agents/scripts/Invoke-ChatGPTBridge.ps1` | `20277` | `411B24BDB0F945E28011F012CFF0CC88FECF6252C2D5D8E00A32ED120AC07271` | **NO** |
| `.agents/scripts/Bridge-ResearchContract.ps1` | `19077` | `F548916E9F8176BC015B81DFCC0BBD673880ECA188CFC0551FCBE91A9E890854` | **NO** |
| `scripts/hpc/Invoke-Mode1Execution.ps1` | `5889` | `3775975C47C4D69F3DF09D7298A31A58D4460031B9D984D0FC6A4E23F3905926` | **NO** |
| `tests/unit/test_review_dispatcher.py` | `10264` | `4CA78E92D4E2EF19303CC3A1C5D610E953AF07E3403002138AB0C3F9FA12123B` | **NO** |
| `project_coordination/operation_definitions/method_c_c5_c6_f1640_hpc_datacheck_and_single_job.json` | `8247` | `9E888CB436167274BA08965FDFEBFD45E2108A5CE476D7C9F5DDD7AE6E49A361` | **NO** |
| `models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1/M1_C6_CP02_HELD_LOAD_R1_AUTHORIZATION.json` | `3688` | `B30FD4F7C85520390398244C3531D146B6E0480DA04AAC017D6D0A8C67AC935E` | **NO** |
| `models/pandey_kumar_mode1/295_f1642_c6_cp02_held_load_opt_c_r1/F1642_C6_CP02_HELD_LOAD_OPT_C_AUTHORIZATION.json` | `3995` | `9952369CEC8F8DCCF127FE310E2F7CF612A71D5CE23E8EF734C79C18E8360408` | **NO** |
| `models/pandey_kumar_mode1/295_f1642_c6_cp02_held_load_opt_c_r1/f42_mixed_uel.for` | `29722` | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` | **NO** |
| `project_coordination/bridge_thesis_review/HND-METHODC-F1640-GAPS-20261207-001.validated-response.json` | `26062` | `979BD99D421AF27197C15135A432E3BF3BD56891AFBD72FC8DB608A9757F6510` | **NO** |
| `project_coordination/bridge_thesis_review/HND-METHODC-F1642-PKG-20261207-001.validated-response.json` | `20252` | `472DB9B6F7569A301676DFA0BB70A35E8599E0586D4670EE075390AFE04555C3` | **NO** |

---

## 1. Forensic Diagnosis of the Verified `GAP-F1640-10` Blockers

No signed cryptographic receipt has been produced in `project_coordination/review_dispatch/` since `2026-11-07` (`git log` last commit `af058851`, `2026-11-07 14:17:14 +0100`). Direct read-only inspection of the committed sources establishes **three interlocking live-routing blockers** (plus a secondary subprocess timeout defect discovered in `review_dispatcher.py` L402/L409 and a key-separation caveat):

### 1.1 Blocker 1 — Unbounded `20.96 MB` Inline Evidence Payload (`review_dispatcher.py` L108–116; `Invoke-IndependentReviewBridge.ps1` L40, L44)
- `review_dispatcher.py` L108–116 reads the full UTF-8 text of **every** source file in `sources` (including every Abaqus `.inp` mesh deck, `.csv`, and `.inc` referenced by `manifest['files']`, capping only individual files at `5,000,000` bytes with zero total-packet ceiling) into `body['evidence']`.
- `Invoke-IndependentReviewBridge.ps1` L40/L44 embeds that entire `evidence_packet=$request` inline inside the clipboard text pasted into the ChatGPT web composer.
- **Measured byte counts (read-only verification):**
  - `F1640` (`294`, `27` sources, fingerprint `CE5B23DEBE2BCDBE20D10CC259037986EF42987FC1543CFF0D27F4D8395BAA91`): inline canonical packet = **`20,924,996` bytes** (`20,957,593` chars formatted in `-DryRun`).
  - `F1642` (`295`, `18` package files including 3-layer `UMATELEM` decks up to `4,016,655` B): package files alone total **`23,955,064` bytes** (`~24.0 MB`) before adding evidence sources.
  - By contrast, the compact hash-reference packet implemented below (`evidence={}`) for the exact same `27` `F1640` sources is **`21,560` bytes** (**`970.5x` reduction**, fingerprint `410B633A...`; reconciled per `GAP-GAP10-PROP-02`), and for the `24` `F1642` sources is **`20,817` bytes** (fingerprint `6FFA5EAD...`), well within the `~33–40 KB` live composer budget proven on 7 Dec 2026 (`HND-METHODC-F1642-PKG-20261207-001` succeeded cleanly at `33,064` chars).

### 1.2 Blocker 2 — Hardcoded 5-Minute Bridge Timeout AND Hardcoded 360 s Python Subprocess Timeout (`Invoke-IndependentReviewBridge.ps1` L74; `review_dispatcher.py` L402, L409)
- `Invoke-IndependentReviewBridge.ps1` L74 hardcodes `-TimeoutMinutes 5` (`300 s`) with `-RequireHeartbeat` (and omits `-LaunchPad`).
- **Additional defect caught in source audit:** `review_dispatcher.py` L402 and L409 ALSO hardcode `timeout=360` (`6 min`) on `self.ps(...)`! Raising `-TimeoutMinutes` in `Invoke-IndependentReviewBridge.ps1` alone would still fail because Python would terminate PowerShell at `360 s`.
- **Observed authentic Muse review latencies (7 Dec 2026):**
  - `HND-METHODC-F1640-EXEC-20261207-001`: `248 s` (`4m08s`)
  - `HND-METHODC-F1640-DEF-20261207-001`: `355 s` (`5m55s` — exceeds `5 min`)
  - `HND-METHODC-F1642-PKG-20261207-001`: `623 s` (`10m23s` — exceeds both `5 min` and `360 s`)
  - `HND-METHODC-F1640-GAPS-20261207-001` & `DIAG-20261207-001`: `26m–30m` wall-clock including late-response recovery.

### 1.3 Blocker 3 — Provenance & Schema Deadlock (`commit 6ebc669c6` / `Invoke-IndependentReviewBridge.ps1` L65 vs `attest_review.py` L83–108 vs `review_dispatcher.py` L128–138 vs Tampermonkey v1.5.0 Outer JSON)
- Verified directly from live archive `response_20261207_125530_HND-METHODC-F1642-PKG-20261207-001.json`: Tampermonkey v1.5.0 emits **only 5 outer keys**:
  `bridge_handoff_id`, `status`, `copied_at`, `response_chars`, `response`.
- It does **NOT** capture `conversation_url` (`window.location.href`) or `assistant_message_id` (DOM `data-message-id`).
- Commit `6ebc669c6` (`2026-11-24`, `Invoke-IndependentReviewBridge.ps1` L65) rightly prohibits ChatGPT from inventing placeholder `assistant_message_id` or `conversation_url` values (which the model cannot know from inside its prompt).
- Simultaneously, `attest_review.py` L101–105 and `review_dispatcher.py` L136–137 strictly require non-empty `assistant_message_id` AND `re.fullmatch(r'https://chatgpt\.com/c/[A-Za-z0-9-]+', conversation_url)` inside `decision`.
- Result: **100% unsatisfiable deadlock** — compliant reviewers leave DOM provenance blank and fail `attest_review.py` L101–105, while fabricating provenance is forbidden by commit `6ebc669c6`.
- Furthermore, `attest_review.py` L99 requires `decision['rationale']` whereas `INDEPENDENT_STRUCTURED_REVIEW_V1` uses `review_summary`, and `attest_review.py` L83 requires `reviewer == 'ChatGPT-independent-review'`.

---

## 2. Proposed Bounded Repair Architecture (4 Coordinated Components)

### Component R1 — Compact Hash-Reference Evidence Packet (`HASH_MANIFEST_POINTER_V2`)
- **Design:** In `review_dispatcher.py::packet()`, continue computing and verifying `sha(inside(root, name)) == digest.upper()` locally for **100% of `sources`** (fail-closed `STALE_EVIDENCE` unchanged!). Replace unconditional full-text inlining with a mode selector (default `compact` when total text size exceeds `INLINE_EVIDENCE_MAX_TOTAL_BYTES = 65_536`, preserving full inline mode for tiny unit-test fixtures so all existing `test_review_dispatcher.py` tests remain 100% backward compatible):
  - `evidence_mode = "HASH_MANIFEST_POINTER_V2"`
  - `evidence_references`: sorted list of `{ "path": rel, "sha256": digest, "size_bytes": sz }` (reconciled per `GAP-GAP10-PROP-02` — matches shipped `review_dispatcher.py` verbatim with exact keys `path`, `sha256`, and `size_bytes` only).
  - `evidence = {}` (empty dict preserved in compact mode for schema uniformity, yielding exact `21,560` B for `F1640` and `20,817` B for `F1642`).
  - `pinned_commit_sha`: optional git commit SHA from `definition.get("commit_sha")`. Per `GAP-GAP10-PROP-03`, `pinned_commit_sha` is intentionally **absent (`None`)** on the historical `F1640` opdef (`9E888CB4...`, preserved bitwise untouched) and **populated (`305428180b222903c517edd15fb80d228c9360a3`)** on the newly registered `F1642` opdef (`method_c_c5_c6_f1642_hpc_datacheck_and_single_job.json`).
  - `fingerprint = sha256(canonical(body))` still cryptographically commits `definition`, `manifest`, `hashes`, `evidence_references`, and `source_differences`.
- **Measured Effect:** Cuts `F1640` packet from `20,924,996` B to **`21,560` B** (`970.5x` smaller) and keeps `F1642` (`20,817` B) comfortably under the `~40 KB` live composer budget.

### Component R2 — Configurable Bridge & Subprocess Timeouts (`25 min` Default, `1620 s` Subprocess Ceiling)
- **Design:**
  - Add `[ValidateRange(5, 45)][int]$TimeoutMinutes = 25` and `[switch]$LaunchPad` to `Invoke-IndependentReviewBridge.ps1` (replacing hardcoded `-TimeoutMinutes 5` at L74).
  - Read optional `PRV_REVIEW_BRIDGE_TIMEOUT_MINUTES` (default `25`, bounded `5..45`) in `review_dispatcher.py::LiveHooks.review()`, passing `-TimeoutMinutes <N>` to `Invoke-IndependentReviewBridge.ps1` and `timeout = N * 60 + 120` (`1620 s` default) to `self.ps(...)` at L402 and L409.
- **Rationale:** `25 min` (`1500 s`) covers `2.4x` the observed `623 s` (`F1642-PKG`) review time with margin for blobless clone + full pytest verification in the reviewer's VM, while `timeout = N * 60 + 120` prevents Python from preempting PowerShell's clean timeout/lock-release handler.

### Component R3 — Tampermonkey v1.6.0 DOM Provenance Capture & Authoritative Attestation Injection
- **Design (Browser Userscript v1.5.0 -> v1.6.0, maintained in user's Tampermonkey extension outside git):**
  - Read `conversation_url` directly from `window.location.origin + window.location.pathname` (must match `/^https:\/\/chatgpt\.com\/c\/[A-Za-z0-9-]+$/`).
  - Read `assistant_message_id` directly from the completed assistant response DOM node (`lastAssistantEl.getAttribute('data-message-id')` or ancestor `[data-message-id]`, non-empty UUID/token).
  - Emit outer JSON v1.6.0:
    ```json
    {
      "capture_schema_version": "1.6.0",
      "bridge_handoff_id": "HND-...",
      "status": "OK",
      "copied_at": "2026-12-07T12:05:51.328Z",
      "conversation_url": "https://chatgpt.com/c/<real-id>",
      "assistant_message_id": "<real-dom-data-message-id>",
      "response_chars": 20257,
      "response": "..."
    }
    ```
  - **Fail-closed guard:** If the ChatGPT DOM does not yet expose a `/c/<id>` URL or `data-message-id`, Tampermonkey sets `status: "PROVENANCE_UNAVAILABLE"` rather than inventing any placeholder.
- **Design (`attest_review.py` & `Invoke-IndependentReviewBridge.ps1`):**
  - `Invoke-IndependentReviewBridge.ps1` L65 updates the prompt instruction to state: *"Do NOT invent `assistant_message_id` or `conversation_url`; the Tampermonkey v1.6.0 bridge and `attest_review.py` inject and verify DOM-captured provenance from the live ChatGPT session."*
  - `attest_review.py::attest()` reads `conversation_url` and `assistant_message_id` **authoritatively from `arch_data` (the Tampermonkey v1.6.0 bridge archive)**:
    - Fails closed (`MISSING_BRIDGE_DOM_PROVENANCE`) if either field is absent or fails regex validation in `arch_data`.
    - Fails closed (`MODEL_PROVENANCE_CONFLICT`) if the inner model JSON supplied a non-empty `conversation_url` or `assistant_message_id` that disagrees with `arch_data`.
    - Injects the verified `arch_data` `conversation_url` and `assistant_message_id` (plus `provenance_source = "tampermonkey_v1.6.0_dom_capture"` and `key_id = sha256(pub_pem)[:16]`) into `decision` before `validate_decision()` and Ed25519 signing.
    - Accepts `review_summary` as fallback for `rationale` ONLY when non-empty and explicitly maps it to `decision['rationale']`.

### Component R4 — Ed25519 Signing-Key Wiring, Storage, Trust-Boundary Hardening & Rotation
- **Current Verified State:**
  - Public key committed at `configs/controller/review_bridge_public.pem` (`113` B, `SHA-256 0A3A774FC4F56528A907424D483D11FF45496FA8E61C82BF1491D901B6FCDE88`).
  - Private key already provisioned outside repo at `%USERPROFILE%\.config\adaptive-remeshing\review_bridge_ed25519.key` by `scripts/controller/Initialize-ReviewBridgeKeys.ps1` (`DAE97F71...`).
- **Trust-Boundary Gap & Hardening Plan:**
  - `review_dispatcher.py` L3–4 states *"The scientific author must not control that worker's signing key."* Storing the private key readable under the same OS user running agent turns provides integrity/tamper-detection against accidental unsigned replies, but **not** full OS-level separation from an autonomous agent sharing that user token.
  - **Tier-1 Immediate Hardening (single-workstation Windows):** Lock NTFS ACLs on `%USERPROFILE%\.config\adaptive-remeshing\review_bridge_ed25519.key` (`icacls <key> /inheritance:r /grant:r "%USERNAME%:R"`), never log or read key bytes in agent scripts, and record `signing_key_id = sha256(public_pem)[:16]` in every receipt.
  - **Tier-2 Recommended OS Isolation (user-operated signer):** Move the private key to a dedicated local non-agent account (e.g. `review-bridge-signer`) or a human-invoked Windows scheduled task / UAC-elevated wrapper (`Invoke-ReviewAttestation.ps1`) that runs `attest_review.py` with read-only access to the key directory while denying read ACL to the agent session.
- **Key Rotation Procedure:**
  1. Archive the retiring `configs/controller/review_bridge_public.pem` to `configs/controller/retired_keys/<old_kid>.pem` so all historical receipts remain verifiable by `key_id`.
  2. Run `scripts/controller/Initialize-ReviewBridgeKeys.ps1 -Force` under the key-holder account (generating a fresh Ed25519 keypair and updating `configs/controller/review_bridge_public.pem`).
  3. Commit and push the updated `configs/controller/review_bridge_public.pem` + retired public key record (`0` private key material ever enters the repo).

---

## 3. Exact Proposed Code Diffs (`PROPOSAL ONLY — NOT APPLIED`)

> **WARNING:** None of the diffs below have been applied. Every file hash in Section 0 remains 100% unchanged.

### 3.1 Proposed Diff — `scripts/controller/review_dispatcher.py` (`5E1C72D9...`)
```diff
--- a/scripts/controller/review_dispatcher.py
+++ b/scripts/controller/review_dispatcher.py
@@ -18,6 +18,8 @@ import uuid
 
 REVIEWER = 'ChatGPT-independent-review'
 FROZEN = 'CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6'
+INLINE_EVIDENCE_MAX_TOTAL_BYTES = 65_536
+DEFAULT_BRIDGE_TIMEOUT_MINUTES = 25
 
 
 def canonical(value):
@@ -105,15 +107,33 @@ def packet(root, operation):
             raise ValueError('STALE_EVIDENCE: ' + name)
-    # Complete, exact text evidence, not a summary-only request. Binary outputs
-    # are intentionally excluded; a candidate must supply extracted evidence.
-    texts = {}
-    for name in sources:
-        path = inside(root, name)
-        if path.stat().st_size > 5_000_000:
-            raise ValueError('EVIDENCE_TOO_LARGE: provide bounded extracted evidence')
-        texts[name] = path.read_text(encoding='utf-8-sig')
+    # Verify all sources exist and match pinned SHA-256 digests locally.
+    # Inline small fixtures (<64 KB total) for backward compatibility; emit compact
+    # hash-manifest pointers (HASH_MANIFEST_POINTER_V2) for large mesh/package packets.
+    total_bytes = sum(inside(root, name).stat().st_size for name in sources)
+    evidence_refs = [
+        {
+            'path': name,
+            'sha256': sources[name].upper(),
+            'size_bytes': inside(root, name).stat().st_size,
+        }
+        for name in sorted(sources)
+    ]
+    if total_bytes <= INLINE_EVIDENCE_MAX_TOTAL_BYTES:
+        texts = {name: inside(root, name).read_text(encoding='utf-8-sig') for name in sorted(sources)}
+        evidence_mode = 'INLINE_TEXT_V1'
+    else:
+        texts = {}
+        evidence_mode = 'HASH_MANIFEST_POINTER_V2'
     body = dict(schema=1, operation_id=operation, definition=definition,
                 manifest=manifest, hashes={k: v.upper() for k, v in sources.items()},
-                evidence=texts, required_decisions=['APPROVE', 'REJECT', 'INSUFFICIENT_EVIDENCE'])
+                evidence_mode=evidence_mode, evidence_references=evidence_refs,
+                evidence=texts, required_decisions=['APPROVE', 'REJECT', 'INSUFFICIENT_EVIDENCE'])
+    if definition.get('commit_sha'):
+        body['pinned_commit_sha'] = definition['commit_sha']
     body['source_differences'] = definition.get('source_differences',
         'No explicit parent diff supplied: require INSUFFICIENT_EVIDENCE if exact sources alone cannot establish the change')
     body['fingerprint'] = hashlib.sha256(canonical(body)).hexdigest().upper()
@@ -392,22 +412,26 @@ class LiveHooks:
     def review(self, request, request_path, resume):
+        timeout_min = int(os.environ.get('PRV_REVIEW_BRIDGE_TIMEOUT_MINUTES', DEFAULT_BRIDGE_TIMEOUT_MINUTES))
+        if not (5 <= timeout_min <= 45):
+            raise ValueError(f'INVALID_BRIDGE_TIMEOUT_MINUTES: {timeout_min}')
+        ps_timeout_s = timeout_min * 60 + 120
         response = request_path.with_suffix('.response.json')
         if response.is_file():
             return read(response)
         if resume:
             # Check if bridge already produced an archive for this correlation_id
             archive_dir = Path.home() / 'OpenClawPAD' / 'ChatGPTBridge' / 'archive'
             if archive_dir.is_dir():
                 matches = list(archive_dir.glob(f"*{request['correlation_id']}*.json"))
                 if matches:
                     self.ps(['-File', 'scripts/controller/Invoke-IndependentReviewBridge.ps1',
-                             '-RequestPath', str(request_path), '-ResponsePath', str(response)], timeout=360)
+                             '-RequestPath', str(request_path), '-ResponsePath', str(response),
+                             '-TimeoutMinutes', str(timeout_min)], timeout=ps_timeout_s)
                     if response.is_file():
                         return read(response)
             raise ValueError('Uncertain prior bridge dispatch: recover signed archived response for same correlation; no automatic resend')
         if not self.key or not Path(self.key).is_file():
             raise ValueError('Authenticated bridge public key unavailable; unsigned legacy bridge is insufficient')
         self.ps(['-File', 'scripts/controller/Invoke-IndependentReviewBridge.ps1',
-                 '-RequestPath', str(request_path), '-ResponsePath', str(response)], timeout=360)
+                 '-RequestPath', str(request_path), '-ResponsePath', str(response),
+                 '-TimeoutMinutes', str(timeout_min), '-LaunchPad'], timeout=ps_timeout_s)
         return read(response)
```

### 3.2 Proposed Diff — `scripts/controller/Invoke-IndependentReviewBridge.ps1` (`91A47DFE...`)
```diff
--- a/scripts/controller/Invoke-IndependentReviewBridge.ps1
+++ b/scripts/controller/Invoke-IndependentReviewBridge.ps1
@@ -1,5 +1,11 @@
 [CmdletBinding()]
-param([Parameter(Mandatory)][string]$RequestPath,[Parameter(Mandatory)][string]$ResponsePath,[switch]$DryRun)
+param(
+    [Parameter(Mandatory)][string]$RequestPath,
+    [Parameter(Mandatory)][string]$ResponsePath,
+    [ValidateRange(5, 45)][int]$TimeoutMinutes = 25,
+    [switch]$LaunchPad,
+    [switch]$DryRun
+)
 $ErrorActionPreference='Stop'
 $root=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
 $request=Get-Content -LiteralPath $RequestPath -Raw|ConvertFrom-Json
@@ -62,16 +68,20 @@ Required JSON fields:
 - master_goal_status: "OPEN"
 - next_operation: a valid research_contract for your next recommended operation
 - next_instruction_to_antigravity: specific scientific next instruction
-- assistant_message_id and conversation_url: actual independently verified message provenance only. Never invent placeholders. If unavailable, state that in rationale; the dispatcher must not treat missing provenance as approval.
+- assistant_message_id and conversation_url: DO NOT invent or guess these fields. The Tampermonkey v1.6.0 bridge and attest_review.py capture and verify them directly from the live ChatGPT DOM envelope.
 
 Do not sign or invent provenance; the separate bridge worker verifies and signs the receipt.
 
 "@
     if($DryRun){
         Invoke-ChatGPTBridge -PromptText $prompt -HandoffId $request.correlation_id -TaskId $taskId -DryRun
         return
     }
-    $reply=Invoke-ChatGPTBridge -PromptText $prompt -HandoffId $request.correlation_id -TimeoutMinutes 5 -RequireHeartbeat
+    $bridgeParams = @{
+        PromptText = $prompt
+        HandoffId = $request.correlation_id
+        TaskId = $taskId
+        TimeoutMinutes = $TimeoutMinutes
+    }
+    if ($LaunchPad) { $bridgeParams['LaunchPad'] = $true }
+    $reply = Invoke-ChatGPTBridge @bridgeParams
     $matchedArchives = @(Get-ChildItem -Path $bridgeArchiveDir -Filter "*$($request.correlation_id)*.json" | Sort-Object LastWriteTime -Descending)
```

### 3.3 Proposed Diff — `scripts/controller/attest_review.py` (`44696DC7...`)
```diff
--- a/scripts/controller/attest_review.py
+++ b/scripts/controller/attest_review.py
@@ -125,18 +125,41 @@ def sign_decision(decision, key_path):
 def attest(request_path, response_path, raw_reply, key_path=None, bridge_archive=None):
     request = read_json(request_path)
+    dom_conv_url = None
+    dom_msg_id = None
     if bridge_archive:
         arch_data = read_json(bridge_archive)
         if arch_data.get('bridge_handoff_id') != request.get('correlation_id'):
             raise ValueError(f"BRIDGE_HANDOFF_ID_MISMATCH: expected {request.get('correlation_id')}, got {arch_data.get('bridge_handoff_id')}")
         if arch_data.get('status') != 'OK':
             raise ValueError(f"BRIDGE_STATUS_NOT_OK: {arch_data.get('status')}")
         if not arch_data.get('response'):
             raise ValueError("EMPTY_BRIDGE_RESPONSE_IN_ARCHIVE")
+        dom_conv_url = (arch_data.get('conversation_url') or '').strip()
+        dom_msg_id = (arch_data.get('assistant_message_id') or '').strip()
+        if not dom_msg_id or not re.fullmatch(r'https://chatgpt\.com/c/[A-Za-z0-9-]+', dom_conv_url):
+            raise ValueError(
+                "MISSING_BRIDGE_DOM_PROVENANCE: Tampermonkey v1.6.0 outer archive must supply "
+                "authentic conversation_url (https://chatgpt.com/c/<id>) and assistant_message_id"
+            )
         raw_reply = arch_data['response']
 
     decision, existing_sig = extract_decision(raw_reply)
+    if bridge_archive:
+        if decision.get('conversation_url') and decision['conversation_url'] != dom_conv_url:
+            raise ValueError('MODEL_PROVENANCE_CONFLICT: conversation_url disagrees with bridge DOM capture')
+        if decision.get('assistant_message_id') and decision['assistant_message_id'] != dom_msg_id:
+            raise ValueError('MODEL_PROVENANCE_CONFLICT: assistant_message_id disagrees with bridge DOM capture')
+        decision['conversation_url'] = dom_conv_url
+        decision['assistant_message_id'] = dom_msg_id
+        decision['provenance_source'] = 'tampermonkey_v1.6.0_dom_capture'
+    if not decision.get('rationale') and decision.get('review_summary'):
+        decision['rationale'] = decision['review_summary']
     validate_decision(decision, request)
```

### 3.4 Proposed Tampermonkey Userscript Upgrade (v1.5.0 -> v1.6.0, Browser Extension External to Repo)
```javascript
// Proposed DOM provenance capture helper (Tampermonkey v1.6.0):
function captureVerifiedDomProvenance(assistantNode) {
  const convUrl = window.location.origin + window.location.pathname;
  const urlOk = /^https:\/\/chatgpt\.com\/c\/[A-Za-z0-9-]+$/.test(convUrl);
  const msgEl = assistantNode && (assistantNode.closest('[data-message-id]') || assistantNode.querySelector('[data-message-id]'));
  const msgId = msgEl ? (msgEl.getAttribute('data-message-id') || '').trim() : '';
  if (!urlOk || !msgId) {
    return { ok: false, conversation_url: null, assistant_message_id: null };
  }
  return { ok: true, conversation_url: convUrl, assistant_message_id: msgId };
}
// Outer clipboard JSON adds:
//   capture_schema_version: "1.6.0",
//   conversation_url: prov.conversation_url,
//   assistant_message_id: prov.assistant_message_id
// If !prov.ok -> emit status: "PROVENANCE_UNAVAILABLE" (fail closed; never fabricate).
```

---

## 4. Dry-Run Validation Plan (Zero Execution, Zero Fabrication)

Once this proposal is reviewed and explicitly approved by the user, implementation will be validated **100% offline** before any datacheck or PBS submission is considered:

1. **Backward-Compatibility Regression:** Run existing `pytest tests/unit/test_review_dispatcher.py` (`16+` tests) and all `test_bridge_research_contract.ps1` (`49` checks) + `test_bridge_thesis_review.ps1` + `test_agy_policy.ps1` suites -> require `100% PASS`.
2. **Compact Packet Size & Hash-Binding Verification:**
   - Assert `packet(root, "method_c_c5_c6_f1640_hpc_datacheck_and_single_job")` produces `evidence_mode == "HASH_MANIFEST_POINTER_V2"`, canonical size `< 65,536` bytes (`21,560` B measured with `evidence={}`), all `27` source SHA-256 digests verified locally, and mutating any 1 byte of any source triggers `ValueError("STALE_EVIDENCE")`.
   - Repeat for the registered `F1642` operation definition (`method_c_c5_c6_f1642_hpc_datacheck_and_single_job.json`, `pinned_commit_sha = 305428180b222903c517edd15fb80d228c9360a3`) referencing `295_f1642_c6_cp02_held_load_opt_c_r1/F1642_C6_CP02_HELD_LOAD_OPT_C_AUTHORIZATION.json` (`9952369C...`), asserting `20,817` B (`< 65,536` B) and full SHA-256 coverage of all 24 sources (18 package files + 5 evidence sources + opdef JSON).
3. **Dry-Run `review_dispatcher.py --check-review` Verification (F1640 & F1642 Fixtures, Isolated `tmp_path`):**
   - Construct isolated `tmp_path` workspace fixtures populated with the exact committed `F1640` (`294`) and `F1642` (`295`) manifests and committed validated Muse review bodies (`979BD99D...` / `472DB9B6...`), wrapped in synthetic Tampermonkey v1.6.0 outer envelopes with an ephemeral test Ed25519 keypair:
     - Run `attest_review.py --bridge-archive ...` -> assert `ATTESTED_RECEIPT_PRODUCED`.
     - Run `review_dispatcher.py --workspace <tmp_path> --operation-id ... --bridge-public-key <tmp_pub.pem> --check-review` -> assert **`AUTHENTICATED_INDEPENDENT_REVIEW`** (Exit `0`) for BOTH `F1640` and `F1642` fixtures without executing any Abaqus or PBS command.
   - Negative fail-closed tests: assert `attest_review.py` / `verify_receipt()` REJECT:
     - v1.5.0 archive missing `conversation_url` or `assistant_message_id` (`MISSING_BRIDGE_DOM_PROVENANCE`);
     - malformed `conversation_url` (e.g., placeholder string or non-`/c/<id>` URL);
     - inner model JSON conflicting with DOM provenance (`MODEL_PROVENANCE_CONFLICT`);
     - altered `reviewed_hashes` or altered Ed25519 signature;
     - unsigned legacy response (`INVALID_INDEPENDENT_REVIEW`).
4. **Truthful Policy for Real Production Execution of `F1642` (Zero Retroactive Fabrication):**
   - Historical v1.5.0 reviews (`HND-METHODC-F1640-PKG/GAPS/EXEC` and `HND-METHODC-F1642-PKG`) did **not** capture live DOM `conversation_url` / `assistant_message_id`, and commit `6ebc669c6` strictly forbids inventing them retroactively.
   - Therefore, after the user approves and applies this repair, unblocking `F1642` execution requires the user's explicit choice between:
     - **Option R1 (Recommended — Clean Forward Attestation):** Apply R1–R4 + install Tampermonkey v1.6.0, register the `F1642` operation definition, and run **one** fresh attested independent review through the repaired v1.6.0 bridge so `review_dispatcher.py --check-review` passes natively with real DOM provenance and Ed25519 signature (`0` fabricated provenance).
     - **Option R2 (Explicit User Governance Decision):** User explicitly authorizes executing `F1642` via `scripts/hpc/Invoke-Mode1Execution.ps1` directly on the committed validated Muse review (`472DB9B6...`) under the standing JOB-FIRST policy while keeping `review_dispatcher --check-review` strictly fail-closed until v1.6.0 is installed in the browser.

---

## 5. Rollback Statement

- **Proposal Commit (Current):** Purely additive documentation + metadata (`0` executable or controller files touched). Removing the proposal requires zero operational rollback.
- **Future Implementation Commit (After Review & User Approval):**
  1. Single forward-only `git revert <impl_commit_sha>` restores `scripts/controller/review_dispatcher.py` (`5E1C72D9...`), `scripts/controller/attest_review.py` (`44696DC7...`), and `scripts/controller/Invoke-IndependentReviewBridge.ps1` (`91A47DFE...`) verbatim.
  2. Re-enable the exported Tampermonkey v1.5.0 userscript backup in the browser extension.
  3. If a key rotation occurred, retain the retired public key in `configs/controller/retired_keys/` and restore `configs/controller/review_bridge_public.pem` (`0A3A774F...`).
  4. Zero impact on `project_coordination/MODE1_BATCH_SUBMISSIONS.json`, `MODE1_EXECUTION_LEDGER.json`, packages `294` or `295`, or frozen UEL `CE8D5EDC...`.
