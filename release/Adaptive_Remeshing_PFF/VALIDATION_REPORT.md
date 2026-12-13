# Validation Report — Adaptive_Remeshing_PFF v1 (summary)

Full manuals: `manuals/Benchmark_Manual.pdf`, `User_Manual.pdf`,
`Technical_Manual.pdf`, `Installation_Manual.pdf`.
Artifact-level truth: `RELEASE_MANIFEST.json` (103 artifacts, SHA-256 verified
at delivery assembly) + `missing_artifact_checklist` disclosures.

## Benchmarks delivered
- **Case_1** — 1×1 mm Mode-I edge-cracked plate: historical adaptive + conventional.
- **Case_2** — 1×1 mm plate, off-axis hole (0.65, 0.65) r=0.10 mm: historical + conventional.
- **Case_3** — 65×120 mm notched plate, central + pin holes: historical_successful,
  improved_incremental (Pkg304/R6 INCR_U, job 1426917), conventional.
- **Case_4_Seven_Holes** (internal Case_5) — 1×1 mm, 7 holes: historical + conventional.

## Delivery verification performed (2026-12-13, clean copy outside repo)
- Python syntax: compileall PASS.
- Manifest hashes: 103/103 match, 0 missing.
- Offline verify (`--benchmark all --mode verify-offline`): exit 0.
- No Abaqus execution was performed for this delivery; no end-to-end claim made.

## Known gaps (explicit, not hidden)
- Case_1 historical energy balance: ENERGY_DECOMPOSITION_ONLY (no W_ext column).
- Case_2 / Case_4 historical `uel_energy_balance.csv`: MISSING_IN_HISTORICAL_ARCHIVE.
- Case_3 historical video: bundled at final ZIP assembly.
See `KNOWN_LIMITATIONS.md` and manifest `missing_artifact_checklist`.

## Method C status (separate lane, not a delivery prerequisite)
Op053 RELEASE8 reproduced historical experimental equilibrium (1e-10) with
physical audit PASS; forward target exhausted (100 accepted, 76 Cauchy
fallback, projection plateau ~8.1e-07). RELEASE9 half-increment is
conditionally approved but was never prepared/executed in this package.
Solver convergence ≠ discretization accuracy ≠ physical validation.
