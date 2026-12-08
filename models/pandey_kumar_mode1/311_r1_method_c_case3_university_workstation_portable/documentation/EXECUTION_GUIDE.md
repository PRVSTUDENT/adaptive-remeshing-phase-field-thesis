# Workstation Execution Guide (Package 311 — Stage N1 Only)

1. **Pre-Authorization Safety**: By default the archive ships ONLY `configuration/authorization_candidate.json` (`live_execution_authorized: false`). Running `run_stage_n1.sh` performs full preflight (`P311_WORKSTATION_PREFLIGHT.json`) and exits cleanly with zero Abaqus launches.
2. **Bounded Execution Scope**:
   - 1 N1 Datacheck (`PK_C3_STAGE_N1_C0_CONSTR_DC`, finite wall cap `1800 s`, no accepted-increment inactivity timer per `P310-PREFLIGHT-03`).
   - 1 1-CPU N1 Nonlinear Solve (`PK_C3_STAGE_N1_C0_CONSTR`, `-memory="8 gb"` within 64 GB RAM margin per `P310-PREFLIGHT-05`, unique chronological `(step, inc)` inactivity limit `7200 s`, wall limit `28800 s`, `automatic_retry: false`).
   - 0 PBS submissions (`cumulative_pbs_submissions_preserved = 113`), 0 HPC SSH connections, 0 N2 runs.
3. **Isolation Guarantees**:
   - Scratch runs land strictly under `/scratch/$USER/method_c_case3_stage_n/attempts/<attempt_id>/`.
   - `/scratch/$USER/method_c_all_benchmarks_pc` and `$HOME/scripts/sync_method_c.sh` are never modified or stopped.
   - Rclone monitoring sync writes ONLY to `gdrive:Master_thesis/Method_C_Case3_Stage_N` and excludes bulky binary solver outputs (`*.odb`, `*.fil`, `*.res`, `*.pac`, `*.abq`, `*.sel`).
4. **Stop Boundary**: After producing `results/PK_C3_STAGE_N1_C0_CONSTR_scientific_audit.json`, specimen plots, `results/N1_INDEPENDENT_REVIEW_HANDOFF.json`, and `results/Method_C_Case3_Stage_N1_Review_Bundle.tar.gz`, execution stops before any N2 receiver generation until independent Muse review approves the authentic N1 donor.
