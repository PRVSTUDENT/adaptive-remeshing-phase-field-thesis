# Dispatch transport block — HND-METHODC-CASE3-TAKEOVER-RECONCILIATION-20261211-001

Date: 2026-12-11 (~16:06 UTC+01:00). Master goal remains OPEN. No scientific decision was obtained.

## What happened

The reconciliation review was dispatched via the guarded `Invoke-ChatGPTBridge.ps1` publisher
(`-LaunchPad`, 30 min). The request published correctly (18138 chars, archived as
`archive/request_20261211_160546_HND-METHODC-CASE3-TAKEOVER-RECONCILIATION-20261211-001.txt`).
PAD was launched; a `bridge_response.ready` appeared ~22 s later, and the publisher failed closed
with `BRIDGE_RESPONSE_INVALID_TRANSPORT_JSON`.

## Diagnosis (transport defect, not a review)

`bridge_response.ready` contained the **request echoed back verbatim, UTF-16 LE encoded**
(36278 bytes = 2-byte BOM + 2 x 18138). It has the `[BRIDGE_HANDOFF_ID=…]` header, the protocol
line, and the full request JSON — but **no outer transport wrapper** (`status`/`copied_at`/
`response_chars`/`response`) and **no ChatGPT assistant reply**. The userscript/PAD wrote the
request text in the wrong encoding instead of capturing the assistant's response.

## Evidence (preserved)

- Raw bytes (UTF-16 LE): local only, sha256 `3d42404395083bbe63f39c85f283f8aeff2b0b33fe17a3c58de0fea7a8f96281`
  (`project_coordination/bridge_thesis_review/HND-METHODC-CASE3-TAKEOVER-RECONCILIATION-20261211-001.raw-bridge-response-utf16le.bin`).
- Decoded echo (UTF-8): `…-001.transport-failure-echo.txt`.
- Publisher result: `…-001.dispatch-result.json` (`DISPATCH_FAILED`) and `…-001.dispatch.log`.
- Publisher archive: `archive/response_20261211_160546_…-001.json`.
- Prior quota-handoff response: `HND-METHODC-CASE3-QUOTA-HANDOFF-20261211-007.raw-bridge-response.json`.

## Resume condition

The Tampermonkey userscript / PAD flow must capture the actual assistant response into the UTF-8
outer JSON wrapper (bridge_handoff_id, status, copied_at, response_chars, response) — a real
clipboard paste that arms the userscript, with no extra Enter. Once fixed, re-dispatch the SAME
correlation `HND-METHODC-CASE3-TAKEOVER-RECONCILIATION-20261211-001` (no new handoff, no invented
fields, no rewritten request). No blind retry or duplicate dispatch before the capture path is
verified. Master goal OPEN; cumulative PBS preserved 138/142.
