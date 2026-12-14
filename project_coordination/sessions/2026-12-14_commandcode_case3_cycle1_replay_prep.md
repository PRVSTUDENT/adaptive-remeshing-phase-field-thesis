# Session — Case 3 Cycle-1 exact-replay preparation + load-level correction (2026-12-14, command-code)

Starting commit: `b0e5f1656` (HOLD_AT_V3). Master goal OPEN. 0 PBS, 0 Abaqus solves.

## Reconciliation findings (correcting the incoming analysis)

1. **Historical Cycle-1 gate was mixed-load.** Remote ODB probe (read-only, guarded SSH + abaqus python): coarse Step-1 terminal u2=0.0500000007 RF2=3.928812 kN; coarse Step-2 terminal u2=0.0561101101 RF2=4.241979 kN; Cycle1 Step-1-Hold u2=0.0500 RF2=3.761434 kN. Headline -11.3283% compares different displacements. Matched-load error = **-4.2603% (PASS)**; donor unloading contributes -7.3826%.
2. **T1/T2 are matched-load at u2=0.050**, not at 0.05611. T1 -0.0888% same-mesh; T2 -0.7110% on a 23,126-element receiver (not the historical 6,825). Improvement -4.26% -> -0.71% is mesh+method confounded.
3. **Cycle 22 F100 was already consumed twice** (V1 job 1428399, V2 job 1428428), both collapsed (-98.92%). V3 S01/P20 also collapsed (-98.93%, jobs 1428434/1428436). Mechanism: COMMON inc-1 history pinning (UEL CE8D lines 248-262), tri SVARS7 init/write conflict, absent nodal u/d init. No passing config; multi-increment escape failed.
4. **Local deck decoys:** `PK_METHOD_C_CASE3_CYCLE1_PHYS.inp` = 7,172 el.; local `PK_METHOD_C_CASE3_CYCLE1.inp` = 24,832 el. Neither is the historical 6,825 receiver. Committed `donor_case3_step1_state.json` (locally modified, uncommitted) is a u2=0.050 frame, not the terminal donor.
5. **Cycles 2-21 / 23-60 gates need recomputation** on matched-load (and absolute-force for near-zero RF2) basis before thesis use. Not done here (0 solves).

## Evidence produced this session

- Remote probe of both 1425070 ODBs (readOnly; RP U/RF + SDV inventory): COARSE ODB sha256 `891924BF272B2395861D8ED546075F1BA91166E30D8620B6FFBF838134AFD292`; CYCLE1 ODB sha256 `9CED32B685696BE33F1F785BBE6EB6E8D905BBE51358B74AC2CA69D57C54E7B0`. Remote originals untouched; probe script at `/scratchtemp/pr21vyci/probe_cycle1_odbs.py`.
- Local custody decks (hash-verified against remote sha256sum): coarse `1B3C9A62...` (555,715 B, 4,671 el.), Cycle1 `21364D79...` (2,903,401 B, 6,825 el.) under `results/validation/case3_cycle1_exact_replay_prep/`.
- `CYCLE1_EXACT_REPLAY_PREPARATION_RECORD.json` sha256 `F84DEDBC519744B4C1173480D5F8D674014211E3CB86ECE5BE618205A6736530`: load-level correction, T1/T2 reconciliation, C22 status, R1/R2 bounded proposals (NOT authorized).
- CURRENT_STATE 14-Dec entry + ARTIFACT_REGISTRY ×3 appended.

## Accounting / gates

- PBS: **0 consumed**. No deck builds, no solves, no remesh, no bridge publication.
- Bridge: no lock/ready files present; last closed transaction `HND-F1852-FINALREC-20261213-001` (Dec 13 23:05). Two `PAD.AutomationServer` instances observed 2026-12-14 — single-consumer reconciliation still required before any publication. Bridge freedom NOT claimed from lock absence alone.
- HOLD_AT_V3 (`b0e5f1656`, HND-F1852-FINALREC APPROVE/WAIT) remains in force. Any R1/R2 execution needs fresh Decision A + owner disposition superseding the hold. Master goal OPEN; no GOAL_COMPLETE.

## Next (owner/reviewer decision required)

R1 (preferred first cell): faithful historical-transfer replication at matched u2=0.050 on the authentic 6,825 mesh (expect ≈-4.26%), then qualified seam-aware transfer on the same mesh — 2 cells, not a blind 2³. R2: one new C22 initialization mechanism (must first clarify a realizable nodal-field/history mechanism; TYPE=DISPLACEMENT SOLUTION-init variant was rejected by Abaqus 2023 in V2). V3-forward beyond 0.05025 mm stays deferred.
