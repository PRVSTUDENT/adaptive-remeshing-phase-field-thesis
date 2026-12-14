# Session — Agent 4 Case 3 fixed-mesh reference qualification (read-only, 0 PBS)

- **Agent:** command-code (`muse-ember-1.1`) · **Task:** `METHOD_C_CASE3_REFERENCE_QUALIFICATION_V1`
- **Start HEAD:** `bff8edbfe` · **Master:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` OPEN · **New PBS:** 0
- **Isolation:** new folder `results/validation/case3_reference_qualification/` only; pre-existing dirty coordination files (factorial session) preserved untouched; HOLD_AT_V3, frozen CE8D5EDC, Method A/F1852, thresholds preserved.

## Verdict
**PARTIALLY QUALIFIED** — qualified to u2=0.050 mm only (REF-A 12,110-el vs REF-B 45,009-el agree −0.03% at matched u; peaks 4.333/4.326/MethodC 4.332 kN). Evidence extends to 0.058158 mm (REF-C only). Above that: no fixed accepted path; only Method C severs. REF-D 146,747-el peak +18.5% = mesh-suspect outlier. F1861/1424466 pre-solver SHA-gate abort, excluded, not repeated. RIKS-V1/1428557 arc-collapse stall (3-change bundle — no isolated attribution).

## Deliverables (hashes in review draft)
FIXED_REFERENCE_INVENTORY.json, MATCHED_DISPLACEMENT_COMPARISON.csv, REFERENCE_QUALIFICATION_REPORT.md, REFERENCE_FAILURE_DIAGNOSIS.json, REFERENCE_EXECUTION_PROPOSAL.json (B-mesh single-change RIKS, fresh Decision A required), fig_reference_comparison + fig_crack_path_ligaments (png/pdf), build script. Decisions separated: (A) prep-only datacheck permission requested; (B) scientific acceptance; (C) goal completion — only (A) requested; master OPEN.
Next: independent structured review via guarded bridge; no execution without authenticated Decision A.
