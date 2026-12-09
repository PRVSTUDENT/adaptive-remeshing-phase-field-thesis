# Independent supervisor-package audit — in progress

Status: **NOT_READY**. The qualification goal remains open. This report is an intermediate artifact, not final acceptance.

## Findings and repairs

- The original adaptive CLI launched a single input deck and never performed the required remeshing cycle. It now fails closed until an actual qualified adapter is available. `src/adaptive_controller.py` provides a sequencing contract tested only with test doubles; it is not an executable scientific implementation.
- The original remesher imported private repository modules. Selected original scientific primitives are bundled in `src/qualified_primitives.py` with source-file SHA-256 provenance. An independent syntax-tree comparison found all five extracted function bodies identical to their source functions. An isolated interpreter executed a synthetic one-element mesh refinement. That check does not qualify a benchmark mesh.
- The history-transfer wrapper referenced a nonexistent function. The corrected wrapper invokes the packaged isoparametric engine and requires explicit donor slit geometry. Same-mesh and synthetic nonmatching constant-field tests pass. These checks do not establish displacement transfer, complete history transfer for real benchmark states, or conservation.
- Environment discovery now distinguishes offline readiness from unverified live solver readiness. A real Abaqus datacheck and compiler/license verification remain necessary.
- All four conventional configuration entries identify the same input as their historical coarse adaptive donor. The packaged normal-deck generator targets different problem families. All four are now configured with hash-matched historical inputs and matching UELs; Cases 2 and 4 use byte-identical reconstructions and Cases 1 and 3 use hash-matched recovered inputs. Case 3 is the narrow-band 1425269 reference, not the full-area 1425066 result. Execution has been tested with a subprocess double only.
- Historical source orchestrators retain repository-specific paths and must not be used as standalone production adapters without qualification. Case 1 checks a maximum damage statistic rather than pointwise irreversibility and transfers damage/history without demonstrating displacement transfer in its documented cycle; simple reuse cannot satisfy the requested gates. Some historical source scripts contain automatic Git actions and are not suitable as a release entrypoint.
- The manuals and seven-hole description were updated and rebuilt. Their qualification notices distinguish historical results from this package's execution. Cases 2 and 4 retain explicit missing-energy disclosures.

## Evidence and limits

The isolated Windows package copy passed the existing five tests before repair. The current branch passes 19 tests plus four controller subtests; controller tests use doubles, not Abaqus. Four-case archived-reference visualization was observed previously; this does not establish a live solve. The machine-readable four-case matrix marks untested requirements explicitly. Linux standalone testing, a clean installation, actual benchmark adapters, scientific case validation, new-result visualization, licensed compilation, HPC execution, and complete four-case adaptive cycles remain open.

No package-qualification PBS jobs have been submitted (task budget: zero of one consumed). No final archive or supervisor delivery has been created.

## Independent-review routing

The canonical bridge policy identifies the separate `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` campaign. A read-only validation of this task's actual `SUPERVISOR_PACKAGE_FINAL_QUALIFICATION_V1` / `SOFTWARE_QUALIFICATION` contract returned `BRIDGE_RESEARCH_SCOPE_CONFLICT`. The canonical policy and existing campaign transaction were not modified. A separate policy-compatible lane must be reconciled with the current transaction owner before publishing a review request; no handoff has been sent.

## Reference reconstruction evidence

The original `stage_normal_baseline_riks.py` transformation was applied to the preserved area-refined sources. Case 2 output SHA-256 `33DCA910A8EADE694F7E8D46A13D7078F9C73161B81E4747500151D6A5C46E74` matches the cluster input for job `1425704`; its UEL is `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`. Case 4 output SHA-256 `1901818CCEFA2171CDD797D0AF395E3AF1AA849F6D2EA0F524EDAF4000B9E18B` matches the cluster input for job `1425705`; its capacity UEL is `D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114`. These are historical source and solver records, not newly executed standalone results.

Case 1 input SHA-256 `7F852D7A7E6A1568E0FD7015C2196BBEADC0CD6658255FC12DD7912AB4382F0F` matches the cluster input for 1425082; Case 3 narrow-band input SHA-256 `39A34B8F3C67D3FB8ECB25C1A2D39DD55F220806F7FECB7D025925096C8576CD` matches job 1425269. Both pair with the historical `CE8D5EDC...` UEL.

## Case 3 offline donor-to-receiver reproduction

The packaged remesher now includes the causal halo implementation used in the recorded `1426939 -> 1427007` preparation. Its numerical function syntax trees match the source after normalizing the standalone imports. The hash-verified donor produced 10,643 -> 12,208 physical elements, with identical node IDs and connectivity to the archived receiver. Maximum coordinate difference was `1.42e-14 mm`; quantized fingerprints differ at a rounding boundary. Mapped displacement, damage and lower-bound arrays matched exactly. All 39,991 GP history values matched within `1.41e-18`; 2,859 GP evaluations were outside the donor GP rectangle and zero were labeled exceptional by the engine. See `SUPERVISOR_PACKAGE_CASE3_MAPPING_AUDIT.json` and `tools/audit_case3_mapping.py`. This is a fixed historical offline reproduction, not a new Hold, energy or propagation test.

A separate synthetic disjoint-triangle test exposed that the preserved GP engine returns a successful extrapolated history even when the receiver triangle is wholly outside the donor domain and reports zero exceptional mappings. The initial failure is preserved in the audit history. The portable API now invokes the Package 297 R2 fail-closed wrapper; the same disjoint case and missing donor history are rejected. The corrected wrapper also reproduced all 39,991 historical Case 3 history values to 1.41e-18 with zero reported fallbacks. This remains an offline check; direct calls to the raw engine bypass the guard, and independent review and four-case live qualification remain open.

## Integrated receiver preparation

`src/receiver_transfer.py` combines the recorded conformal remesher and the fail-closed history wrapper. With the authentic Case 3 donor and explicit recorded parameters, its output matched receiver node IDs, element connectivity, displacement, damage, lower bound and all 39,991 GP history values; maximum coordinate serialization difference was `1.42e-14 mm`. See `SUPERVISOR_PACKAGE_CASE3_RECEIVER_AUDIT.json`. The result explicitly remains `PREPARED_NOT_SCIENTIFICALLY_ACCEPTED`: multiplier and other internal-state transfer, donor provenance binding, mesh and boundary acceptance, common-point no-healing, energy, deck, Hold, and Advance require further work and review. No live solver or new PBS job was run.

## Case 3 receiver-deck serializer

The recorded Package 312 serializer and its topology, bounds and shape-function dependencies were ported with source hashes and syntax-tree comparisons. The guarded Case 3 candidate interface requires explicit states, boundary sets, coupling equations and the recorded incremental UEL hash. With archived receiver mesh and state data, it reproduced the historical `1427007` input byte for byte (SHA-256 `6E241C5D7BFD7DDC265FBFB63DE752C43F21381B273EAC2B822D4787AE05F74C`). See `SUPERVISOR_PACKAGE_CASE3_DECK_AUDIT.json` and `tools/audit_case3_deck.py`. This offline serialization parity does not verify how a new state was generated, mapping energy, common-point irreversibility, datacheck, Hold or Advance; the candidate remains unaccepted.

## Integrated Case 3 checkpoint-to-deck reproduction

`src/case3_donor.py` checks explicit expected donor hashes, cutoff, array shapes, node identities and GP coverage; this is artifact integrity, not independent scientific acceptance. `src/case3_preparation.py` connects that loader to the recorded remeshing, guarded history transfer and candidate writer, requiring the recorded Case 3 multiplier-reset policy explicitly. From the historical donor at step 2 increment 400, an isolated package copy regenerated the archived receiver deck byte for byte: SHA-256 `6E241C5D7BFD7DDC265FBFB63DE752C43F21381B273EAC2B822D4787AE05F74C`, 10,643 to 12,208 physical elements, 39,991 GP values with 100 percent recorded coverage and zero fallbacks. See `SUPERVISOR_PACKAGE_CASE3_INTEGRATED_AUDIT.json`. It remains `CANDIDATE_NOT_SCIENTIFICALLY_ACCEPTED`; independent donor acceptance, post-Hold no-healing, mapping-energy interpretation, datacheck, Hold, and Advance remain open. No Abaqus or PBS execution occurred.

## Sampled pre-Hold no-healing check

The recorded Stage L point-evaluation and sampled irreversibility functions were ported without numerical changes. The standalone wrapper additionally rejects incomplete sample coverage or nonfinite inputs. In an isolated package copy, the historical Case 3 checkpoint-to-deck reproduction sampled donor nodes, receiver nodes, receiver GPs and wake interior points: minimum receiver lower-bound minus donor damage was `-1.04183883742337e-11`, with zero violations below `-1e-7` and no out-of-domain samples. See `SUPERVISOR_PACKAGE_CASE3_SAMPLED_PREPARATION_AUDIT.json`. This sampled pre-Hold result is not proof over the continuous domain and does not establish post-Hold irreversibility, energy continuity or solver acceptance.

## Case 3 mapping-energy measurement

The recorded U5 and energy-assembly functions were ported without numerical changes and integrated into provisional preparation. On the archived donor, the isolated package measured donor total `0.08408741094272551 kN mm` and mapped total `0.08410627212506903 kN mm`, a `+0.02243044723587828%` difference. All compared values match the hash-identified historical preparation audit exactly; see `SUPERVISOR_PACKAGE_CASE3_ENERGY_COMPARISON.json`. This is a measurement and reproduction, not a new threshold or acceptance; `CASE3-ENERGY-01` remains open and no external work, Hold, or Advance was revalidated.
