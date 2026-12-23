# C3 V21DISC4L0 R1 harvest — 1431213

- Status: **STOPPED_PHYSICAL_SNAP_EVENT** Exit0 mediumq wall 00:55:24 cput 00:54:18; term `GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW`
- Total accepted/rejected: **4/4** (cycle5 h0-h3 all rejected)
  - cycle05_att01_h0: h0, advance 0.00625 mm, target 0.07411532600000001 mm, hold jump **-7.1345%**, RF2 2.7928111 kN = 68.9043% peak, reject `RF2_HOLD_JUMP_-7.1345PCT_OUTSIDE_PM5PCT`
  - cycle05_att02_h1: h1, advance 0.003125 mm, target 0.070990326 mm, hold jump **-7.1345%**, RF2 2.7268337 kN = 67.2765% peak, reject `RF2_HOLD_JUMP_-7.1345PCT_OUTSIDE_PM5PCT`
  - cycle05_att03_h2: h2, advance 0.0015625 mm, target 0.069427826 mm, hold jump **-7.1345%**, RF2 2.6809094 kN = 66.1434% peak, reject `RF2_HOLD_JUMP_-7.1345PCT_OUTSIDE_PM5PCT`
  - cycle05_att04_h3: h3, advance 0.00078125 mm, target 0.068646576 mm, hold jump **-7.1345%**, RF2 2.6568315 kN = 65.5494% peak, reject `RF2_HOLD_JUMP_-7.1345PCT_OUTSIDE_PM5PCT`
- Peak: **4.0531747 kN** = -21.065% vs Normal 5.134822 / -14.195% vs MethodA 4.7237 (both FAIL 5%)
- Terminal accepted c4: 3.2693796 kN = **80.6622% peak**, severed **NO**
- Healing d/h: 0/0; snaps 0; elems accepted 5882->9890, all-attempt max 13916
- Cost incl rejected: 8007.132 s total cycle (5978.211 s solver), rows 9
- Why stopped: 4 cycle-5 attempts h0-h3 all rejected with identical Step-1 RF2 hold jump -7.1345157% (outside +/-5%); healing 0/0; max 3 halvings exhausted; peak 68.9% so snap exception ineligible (>40%). Halving mechanism worked (advance .00625 -> .003125 -> .0015625 -> .00078125); hold jump invariant under halving, so review stop.
