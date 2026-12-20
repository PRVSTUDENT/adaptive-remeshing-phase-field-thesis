# SUPERVISOR STATUS — 2026-12-21 00:50 CET (pre-shutdown checkpoint)

- Branch: `exp/method-c-adaptive-increment-controller-v1-r3` (pushed to origin).
- Latest commit before this file: `af2830fe9` (A2 C02 handoff 069 + A2 C03 package); final status/accounting commit follows this file (`git log -1`).
- Master goal: **OPEN**. Shutdown target ~01:05 CET.
- Models actually used: Command Code coordinator/sole writer; no free subagents launched; Muse / muse-ember-1.1 external via PAD bridge; Agent-2 external driver observed via qstat only.

## Queue and jobs (qstat 00:46 CET)
| PBS ID | Job name | Lane | State | Note |
|---|---|---|---|---|
| 1430588.mmaster02 | PK_NORM_R3_CASE4_LONGQ_EQ | Case 4 Normal (Agent-3) | R longq | started ~00:35, elapsed 11m; Case4 comparison now filling |
| 1430711.mmaster02 | PK_AUTODRV_C3_SINGLEJOB_EQ_V8 MQ64 | Agent-2 C3 V8 | Q mediumq | 64GB/36h |
| 1430749.mmaster02 | PK_AUTODRV | Agent-2 | R shortq | elapsed 2h22m |
| 1430814.mmaster02 | PK_AUTODRV | Agent-2 | R shortq | elapsed 22m |
| 1430811.mmaster02 | PK_C4_PAIMP_C02_U006290_EQ | B3 improved C02 SOLVE | R shortq | 61,961 el; DC 1430810 PASS/sealed; elapsed 48m; Step2 inc44/50 at ~00:48; driver auto-harvests ev_c02/ev_1430811 |
| 1430816.mmaster02 | PK_C2_PAIMP_C09_U006604_EQ | B2 improved C09 SOLVE | R shortq | 22,524 el; DC 1430815 PASS/sealed; elapsed 11m; Step2 inc34/60 at ~00:48; driver auto-harvests ev_c09/ev_1430816 |
| 1430818.mmaster02 | PK_C4_PA_C03_U006790_EQ | A2 baseline C03 SOLVE | R shortq | 74,112 el; DC 1430817 PASS/sealed; just started; driver waits/harvests ev_c03/ev_1430818 |
| — | 1430273.mmaster02 | Method A C3 Normal (Agent-3) | absent from qstat | was R 9h47 at 00:33; completed ~00:35–00:40; external Agent-3 confirmation pending |

Notes: shortq now runs many user jobs concurrently. Completed/consumed PBS IDs (1430718–1430817 as applicable) must never be resubmitted. Drivers for A2 C03, B2 C09, B3 C02 are local background processes; if local monitoring stops before they finish, their jobs remain on the cluster and will be harvested on restart (or via `resume_solve_cycle.py`/harvest without resubmission).

## Per-lane state

### A1 — Case 1 baseline (no holes)
- Donor D0R2: DC 1430720 PASS, SOLVE 1430721 PASS; 3,367 el; peak 0.905956 kN (+14.21% vs Case1 Normal 0.793233; disclosed).
- C01: DC 1430722 PASS; SOLVE 1430723 failed Exit1 Step-2 inc2 (preserved). C01R2 1430727/1430729 Exit0, 25,361 el, hold RF2 −1.60%, healing 0/0, cutoff S2 Inc55 u2=0.006120167. Bridge 057 APPROVE.
- C02: DC 1430742 PASS; SOLVE 1430743 Exit0, 30,727 el, hold −1.564%, healing 0/0, cutoff S2 Inc34 u2=0.006375. Bridge 061 APPROVE.
- C03: DC 1430788 PASS; SOLVE 1430797 Exit0, 37,518 el, hold −2.006%, healing 0/0, cutoff S2 Inc16 u2=0.006575. Bridge 067 APPROVE/CONTINUE. Artifacts `d707f3f7f`; handoff commit `dcb14ba0c`.
- C04: local build blocked by shared refiner defect — `verify_mesh_strictly_conforming` raised "3 T-junction vertices on degree-1 edges". No PBS consumed. Log: `D:\Master thesis\Adaptive remeshing\results\validation\pathahead_lanes\A1\A1_C04_BUILD_REFINER_ERROR.log`. Next: reviewed shared-engine refiner correction (no gate/physics changes).

### A2 — Case 4 baseline (7 holes)
- Donor D0: DC 1430718 PASS, SOLVE 1430719 Exit0, 23,362 el; peak 0.738561 kN (−0.28% vs Normal partial 0.740600 when longq was pending); prefix S1 Inc116 u2=0.005290234.
- C01: DC 1430748 PASS; SOLVE 1430750 Exit0, 58,963 el, hold −0.471%, healing 0/0, cutoff S2 Inc50 u2=0.005790, max_d=0.4801. Bridge 062 APPROVE (`64378db57`).
- C02: DC 1430804 PASS; SOLVE 1430806 Exit0, 67,367 el, hold −0.546%, healing 0/0, cutoff S2 Inc50 u2=0.006290, max_d=1.0, tip (0.9518, 0.5002), RF2 0.5197; campaign peak 0.739393 (−0.16% vs Normal partial). Bridge 069 APPROVE/CONTINUE (`421c68600`; handoff committed `af2830fe9`).
- C03: 74,112 el, offline RF2 −0.522%, advance du2=+0.0005 → u2 0.006790; DC 1430817 PASS/sealed; SOLVE **1430818 R**. Next: driver harvest `ev_c03/ev_1430818`, finalize (prev A2_C02, donor analysis), figures, bridge, build C04.

### B1 — Case 1 improved (graded-h, ZZ top-1%, full lookahead ball; oriented band disabled)
- C01: 1430725/1430726 Exit0, 25,214 el, hold −1.71%, healing 0/0, peak 0.79006 kN (−0.40% vs Normal), cutoff S2 Inc41 u2=0.006574333. Bridge 055 APPROVE.
- C02: 1430739/1430741 Exit0, 28,921 el, hold −2.249%, healing 0/0, cutoff S2 Inc23 u2=0.006765667; campaign peak 0.795250 (+0.254%). Bridge 059 APPROVE (`91d3f56f6`).
- C03: 1430766/1430776 Exit0, 31,985 el, hold −2.719%, healing 0/0, cutoff S1 Inc9 u2=0.006766; campaign peak 0.795250. Bridge 064 APPROVE (`82731a0d5`).
- C04: local build blocked by same shared refiner defect — "1 T-junction vertex on degree-1 edges". No PBS consumed. Log: `D:\Master thesis\Adaptive remeshing\results\validation\pathahead_lanes\B1\B1_C04_BUILD_REFINER_ERROR.log`. Next: shared refiner correction/review.

### B2 — Case 2 improved (gates unchanged)
- C01: 15,146 el vs baseline 16,128 (−6.1% actual), hold −0.63%, healing 0/0, peak 0.48766 (1430724/1430728). Bridge 053 APPROVE.
- C02: 15,961 el, hold −0.14%, healing 0/0, peak 0.50661 (1430730/1430731). Bridge 054 validation-rejected (expected_numerical_result 9 chars <12; raw preserved; not resent).
- C03: 16,674 el, hold −0.10%, healing 0/0, peak 0.54341 (−0.24% vs Normal partial) (1430734/1430735). Bridge 056 APPROVE.
- C04: 17,268 el, hold −0.16%, healing 0/0, peak 0.56607 (+3.92% vs Normal partial, −6.94% vs Method A), cutoff S1 Inc10 u2=0.005115. Bridge 058 APPROVE.
- C05: DC 1430744 PASS; SOLVE 1430745 Exit0, 17,967 el, hold −0.092%, healing 0/0, cutoff S2 Inc9 u2=0.005259; campaign peak 0.577709 (+6.06% vs Normal partial, −5.03% vs Method A). Bridge 060 APPROVE (`0a05f0e7c`).
- C06: DC 1430765 PASS; SOLVE 1430777 Exit0, 18,512 el, hold −0.287%, healing 0/0, cutoff S2 Inc8 u2=0.005387. Bridge 063 APPROVE (`64378db57`).
- C07: DC 1430803 PASS; SOLVE 1430805 Exit0, 19,291 el, hold −1.206%, healing 0/0, cutoff S1 Inc5 u2=0.005387. Bridge 066 APPROVE (`57c393c98` → handoff `b7cf60bc2`).
- C08: DC 1430812 PASS; SOLVE 1430813 Exit0, 21,516 el, hold −1.336%, healing 0/0, cutoff S2 Inc13 u2=0.005603667, max_d=1.0; campaign peak 0.577709. Bridge 068 APPROVE/CONTINUE (`6cd72f107`).
- C09: 22,524 el, offline RF2 −0.420%, u2 advance 0.0010 → 0.006604; DC 1430815 PASS/sealed; SOLVE **1430816 R** (running ~11m at 00:46). Driver auto-harvests `ev_c09/ev_1430816`. Next: if completed before shutdown finalize (prev B2_C08), figures, bridge; then build C10; never resubmit 1430815/1430816.

### B3 — Case 4 improved (all 7 holes)
- C01: DC 1430747 PASS; SOLVE 1430767 Exit0, 57,519 el vs A2 58,963 = −2.45% actual; hold −0.515%, healing 0/0, cutoff S2 Inc50 u2=0.005790, max_d=0.4807; campaign peak 0.73583 kN (−0.64% vs Normal partial; donor peak −0.28% disclosed). Bridge 065 APPROVE (`82731a0d5`).
- Disabled improvements (unchanged gates breached): oriented band (4·l0 lookahead gate), 90° sector annulus (full-annulus gate). Retained graded-h + annulus priority, ZZ top-1%, full annulus; wake coarsening/fewer-T3 not implemented.
- C02: 61,961 el, offline RF2 −0.120%, u2 advance 0.0005 → 0.006290; DC 1430810 PASS/sealed; SOLVE **1430811 R** (running ~48m at 00:46, Step2 inc44/50 ~00:48, expected finish ~00:54). Driver auto-harvests `ev_c02/ev_1430811`. Next: finalize (prev B3_C01, donor analysis), figures, bridge, build C03; do not resubmit 1430810/1430811.

## Other agents
- Agent-3: 1430273 (Method A C3 Normal) absent from qstat, completed ~00:35–00:40 (external confirmation pending); 1430588 (Case4 Normal longq) now **R** since ~00:35. Case 4 Normal peak comparison now populated when 1430588 reaches outputs.
- Agent-2: 1430711 Q mediumq; 1430749 R; 1430814 R; earlier 1430737/1430751 completed. No local V18/V19 definitions; no duplicate actions.

## Resume on restart
1. Read this file, `qstat -u pr21vyci`, `git status --short`, `git log -5 --oneline`, `git fetch origin`; preserve dirty unrelated paths.
2. Never resubmit consumed PBS IDs. Harvest/verify overnight completions for **1430811** (B3 C02), **1430816** (B2 C09), **1430818** (A2 C03); their drivers write `OK ... ev=...` on completion. Finish finalize/figures/bridge/build-next for any not completed before shutdown; reuse existing `scratchpad/pa_lanes/<lane>/ev_*` dirs.
3. Resolve Case 1 C04 refiner blocker in both A1/B1 via a reviewed shared-engine correction with regression scope; do not disable conforming checks or alter gates/physics. Preserve error logs.
4. Continue all five lanes to severance RF2 ≤ 5% of peak; produce final A/B comparison (peak error, elements, solve time, hold jumps, healing) with actual values and honest element-reduction reporting.
5. B2 C02 handoff 054 rejected contract remains archived; document exception or resend. Master stays OPEN until severance + independent review.
