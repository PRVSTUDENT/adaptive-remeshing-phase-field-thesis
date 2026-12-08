# Package 311 R1 — Corrected Portable University Workstation (`imfd024`) Stage N1 Package Report

- **Task ID**: `METHOD-C-CASE3-PKG311-R1-WORKSTATION-20261208`
- **Master Goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`)
- **Predecessor Review**: `HND-METHODC-CASE3-PKG311-WORKSTATION-20261208-001` (`47E14A07BD3E054A90A2B18BEE07837F8EE1CBBECE71256024220771B21A7CEC`, `APPROVE` architecture / `CONTINUE` focused `P311_R1` correction release)
- **Package Directory**: [311_r1_method_c_case3_university_workstation_portable](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/311_r1_method_c_case3_university_workstation_portable)
- **Final Portable ZIP Archive**: `C:\Users\pruth\Downloads\Method_C_Case3_Stage_N1_University_PC_P311_R1.zip`
  - **ZIP SHA-256**: `017F1FCB97520F0BDAB9705F60DA0B2A2E473770C510241FE640C66B6CC112CC`
  - **Compressed Size**: `788,633` bytes (`0.75 MiB`)
  - **Uncompressed Content Size**: `6,624,370` bytes (`6.32 MiB`, `48` files, UNIX LF line endings and `0755` permissions on all `.sh` scripts)
  - **Package Manifest SHA-256**: `5D35FD30EBC30808619BE06B4B816244E8F184F709E4DC8BF7224B5E3D5A86B6`

## 1. Preserved Baselines & Zero Unauthorized Executions
- `0` local Windows Abaqus executions, `0` workstation executions, `0` HPC PBS submissions (`cumulative_pbs_submissions = 113` preserved), `0` HPC SSH connections.
- Bitwise preserved: commit `417d0b40ed89c7db7124802637cef952e0dd8b57` & `Method_C_Case3_Stage_N1_University_PC_P311.zip`, frozen Stage N commit `199a50dec8f4a599f8f7ae08b25d459796d3cc6d`, Package 304 UEL `DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E`, N1 deck `359A50827C72BCB852CE682737BD61084560F800B5745C00D6C77C13126F673B`, Cases 1/2/5, Packages 171 R12 & 296–310, and `MA_AdaptiveRemeshing_Report_2026/`.

## 2. All `P311_R1` Targeted Fixes Implemented
- **`P311-AUDIT-01..06`**: Replaced custom adapter in [scientific_audit.py](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/311_r1_method_c_case3_university_workstation_portable/src/scientific_audit.py) with exact frozen Stage N interface: `v3r2.parse_authoritative_sta_rows()` iterating over every `sta_info["rows"]`, `sl.parse_ascii_fil_nodal_u_rf()` using keys `"step"`, `"increment"`, `"U"`, `"RF"`, `"lpf"` (`d=U[2]`, `lam=U[3]`), fail-closed rejection on missing/duplicate `.fil` increments or missing constrained `RF`, `v3r2.parse_energy_csv_strict()` and `v3r2.parse_u5_state_audit_csv()`, full `LOP2_COMMIT` nodal + GP snapshot verification (`18,297` GPs on N1), and complete frozen `<job>_terminal_donor_state.npz` serialization (13 arrays/scalars). Tested end-to-end against authentic frozen K1 CSV/STA formats and Fortran `D22.15` ASCII `.fil` fixtures + negative missing-increment/missing-U4/incomplete-GP cases!
- **`P311-LICENSE-01..02` & `P311-AUTH-01` & `P311-DECK-01` & `P311-PREFLIGHT-03`**:
  - `probe_workstation_license_readonly()` fails closed without affirmative university/FlexNet/DSLS evidence (`returncode=0` & non-empty recognized output).
  - `execute_datacheck()` enforces the identical license, bound-review authorization, integrity, and frozen `validate_serialized_stage_n_deck_strict()` gates directly (zero helper bypass).
  - `verify_authorized_execution()` validates bound `approved_muse_review.json` SHA-256 (`decision=APPROVE` and `bounded_workstation_n1_authorization.live_execution_authorized=true`), finite UTC validity window, exact host/user/exe/jobs/resources/limits, and payload hashes.
  - Workstation-wide once-only ledger & `campaign.lock` reside in `$HOME/.local/state/method_c_case3_stage_n1` (blocking duplicate ZIP copy budgets).
- **`P311-ZIP-01..03`, `P311-SYNC-01..04`, `P311-BACKUP-01`, `P311-FAILURE-01`**:
  - Single-command installer verifies ZIP SHA-256 before extraction, checks safe paths, prevents blind overwrite of a differing directory, verifies `SHA256SUMS.txt`, runs standalone smoke tests, and launches `run_stage_n1.sh`.
  - Detached logs are timestamped & `flock`-protected; solver failure/watchdog triggers failure-preservation (partial collection + permanent raw backup + partial diagnostic audit + final permitted sync, `automatic_retry=false`).
  - `sync_results.sh` enforces `600 s` interval, `--transfers 2 --checkers 4 --bwlimit 5M --min-age 1m`, `flock`, process identity check on `--stop`, truthful status JSON/logging, and strict monitoring allowlist (excluding `.inp`, `.for`, `configuration/`, credentials, `.odb`, `.fil`, `.res`).
  - Permanent raw-output backup copies complete authentic datacheck & solve raw attempts (`.odb/.fil/.dat/.msg/.sta/.inp/.for/CSVs/.npz`) to `$HOME/Master_thesis/Method_C_Case3_Stage_N_Archive/` and verifies every SHA-256 into `RAW_BACKUP_SHA256_MANIFEST.json`.

## 3. Verification Results
- **Package 311 R1 Focused Suite**: `6/6` passed (`3.77s`, [test_case3_package311_r1_workstation_portable.py](file:///D:/Master%20thesis/Adaptive%20remeshing/tests/unit/test_case3_package311_r1_workstation_portable.py)).
- **Combined Case 3 Pytest Suite**: **`118 passed in 126.02s (0:02:06)`** (`0` skipped).
- **Standalone Offline Smoke Tests (Repo + Extracted R1 ZIP)**: **`7/7` passed (`1.701s`)**.
- **Shell Syntax & Governance**: `8/8` `.sh` passed `C:\Program Files\Git\bin\bash.exe -n`; `test_agy_policy.ps1`, `test_bridge_research_contract.ps1` (`49/49`), `test_bridge_thesis_review.ps1` all passed.

## 4. University Workstation Execution Reference
- **Single Terminal Command (Verify SHA-256 -> Safe Extract -> Offline Smoke -> Preflight)**:
  ```bash
  ZIP="$HOME/Downloads/Method_C_Case3_Stage_N1_University_PC_P311_R1.zip" && DEST="$HOME/Master_thesis/Method_C_Case3_Stage_N_P311_R1" && echo "017f1fcb97520f0bdab9705f60da0b2a2e473770c510241fe640c66b6cc112cc  $ZIP" | sha256sum -c - && /usr/bin/python3 -c "import zipfile,sys; zf=zipfile.ZipFile(sys.argv[1]); bad=[n for n in zf.namelist() if n.startswith('/') or '..' in n.split('/')]; sys.exit(2 if bad else 0)" "$ZIP" && ( [ ! -d "$DEST" ] || (cd "$DEST" && sha256sum -c manifests/SHA256SUMS.txt >/dev/null 2>&1) ) && mkdir -p "$DEST" && unzip -q -n "$ZIP" -d "$DEST" && (cd "$DEST" && sha256sum -c manifests/SHA256SUMS.txt >/dev/null) && bash "$DEST/run_stage_n1.sh"
  ```
- **Monitoring Command**: `bash "$HOME/Master_thesis/Method_C_Case3_Stage_N_P311_R1/monitor_status.sh"`
- **Google Drive Monitoring Destination**: `gdrive:Master_thesis/Method_C_Case3_Stage_N` (600s allowlist monitoring only)
- **Permanent Raw-Evidence Backup Location**: `$HOME/Master_thesis/Method_C_Case3_Stage_N_Archive`
