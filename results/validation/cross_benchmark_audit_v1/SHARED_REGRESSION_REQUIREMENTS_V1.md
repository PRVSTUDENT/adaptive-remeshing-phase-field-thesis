# Cross-Benchmark Shared Regression Requirements (Cases 1 / 2 / 3 / 4)

**Authority:** `results/validation/cross_benchmark_audit_v1/CROSS_BENCHMARK_AUDIT_MATRIX.md`
(commit `19c373e96`). **Production code unchanged; historical results preserved.**
**Zero PBS.**

## Status preservation

- **Case 1** remains a **macroscopic fracture-completion demonstration**
  (PBS `1425354.mmaster02`: five cycles, tip `(1.0000, 0.4857)`, RF2
  `0.000733 kN` / 99.91 % drop, arc `0.5004`); its **strict spatial
  qualification is unresolved** (global-max gate defect, bounds
  `−0.0112 / 1.002208`, missing continuum/committed-history/energy/restart
  evidence, purged binaries). Historical job and code preserved.
- **Case 2** remains a **macroscopic fracture-completion demonstration**
  (PBS `1425355.mmaster02`: five cycles, tip `(1.0000, 0.6395)`, RF2
  `0.000956 kN` / 99.85 %, arc `0.5418`); strict spatial qualification is
  unresolved (1805 GP violations, min `−0.0010639`, `d>1`; reference
  `1425097` failed/incomplete; purged binaries). Historical job and code
  preserved.
- **Case 3** uses the frozen CE8D / experimental RC03 lineage split; the shared
  gate and successor transfer strategy apply.
- **Case 4** requires **multiple-front and multi-ligament fracture support** in
  the shared operator schema; only the pre-fracture F1722 pilot exists
  (`d_max = 0.5425`), with full five-hole failure/coalescence and reference
  missing.

## Shared regression requirements (one operator family, no per-case algorithms)

1. `R01_DAMAGE_BOUNDS` — raw solved/committed `d` obeys
   `max(-d_min, d_max-1) <= 1e-7`.
2. `R02_POINTWISE_IRREVERSIBILITY` — complete parent/GP pointwise
   `min(d_receiver - d_donor) >= -1e-7`; global maximum is diagnostic only.
3. `R03_CONTINUUM_CROSS_MESH` — 100 % certified, zero unresolved/failed area
   and pairs.
4. `R04_COMMITTED_HISTORY_PROVENANCE` — `AUTHENTIC_COMMITTED`, native restart
   verified, authenticated hashes; `TRIAL_PROXY` rejected.
5. `R05_HISTORY_TRANSFER` — complete GP coverage, `H >= 0`, conservative
   parent-lower-bound transfer.
6. `R06_DISPLACEMENT_BC_CONSISTENCY` — nodal U/MPC/BC transfer receipt and
   force balance/overlay neutrality.
7. `R07_FIXED_LOAD_RE_EQUILIBRATION` — same-load re-equilibration, registered
   force continuity `|ΔRF| <= 5 %`, residual gates.
8. `R08_ENERGY_BALANCE` — registered component continuity ≤5 % and
   thermodynamic balance residual ≤1e-7; missing evidence rejects.
9. `R09_ACCEPTED_INCREMENT_AND_ROLLBACK` — accepted-increment commitment only;
   cutback/rejected trials cannot increase committed state; shared
   rollback + re-transfer.
10. `R10_RESTART_SERIALIZATION` — authenticated restart/checkpoint parity.
11. `R11_CAUSAL_MARKING` — donor-cutoff-only markers, no future path seeding.
12. `R12_COMPLETE_FRACTURE_AND_REFERENCE` — geometry-aware connected severance,
    multiple fronts/ligaments for Case 4, reference agreement; scalar triggers
    alone insufficient.

The isolated common implementation and fixtures are in
`results/validation/shared_acceptance_gate_v2/` (`SHARED_ACCEPTANCE_GATE_SPEC_V2.json`,
`shared_acceptance_gate_v2.py`, `acceptance_gate_fixtures_v2.py`,
`test_shared_acceptance_gate_v2.py`). The successor transfer strategy proposal
is `results/validation/donor_space_hierarchical_refinement_v1/DONOR_SPACE_HIERARCHICAL_REFINEMENT_PROPOSAL_V1.md`.

**Master goal remains OPEN; no benchmark is declared fully qualified.**
