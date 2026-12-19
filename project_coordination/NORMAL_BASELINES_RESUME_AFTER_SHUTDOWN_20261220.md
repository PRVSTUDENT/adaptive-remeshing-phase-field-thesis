# Normal-baseline overnight resume note (2026-12-20, PC shutdown)

Author: commandcode-deepseek-v4.1-flash (coordinator). Subagent audits: free-auditor
(Glyph Cluster), free-explorer (Crux-alpha). No new PBS submitted in this turn.

## Cluster state at checkpoint (PC can be powered off; PBS continues)

| PBS | Job name | Queue | State | Notes |
|---|---|---|---|---|
| 1430228 | PK_NORM_R3_CASE2R2_36H_EQ | mediumq 36h | R (29:13 at 00:14 CET) | Step 2, inc 6791, t=0.570, residual falling, no cutbacks. 35h55m watchdog ~06:59 CET, PBS cap 07:04 CET. |
| 1430273 | PK_NORM_R3_METHODA3_LONGQ_EQ | longq 168h | Q | Method A Case 3 longq. |
| 1430587 | PK_NORM_R3_CASE2R2_LONGQ_EQ | longq 168h | Q | Case 2 longq solve. |
| 1430588 | PK_NORM_R3_CASE4_LONGQ_EQ | longq 168h | Q | Case 4 longq solve. |

1430584 (PK_AUTODR) and 1430611 (PK_C2_PA) belong to other lanes; ignore.

## Authorization state

Last validated bridge review (HND-NORM-LONGQ-C2C4-20261219-001, commit 7e343e755)
APPROVED: retain truncated Case 3 36h dataset as reference, NO Case 3 benchmark,
let 36h predecessors hit the watchdog and harvest partials, monitor/harvest
1430587/1430588. Therefore no Case 3 longq / new overnight job may be submitted.
The authorized overnight set is already submitted. Master goal OPEN.

## Resume procedure (first action after boot)

1. `powerShell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "qstat -u pr21vyci"`
   If a target id is absent, check history: `qstat -xf -F json <id>`.
2. Harvest terminals (guard requires state F and exact Job_Name; never re-harvest):
   - `powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File scripts\analysis\normal_baseline_terminal_harvest.ps1 -Case 2 -PbsId 1430228.mmaster02`
   - `... -Case 2 -PbsId 1430587.mmaster02 -Longq`
   - `... -Case 4 -PbsId 1430588.mmaster02 -Longq`
   Expected outputs: `NORMAL_BASELINES_R3_CASE{2,2,4}_{1430228,1430587,1430588}_TERMINAL_20261218.json`
   plus `_CURVE_20261218.{csv,json}` and evidence under `harvest_20261218/normal_case{2,4}_<id>/`.
   `damage_path` stays MISSING by design; do not infer it.
3. If a job is still R, take one partial snapshot instead:
   `... -File scripts\analysis\normal_baseline_partial_harvest.ps1 -Case 2 -PbsId 1430228.mmaster02 -Stamp YYYYMMDD_HHMM`
4. Commit only governed files selectively, push `origin exp/normal-baselines-20261217`,
   then dispatch the guarded bridge handoff with the commit-pinned image manifest.

## Verified audit facts (this run)

- Ledger vs execution ledger: 1430228/1430273/1430587/1430588 each reserved exactly
  once, job name and remote_run_dir match, no duplicate reservation (PASS).
- Harvest regex accepts case2r2_longq and case4_longq run dirs (PASS).
- No evidence dir exists for 1430587/1430588; default names are free (PASS).
- Do NOT pass -Longq for 1430228 and do NOT pass the existing partial dir name as
  -EvidenceName; both abort before writing evidence.
