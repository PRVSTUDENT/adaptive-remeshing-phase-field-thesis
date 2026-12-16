# Native `1429286.mmaster02` (`PK_C1_C00_EXP5R1_DONOR_V2_DC`) Failure Forensics

- **PBS Job**: `1429286.mmaster02` (`job_state=F`, `Exit_status=2`, `walltime=00:00:18`, `cput=00:00:11`)
- **Consumed Reservation**: `RES-M1P0-C1-C00-EXP5R1-V2-DC-0001` (preserved permanently)
- **Abaqus 2023 Datacheck**: **`returncode=0` (`ANALYSIS DATACHECK COMPLETE`)**, obstacle authenticated (`2988` nodes, `2906` elements, `21930AC3...`), `0` `forrtl` errors, `0` `UR3` warnings, `0` `N_RP` warnings, `104,996`-byte `cb_obstacle_v1.txt` uploaded cleanly via V10R2 `Submit-Mode1Batch.ps1` `-UploadFile`.
- **Exact Exit-2 Defect**: `submit_PK_C1_C00_EXP5R1_DONOR_V2_DC.pbs:44` passed stale argparse flags (`--binding --work-dir --solve-job --inp --dc-rc --out-json`) to `n2_execution_guard.py verify-datacheck`, failing in `argparse` after Abaqus had already completed cleanly.
- **Remediation**: Distinct corrective package **`P0_case1_c00_exp5_r1_donor_v3`** (`EXP_V5_R1` `40D3803C` unchanged) matching proven G0 R1 `1429275` `verify-datacheck` invocation + offline test executing the exact bash line parsed from `.pbs`.
