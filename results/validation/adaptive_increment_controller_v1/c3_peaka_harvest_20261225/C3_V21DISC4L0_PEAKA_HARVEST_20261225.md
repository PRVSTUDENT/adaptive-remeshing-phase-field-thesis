# Case 3 Variant A (R=4*l0) peak harvest — job 1431539 (stopped)

- Job: `PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_PEAKA_MQ64` (`1431539.mmaster02`), queue mediumq, exec host mnode042/0; stopped by author-authorized `qdel 1431539.mmaster02`; final PBS state F (Exit_status 271), walltime 02:30:17, cput 02:26:33; active queue verified without 1431539.
- Accepted cycles: 1–5; rejected coverage-guard attempts: 14; interval halvings: 14 (by cycle: c2=2, c3=3, c4=2, c5=2, c6=4); current cycle 6 was at attempt 6/h5 when stopped.
- Accepted solver-increment peak: **4.5216326 kN** at cycle 4, u2 = **0.063174048 mm** (Step 2 inc 4); accepted endpoint peak 4.4663239 kN at u2 0.063177826 mm.
- Fixed peak-so-far: 4.820729 kN → difference **-6.204%**; previous incremental peak 4.0531747 kN → **+11.558%**; target ~4.58 kN → **-1.274% (not reached)**.
- Cumulative accepted Step-1 hold loss: **-0.306563 kN** (-6.780% of accepted peak); latest accepted c5 hold jump −2.7267%.
- Healing: d/h = 0/0; snaps applied: 0; holes untouched: yes.
- Elements: donor 5,600; accepted range 5,899–8,520 (peak cycle 4: 7,413; final accepted c5: 8,520); completed attempts up to 9,573.
- Cost: all 19 cycle attempts total cycle 7824.5 s (preprocess 4063.3 s, Abaqus solve 3555.2 s, postprocess 205.9 s); accepted portion 1787.7 s; rejected portion 6036.8 s; donor 954.3 s; PBS walltime 02:30:17, cput 02:26:33.
- RF-u from (0,0): `C3_V21DISC4L0_PEAKA_RF_u_from_zero_20261225.csv` and curve image `C3_V21DISC4L0_PEAKA_RF_u_from_zero_20261225.png`; comparison table `C3_V21DISC4L0_PEAKA_COMPARISON_20261225.csv`/`C3_V21DISC4L0_PEAKA_COMPARISON_20261225.md`; separate peak mesh-only `C3_V21DISC4L0_PEAKA_cycle04_peak_mesh_only.png` and damage-only `C3_V21DISC4L0_PEAKA_cycle04_peak_damage_only.png` (inferno d=0–1, label `Phase-field damage, d`).
- Thesis Case 3 result not replaced.
