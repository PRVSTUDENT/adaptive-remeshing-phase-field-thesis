# Session report — operation 012 minimal physical readiness (claude)

Date: 2026-12-11 (~18:0x UTC+01:00). Master goal OPEN. Authorized by
`HND-METHODC-CASE3-NATIVE-CONTAINMENT-RESULT-20261211-001` (APPROVE /
`ACCEPT_VERIFIED_SYNTHETIC_PROGRESS_AND_PRIORITIZE_MINIMAL_PHYSICAL_EXECUTION_READINESS`).

## F02B — RESOLVED (creation-time containment)
The helper now launches the child with `CreateProcess` + `CREATE_SUSPENDED`, assigns the suspended
process to the kill-on-close Job Object, then calls `ResumeThread`. No executable code runs before
containment is established, eliminating the startup race. I/O capture is preserved via
`AnonymousPipeServerStream` (corrected pipe directions). The abrupt-parent suite still passes (child
and descendant terminate within 15 s of wrapper-parent kill), and a focused helper regression
confirms stdout/stderr/exit/timeout and containment-basic behavior.

## F01 / F03 / F02A — unchanged and re-verified
The 28-check wrapper suite passes. The Job Object continues to use the extended-limit structure
(information class 9) with the flag at `BasicLimitInformation.LimitFlags`.

## Authorization-record reconciliation
Recorded that the prior review `HND-METHODC-CASE3-WRAPPER-CONTAINMENT-RESULT-20261211-001` carried an
incorrect `canonical_policy_sha256`. The correct policy hash is
`D7276CA4505C1347E813CBBA62E1716A8562E84449043917B7A03A5ADEEB5C80`. Historical evidence preserved
unchanged; the discrepancy is recorded, not retroactively authenticated.

## Test results
- suite_1 `test_mode1_local_stageab.ps1`: **PASS — 28 checks**, exit 0.
- suite_2 `test_mode1_abrupt_parent_containment.ps1`: **PASS**.
- suite_3 `test_mode1_bounded_process_helper.ps1`: **PASS**.

## Source identities (post-correction)
- `scripts/validation/Invoke-BoundedAgyProcess.ps1` — `cf7978b3cc3111734b132a202548faa1c412c84fa7c55c0b5098f56ab3a28876`
- `scripts/validation/Invoke-Mode1LocalStageAB.ps1` — `466e2fa1c5f57f2df6f75fa1679f93ee4a0135000f212a2b07216b98261f88cf`
- `tests/unit/test_mode1_local_stageab.ps1` — `004077013799da182df2272937158810f3d1d1336c6b3bb69963088c785ede3e`
- `tests/unit/test_mode1_abrupt_parent_containment.ps1` — `e5baaebc98c47805c3361e0ff5660861f8d46881f4f3321abb9cafe99971d6bf`
- `tests/unit/test_mode1_bounded_process_helper.ps1` — `e028b2632492b0f15d6704fadeeb6a5c5992ec10bb314ac8c56c16b452985b4f`

Protected numerical solver / frozen UEL / immutable inputs / thresholds unchanged. HPC sentinel
active; cumulative PBS 138/142; zero physical/Abaqus/PBS.

## Next
Submit the exact physical Stage A/B release request (release manifest prepared) for independent
authorization against numerical commit `97f8c363f` and the immutable increment-15 donor.
