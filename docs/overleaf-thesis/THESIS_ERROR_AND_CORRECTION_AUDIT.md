# Thesis revision audit — preliminary, 16 December 2026

Status: IN PROGRESS. The complete manuscript and scientific evidence audit has not been completed. No revised thesis or scientific acceptance is claimed.

## Baseline and preservation

- Original requested PDF: `main.pdf`, SHA-256 `096BBAA2AD44A5ED6899664643DA2B12DDD9F92B5C728C2F5CCB5349C4BD53CF`; backed up in GitHub branch `backup/thesis-20261216-140941`, commit `fb1373c1a7649d773225084cd268459010bde8f2`. Its Git blob matches the original.
- The backed-up PDF reports 60 pages and creation on 6 December 2026. Several LaTeX chapter files are dated 15 December 2026. A separate baseline build of the present source completed as 69 pages; it is not the revised thesis.
- AGY's concurrent research session and all existing working-tree changes have been preserved. No HPC job was submitted for this task.

## Initial findings requiring full review

| Scope | Observation | Required next action |
|---|---|---|
| Abstract | Current text is dense with campaign-specific numerical details and predates the 16 December investigations. | Rewrite after verification of the full results. |
| Chapters 1–3 | Complete claim, literature, equation and figure audit not yet performed. | Inspect all sources and original literature before revising. |
| Chapter 4 | The current source already includes an outer absolute value in the displayed force criterion; its second criterion is the historical global-maximum screen. | Retain the correct absolute value and distinguish the historical screen from pointwise admissibility. |
| Chapter 4, Cases 1 and 2 | `results/validation/cross_benchmark_resolution_v2/CASE1_RESOLUTION_STATUS.json` and `CASE2_RESOLUTION_STATUS.json` document donor healing and receiver limitations; Case 1 records a welded slit and an offline topology-preserving receiver. | Check primary artifacts and incorporate verified findings with clear limitations. |
| Chapter 4, patch | The registered G0 contract distinguishes reference predictions from native results. A newer native solve record `1429277` reports return code zero, but this alone is not scientific acceptance. | Inspect the independently evaluated result and all acceptance metrics before classifying it. |
| Case 4 | The `CASE4_RESOLUTION_STATUS.json` investigation explicitly concerns a five-hole specimen. | Keep it separate from the canonical seven-hole thesis benchmark. |
| Chapter 5 and 6 | Full consistency review pending. | Update synthesis and outlook after case-by-case verification. |
| Appendix A | Existing examples include a six-CPU run and list higher defaults. | Verify actual command interfaces and distinguish legacy defaults from qualified serial guidance. |
| Appendix B | Full provenance and state-variable audit pending. | Reconcile the original and experimental versions against their actual sources. |
| Layout and references | Baseline source build completes, with overfull and underfull boxes reported. | Audit log, citations and render all revised pages before delivery. |

## Outstanding deliverables

Complete LaTeX revision and compilation; page-by-page visual review; claim-to-evidence matrix; full numerical and missing-evidence inventory; complete chapter-by-chapter correction audit; revision summary. Do not represent this preliminary note or the baseline build as completion.
