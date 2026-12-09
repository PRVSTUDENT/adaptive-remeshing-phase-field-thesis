# Independent supervisor-package audit — in progress

Status: **NOT_READY**. The qualification goal remains open. This report is an intermediate artifact, not final acceptance.

## Findings and repairs

- The original adaptive CLI launched a single input deck and never performed the required remeshing cycle. It now fails closed until an actual qualified adapter is available. `src/adaptive_controller.py` provides a sequencing contract tested only with test doubles; it is not an executable scientific implementation.
- The original remesher imported private repository modules. Selected original scientific primitives are bundled in `src/qualified_primitives.py` with source-file SHA-256 provenance. An independent syntax-tree comparison found all five extracted function bodies identical to their source functions. An isolated interpreter executed a synthetic one-element mesh refinement. That check does not qualify a benchmark mesh.
- The history-transfer wrapper referenced a nonexistent function. The corrected wrapper invokes the packaged isoparametric engine and requires explicit donor slit geometry. Same-mesh and synthetic nonmatching constant-field tests pass. These checks do not establish displacement transfer, complete history transfer for real benchmark states, or conservation.
- Environment discovery now distinguishes offline readiness from unverified live solver readiness. A real Abaqus datacheck and compiler/license verification remain necessary.
- All four conventional configuration entries identify the same input as their historical coarse adaptive donor. The packaged normal-deck generator targets different problem families. Cases 1 and 3 remain fail-closed. For Cases 2 and 4, the original staging algorithm reconstructs decks whose SHA-256 values match the files at the historical job paths; the CLI stages those decks with their corresponding verified UEL hashes. Execution has been tested with a subprocess double only.
- Historical source orchestrators retain repository-specific paths and must not be used as standalone production adapters without qualification. Case 1 checks a maximum damage statistic rather than pointwise irreversibility and transfers damage/history without demonstrating displacement transfer in its documented cycle; simple reuse cannot satisfy the requested gates. Some historical source scripts contain automatic Git actions and are not suitable as a release entrypoint.
- The manuals and seven-hole description were updated and rebuilt. Their qualification notices distinguish historical results from this package's execution. Cases 2 and 4 retain explicit missing-energy disclosures.

## Evidence and limits

The isolated Windows package copy passed the existing five tests before repair. The current branch passes 19 tests plus four controller subtests; controller tests use doubles, not Abaqus. Four-case archived-reference visualization was observed previously; this does not establish a live solve. The machine-readable four-case matrix marks untested requirements explicitly. Linux standalone testing, a clean installation, actual benchmark adapters, scientific case validation, new-result visualization, licensed compilation, HPC execution, and complete four-case adaptive cycles remain open.

No package-qualification PBS jobs have been submitted (task budget: zero of one consumed). No final archive or supervisor delivery has been created.

## Independent-review routing

The canonical bridge policy identifies the separate `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` campaign. A read-only validation of this task's actual `SUPERVISOR_PACKAGE_FINAL_QUALIFICATION_V1` / `SOFTWARE_QUALIFICATION` contract returned `BRIDGE_RESEARCH_SCOPE_CONFLICT`. The canonical policy and existing campaign transaction were not modified. A separate policy-compatible lane must be reconciled with the current transaction owner before publishing a review request; no handoff has been sent.

## Reference reconstruction evidence

The original `stage_normal_baseline_riks.py` transformation was applied to the preserved area-refined sources. Case 2 output SHA-256 `33DCA910A8EADE694F7E8D46A13D7078F9C73161B81E4747500151D6A5C46E74` matches the cluster input for job `1425704`; its UEL is `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`. Case 4 output SHA-256 `1901818CCEFA2171CDD797D0AF395E3AF1AA849F6D2EA0F524EDAF4000B9E18B` matches the cluster input for job `1425705`; its capacity UEL is `D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114`. These are historical source and solver records, not newly executed standalone results.
