# `GAP-F1640-10` Option R1 Implementation, Dry-Run Validation & Tampermonkey v1.6.0 Install Guide

- **Task ID:** `METHOD-C-GAP-F1640-10-R1-IMPLEMENTATION-20261207`
- **Branch:** `agy/gap-f1640-10-r1-implementation` (branched from `36347fb797d992a42454eab6267af146a109f2f3`)
- **Authorizing Directive:** `HND-METHODC-GAP10-R1-20261207-001` (`APPROVE`, user explicitly chose **Option R1** on 7 Dec 2026 15:17 CET)
- **Goal ID:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`master_goal_status = OPEN`)
- **Strict Offline Boundary:** **`0` PBS submissions, `0` solver runs, `0` datachecks, `0` fabricated receipts, `0` fresh attested `F1642` review executed yet.** Packages `294` (`C744201F...`) and `295` (`3C9700A8...`), frozen UEL `f42_mixed_uel.for` (`CE8D5EDC...`), shared state-transfer engines, `Invoke-Mode1Execution.ps1`, `Invoke-ChatGPTBridge.ps1`, `configs/controller/review_bridge_public.pem` (`0A3A774F...`), and `F1640` opdef (`9E888CB4...`) remain bitwise untouched.
- **Browser Extension Status:** **`tampermonkey_v1_6_0_installed_by_user = false`** — Tampermonkey v1.6.0 is prepared below for **manual user installation**; `GAP-F1640-10` stays **OPEN** until Muse approves this implementation, the user confirms v1.6.0 installation, AND one fresh attested `F1642` review passes through the repaired bridge.

---

## 1. Applied Controller Changes & `F1642` Operation Registration

| File | Pre-Impl SHA-256 | Post-Impl SHA-256 | Summary of Exact R1–R4 Change |
| :--- | :--- | :--- | :--- |
| `scripts/controller/review_dispatcher.py` | `5E1C72D9...` | `05E54E4B77959FDD4900A267E22785474EC4FD2A0446034CEE712AFC60453F66` | Added `INLINE_EVIDENCE_MAX_TOTAL_BYTES = 65_536`, `DEFAULT_BRIDGE_TIMEOUT_MINUTES = 25`, `HASH_MANIFEST_POINTER_V2` compact mode (`evidence = {}`, sorted `evidence_references`, optional `pinned_commit_sha`, fail-closed `STALE_EVIDENCE` unchanged), and `PRV_REVIEW_BRIDGE_TIMEOUT_MINUTES` bounded `[5, 45]` with `ps_timeout_s = timeout_min * 60 + 120` at L402/L409 (`-LaunchPad` on fresh dispatch). |
| `scripts/controller/Invoke-IndependentReviewBridge.ps1` | `91A47DFE...` | `12E5839692C6879654F5997914C45206F3710FFD016D9F101E111D8CA61D0CD2` | Added `[ValidateRange(5, 45)][int]$TimeoutMinutes = 25` and `[switch]$LaunchPad`, updated L65 prompt instruction stating Tampermonkey v1.6.0 + `attest_review.py` capture and verify DOM provenance, and wired `@bridgeParams` to `Invoke-ChatGPTBridge`. |
| `scripts/controller/attest_review.py` | `44696DC7...` | `99F9114C86B99CCA6A04B648EC51B087F925692939BADAD072BDA7820C7B89DF` | Reads `conversation_url` & `assistant_message_id` authoritatively from `--bridge-archive`, fails closed on `MISSING_BRIDGE_DOM_PROVENANCE` and `MODEL_PROVENANCE_CONFLICT`, injects verified DOM provenance + `provenance_source = 'tampermonkey_v1.6.0_dom_capture'`, maps `review_summary -> rationale` only when `rationale` is empty, and records `signing_key_id = sha256(public_pem)[:16]` in every signed receipt via `sign_decision_with_kid()`. |
| `project_coordination/operation_definitions/method_c_c5_c6_f1642_hpc_datacheck_and_single_job.json` | *(new)* | `89DDAE05FBD0AB852C7A4D645436A19C9818A7A0AA47FD6CF04F30C4F518DD32` | Registered `F1642` operation definition (`PROPOSED_FOR_INDEPENDENT_REVIEW`, `commit_sha = 305428180b222903c517edd15fb80d228c9360a3`, binding `295` authorization `9952369C...`, `--check-package` PASS). |
| `scripts/controller/tampermonkey_chatgpt_bridge_v1.6.0.user.js` | *(new)* | `06BC9951598E6463D0F9CEA0EC5F111046EDBC4548BDE7D149BEE364A8DBD1F4` | Installable Tampermonkey v1.6.0 userscript (`32,900` B, `node --check` Exit `0`). |

---

## 2. Reconciled Proposal Notes (`GAP-GAP10-PROP-01..03`)

- **`GAP-GAP10-PROP-01` CLOSED:** Corrected `294` authorization size in [GAP_F1640_10_SIGNED_RECEIPT_DISPATCHER_REPAIR_PROPOSAL.md](file:///D:/Master%20thesis/Adaptive%20remeshing/docs/validation/GAP_F1640_10_SIGNED_RECEIPT_DISPATCHER_REPAIR_PROPOSAL.md) Section 0 (`3513` -> `3688` B) and added the 15th row (`295` `f42_mixed_uel.for`, `29722` B, `CE8D5EDC...`) so the MD table matches all 15 baseline JSON sources.
- **`GAP-GAP10-PROP-02` CLOSED:** Reconciled compact canonical byte size across MD, JSON, shipped `review_dispatcher.py` (`evidence = {}`), and tests to exact **`21,560` B** (`970.5x` reduction for `F1640`, fingerprint `410B633A...`) and **`20,817` B** for `F1642` (fingerprint `6FFA5EAD...`); removed unused `github_blob_url` phrase from MD.
- **`GAP-GAP10-PROP-03` CLOSED:** Documented explicitly that historical `F1640` opdef (`9E888CB4...`) is preserved bitwise untouched (`pinned_commit_sha = None`), while the newly registered `F1642` opdef carries `commit_sha = 305428180b222903c517edd15fb80d228c9360a3` so `pinned_commit_sha` is populated and verified on `F1642`.

---

## 3. Tier-1 Key Hardening & Tier-2 Deferral

- **Tier-1 Applied:** Executed `icacls "%USERPROFILE%\.config\adaptive-remeshing\review_bridge_ed25519.key" /inheritance:r /grant:r "%USERNAME%:R"`; verified ACL `PRUTHVI\pruth:(R)` with zero key bytes ever read or logged. Every Ed25519 receipt generated by `attest_review.py` now records `signing_key_id = sha256(SubjectPublicKeyInfo_PEM).upper()[:16]`.
- **Tier-2 Deferred (Non-Blocking):** Dedicated local non-agent signer Windows account / scheduled-task wrapper is deferred for workstation admin configuration by the user per `HND-METHODC-GAP10-R1-20261207-001`.

---

## 4. Tampermonkey v1.6.0 Userscript — User Installation Steps (NOT YET INSTALLED)

File to install: [tampermonkey_chatgpt_bridge_v1.6.0.user.js](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/controller/tampermonkey_chatgpt_bridge_v1.6.0.user.js) (`32,900` B, SHA-256 `06BC9951598E6463D0F9CEA0EC5F111046EDBC4548BDE7D149BEE364A8DBD1F4`).

1. Open your browser's **Tampermonkey Dashboard** -> **Installed Userscripts**.
2. Back up/export your current `ChatGPT - Autonomous Bridge Auto Send + Response` script (for rollback if ever needed), then open it in the Tampermonkey editor (or click **+** to create a script and disable the old one so **only ONE** bridge userscript is enabled).
3. Replace the full script contents with `scripts/controller/tampermonkey_chatgpt_bridge_v1.6.0.user.js`, press **Ctrl+S** to save, and verify the header shows `@version 1.6.0`.
4. Reload your live `https://chatgpt.com/c/<id>` tab and confirm the status panel appears.
5. Reply confirming v1.6.0 is installed (only after Muse approves this R1 implementation will the single fresh attested `F1642` review run).
