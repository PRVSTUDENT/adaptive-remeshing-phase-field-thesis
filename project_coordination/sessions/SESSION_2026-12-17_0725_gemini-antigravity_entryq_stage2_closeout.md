# Session Report — 2026-12-17 (`entryq -> shortq` Reroute Execution, Stage-2 Case 2 & Case 4 SOLVEs, and Offline Failure Diagnoses)

- **Agent / Model**: `gemini-antigravity` / `Gemini 4 Hydrogen (High)`
- **Session ID**: `2026-12-17_0627_gemini-antigravity_entryq_shortq_reroute_v12`
- **Branch**: `exp/method-c-adaptive-increment-controller-v1-r3`
- **Master Goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (**OPEN**)

## Summary of Executed Actions
1. **Queue Investigation & Reroute Approval (`HND-001` & `HND-002` `APPROVE`)**:
   - Read-only `qmgr`/`pbsnodes`/`id` audit confirmed `normal_imfdfkmq` and `short_imfdfkmq` are both restricted to saturated fat nodes `mnode097`–`106`, and `normal_imfdcpuq` (`entry_imfdq`) requires unheld ACL `t2-dl-rights-hpc_hw_schwarze`.
   - Under Owner Option A (2026-12-17 06:27 CET), deployed isolated 7-file `entryq -> shortq` controller expansion (`ENTRYQ_LIVE_DEPLOYMENT_RECEIPT.json` `84887460...`, tests `46/46` + `8/8` + `10/10` PASS, login-node Python `3.6.8` + PBSPro `qselect` fix).
   - Submitted 4 `_EQ` jobs once each via `scripts/hpc/Invoke-Mode1Execution.ps1` and cleanly `qdel`'d all 4 stalled `normal_imfdfkmq` originals (`1429337`, `1429358`, `1429359`, `1429361`):
     - `1429446.mmaster02` (`PK_C1_C00_EXP5R1_DONOR_V4_EQ`): ran on `mnode001/4` (`00:04:26`), converged `Step 1 Inc 1..400` (`N_RP U2 = 0.0083000 mm`, `RF2 = 1.0316313 kN`, `max d = 0.5870` at node `97`, `cb_committed_state_v3.bin` `409800` bytes), diverged at `Inc 401` (`Exit_status=1`, `NODE 350 DOF 3`).
     - `1429447.mmaster02` (`PK_EXP5R1_PATCH_RESTART_V1_EQ_DC`): ran on `mnode004/5` (`00:00:26`), `Exit_status=1` (`MISESERI` not available in `*RESTART, READ`). G0 Restart Stage-2 kept blocked.
     - `1429448.mmaster02` (`PK_C2_C00_EXP5R1_DONOR_EQ_DC`): ran on `mnode008/4` (`00:00:24`), **`Exit_status=0` PASS** (`p1_c2_eq_stage1_terminal_receipt.json` `EDBAA421...`, digest `54DD839E...`).
     - `1429449.mmaster02` (`PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC`): ran on `mnode010/1` (`00:00:24`), **`Exit_status=0` PASS** (`p2_c4_eq_stage1_terminal_receipt.json` `29E2089B...`, digest `7DE3E465...`).

2. **Stage-2 Case 2 & Case 4 SOLVE Approval (`HND-003` `APPROVE`) & Execution**:
   - Reconciled `HND-C22R-ADAPTINC-ENTRYQ-20261217-003.validated-review.json` (`0FA02927...`), deployed exact 3-file Stage-2 candidate (`ENTRYQ_STAGE2_LIVE_DEPLOYMENT_RECEIPT.json` `086914EB...`, `py_compile=True`, PS1 `AST_ERRORS=0`), passed live `-VerifyOnly` on both Stage-2 manifests (`P1_CASE2_EQ_SOLVE_LIVE_PREFLIGHT_PROOF.json` `3003D47F...`, `P2_CASE4_EQ_SOLVE_LIVE_PREFLIGHT_PROOF.json` `59F95F44...`), and submitted both once each via `Invoke-Mode1Execution.ps1`:
     - `1429451.mmaster02` (`PK_C2_C00_EXP5R1_DONOR_EQ`): ran on `mnode001/4` (`00:00:42`, `mem=366644kb`), converged `Step 1 Inc 1..20` in 1 iter/inc to `N_RP U2 = 0.0050000 mm` (`RF2 = 0.54831437 kN`, `max d = 0.2288`, `cb_committed_state_v3.bin` `410504` bytes, `cb_hold_receipt_v3.manifest` `F55203D0...`), accepted `Step 2 Inc 1` (`LPF=0.001973`, softening `RF2 = 0.54677378 kN`), then diverged at `Step 2 Inc 2` (`*STATIC, RIKS`, `LPF=-2.830e-5`, `NODE 217 DOF 3`, `Exit_status=1`).
     - `1429453.mmaster02` (`PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ`): ran on `mnode004/5` (`00:00:51`, `mem=427388kb`), converged `Step 1 Inc 1..20` in 1 iter/inc to `N_RP U2 = 0.0050000 mm` (`RF2 = 0.68213840 kN`, `max d = 0.1786`, `cb_committed_state_v3.bin` `363480` bytes, `cb_hold_receipt_v3.manifest` `A8427A8B...`), accepted `Step 2 Inc 1` (`LPF=0.001920`, softening `RF2 = 0.67965903 kN`), then diverged at `Step 2 Inc 2` (`*STATIC, RIKS`, `LPF=-8.684e-5`, `NODE 19 DOF 3`, `Exit_status=1`).

3. **Offline Failure Diagnoses & Cluster State**:
   - Prepared `FAILURE_DIAGNOSES_20261217.md` (`223EB753...`) and `.json` (`8590ECBB...`).
   - Cluster `qstat -u pr21vyci`: `0` active/queued jobs (`1429446`–`1429449`, `1429451`, `1429453` all `F`; stalled originals `1429337`, `1429358`, `1429359`, `1429361` `qdel`'d).
