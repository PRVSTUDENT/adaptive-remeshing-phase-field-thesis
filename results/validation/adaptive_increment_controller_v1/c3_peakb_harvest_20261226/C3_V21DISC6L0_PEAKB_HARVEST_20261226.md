# Case 3 Variant B (R=6*l0) harvest — job 1431549

- **Final status:** `STOPPED_COVERAGE_GUARD_LIMIT` — `COVERAGE_GUARD_MAX_HALVINGS_8_PRESERVE_FOR_REVIEW`; PBS F, Exit 0, walltime 02:46:43 (10003 s), cput 02:42:50. **Not severed**; thesis Case 3 result not replaced.
- **Accepted cycles:** 1–4; **rejected attempts:** 16 (20 cycle attempts total); cycle 5 stopped at coverage-guard halving limit; heals/snaps absent.
- **Accepted solver-increment peak:** **4.8718279 kN** at u2 **0.067725638 mm**, cycle **3** (`cycle03_att02_h1`, Step 2 increment 6).
- **Accepted endpoint peak:** **4.7555836 kN** at u2 **0.067865326 mm**, cycle **3**.
- **Peak differences:** solver peak vs Variant A 4.5216326: **+7.7449%**; vs ~4.58 target: **+6.3718%**; vs fixed 4.820729: **+1.0600%**; vs previous incremental 4.0531747: **+20.1978%**. Endpoint peak vs target: **+3.8337%**; vs fixed: **-1.3514%**. **Target ~4.58 kN reached by both accepted peaks.**
- **Final accepted c4:** u2 **0.068255951 mm**, RF2 **4.4731033 kN**, **94.0600%** of accepted endpoint peak (summary 94.06%) / **91.8157%** of solver-increment peak; not severed.
- **Guard rejections/halvings by cycle:** cycle 2 = 1 rejection (h0→accepted h1); cycle 3 = 1 rejection (h0→accepted h1); cycle 4 = 5 rejections (h0–h4→accepted h5); cycle 5 = 9 rejections (h0–h8; stopped at h8 limit). Final c5 cause: 2 coarse elements within 4*l0 ahead (max h 0.172644 mm > l0/2) at h3–h8; outside-refined damage 0 at h3+.
- **Accepted outside-refined damage:** 0 nodes / max d 0.0 in all accepted cycles 1–4.
- **Cumulative Step-1 hold/transfer force loss:** net cumulative hold loss **-0.296019 kN** (per-cycle +0.003751, -0.042093, -0.089582, -0.168096 kN); transfer inc1 jumps 0.1759%, -0.0923%, -0.1949%, -0.3720%.
- **Healing/snaps:** d/h healing 0/0 accepted and rejected; snap exception applied 0; no snap accepted.
- **Elements:** donor 6,954; accepted range **7,252–10,755**; peak cycle 3 = **9,185**; final c4 = **10,755** (7,939 Q4, 2,816 T3, 9,565 nodes); rejected c5 mesh 12,806.
- **Cost including rejected work:** solver **5605.330 s** (accepted cycles 639.769 s, donor 1132.639 s, rejected 3832.923 s); preprocessing **4083.091 s**; postprocessing **309.463 s**; total driver cost **9997.994 s** (166.63 min); PBS walltime 10,003 s; rejected share 73.60%.
- **Recommendation:** **continue Variant B from preserved cycle-4 checkpoint to complete fracture** because peak >= ~4.58 kN; cycle-5 coverage-guard blocker (2 coarse elements ahead, max h 0.172644 mm) remains to be resolved/expected before complete fracture.
- **Artifacts:** `C3_V21DISC6L0_PEAKB_RF_u_from_zero_20261226.csv`, `C3_V21DISC6L0_PEAKB_RF_u_from_zero_20261226.png`, `C3_V21DISC6L0_PEAKB_RF_u_OVERLAY_20261226.png`, `C3_V21DISC6L0_PEAKB_cycle03_peak_mesh_only.png`, `C3_V21DISC6L0_PEAKB_cycle03_peak_damage_only.png`, `C3_V21DISC6L0_PEAKB_COMPARISON_20261226.csv` / `.md` / `.json`, `C3_FIXED_BAND8_1431457_RF_u_peak_so_far_20261226.csv`.
