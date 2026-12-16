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
