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

All four cases ship compressed, byte-exact historical fixed-mesh inputs. The runner verifies the uncompressed input and paired UEL hashes before calling Abaqus. Case 4 requires the capacity-adjusted UEL. Case 3 is the narrow-band reference from job 1425269, using l0=0.285 mm and Gc=0.00228 kN/mm; it is distinct from the full-area reference from job 1425066. These commands have been tested with a subprocess double only; independent live package runs remain unexecuted. Historical full Case 2 and Case 4 runs took approximately 19.4 and 8.0 hours respectively.

```bash
python run_benchmark.py --benchmark Case_1 --mode conventional --cpus 1 --workdir ./work_case1_normal
python run_benchmark.py --benchmark Case_2 --mode conventional --cpus 1 --workdir ./work_case2_normal
python run_benchmark.py --benchmark Case_3 --mode conventional --cpus 1 --workdir ./work_case3_normal
python run_benchmark.py --benchmark Case_4 --mode conventional --cpus 1 --workdir ./work_case4_normal
```

Use a fresh work directory for each run.

Work-directory visualization supports explicitly extracted frame manifests and chronological reaction data; see [WORKDIR_FORMAT.md](visualization/WORKDIR_FORMAT.md). Automatic live Abaqus result extraction is not yet qualified.

The archived Case 3 donor-to-receiver mapping can be independently compared with externally supplied authentic artifacts using `tools/audit_case3_mapping.py`; see `SUPERVISOR_PACKAGE_CASE3_MAPPING_AUDIT.json`. A previously observed disjoint-triangle history-mapping failure is rejected by the portable fail-closed wrapper; the raw engine and live qualification limitations are documented in `KNOWN_LIMITATIONS.md`.

`src/receiver_transfer.py` combines the restored causal remesher and guarded history mapping. It was compared offline against the recorded Case 3 receiver; it does not yet verify all internal states, generate a deck, or run Hold and Advance.

`src/case3_deck_candidate.py` can write a provisional Case 3 incremental receiver deck from explicitly supplied states and the matching UEL. Its serializer reproduced the recorded receiver deck byte for byte offline; it does not qualify donor provenance, mapping energy, datacheck, Hold, or Advance.

`src/case3_preparation.py` connects an explicit hash/cutoff-checked Case 3 donor to provisional remeshing, transfer and deck generation. It reproduces the recorded checkpoint-to-deck result offline with the recorded settings; independent provenance and mapping-energy acceptance, post-Hold no-healing, datacheck, Hold, and Advance remain required.

The provisional Case 3 preparation also runs the recorded sampled common-point lower-bound versus donor-damage check, requiring complete sample coverage. It is an offline mapping check and does not replace a post-Hold no-healing audit.

The provisional Case 3 preparation reports the recorded elastic and fracture mapping-energy values without applying a new acceptance threshold. `CASE3-ENERGY-01` remains open; see `SUPERVISOR_PACKAGE_CASE3_ENERGY_COMPARISON.json`.
