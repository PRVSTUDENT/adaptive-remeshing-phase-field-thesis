# Disc4l0 V21 harvest — 23 Dec 2026

| Case | PBS | Status | Acc/Rej cycles | Peak kN | vs Normal | vs Method A | 5% Normal/MethodA | Terminal % peak severed | Healing d/h | Snaps | Elements start->max (incl rej max) | Cost incl rejected (solver s) | Figures/ snapshots |
|---|---|---|---:|---:|---:|---:|:---:|---:|---:|---:|---|---:|---:|
| C1 | 1431138 | COMPLETED_SEVERANCE | 21/0 | 0.75308335 | -5.062% | -4.517% | FAIL/PASS | 0.514% YES | 0/0 | 1 | 4040->15051 (15051) | 7964.269 (7316.239) | 22/21 |
| C2 | 1431139 | FAILED_COARSE_DONOR | 0/0 | 0.0 | None% | None% | FAIL/FAIL | None% NO | 0/0 | 0 | None->None (None) | 266.802 (266.642) | 0/0 |
| C3 | 1431140 | STOPPED_PHYSICAL_SNAP_EVENT | 4/1 | 4.0531747 | -21.065% | -14.195% | FAIL/FAIL | 80.6622% NO | 0/0 | 0 | 5882->9890 (13916) | 4686.906 (3494.869) | 6/5 |
| C4 | 1431141 | STOPPED_PHYSICAL_SNAP_EVENT | 5/1 | 0.72496766 | -2.111% | -0.016% | PASS/PASS | 90.2578% NO | 0/0 | 0 | 11970->14901 (15680) | 9757.957 (9292.470) | 7/6 |

C1 snap exception: cycle21 RF2_HOLD_JUMP -6.2115% outside ±5%, accepted only under documented snap exception (hold-end 0.514% peak <40%, E_FR jump +1.9103% <=10%, falling RF, healing 0, disclosed). C1 peak -5.062% vs Normal FAILS strict Normal 5% criterion by 0.062 pp; -4.517% vs Method A PASSES 5%. Honest note; no wider refinement without owner approval.
C2 1431139 FAILED_COARSE_DONOR (donor rejected, 0 cycles); 40 distorted sliver triangles near notch-tip damage zone; Step-1 failed at inc104 after 10 cutbacks. One fix: constrained Laplacian quality repair of C2 donor (40->0 bad <10deg; 91->5 bad <15; h limits preserved; hole untouched; no wider region); R1 submitted as 1431205 running.
C3 peak -21.065% Normal / -14.195% Method A FAILS both; stopped c5 rejected RF2_HOLD_JUMP -7.1345% at 68.9043% peak (snap exception not eligible); accepted c4 terminal 80.6622% peak; not severed.
C4 peak -2.111% Normal / -0.016% Method A PASSES both; stopped c6 rejected RF2_HOLD_JUMP -7.301% at 69.4815% peak (snap exception not eligible); accepted c5 terminal 90.2578% peak; not severed.
