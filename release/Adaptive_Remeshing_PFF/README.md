# Adaptive_Remeshing_PFF — Supervisor Review Candidate (4 Benchmarks)

Portable phase-field fracture adaptive remeshing package prepared for **Dr.-Ing. Stephan Roth** (TU Bergakademie Freiberg, IMFD). Version 2 remediation (audit G14–G27): distinct adaptive/conventional execution paths, bundled exact conventional decks, complete F1852 dependency closure, sanitized orchestrators, corrected formulation documentation, serial-only execution, complete manifest coverage. Evidence cutoff: 2026-12-13 (see VALIDATION_REPORT.md).

## Included Benchmarks

| Release ID | Internal Repo ID | Geometry | Variants Included |
|---|---|---|---|
| `Case_1` | `Case_1` | `1.0 x 1.0 mm` Mode-I edge-cracked plate | `historical` adaptive + `conventional` reference |
| `Case_2` | `Case_2` | `1.0 x 1.0 mm` Mode-I plate with off-axis hole | `historical` adaptive + `conventional` reference |
| `Case_3` | `Case_3` | `65 x 120 mm` notched plate with 3 holes | `historical_successful` (`1425070`, `1425369`/`1425778`), `improved_incremental` (Pkg 304 + R6 `INCR_U` `1426917`), `conventional` |
| `Case_4` (`Case_4_Seven_Holes`) | `Case_5` | `1.0 x 1.0 mm` plate with **7 circular holes** (3× r=0.10 mm + 4× r=0.05 mm) | `historical` adaptive + `conventional` reference (`1425705`/`1424423`) |

## Quick Start (Offline Verification — No Abaqus Required)

```bash
python run_benchmark.py --check-env
python run_benchmark.py --benchmark all --mode verify-offline --workdir ./outputs_all
python visualization/generate_all_visualizations.py --benchmark all --source reference --output-dir ./outputs_all
```

See `KNOWN_LIMITATIONS.md`, `CHANGELOG.md`, and `RELEASE_MANIFEST.json` for exact artifact SHA-256 hashes, provenance, and missing-data disclosures.
