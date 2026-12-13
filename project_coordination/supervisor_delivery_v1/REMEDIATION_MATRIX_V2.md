# Remediation closure matrix V2 (audit G14–G27)

ZIP: PRV_Adaptive_Remeshing_Supervisor_Review_v2.zip (148 entries)
Evidence cutoff: 2026-12-13. No Abaqus/PBS executed. Nothing sent.
Model used: muse-ember-1.1 (free), id meta/muse-ember-1.1:free.

| ID | Defect | Correction | Verification |
|---|---|---|---|
| G14 | adaptive==conventional deck | Distinct bundled decks + byte-equality guard, fail-closed | Mocked runs: Case_1/3/4 adaptive≠conventional SHA (see below) |
| G15 | wrong conventional generator | Exact executed decks bundled (PK_COST_*_NORMAL.inp ×4) | Hashes in manifest; configs repointed |
| G16 | missing F1852 deps | Bundled f1849+f1852+f1846+stage_n3+stage_m3; sibling imports | Clean-dir import OK + select_driver OK |
| G17 | git ops in orchestrators | Executable copies sanitized (git_disabled); originals in archive_originals/ | No `"git",` exec remains in executable copies; compile OK |
| G18 | Miehe claim wrong | Manual corrected to scalar DEG + positive-trace driver | Technical_Manual.tex + recompiled PDF |
| G19 | Method A unclear | Capability matrix separates Method A (validated historical) vs Method C lanes; distinct decks | Docs |
| G20 | Case3 not like-for-like | Classified contextual, disclosed in VALIDATION_REPORT | Docs |
| G21 | cost provenance | Retained historical ratios labelled reported/cross-platform; discrepancies disclosed | Docs |
| G22 | energy incomplete | Disclosures preserved; CASE3-ENERGY-01 OPEN | Docs |
| G23 | manifest 103/133 | Full coverage 147 payload hashes (+manifest self excluded by design) | Build output |
| G24 | Case3 animation | Improved 2-state frames labelled as such; historical disclosed separately | Docs |
| G25 | manuals short/wrong title-geometry | README fixed (Dr.-Ing., 3×0.10+4×0.05); QUICK_START.pdf + VALIDATION_REPORT.pdf added; manuals recompiled | pdflatex exit 0 |
| G26 | status outdated | Cutoff 2026-12-13 stated; RELEASE8/9 status separated | Docs |
| G27 | parallel/shared | cpus must ==1 enforced (mock test exit 2 with error); sharing flags false + owner-approval note | Runner guard |

Mocked differentiation (mock abaqus.bat, extracted v2 ZIP):
- Case_1 adaptive 6E671AB2… ≠ conventional 7F852D7A…
- Case_3 adaptive E16BEDDE… ≠ conventional 71DC0FA9…
- Case_4 adaptive 1B6F9127… ≠ conventional D4FB9DD0…
(Mock success is NOT a physical simulation claim.)

Remaining limitations: live Abaqus adaptive regeneration not exercised;
Case_2/Case_4 energy CSVs still missing (disclosed); redistribution
permissions unverified; owner approval required before sending.
