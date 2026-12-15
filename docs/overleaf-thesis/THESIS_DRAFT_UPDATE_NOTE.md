# Thesis draft update note — Method C Case 3 prospective C02–C06 evidence

Operation: offline integration of the authenticated prospective Method C Case 3 evidence pack
(`results/validation/case3_orchestration/thesis_c02_c06_pack/`, `C02_C06_THESIS_READY_EVIDENCE_PACK_V1`,
generated 2026-12-15T12:50:09Z) into the December 17, 2026 thesis draft.

Constraints observed: offline only; no PBS, SSH, solver run, HPC/controller change, PAD/bridge interaction or
threshold change; no research-evidence files modified; no git commit (coordinator commits). All edits are under
`docs/overleaf-thesis/`.

## Changed files and line counts

| File | Before (lines) | After (lines) | Change |
|---|---:|---:|---|
| `docs/overleaf-thesis/method-c.tex` | 340 | 457 | Added Section 4.4.3 (prospective C02–C06), 2 tables, 4 figures, displacement/disclosure text; cross-references in Section 4.1 and 4.6 |
| `docs/overleaf-thesis/discussion.tex` | 72 | 74 | Added synthesis paragraph on C02–C06; updated Case 3 row of Table 5.1 |
| `docs/overleaf-thesis/summary.tex` | 35 | 38 | Added "Prospective Case 3 chain (C02–C06)" paragraph; added limitation (vi) and changed "Five" to "Six" |
| `docs/overleaf-thesis/abstract.tex` | 8 | 8 | Appended two-sentence C02–C06 partial-demonstration statement to the existing abstract paragraph |
| `docs/overleaf-thesis/THESIS_DRAFT_UPDATE_NOTE.md` | — | new | This change record |
| `docs/overleaf-thesis/figures/fig_ch4_case3_c02c06_rf.png` | — | new | Byte-identical copy of pack `figures/fig01_force_displacement_C02_C06.png` (SHA-256 `58f5abfc72cc1e28af2195299f30a92f96a942b11ef280e76a68b3242b75dee7`) |
| `docs/overleaf-thesis/figures/fig_ch4_case3_c02c06_mesh.png` | — | new | Byte-identical copy of pack `figures/fig03_mesh_evolution.png` (SHA-256 `21b80b0f6dd15ebe06d87982f33ad6877297bb7c0124f32506d1aa713993da92`) |
| `docs/overleaf-thesis/figures/fig_ch4_case3_c02c06_energy.png` | — | new | Byte-identical copy of pack `figures/fig04_energy_balance_C05_C06.png` (SHA-256 `d315ca01e84f4c0c9b884e33350e74d01e6a4d78fd1990ced7a1952bf234de3f`) |
| `docs/overleaf-thesis/figures/fig_ch4_case3_c06_damage_hist.png` | — | new | Byte-identical copy of pack `figures/fig05_C06_terminal_damage_histogram.png` (SHA-256 `ea21fa51986c030c57234bd3f40bcf50392a3166deed6161334c9c13161bb6a1`) |

Not changed: `appendix.tex`, `method-a.tex`, `theory.tex`, `introduction.tex`, `literature.bib`, `main.tex`,
`preambel.tex`, `newcommands.tex`, committed build outputs (`main.aux`, `main.bbl`, `main.log`, `main.pdf`,
`main.toc`), and all files in `results/validation/case3_orchestration/thesis_c02_c06_pack/`.

## What was added

### `method-c.tex`
- New subsection `4.4.3 Case 3: prospective incremental transitions C02--C06` (`\label{sec:MethodC-Case3-Prospective}`),
  inserted after subsection 4.4.2 and before Case 4 (now 4.4.4):
  - Acceptance context: PBS jobs `1428628`, `1428658`, `1428684`, `1428697`, `1428721`; datachecks
    `1428624`, `1428637`, `1428677`, `1428696`, `1428704` (0 errors); Abaqus `THE ANALYSIS HAS COMPLETED SUCCESSFULLY`;
    classification `COMPLETED_WITH_QUALIFIED_ADVANCEMENT`; explicitly separated from the earlier 60-cycle run
    `1425070`; start at historical Cycle-1 state `u2 = 0.060010 mm`, end at `u2 = 0.11001029 mm`; no severance/complete fracture.
  - Evidence-basis paragraph naming the pack and the 25 re-hashed local solve-evidence files.
  - Table `tab:ch4-c02c06-response`: receiver-mesh class, physical elements, accepted Step-2 increments
    (cutbacks), hold→terminal `u2` and `|RF2|`, matched-load continuity `%`, terminal tips.
  - Equation `eq:ch4-c02c06-continuity`: near-matched force-comparison definition; max `|Δu2| = 4.00e-5 mm`;
    C03–C06 deviations `-1.149`, `-1.831`, `-1.473`, `-2.141 %`; C02 `-0.314 %` explicitly labelled
    cross-campaign corroboration only (NA-06); scalar screen ≠ full-field equivalence.
  - Figure `fig:ch4-c02c06-rf` (force–displacement, all 1,897 accepted Step-2 rows + 5 hold rows).
  - Mesh paragraph + Figure `fig:ch4-c02c06-mesh`: counts/quad/tri/nodes; C02–C04 `HISTORICAL_RECEIVER_REUSE`,
    C05–C06 `FRESH_DONOR_DRIVEN_RECEIVER`; 66.6 % element-count reduction vs 45,009-element one-shot mesh
    qualified as element count only (no accuracy/speedup before B45K).
  - Energy paragraph + Figure `fig:ch4-c02c06-energy`: C05/C06 values, C06-vs-C05 deltas `-2.18 % / +1.05 % / -0.45 %`;
    C02–C04 rows and C05 continuity NOT AVAILABLE (NA-04/NA-05).
  - Damage/crack-front paragraph + Figure `fig:ch4-c06-damage-hist`: only C06 terminal extract available
    (`max d = 1.0`, mean `0.1567`, `d ≥ 0.5`: 1,716 nodes / 11.38 %, `d ≥ 0.95`: 558 nodes / 3.70 %);
    C04–C06 tips as recorded; tip definition (max-x physical node with `d ≥ 0.95`, C06 re-verified to `< 4e-8 mm`);
    chords 16.245/19.994/22.625 mm; 22.89 mm damaged-extent centreline length explicitly diagnostic only.
  - Cost paragraph + Table `tab:ch4-c02c06-cost`: solver-only execution walltimes, Abaqus wallclock/CPU,
    per-increment values, minimum-memory estimates; totals 1,897 increments, 158 cutbacks, 7,024.32 s
    (~1 h 57 min), 6,886 s CPU; explicit exclusion of remeshing, transfer, datachecks, queue delays,
    qualification and preparation; PBS accounting only for C03 (NA-07/NA-08).
  - Cross-campaign corroboration paragraph: historical cycles 2–4 match prospective C02–C04 to ≤3e-7 kN /
    ≤3e-9 mm; historical cycles 5–6 differ at C05/C06 (reported, not interpreted).
  - Limitations/disclosure list: C07 failure (registered 1e-7 common-coordinate damage audit: min Δd = -0.0815
    donor phase nodes / 5,257 violations; -0.0402 receiver quad Gauss points / 21,616 violations; receiver nodes
    pass -1.2e-10; element mean -0.11998 informational; element 16256 history defect 0.0 → 84.183140 MPa;
    values from ORCH50 review, reported-only), missing fields/tips/geometry inconsistency, missing energy/history
    and generator identity, no complete fracture and no converged B45K reference.
- Section 4.1: one paragraph pointing to the prospective subsection and stating historical-reuse vs fresh-mesh
  distinction, lack of complete fracture, and rejected C07 transfer.
- Section 4.6: new item 5 restating the partial C02–C06 demonstration and C07 exclusion; "Four specific boundaries"
  changed to "Five specific boundaries".

### `discussion.tex`
- New paragraph in Section 5.1 summarising the partial C02–C06 demonstration, its three qualifications and the
  element-count/walltime caveats.
- Table `tab:ch5-synthesis`, Case 3 row: added prospective C02–C06 partial status and C07 transfer rejection.

### `summary.tex`
- New paragraph `Prospective Case 3 chain (C02–C06)` after the four key findings.
- Principal limitations: added item (vi) and changed "Five concrete boundaries" to "Six concrete boundaries".

### `abstract.tex`
- Appended a concise statement of the C02–C06 partial demonstration, historical-vs-fresh mesh distinction,
  C07 audit failure, missing evidence, and the element-count/walltime qualifications.

## Claim-source mapping

| Claim(s) in thesis | Source |
|---|---|
| Job IDs, acceptance dates, datachecks, completion verdict, classification, accepted increments, cutbacks, hold/terminal `u2` and `RF2`, terminal LPF | Pack `C02_C06_CYCLE_SUMMARY.csv`, `C02_C06_FORCE_DISPLACEMENT.csv`; `THESIS_SECTION_C02_C06.md` §§1–2; `C02_C06_PROVENANCE.csv` Q001–Q065 |
| Receiver classes (C02–C04 historical reuse; C05–C06 fresh donor-driven) | `C02_C06_MESH_EVOLUTION.csv`; `C02_C06_CYCLE_SUMMARY.csv` `receiver_class`; `THESIS_SECTION_C02_C06.md` §4; `C02_C06_PROVENANCE.csv` Q085/Q092/Q099/Q106/Q116; ORCH50-THESIS-02 |
| Matched-load continuity definition and C03–C06 deviations; C02 cross-campaign -0.314 % | `C02_C06_MATCHED_LOAD_CONTINUITY.csv`; `THESIS_SECTION_C02_C06.md` §3; NA-06; Q123–Q131/Q153 |
| Mesh counts, quad/tri split, physical nodes | `C02_C06_MESH_EVOLUTION.csv`; `C02_C06_CYCLE_SUMMARY.csv`; `THESIS_SECTION_C02_C06.md` §4 |
| UEL energy values and C06-vs-C05 energy continuity | `C02_C06_UEL_ENERGY_BALANCE.csv`; `C02_C06_ENERGY_CONTINUITY.csv`; `THESIS_SECTION_C02_C06.md` §6; Q066–Q079, Q140–Q142; NA-04/NA-05 |
| C06 terminal damage statistics | `THESIS_SECTION_C02_C06.md` §5; C06 terminal-state extract (`C3_PROSP_C06.odb` Step-2-Advance frame 54); Q132–Q135; NA-01/NA-02 |
| C04–C06 crack tips, chords, increments, tip definition, 22.89 mm diagnostic | `C02_C06_CRACK_FRONT.csv`; `THESIS_SECTION_C02_C06.md` §5; Q136–Q139; NA-03; pack `README.md` definitions |
| Computational cost per cycle and totals (1,897 increments; 7,024.32 s; 6,886 s CPU; 158 cutbacks; queue wait; memory estimates) | `C02_C06_COMPUTATIONAL_COST.csv`; `THESIS_SECTION_C02_C06.md` §8; ORCH50 `thesis_ready_numerical_evidence.derived_summary`; NA-07/NA-08 |
| 66.6 % element reduction vs 45,009 elements and qualification | ORCH50 `derived_summary.C06_terminal_mesh_reduction_relative_to_45009_elements_percent_approx`; 45,009-element one-shot Case 3 mesh in `discussion.tex`; ORCH50-THESIS-02/03 |
| Cross-campaign corroboration (historical cycles 2–4 match; cycles 5–6 differ) | `THESIS_SECTION_C02_C06.md` §7; `C02_C06_CRACK_FRONT.csv`; Q153 |
| C07 transfer failure numbers (min Δd -0.0815/5,257; -0.0402/21,616; -1.2e-10; -0.11998; element 16256 0.0→84.183140 MPa) | ORCH50 review `HND-C22R-ORCH50-20261215-001` findings ORCH50-C07-01/C07-02 (reported-only; not in the C02–C06 pack) |
| Missing-evidence list (NA-01..NA-13) | Pack `C02_C06_NOT_AVAILABLE.csv`; `THESIS_SECTION_C02_C06.md` §9 |
| "Partial demonstration, not all acceptance criteria met" | ORCH50-THESIS-02/03; `THESIS_SECTION_C02_C06.md` §9 (NA-10, NA-13) |

No numbers were extrapolated, interpolated or invented. The only derived arithmetic used in prose is the
66.6 % element reduction (15,034 vs 45,009 elements) supplied by the ORCH50 derived summary, and the 1 h 57 min
conversion of 7,024.32 s.

## Compile outcome

MiKTeX (`pdflatex`, `bibtex`) is available locally. A scratch build copy was made under the session scratchpad
(`.../scratchpad/thesis_build/overleaf-thesis/`) and built there without overwriting the committed build outputs in
`docs/overleaf-thesis/`.

- `pdflatex` (pass 1): exit 0
- `bibtex main`: exit 0
- `pdflatex` (passes 2 and 3): exit 0, exit 0
- Output: `main.pdf` 68 pages (committed pre-update `main.pdf`/`main.log`: 60 pages)
- No undefined references or citations in `main.log`.
- New subsection occupies pp. 31–38 (`4.4.3`), Case 4 begins p. 39.
- Residual overfull boxes in the new content are minor (≤1.4 pt, mostly table-header/cell breaks); other
  overfull warnings in the log are pre-existing in earlier chapters/appendix.

## Open issues / limitations disclosed in the thesis

- C07 physical release rejected after the registered 1e-7 common-coordinate damage audit (values from ORCH50
  review, reported-only).
- No complete fracture: sequence stops at C06 (`u2 = 0.11001029 mm`); no crack severance.
- No converged matched-displacement B45K reference yet (NA-13); therefore no accuracy or speedup inference from
  the element-count reduction.
- No local ODB damage fields for C02–C05 and no per-increment damage series (NA-01/NA-02).
- C02/C03 terminal tips absent (NA-03); C02–C04 energy rows and C05 energy continuity absent (NA-04/NA-05).
- C02 matched-load donor is cross-campaign historical only (NA-06).
- Memory is Abaqus minimum-memory estimate, not RSS; PBS `resources_used` only for C03 (NA-07/NA-08).
- Transferred GP history classified as trial proxy (NA-09); fresh-mesh generator identity not available locally (NA-11);
  C07 severance-reference hole-centre inconsistency 38.0 vs 36.5 mm (NA-12).
- C02–C04 reused historical HPC receiver meshes; only C05–C06 are freshly generated donor-driven receiver meshes.
- Cost figures are solver-only execution walltimes; complete adaptive workflow cost (remeshing, transfer,
  datachecks, queue delays, qualification/preparation) is excluded.
- `appendix.tex` was not modified; C02–C06 job IDs are therefore not added to the appendix run-inventory table
  (possible follow-up if the coordinator wants them indexed there).
