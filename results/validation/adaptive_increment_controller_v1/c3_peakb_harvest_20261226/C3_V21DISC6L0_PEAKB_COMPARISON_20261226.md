# Case 3 Variant B (R=6*l0) peak comparison — job 1431549

| Reference / variant | Peak RF2 (kN) | Peak u2 (mm) | vs fixed 4.820729 | vs Variant A 4.5216326 | vs prev. incremental 4.0531747 | vs ~4.58 target |
|---|---:|---:|---:|---:|---:|---:|
| Fixed BAND8 peak-so-far 1431457 | 4.8207290 | 0.070551510 | +0.0000% | +6.6148% | +18.9371% | +5.2561% |
| Previous thesis incremental R5 1431436 | 4.0531747 | 0.055365330 | -15.9220% | -10.3604% | +0.0000% | -11.5027% |
| Variant A R=4*l0 solver-increment peak 1431539 | 4.5216326 | 0.063174048 | -6.2044% | +0.0000% | +11.5578% | -1.2744% |
| Variant A R=4*l0 accepted endpoint peak 1431539 | 4.4663239 | 0.063177826 | -7.3517% | -1.2232% | +10.1932% | -2.4820% |
| Variant B R=6*l0 solver-increment peak 1431549 | 4.8718279 | 0.067725638 | +1.0600% | +7.7449% | +20.1978% | +6.3718% |
| Variant B R=6*l0 accepted endpoint peak 1431549 | 4.7555836 | 0.067865326 | -1.3514% | +5.1740% | +17.3298% | +3.8337% |

- Variant B solver-increment peak 4.8718279 kN at u2 0.067725638 mm (cycle 3, Step 2 increment 6).
- Variant B accepted endpoint peak 4.7555836 kN at u2 0.067865326 mm (cycle 3 endpoint).
- Both peaks exceed the ~4.58 kN continuation target; Variant B is above Variant A and previous incremental peak and above fixed peak-so-far at solver-increment level.
- Recommendation: peak >= ~4.58 kN, so continue Variant B from preserved cycle-4 checkpoint to complete fracture; note cycle 5 stopped with 2 coarse elements ahead within 4*l0 (max h 0.172644 mm) even at h8, so continuation must address/expect that coverage-guard blocker.
- Thesis Case 3 result is not replaced.
