# Session Report — PBS Queue Investigation & Morning Report (2026-12-17 06:15 CET)

- **Date / Time (CET)**: `2026-12-17 06:15–06:30 CET`
- **Agent / Model Used**: `gemini-antigravity` / `Gemini 4 Hydrogen (High)`
- **Branch**: `exp/method-c-adaptive-increment-controller-v1-r3`
- **Starting Commit**: `6a057f6747ccdce85eb215dc7adbc8174474e3ed`
- **Master Goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`, `master_goal_complete = false`)
- **New PBS Submissions / `qmove` / `qdel` / Direct `qsub`**: `0` (`NO_DUPLICATES_CREATED`)

## 1. Read-Only Queue Investigation Findings

1. **`normal_imfdfkmq`**: `queue_type = Execution`, `from_route_only = True` (via `entry_imfdfkmq`), `resources_max.walltime = 336:00:00`, `acl_groups = t1-dl-rights-hpc_administratoren, t2-dl-rights-hpc_hw_kieferams` (`pr21vyci` authorized). `default_chunk.Qlist = normal_imfdfkmq` binds exclusively to the 10 `extension2` fat nodes `mnode097`–`mnode106` (16 CPUs / 748 GB RAM each). All 9 online nodes (`mnode097`–`105`) are at `16/16` CPUs assigned (`0` free CPUs), and `mnode106` is `offline`.
2. **`short_imfdfkmq` (preferred)**: `queue_type = Execution`, `from_route_only = True`, `resources_max.walltime = 12:00:00`, `acl_groups = t1-dl-rights-hpc_administratoren, t2-dl-rights-hpc_hw_kieferams, t2-dl-rights-hpc_user` (`pr21vyci` authorized). **UNUSABLE under Step 2**: `default_chunk.Qlist = short_imfdfkmq` binds exclusively to the **exact same 10 saturated fat nodes `mnode097`–`mnode106`**, and `entry_imfdfkmq` (`route_destinations = normal_imfdfkmq,short_imfdfkmq`) routes `pr21vyci` to `normal_imfdfkmq` first.
3. **`normal_imfdcpuq`**: `queue_type = Execution`, `from_route_only = True`, `default_chunk.Qlist = normal_imfdcpuq` maps to general `main` nodes `mnode089`–`mnode096` (40 CPUs / ~181 GB each, with `mnode090`, `mnode091`, `mnode093`, `mnode094` `free` at `0/40` CPUs). **UNUSABLE under Step 2**: sole route queue `entry_imfdq` enforces `acl_groups = t2-dl-rights-hpc_hw_schwarze`, which `id pr21vyci` confirms `pr21vyci` does **not** hold.
4. **Informational Alternatives Observed (Not Whitelisted / Not Submitted)**: `entryq -> shortq` (`walltime <= 12h`, `t2-dl-rights-hpc_user`, free `main` nodes `mnode027/044/088/090/091/093/094` + `mfatnode005`) and `testq` (`from_route_only = False`, `walltime <= 4h`, `t2-dl-rights-hpc_user`, `0` jobs, free `mfatnode005`/`mfatnode002`).

## 2. Monitored Job Status & Offline Stage-2 Verification

- **Queued Jobs Untouched (`Q` in `normal_imfdfkmq`, `estimated.start_time = Mon Dec 28 14:34:22 2026`, `Placement set is too small`)**: `1429337.mmaster02` (Lane A V4 donor, 2h), `1429358.mmaster02` (`PK_EXP5R1_PATCH_RESTART_V1_DC`, 1h), `1429359.mmaster02` (`PK_C2_C00_EXP5R1_DONOR_DC`, 1h), `1429361.mmaster02` (`PK_C4_EXP5R1_SEVENHOLE_DONOR_DC`, 1h). DATACHECKs & `G_CKPT_01..06` remain `PENDING / NOT RUN`.
- **Protected Job Observed (Monitor-Only)**: `1429182.mmaster02` (`C3_B45K_RIKS_SOLVE_V4`) finished at `2026-12-16 17:46:01` with `job_state = F`, `Exit_status = 247`, `walltime = 07:55:10`, `mem = 16777216kb` (untouched).
- **Offline Stage-2 SOLVE Packages**: All 4 Stage-2 SOLVE manifests (`P0 V4`, `G0 RESTART`, `P1 Case 2`, `P2 Case 4`) verified `files_ok = True` on disk (`entry_imfdfkmq`), awaiting Stage-1 DC pass + owner morning decision.

## 3. Artifacts Produced & Next Decision

- `results/validation/adaptive_increment_controller_v1/QUEUE_INVESTIGATION_20261217_0615.json` (`04161C8CD6732CA98E1EE6C1BDE21A5C15D947EF15EA284FE2767310DB04D9F0`)
- `results/validation/adaptive_increment_controller_v1/MORNING_REPORT_20261217.md` (`0F5A6B08B32C5ACE9AE5B29385A448A669E82651A8DA358C12A625751C8AAFBF`)
- **Bridge Handoff (`HND-C22R-ADAPTINC-QINV-20261217-001`, commit `2ba89cf562095761fec8fc89ab5614a8316754d3`)**: Published via `Invoke-ChatGPTBridge.ps1` (`24,068` chars, `request_20261217_062215_HND-C22R-ADAPTINC-QINV-20261217-001.txt` SHA-256 `B3C0E51D...`, all 3 GitHub URLs verified `HTTP 200`). Initial PAD echo (`48,138`-byte UTF-16LE `BRIDGE_RESPONSE_INVALID_TRANSPORT_JSON`) preserved at `bridge_response.ready.consumed-20261217_062255_echo40s_utf16le_HND-C22R-ADAPTINC-QINV-20261217-001` (`5A9BFFF2...`). User-relayed matching outer JSON (`copied_at=2026-12-17T05:24:59.305Z`, `response_chars=3653`, `4C903356...`) passed `Read-BridgeValidatedReply` (`BRIDGE_REPLY_VALIDATED_OK`) and was archived at `results/validation/adaptive_increment_controller_v1/HND-C22R-ADAPTINC-QINV-20261217-001.validated-review.json` (`2FB5EEE8...`): **`decision = APPROVE`**, **`action = WAIT`**, **`master_goal_status = OPEN`**.
- **Next Decision**: Owner chooses whether to authorize `entryq -> shortq` (or `testq`) queue-variant packages + controller whitelist update + disposition (`qdel` vs retain) of stalled `normal_imfdfkmq` jobs, OR wait in `normal_imfdfkmq`.
