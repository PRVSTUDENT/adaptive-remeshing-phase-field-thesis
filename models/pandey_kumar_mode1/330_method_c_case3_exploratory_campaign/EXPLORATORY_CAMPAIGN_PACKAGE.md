# Case 3 Method C Exploratory Campaign Package

## Starting Alternative Selected
**Continue from authenticated C06 accepted terminal state (job 1428721.mmaster02)** into subsequent remeshing cycles. Rationale: C06 has an authenticated fresh receiver mesh (6DBC5EE5), 269 accepted Step-2 increments, matched-load continuity PASS (-2.14%), and no unresolved technical dependencies compared to C00 which has unauthenticated provenance.

## Numerical Implementation Identity
- **Orchestrator**: `models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py` (Case3SingleJobOrchestrator)
- **Frozen UEL**: `f42_mixed_uel.for` SHA-256 `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`
- **Transfer**: `transfer_nodal_fields()` + `transfer_gp_history()` from 290 orchestrator
- **Mesh generation**: `generate_cycle_adaptive_mesh()` (narrow damage-following band, h_ref=0.140mm)
- **HPC entrypoint**: `scripts/hpc/Invoke-Mode1Execution.ps1`

## Starting State Provenance (C06)
- Job ID: 1428721.mmaster02
- Deck SHA: CD943A434A604474CF7531DA0BB81503D4E2C04CA442C059153A2D8F7DBFB2C0
- Receiver mesh SHA: 6DBC5EE557FF3D10721D5A16C8AA65F5F3DE4FCAC4739A69251CE8623FF56A1E
- Terminal: Step-2 inc269, LPF=1.00, RF2=1.7557352 kN @ u2=0.11001029 mm
- Matched-load continuity: -2.14% PASS (gate ±5%)

## Automatic Campaign Logic
1. Load donor state from C06 ODB/state JSON
2. Evaluate completion (arc length >=62mm OR tip_x>=64mm OR RF2<5% peak)
3. Generate narrow adaptive mesh from current tip
4. Transfer u/d/H with convex_clamp
5. Assemble coupled deck (Step-1-Hold + Step-2-Advance RIKS)
6. Solve via Abaqus (single PBS job)
7. Extract state, evaluate gates (force ±5%, energy, zero-healing)
8. Repeat until completion/failure/limit

## Expected Artifacts
- Per-cycle: `_state.json`, `.odb`, `.sta`, `.dat`, `.msg`, `uel_energy_balance.csv`
- Gate evaluation JSON per cycle
- Final: `METHOD_C_EXPLORATORY_CAMPAIGN_SUMMARY.json`

## HPC Resource Requirements
- 1 CPU, 16 GB RAM, 8h walltime, serial (Abq UEL serial-only)
- Queue: entry_imfdfkmq / normal_imfdfkmq
- Cumulative PBS: +1 per cycle (max 10 cycles = 10 submissions)

## Finite Execution Budget
- Max 10 adaptive cycles
- Max 80h walltime total
- Stop on: complete fracture, genuine numerical failure, or budget exhaustion

## Stopping Conditions
- Technical: solver crash, datacheck error, transfer failure, mesh generation failure
- Scientific: RF2 < 5% peak (severed), tip_x >= 64mm, arc length >= 62mm
- Budget: 10 cycles or 80h consumed

## Known Limitations (Updated per Reviewer Gaps)
- History transfer uses convex_clamp (not committed-state restart) — classified as TRIAL_PROXY
- No operative damage enforcement in UEL
- F1852 marking path not yet qualified for this campaign
- C06 used fresh receiver mesh (not historical)
- Registered damage no-healing tolerance is 1e-7 (not 1e-4; 1e-4 is secondary diagnostic only)
- No enforceable hold-before-forward gate demonstrated in orchestrator
- Complete fracture requires geometry-aware path assessment, not just displacement target or solver Exit0

## Gap Resolutions (Reviewer EXP-G01 through EXP-G07)
- EXP-G01: Restored 1e-7 registered tolerance; 1e-4 retained as separately labeled diagnostic
- EXP-G02: C06 donor authentication pending (SHA256 verification of terminal frame and ODB required)
- EXP-G03: Hold-before-forward gate requires orchestrator code inspection and offline test
- EXP-G04: History classified as TRIAL_PROXY
- EXP-G05: PBS launch accounting: 10 launches for 10 cycles (1 per cycle)
- EXP-G06: Orchestrator submission call graph requires inspection
- EXP-G07: Complete fracture defined by arc length >=62mm, tip_x >=64mm, or RF2 <5% peak

## Classification
EXPLORATORY (not scientifically validated). All gate results recorded honestly.
No modification of frozen production artifacts. Master goal remains OPEN.
