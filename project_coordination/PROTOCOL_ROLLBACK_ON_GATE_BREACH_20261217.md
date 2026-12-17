# PROTOCOL — ROLLBACK-ON-GATE-BREACH (owner-approved 2026-12-17 21:57 CET)

**Status**: ACTIVE, effective immediately for all Method C cycles (Case 1, Case 4, and Case 2 continuation).
**Owner directive date**: 2026-12-17 21:57 CET.
**Applies to**: every Method C cycle (re-equilibration hold after remesh/transfer, and subsequent advance).

## Motivating event
Case 2 C06 (PBS 1429954, SOLVE Exit 0) converged with `max_d=1.0` but its Step-1 Hold ended at **RF2 −12.14 % vs the donor terminal state** (gate ±5 %). No Abaqus cutback occurred (Newton converged; 68 increments), the framework treated the cycle as accepted and continued to C07. That must not happen again. (C06 also had one frame with min_dd −2.98e-8, within 1e-7.)

## Rule
For all Method C cycles (Case 1, Case 4, Case 2 continuation):
1. After every re-equilibration hold, check **RF2 continuity vs donor end state**.
2. If |jump| > 5 %: **REJECT** the cycle. **Roll back** to the previous accepted cycle state.
3. **Retry** with half the load advance (e.g. u2 midpoint) and remesh at that earlier state.
4. If the retry still exceeds 5 %, **halve again** (max 3 halvings). If still exceeding: preserve all attempts, report as a **physical snap event with evidence**, and request review before continuing — do not silently accept.
5. Record every rejected attempt in cycle metrics, labelled **REJECTED_GATE_BREACH**, with jump %, tip position, and retry lineage. Never delete rejected evidence.
6. **Healing > 0** or **non-convergence** follows the same rollback path.

## Applied so far (as of commit time)
- Case 2 C07 (1429956): hold RF2 −0.10 % (PASS), healing 0 → accepted (before protocol).
- Case 2 C08 (1429959, post-hole continuation): hold RF2 −0.05 %, E_el −0.03 %, E_fr +0.06 %, healing 0 → PASS.
- Case 2 C06 (1429954): hold RF2 −12.14 % — retrospective motivating event; preserved as recorded (not retried retroactively; documented in continuation report).
- Case 1 C01 (1429967): see `C1_C01_CYCLE_METRICS.json` — evaluated against the ±5 % gate after this protocol took effect.

Reference in handoffs: `HND-C22R-ADAPTINC-SEQ3-20261217-023`.
