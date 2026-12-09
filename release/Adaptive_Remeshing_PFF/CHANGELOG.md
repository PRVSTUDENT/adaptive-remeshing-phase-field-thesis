# Changelog (`Adaptive_Remeshing_PFF`)

## In-progress Case 3 mapping-energy measurement (2026-12-09)
- Integrated the recorded Case 3 energy assembly. Historical mapping energies reproduce exactly offline; no new threshold was introduced and CASE3-ENERGY-01 remains open.

## In-progress sampled pre-Hold audit (2026-12-09)
- Integrated the recorded sampled lower-bound versus donor-damage audit with fail-closed sample coverage checks. Historical Case 3 data pass offline; this is not post-Hold or solver acceptance.

## In-progress integrated Case 3 checkpoint preparation (2026-12-09)
- Connected explicit checkpoint hash and cutoff checks, recorded remeshing and history transfer, and guarded candidate deck generation. The historical checkpoint-to-deck result matches byte for byte offline; scientific acceptance and solver stages remain open.

## In-progress Case 3 deck serialization (2026-12-09)
- Ported the recorded incremental receiver writer and qualified helper functions; offline reconstruction matches the historical input byte for byte. Added a guarded candidate interface. Solver and scientific acceptance remain open.

## In-progress integrated receiver preparation (2026-12-09)
- Combined the restored remesher and guarded GP transfer into a provisional receiver API. Recorded Case 3 receiver fields match offline; scientific acceptance, other internal state, deck and solver stages remain open.

## In-progress Case 3 mapping parity (2026-12-09)
- Restored the causal halo from the recorded Package 312 remesher, preserving numerical function syntax trees, and reproduced the historical donor-to-receiver mesh and mapped fields offline.
- Preserved the disjoint-triangle extrapolation failure and routed the portable API through the recorded Package 297 R2 fail-closed wrapper; offline parity and rejection tests pass. Production transfer remains unqualified pending independent review and live validation.

## In-progress results visualization (2026-12-09)
- Added chronological signed load-displacement plots and explicit work-directory validation. Synthetic four-case tests exercise the input format; an archived Case 3 curve was plotted without reordering. No live result extractor or numerical acceptance is implied.

## In-progress conventional reference recovery (2026-12-09)
- Recovered hash-matched historical reference decks for all four cases and paired UELs; archived them losslessly for standalone staging. Case 3 uses the distinct narrow-band 1425269 reference. Test-double verification only; no new solver execution.

## In-progress independent core repair (2026-12-09)
- Isolated remesher primitives from private repository imports and recorded source hashes; syntax-tree equivalence was checked against source functions.
- Environment discovery now distinguishes offline readiness from unverified live solver readiness.
- Adaptive execution fails closed while the sequential controller is incomplete. The original conventional entries pointed to coarse donors; that issue was subsequently repaired.
- Fixed the history-transfer wrapper entrypoint and added same-mesh and refined-mesh constant-field regression checks. Transfer options must be set for each benchmark geometry.
- Updated and rebuilt the four manuals with the current qualification limits and corrected seven-hole sizes.
- Added structural validation for all four benchmark configurations and package-contained input paths; scientific equivalence remains separately unverified.
- Added a test-double-only adaptive sequencing contract. No production benchmark adapter is registered and this is not live numerical qualification.
- Added isolated import, mesh transition, and fail-closed regression tests. No new solver or adaptive qualification is implied.

## `0.1.0-rc1` (2026-12-09 — Pre-Freeze Supervisor Review Scaffold)
- Initialized isolated portable release workspace (`SUPERVISOR_RELEASE_01..02`) free of personal paths, credentials, and controller infrastructure.
- Documented Case 1 primary benchmark (`1425061` vs `1425082`) and Case 3 supplementary benchmark (`imfd026` N1 donor + `INCR_U` Control A live qualification).
- Added portable `run_benchmark.py --check-env` / `--mode verify-offline` entrypoint, `requirements.txt`, `config/case1_mode1.json`, `config/case3_notch_holes.json`, and `KNOWN_LIMITATIONS.md`.
