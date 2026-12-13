# Capability Matrix — Adaptive_Remeshing_PFF v1

| Capability | Status | Evidence / notes |
|---|---|---|
| Method A F1852 one-shot adaptive remeshing, Cases 1/2/3/5 | VALIDATED (historical results) | Bundled adaptive decks + exact conventional decks run via distinct runner paths (v2); frozen UEL CE8D5EDC… unchanged. Cost ratios are historical reported values, not like-for-like controlled benchmarks (see VALIDATION_REPORT.md) |
| Offline benchmark verification (no Abaqus) | VALIDATED | `verify-offline` exit 0 from clean copy (this delivery) |
| Visualization (mesh/phase-field PNG + MP4) | VALIDATED | 59 PNGs + videos generated in clean test |
| Method C incremental transfer + continuation (Case 3) | PARTIALLY_VALIDATED | Historical successful lineage (1425070-class) + improved incremental (1426917); see KNOWN_LIMITATIONS |
| Method C forward coupled equilibrium at Op053 target | NOT_VERIFIED | Evidence cutoff 2026-12-13: RELEASE8 historical PASS, forward SHARED_OUTER_NATURAL_EXHAUSTION (100 accepted, 76 Cauchy); RELEASE9 half-increment Decision A APPROVED, binding/execution not completed in this package |
| Native MISESERI-driven sizing (separate lane) | PARTIALLY_VALIDATED | Distinct provenance from damage-driven F1852; do not conflate |
| Multi-rank MPI execution | NOT_IMPLEMENTED | Serial / shared-memory only for the frozen UEL |
| Unattended watchdog recovery of agent sessions | EXPERIMENTAL | V3 monitor observe-only tonight; managed relaunch not approved |
| Cluster/HPC submission from this package | NOT_IMPLEMENTED | Intentionally excluded; local Abaqus only |

Frozen invariants: UEL `CE8D5EDC…`, job 1424916 untouched, PBS accounting
unchanged by this package (0 submissions).
