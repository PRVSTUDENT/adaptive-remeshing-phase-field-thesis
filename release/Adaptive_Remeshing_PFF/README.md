# Adaptive_Remeshing_PFF — Supervisor Review Candidate (4 Benchmarks)

Portable phase-field fracture adaptive remeshing package prepared for **Prof. Stephan Roth** (TU Bergakademie Freiberg, IMFD).

## Included Benchmarks

| Release ID | Internal Repo ID | Geometry | Variants Included |
|---|---|---|---|
| `Case_1` | `Case_1` | `1.0 x 1.0 mm` Mode-I edge-cracked plate | `historical` adaptive + `conventional` reference |
| `Case_2` | `Case_2` | `1.0 x 1.0 mm` Mode-I plate with off-axis hole | `historical` adaptive + `conventional` reference |
| `Case_3` | `Case_3` | `65 x 120 mm` notched plate with 3 holes | `historical_successful` (`1425070`, `1425369`/`1425778`), `improved_incremental` (Pkg 304 + R6 `INCR_U` `1426917`), `conventional` |
| `Case_4` (`Case_4_Seven_Holes`) | `Case_5` | `1.0 x 1.0 mm` plate with **7 circular holes** (three `r=0.10 mm`, four `r=0.05 mm`) | `historical` adaptive + `conventional` reference (`1425705`/`1424423`) |

## Quick Start (Offline Verification — No Abaqus Required)

```bash
python run_benchmark.py --check-env
python run_benchmark.py --benchmark all --mode verify-offline --workdir ./outputs_all
python visualization/generate_all_visualizations.py --benchmark all --source reference --output-dir ./outputs_all
```

See `KNOWN_LIMITATIONS.md`, `CHANGELOG.md`, and `RELEASE_MANIFEST.json` for exact artifact SHA-256 hashes, provenance, and missing-data disclosures.

## Historical conventional inputs

Case 2 and Case 4 ship compressed byte-exact reconstructions of the inputs used in jobs 1425704 and 1425705. The runner checks each uncompressed deck and its paired UEL hash before invoking Abaqus. Case 4 uses the capacity-adjusted UEL required by its 155,054 elements. These commands have only been exercised with a solver test double in this package; an independent live package run is still required. Historical runs took approximately 19.4 and 8.0 hours respectively.

```bash
python run_benchmark.py --benchmark Case_2 --mode conventional --cpus 1 --workdir ./work_case2_normal
python run_benchmark.py --benchmark Case_4 --mode conventional --cpus 1 --workdir ./work_case4_normal
```

Case 1 and Case 3 conventional commands remain disabled pending verified reference inputs. Use fresh work directories.
