# Case 1 guard-corrected continuation preparation (offline; not submitted)

- Resume source: accepted cycle 16 of job 1431540 (`cycle16_att01_h0_r3`), u2 0.006525 mm, RF2 0.70139545 kN, 6,393 elements (3,921 Q4, 2,472 T3, 5,295 nodes).
- New config: `results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v21.json` SHA256 `8FE3F8E645D3E5CF9F1B7490C95EB9C10BCB2DFC6A988F0E14FB4C22A026B052`.
- **Guard correction:** coarse-ahead-only rejection returns to previous accepted donor, keeps advance unchanged, increments enlargement level and retries with enlarged damage-derived path-ahead refinement band/eval radius by 4*l0 per level until guard-zone h<=l0/2; damage-outside-refined retains advance halving. Preserves hold gate ±5%, healing zero, severity 5% peak, snap policy and physics/UEL.
- Offline tests: `test_autonomous_driver_guard_enlarge.py`, `test_autonomous_driver_coverage_guard_and_peak_stop.py`, `test_autonomous_driver_v1.py`, `test_autonomous_driver_step2_subdivision.py`, `test_autonomous_driver_rf_tail_extension.py` all PASS.
- Previews: separate c16 donor mesh-only and inferno d=0–1 damage-only images.
- **No Case 1 continuation submitted or staged**; author visual approval is the next gate.
