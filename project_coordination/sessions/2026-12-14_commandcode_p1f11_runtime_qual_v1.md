# Session report — P1_F11 runtime qualification V1 (FACT34-B05 closure, REAL PowerShell)

- **Agent:** command-code (Agent 3 runtime lane) · **Master:** `P1_F11_RUNTIME_EXECUTION_QUALIFICATION_V1` / `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` — **OPEN**
- **Resumed from:** `0273a08d0` V2 package (not rebuilt). **New PBS:** 0. **SSH/HPC:** none. **Prod deployed:** none.
- **Preserved:** B0E0B33F, C0FA67C6/deck 13750172/CE8D/DC 1428701/±5% gate; production hashes identical pre/post (Invoke 7C164132, Submit 90BDB249, gate C7387DFF, preflight ADC8F2B2). Agent1/4 untouched; P1_F11 **not** submitted (Agent 2 owns).

## What was done
Replaced the Python-replica harness with `test_p1_v2_realPS_integrated.py` executing the **real** `Invoke-Mode1Execution.ps1` → real preflight `check()` → real engine `prepare/status/reserve` (sandbox ledger) → real `Submit-Mode1Batch.ps1`+V2 insert (real `P1_V2_STAGE_VERIFY.ps1` twice) → mock qsub counted **before** compute → compute verification (B04+anchor+predecessor+`run-watchdog --mandatory-binding`) → sentinel. Only boundaries mocked (guarded-SSH channel, qstat answers, bash transport, sandbox ROOT/HOME).
Results (`P1_V2_REALPS_TEST_RESULTS.json` 1AF22C45…): genuine qsub=1/sentinel=1; 9 pre-submission faults qsub=0/sentinel=0; 2 launch tamperings qsub=1/sentinel=0; prod unchanged; temp cleaned. Prior V2 tests preserved (12/12).
Fixed two real V2 proposal defects: missing mandatory `-TemplatePath` and absolute→relative manifest path in the Submit insert (`Submit-Mode1Batch_V2.ps1.proposed` 14EAF30A…). Documented PS 5.1 deployment gaps (HashData/ToHexString absence; nested-exit swallowing).

## Governance
(A) deployment/solve permission — **not granted, fresh Decision B/A required**; (B) acceptance — requested via new packet; (C) completion — **not claimed**. Handover: after Decision A + deployment + live VerifyOnly, Agent 2 runs the single P1_F11 solve. Master OPEN.
Evidence: `results/validation/case3_factorial_campaign/p1_final_runtime_v2/` (harness + results + qualification record).
