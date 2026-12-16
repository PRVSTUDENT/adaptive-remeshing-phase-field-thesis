# Thesis scientific revision — IN PROGRESS

Evidence cutoff for this draft: source commit `7f5101bd16d4832d3250081d156a179a8cb31f8e`; the subsequent independent review `HND-C22R-G0EXP5R1-20261216-003` was untracked at inspection and SHA-256 `F11479EFD97CDE247249B82875127D64CA9BAB68A3CBA1FCA7BBAA1D7718FDF4`. Research remains active; later evidence has not been incorporated. This is not a completed comprehensive audit.

| Location | Finding and correction in working draft | Evidence and limitations |
|---|---|---|
| Abstract | Rewritten to distinguish historical results, experimental corrections and unfulfilled validation. | Chapter-level claims still require full verification. |
| Introduction | Defined the full objective and distinguished partial achievements. | Proposal and entire introduction still require full original-source review. |
| Theory | Added constrained admissible-set stationarity, interpolation, shear convention and units. | Complete equation-by-equation and implementation comparison remains pending. |
| Method A | Qualified the historical Case 3 boundary-arrival description. | Full audit of benchmark data, figures and original publication remains pending. |
| Method C | Added separate later Case 1 and 2 donor/receiver findings, experimental transfer, separate offline Case 3 results, and G0 patch qualification caveats. Clarified Case 4 mesh reuse and force ratio. | Exact experiment evidence: cross-benchmark Case 1/2 status and forensics JSONs; Case 3 T2 and V3 summaries; seven-hole full-run report; G0 independent review. More source-level and cross-reference checking remains. |
| Discussion and outlook | Added diagnostic synthesis and correction qualification; prioritized validating donor, transfer and subsequent genuine cycles. | Full chapter restructuring and verification remain pending. |
| Appendix A | Replaced the six-CPU example with one CPU and identified historical multicore defaults. | All other commands, paths and state descriptions still require verification. |
| Appendix B | No completed revision. | State layouts, provenance and numerical inventories still require a detailed audit. |

The claim matrix and numerical inventory are initial subsets, not exhaustive inventories. Figures have not been comprehensively audited or regenerated. All retained claims, references and tables require further checking.

## Cross-check of independent reviews, 16 December 2026

- Equation 4.1: review finding is stale for the 81-page input PDF; its absolute value already implements the two-sided force screen. Near-zero conditioning was also already disclosed.
- The displacement-controlled reconstruction equation was ambiguous; free- and constrained-DOF equilibrium and recovered reaction are now explicit in Chapters 2 and 4.
- Numerical damage above one is now called a bound violation. RIKS records are identified as accepted Step-2 increments, not all forward-displacement increments; C06 has a positive reported minimum LPF.
- Case 4 local CSV has 387 rows. 1 - 0.079900395/0.74582511 = 89.28698%, rounded to 89.29%; the eleven cycles comprise C00-C10 and do not imply eleven new meshes. Cost figure caption identifies the three HPC runs.
- C02/C03/C04 energy logs have 484/445/516 rows respectively; no consecutive fracture-energy decrease in those printed records and energy-component sum discrepancy at most 1e-8 kN mm. The five-cycle figure uses the retained CSVs and compares four receiver-hold/terminal total-energy differences (-0.979067%, -0.931358%, -0.874501%, -0.450058%). These do not prove work-energy balance or local irreversibility. Independent full replay remains outstanding.
- Published Pandey and Kumar section 4.3 distinguishes about 86,000 elements for standard PFM (2 mm global) from a proposed PFM beginning with 1.5 mm global mesh. Source: https://www.techscience.com/CMES/v144n3/63944/html . The review's exact 13,785 proposed mesh count was not independently verified from accessible figure data and was not adopted.
- Case 3 mesh display uses the local Cycle 53 deck and node-state data, whereas 26,611 refers to the distinct HPC case; caption corrected. The original source uses element-mean nodal damage for mesh coloring.
- Failed Case 3 C01, C22, and wider-band C28 diagnostics are marked from the per-cycle bundle, at the preceding donor terminal displacement. Full independent raw adaptive-history reconciliation remains outstanding.
- Contours generated through Delaunay interpolation are explicitly identified as element-average visualization; topology-aware treatment near crack flanks and holes remains unverified. C06 nodal percentages are explicitly mesh-density dependent.
- G0 residual and full-run energy failure remain reported-only in the audit; caption now makes their failures prominent. No new numerical replay or validation is claimed.
- Remaining requests: raw adaptive curve reconciliation, topology-aware damage-contour rebuild, full claim and bibliography audit, complete high-resolution per-page inspection, further methodology illustrations and independent review of new figure data. The review does not justify replacing missing evidence with schematic data.

## Independent re-review and third-pass corrections

- Preserved Equation 4.1 unchanged; outer absolute-value gate was already correct.
- Case 3 historical boundary arrival no longer implies validated physical severance. Prospective C02-C06 acceptance is explicitly limited to recorded solver and scalar checks.
- Historical donor displacement near 0.060 mm is distinguished from C02 terminal reaction 3.0287 kN at 0.070009 mm; C06 ends at 0.110010 mm / 1.7557 kN. Case 4 five-cycle historical run is C00-C04, with Cycle 1 mesh reused at C02-C04. Case 2 fixed RIKS reaches low force, but its missing ODB prevents spatial-path verification.
- Direct CSV recalculation (elastic, fracture, total; receiver hold relative to preceding donor terminal): C02-C03 -1.163%, -0.613%, -0.979%; C03-C04 -1.844%, +0.411%, -0.931%; C04-C05 -1.477%, -0.253%, -0.875%; C05-C06 -2.180%, +1.049%, -0.450%. Records are descriptive and not work-energy balance or proof of local irreversibility.
- The Case 1 and Case 2 curves have separate vector figures. Adaptive-curve source reconciliation remains incomplete. G0 plotted residual values are reported audit quantities, not a new independent reproduction.
- Guarded read-only `qstat -xf 1429182.mmaster02`: job C3_B45K_RIKS_SOLVE_V4, state F, PBS Exit_status 247, end 16 December 2026 17:46 cluster time. The scheduler record alone does not establish physical progress or the precise solver cause; no matched-displacement reference qualification is claimed.
- Outstanding: topology-aware contour rebuild, all raw adaptive histories and quantitative claims, bibliography, comprehensive page inspection, independent scientific review and author-completed declaration and AI disclosure. No new Abaqus/PBS jobs were initiated.

## Final verification pass - partial coverage

- Equation 4.1 and previously accepted corrections retained. Printed page 46 now contains the Case 4 subsection; G0 figures 4.23-4.25 precede section 4.5. Lists of figures and tables added with duplex breaks.
- The Gamma-convergence statement is limited to the applicable regularized functional and theorem assumptions. It is not asserted for the hybrid numerical implementation.
- Lane B controller update, gates, conditional refinement and rollback are described as experimental. Independent review HND-C22R-ADAPTINC-R2-20261216-001 rejects the R2 donor as energy-inadmissible and the receiver as unqualified; no successful R1/R2 remeshing is claimed.
- Read-only B45K job 1429182 .dat source SHA-256 `4c65b464335461b038d72408c410f768426f22700e1414c0805366c011a212d4`. The raw file is retained locally outside Git; `figures/case3_b45k_1429182_unqualified.csv` has 1896 printed RP rows and SHA-256 `c6dd7c3fe568abcA99383573f924fdbbfc86fac5a86fd17d740484f06385c7d4`. Last printed Step-2 increment 1834 is u2=0.10781812 mm, RF2=1.5670853 kN; peak printed magnitude is 4.313802 kN at u2=0.055787187 mm. These are unreviewed and excluded from reference comparisons; they do not prove completion or qualification. PBS exit 247 remains a separate scheduler observation.
- Required remaining work: raw adaptive histories against solver records, topology-aware full damage contours, complete claim-to-source and bibliography verification, each-page high-resolution visual inspection, actual donor/receiver and hanging-node figures, and independently reviewed final Lane A/B outcomes. Do not treat the current partial audits as complete. Author must personally complete and verify the declaration and AI disclosure.
- Failed initial build: local MiKTeX lacked `placeins.sty`; removed the dependency and used a LaTeX `clearpage` boundary. The subsequent build completed successfully.

## User-supplied conclusion and reviewed R3 evidence

The conclusion was incorporated with the donor identified specifically as the R3 offline diagnostic. The independently reviewed records support 71 donor advances within the registered thresholds; the refined fixed-load receiver remained inadmissible and no forward continuation was accepted. The preceding R2 donor failed its energy gate. Review `results/validation/adaptive_increment_controller_v1/HND-C22R-ADAPTINC-R3-20261216-001.validated-review.json`, SHA-256 `bf013beabdd81cfe24f01e031f057505513f4fc8b6aa0a9d3e77c3ad3ee8c534`, decision REJECT, inspected source and reported data but did not independently replay the numerical simulation. Native restart parity and a qualified remesh-and-continue cycle remain unestablished. The review also identifies a defective parent-child stiffness attribution; no causal explanation is asserted.
