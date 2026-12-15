# Thesis-ready C02–C06 evidence pack — Method C Case 3

Operation `C02_C06_THESIS_READY_EVIDENCE_PACK_V1` · generated 2026-12-15T12:50:09Z (offline; 0 PBS; no SSH; no solver; no commit).

Priority context: ORCH48 `deadline_priority.priority_0` item 4 — *"Prepare thesis-ready C02–C06 results from
authentic existing evidence without waiting for complete fracture"* (owner-accepted 15–17 Dec schedule,
first draft 2026-12-17, final submission 2027-01-13).

## What is in this pack

| File | Content |
|---|---|
| `C02_C06_EVIDENCE_PACK.json` | machine-readable master pack (per-cycle force–displacement, mesh, damage, crack front, energy, cost, matched-load continuity, historical corroboration, provenance lists, NOT-AVAILABLE list) |
| `C02_C06_FORCE_DISPLACEMENT.csv` | every accepted increment of the five prospective solves (Step-1 hold + Step-2 Riks branch), with `.dat`/`.sta` line numbers |
| `C02_C06_CYCLE_SUMMARY.csv` | one row per cycle: counts, hold/terminal values, mesh, tip, cost |
| `C02_C06_MESH_EVOLUTION.csv` | node/element counts per deck, donor/receiver identities and SHA-256 |
| `C02_C06_MATCHED_LOAD_CONTINUITY.csv` | donor–hold force continuity, derived and recorded |
| `C02_C06_UEL_ENERGY_BALANCE.csv` | all uel_energy_balance rows for C05 and C06 |
| `C02_C06_ENERGY_CONTINUITY.csv` | energy continuity availability and deltas |
| `C02_C06_CRACK_FRONT.csv` | recorded terminal tip coordinates and derived chord/arc measures |
| `C02_C06_COMPUTATIONAL_COST.csv` | wall/CPU/queue-wait/memory estimate per solve |
| `C02_C06_PROVENANCE.csv` | one row per quoted quantity: value, status, source file, SHA-256, field/line basis |
| `C02_C06_PROVENANCE_FILES.csv` | all input files: path, SHA-256, size, role |
| `C02_C06_NOT_AVAILABLE.csv` | explicit NOT AVAILABLE / UNVERIFIED list |
| `THESIS_SECTION_C02_C06.md` | thesis-ready section with tables and labelled figures |
| `figures/*.png` | six matplotlib figures built only from real numbers |
| `build_thesis_pack.py` | the offline builder that produced this pack (reproducible) |
| `PACK_SHA256SUMS.txt` | SHA-256 of every other file in the pack (written after the build) |

## Source hierarchy used for every number

1. **AUTHENTIC_LOCAL_PARSED_DAT / STA / DECK / JSON** — parsed now from the local files in
   `models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/`.
   All 25 local solve evidence files (sta/msg/dat/exec_record/stdout for C02–C06) were re-hashed and
   match the SHA-256 values recorded in the corresponding `C3_PROSP_C0x_SOLVE_RECEIPT.json`
   (`receipt_evidence_hash_verification`, all `match: true`).
2. **RECORDED_RECEIPT / RECORDED_GENERATION_RECORD** — values copied from the recorded JSON receipts
   and generation records (cited by field name in `C02_C06_PROVENANCE.csv`).
3. **DERIVED_LOCAL** — computed in this pack from authentic local data (formula and inputs stated
   row-by-row in the provenance table).
4. **CROSS_CAMPAIGN_CORROBORATION** — only used for the C02 donor-side force and for a corroboration
   table; the historical file is a *separate* campaign record (`rp_history_all_cycles.json`) and is
   never presented as a prospective-cycle measurement.
5. **NOT AVAILABLE / UNVERIFIED** — listed explicitly in `C02_C06_NOT_AVAILABLE.csv` (13 items) and
   repeated in the thesis section.

## Definitions kept separate (do not conflate)

* **LPF** = load proportionality factor of the Riks Step-2 (`.sta` column "TOTAL TIME/LPF" and `.dat`
  "CURRENT LOAD PROPORTIONALITY FACTOR"). **Not** the cumulative Riks arc-length parameter
  (`.dat` "TOTAL ARC LENGTH", equal to the recorded `step_time_LPF`/`step_time_cumulative_RIKS_arc_parameter`
  donor-identity fields).
* **matched-load continuity** = (receiver Step-1-Hold terminal `RF2` at the prescribed hold `u2` − donor
  Step-2 terminal `RF2`) / donor terminal `RF2` × 100 — direct printed points, no interpolation.
* **tip** = recorded `donor_identity.tip` (max-x node with `d≥0.95` in the donor terminal frame, per
  `method_c_all_benchmarks_pc/src/portable_common.py::damage_geometry`); only C06 was re-verified locally.
* **crack arc length** = `portable_common.damage_geometry` bin-centreline distance through the `d≥0.95`
  region (bin width `l0 = 0.285 mm`, `x ≥ a = 10 mm`) — a diagnostic geometric measure, not a fracture
  mechanics arc-length.
* **identities (hashes)** = SHA-256 of deck, receiver mesh, donor terminal state, solve outputs; no UUIDs
  are asserted by this pack.

## Honesty notes

* No value in this pack is extrapolated, interpolated or smoothed. Where an increment series is missing it
  is marked NOT AVAILABLE, not reconstructed.
* `PROSPECTIVE_C07_GENERATION_RECORD.json` uses `hole_center_x_mm = 38.0` in its severance block, while the
  corridor generator defines the central hole at x = 36.5 mm (r = 10 mm). This mismatch is recorded, not resolved
  (NA-12), and is outside the C02–C06 scope.
* Figures are generated from the numbers in the CSVs; every figure carries a status label in the thesis section.
