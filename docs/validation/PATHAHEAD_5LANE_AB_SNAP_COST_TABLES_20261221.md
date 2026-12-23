# Method C Path-Ahead 5-Lane A/B, Snap, Cost and Prepared-Queue Tables — 2026-12-21

Status: master goal **OPEN**, no lane severed yet. PBS scheduler outage since ~14:04 CET (qstat `Connection refused` to mmaster); SSH works and completed solves were harvested with explicit outage provenance (attempt `_exec_record.json` returncode=0 + `.sta` completion; walltime from exec_record wall_s; cput null; no fabricated qstat fields). All values below are coordinator-verified against committed finalize/metrics artifacts.

## 1. A/B comparison (latest accepted cycle per lane)

| Lane | Case / recipe | Latest accepted | Elems | Campaign peak RF2 (kN) | vs Normal partial | vs Method A | Cutoff u2 (mm) / RF2 (kN) | Latest terminal RF2 (kN) | % peak at terminal | 5% peak threshold (kN) | Severed? |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| A1 | Case 1 baseline (Case-2 recipe; L7 extent) | C09T7 (1431074, **SEVERED**, snap 103) | 76,256 | 0.90595569 | +14.211% | +10.707% | 0.012 / 0.00021184743 | 0.00021184743 | 0.0234% | 0.04529778 | **YES (Muse 103 confirmed)** |
| B1 | Case 1 improved | C12L7 (1431204, **SEVERED**, snap 110) | 69,380 | 0.79525023 | +0.254% | -2.821% | 0.01575 / 0.00016643221 | 0.00016643221 | 0.0209% | 0.03976251 | **YES (Muse 110 confirmed)** |
| A2 | Case 4 baseline | C06 (1431022, SEVERED, snap 098) | 89,621 | 0.73939271 | -0.163% | +1.859% | 0.00954 / 0.000525823 | 0.000525823 | 0.071% | 0.03696964 | **YES (Muse 098 confirmed)** |
| B2 | Case 2 improved (L7 extent; cosine Step-1 ramp) | C18L7 (1431133, snap 109) | 61,014 | 0.59578681 | +9.376% | -2.058% | 0.0098305 / 0.56837511 | 0.1028661 | 17.27% | 0.02978934 | No |
| B3 | Case 4 improved | C08 (1431075, **SEVERED**, snap 104) | 77,895 | 0.74121286 | +0.083% | +2.109% | 0.00879 / 0.000700199 | 0.000700199 | 0.0945% | 0.03706064 | **YES (Muse 104 confirmed)** |

Notes: Normal partial peaks: Case 1 0.793233 kN; Case 2 0.54471624 kN; Case 4 0.740600 kN (longq pending, disclosed). Method A peaks: Case 1 0.818335 kN; Case 2 0.60830435 kN; Case 4 0.725900 kN. A1 coarse-donor peak +14.211% disclosed; B2 improved-lane peak drift +9.376% vs Normal disclosed (improved peak advantage lost); A2/B3 Case 4 longq comparison pending.

## 2. Documented snap exceptions (all healing 0/0, Exit0 converged; disclose in thesis table)

| Lane / cycle | Hold RF2 % | E_el % | E_fr % | Healing d/h | Cutoff | Tip / note | Terminal RF2 (kN) [% peak] | Review | Disposition |
|---|---:|---:|---:|---|---|---|---|---|---|
| A1 C07L7 | -5.1998 | -5.1592 | +9.5227 | 0/0 | S2 inc12 u2 0.008086875 | tip (0.73296, 0.49554) | 0.34571465 [38.16%] | Muse 091 | Accepted documented marginal snap (-5.20% just over ±5% gate); E_fr rise > elastic drop |
| A2 C03R1 | -8.5613 | -9.7653 | +17.6416 | 0/0 | S2 inc50 u2 0.00654 | tip (1.0, 0.4825) right boundary | 0.26977035 (cutoff) | Muse 077 | Accepted post-snap continuing smaller advance |
| B3 C03 | -8.7383 | -10.0738 | +18.1901 | 0/0 | S2 inc50 u2 0.00679 | tip x=1.0 right boundary | 0.27610836 (cutoff) | Muse 076 (user-provided) | Accepted |
| B3 C05 | -32.0514 | -31.3542 | +7.7583 | 0/0 | S1 inc2 u2 0.00704 | tip (0.00865, 0.39893) left boundary; crack path traversed seven holes | 0.10674023 [14.40%] | Muse 086 | Accepted MAJOR snap; energy imbalance disclosed; do NOT claim gate pass |
| B3 C06 | -29.8115 | -28.5662 | +6.2174 | 0/0 | S1 inc2 u2 0.00704 | tip (0.0, 0.3925) left boundary; repeated S1 inc2 due pre-snap donor | 0.10510723 [14.18%] | Muse 092 | Accepted MAJOR snap; donor-selection flaw identified; post-snap donor rule enforced from C07 |
| A1 C08L7 | -7.4778 | -7.4145 | +10.3891 | 0/0 | S2 inc8 u2 0.008513625 | tip (0.7751, 0.4982); terminal tip [1.0, 0.44] right boundary | 0.11723262 [12.94%] | Muse 097 | Accepted documented snap; E_fr rise > elastic drop; C09 uses post-snap terminal donor |
| A2 C06 | -49.7229 | -45.7574 | +16.1301 | 0/0 | S2 inc50 u2 0.00954 | tip (0.0, 0.3825); 60 contiguous increments 0 cutbacks | 0.000525823 [0.071%] | Muse 098 | Accepted MAJOR snap + **SEVERED CONFIRMED**; energy imbalance disclosed, not gate pass; A2 lane complete |
| B3 C07 | -53.3474 | -51.1616 | +17.5415 | 0/0 | S2 inc50 u2 0.008665 | tip (0.0, 0.385); 60 contiguous increments 0 cutbacks | 0.060255758 [8.13%] | Muse 099 | Accepted MAJOR snap; energy imbalance disclosed, not gate pass; continue smaller advance C08 post-snap |
| A1 C09T7 | -99.9585 | -99.9446 | +143.7048 | 0/0 | S2 inc64 terminal u2 0.012 | tip (1.0, 0.4375); 74 contiguous increments 0 cutbacks; hold start 0.11723262→inc1 0.09240956→end 0.00022111302 | 0.00021184743 [0.0234%] | Muse 103 | Accepted MAJOR snap + **SEVERED CONFIRMED**; energy imbalance disclosed not gate pass; A1 lane complete |
| B3 C08 | -37.1779 | -40.2904 | +4.0816 | 0/0 | S2 inc50 terminal u2 0.00879 | tip (0.0, 0.385); 60 contiguous increments 0 cutbacks; hold start 0.060255758→inc1 0.059831254→end 0.03785396 | 0.00070019916 [0.0945%] | Muse 104 | Accepted MAJOR snap + **SEVERED CONFIRMED**; energy imbalance disclosed not gate pass; B3 lane complete |
| B1 C11L7 | -5.2720 | -5.1378 | +10.4315 | 0/0 | S1 inc9 cutoff u2 0.007527; terminal S2 inc64 u2 0.0155 | terminal tip [1.0,0.4]; 74 contiguous increments; hold start 0.65417939→inc1 0.65407224→end 0.61969111 | 0.055528787 [6.98%] | Muse 108 | Accepted marginal snap; energy rise exceeds elastic drop; B1 C12 uses post-snap terminal S2 inc64 |
| B1 C12L7 | -99.9733 | -99.9449 | +457.1648 | 0/0 | S2 inc64 terminal u2 0.01575 | tip [1.0,0.3975]; 74 contiguous increments 0 cutbacks; hold inc1 transient RF2 0.897464 (+44.14%; excluded from campaign peak per Muse 110) → hold end 0.00016617831; E_fr tiny denominator/transient | 0.00016643221 [0.0209% of historical 0.79525023] | Muse 110 | Accepted MAJOR snap + **SEVERED CONFIRMED**; transient hold-inc1 peak disclosed/excluded; B1 lane complete |
| B2 C18L7 | -5.4327 | -5.3422 | +17.4893 | 0/0 | S2 inc27 u2 0.0098305 cutoff; terminal S2 inc64 u2 0.014104 | tip cutoff [0.7890,0.6451]; terminal tip [0.9973,0.7352]; 155 increments; max_h/l0=1.298 gate flag (38 trigger frames; accepted chain never exited refined zone) | 0.1028661 [17.27%] | Muse 109 | Accepted marginal snap; max_h gate flag disclosed; B2 C19 uses post-snap terminal; C19 NOLS failed, C19R1/R2 offline checks no improvement, C19R3 line-search pending queue |

## 3. Rejections, reclassifications, wasted-cycle and extent cost

| Item | Evidence | Resolution / disclosure |
|---|---|---|
| B2 C14 original healing_d=1, min_dd = -2.9802322387695312e-8, rollback_breach=true (hold -2.1706%, E_fr +12.8073%) | `B2_C14_FINALIZE_SUMMARY.json`, `B2_C14_REJECTED_GATE_BREACH.json`, `B2_C14_GATE_RECLASSIFICATION_MUSE093.json` | Muse 093: min_dd -2.98e-8 is roundoff; healing gate is dd < -1e-6 all lanes; C14 ACCEPTED effective healing 0/0; original metrics preserved; C14R1 halved retry CANCELED do-not-submit; code `HEALING_D_TOL=-1e-6` + 3 unit tests |
| B2 C14R1 prebuilt package | `P1_case2_paimp_c14r1_u008854_entryq/CANCELED_C14R1_MUSE093.txt` | Canceled; not registered/submitted |
| A2 C03 attempt1 rejected | hold -8.56%, healing 1; preserved separately | Replaced by C03R1 halved advance `du2=+0.00025`; C03R1 accepted snap under Muse 077 |
| B1 C05 inefficiency | lookahead trigger fired Step1 Inc1 (h/l0 0.5095 marginal); cutoff u2 unchanged 0.006791 from C04 | Extent enlarged C06L5 (lookahead 5/graded inner 5); disclosed wasted cycle cost (Muse 080) |
| B1 C06 extent insufficient | trigger S1 inc7 h/l0 0.59262, u2 unchanged 0.006791, tip advanced only 0.601→0.608 | Extent enlarged C07L7 (lookahead 7/graded inner 6); gates unchanged; disclose extent change cost (Muse 085) |
| A1 C05/C06 extent | C05/C06 trigger efficiency; C06 cutoff u2 0.00753; C07L7 cutoff 0.008086875 with lookahead 7 | Disclose extent change in A/B accounting (Muse 081/085) |
| B2 C12/C13 early triggers | C12 cutoff u2 0.005604 inc3 h/l0 0.7938; C13L5 cutoff u2 0.005838375 h/l0 0.51268, peak drift +9.376% vs Normal | L5/L7 extent and peak-drift disclosure (Muse 083/085/088/093) |
| B3 C06 repeated snap | donor C05 cutoff S1 inc2 was pre-snap; C06 donor same frame repeated snap, u2 stuck 0.00704 | Muse 092: post-snap donor rule all lanes; B3 C07 donor C06 terminal S2 inc50 u2 0.007165 RF2 0.105107 |
| A2 C05 advance jump | hold clean -0.4169%; during advance tip jumps to left boundary x=0.0065→0.0, terminal RF2 0.12734428 (17.22% peak) | Disclosed in 089; A2 C06 uses post-snap terminal S2 inc50 donor |

## 4. Cost table (latest completed cycles; outage harvests: walltime from exec_record, cput null)

| Lane / cycle | PBS SOLVE | Elems | Walltime | cput | Hold RF2 % | Healing | E_fr % | Cutoff u2 / RF2 | Notes |
|---|---|---|---:|---|---:|---|---:|---|---|
| A1 C06L5 | 1430869 | 48,572 | 00:51:35 | 00:50:55 | -3.0259 | 0/0 | +7.9413 | 0.0075301719 / 0.62481904 | clean |
| A1 C07L7 | 1430879 | 53,848 | 01:03:02 | null (outage) | -5.1998 | 0/0 | +9.5227 | 0.008086875 / 0.58678868 | snap accepted; walltime from exec_record |
| A2 C04 | 1430863 | 80,400 | 00:42:05 | 00:41:22 | -0.2302 | 0/0 | +0.1572 | 0.00679 / 0.27481706 | clean post-snap |
| A2 C05A8 | 1430874 | 84,313 | 01:11:28 | null (outage) | -0.4169 | 0/0 | +0.3395 | 0.007615 / 0.21829630 | advance tip jump disclosed |
| B1 C06L5 | 1430868 | 37,156 | 00:42:26 | 00:41:51 | -3.3913 | 0/0 | +9.5344 | 0.006791 / 0.69616227 | extent L5 |
| B1 C07L7 | 1430878 | 39,392 | 00:47:25 | null (outage) | -2.7166 | 0/0 | +8.8714 | 0.0070228125 / 0.69133732 | extent L7 |
| B2 C13L5 | 1430871 | 25,988 | 00:25:19 | 00:24:51 | -1.5309 | 0/0 | +10.8063 | 0.005838375 / 0.55807109 | peak drift |
| B2 C14L7 | 1430902 | 27,923 | 00:25:41 | null (outage) | -2.1706 | 1→effective 0/0 (Muse 093) | +12.8073 | 0.0062972812 / 0.57236376 | reclassified accepted; C14R1 canceled |
| B3 C05 | 1430864 | 71,363 | 00:56:51 | 00:56:06 | -32.0514 | 0/0 | +7.7583 | 0.00704 / 0.22117744 | major snap accepted |
| B3 C06 | 1430881 | 73,301 | 00:52:42 | null (outage) | -29.8115 | 0/0 | +6.2174 | 0.00704 / 0.20877020 | repeated major snap; donor flaw corrected |
| A1 C08L7 | 1431021 | 59,614 | 01:37:37 | null (outage) | -7.4778 | 0/0 | +10.3891 | 0.008513625 / 0.53228908 | snap accepted 097; terminal RF2 0.11723 (12.94% peak) |
| A2 C06 | 1431022 | 89,621 | 01:15:38 | null (outage) | -49.7229 | 0/0 | +16.1301 | 0.00954 / 0.000525823 | **SEVERED confirmed 098**; major snap accepted; energy imbalance disclosed |
| B3 C07 | 1431020 | 76,267 | 00:54:21 | null (outage) | -53.3474 | 0/0 | +17.5415 | 0.008665 / 0.060255758 | major snap accepted 099; 8.13% peak; post-snap donor C08 |
| B2 C17L7 | 1431097 | 30,642 | 00:20:52 | 00:20:46 | n/a | n/a | n/a | 0.0064472187 / 0.55462064 | **REJECTED_NUMERICAL_NONCONVERGENCE** Exit1: step1 hold inc1, force equilibrium not achieved / diverging / 10 cutbacks (1U..10U), 0 accepted increments; no resubmission; review 105 |
| B2 C19L7 | 1431216 | 78,542 | 00:43:22 | 00:43:14 | n/a | n/a | n/a | 0.014104 / 0.1028661 donor | **REJECTED_NUMERICAL_NONCONVERGENCE** Exit1: cosine hold inc1 10 cutbacks (1U..10U, 60 iters), 0 accepted increments; offline single-pass -69.885%; distorted 10,139/78,542; preserved; review 111 |
| B2 C17R1L7 | 1431118 | 30,642 | 01:04:37 | 01:04:08 | -4.2704 | 0/0 | +16.1467 | 0.0067121719 / 0.54591594 | cosine Step-1 ramp (21-pt, dt 0.02, INC200); 3 early cutbacks then 80 hold inc + 64 advance inc; terminal RF2 0.3165388 (53.13% peak) |
| B1 C11L7 | 1431119 | 46,177 | 01:04:49 | 01:04:15 | -5.2720 | 0/0 | +10.4315 | 0.007527 / 0.62262126 | marginal snap accepted 108; terminal RF2 0.0555288 (6.98% peak), tip [1,0.4]; post-snap donor C12 |
| B1 C12L7 | 1431204 | 69,380 | 00:58:49 | 00:58:08 | -99.9733 | 0/0 | +457.1648 | 0.01575 / 0.00016643221 | **SEVERED confirmed 110**; major snap accepted; hold-inc1 transient peak 0.897464 disclosed/excluded; terminal 0.0209% historical peak |
| B2 C19L7 | 1431216 | 78,542 | 00:43:22 | 00:43:14 | n/a | n/a | n/a | 0.014104 / 0.1028661 donor | **REJECTED_NUMERICAL_NONCONVERGENCE** Exit1: Step-1 inc1 cosine hold 10 cutbacks (1U..10U 60 iters), 0 accepted increments; offline single-pass RF2 jump -69.885%; distorted 10,139/78,542; preserved; no resubmission; review 111 |
| B2 C18L7 | 1431133 | 61,014 | 02:13:57 | null (outage) | -5.4327 | 0/0 | +17.4893 | 0.0098305 / 0.56837511 | snap accepted 109; max_h/l0 1.298 gate flag disclosed; terminal RF2 0.1028661 (17.27% peak); post-snap donor C19 |
| B2 C19R1L5 / C19R2L5 | unsubmitted offline | 78,206 | — | — | — | — | — | 0.014104 / 0.1028661 donor | Offline checks only (no solve): extent5/graded5 lookahead max_h 0.442 fixed but offline jump -69.885% unchanged; Laplacian 0 iters (harmonic interior); C19R3 line-search built/registered |
| B2 C19R3L5 | 1431227 | 78,206 | null (Exit -20; qstat walltime/cput null) | null | n/a | n/a | n/a | 0.014104 / 0.1028661 donor | **REJECTED_TERMINATED_EXIT-20** line-search run: Step1 progressed to inc133 time .781 dt .02, then inc134 pending; job ended F Exit_status -20 without completion; preserved B2_C19R3_FAILURE; no resubmission; review 113 authorized cutoff-donor exception C19R4C |
| B2 C19R4L5C | 1431283 | 65,414 | 01:24:52 | 01:24:31 | n/a | n/a | n/a | donor C18 cutoff S2 inc27 u2=0.0098305 / 0.56837511 | **REJECTED_NUMERICAL_NONCONVERGENCE** Exit1: Step-1 inc1 10 cutbacks (1U..10U 60 iters), 0 accepted increments; offline single-pass RF2 jump -3.8221%, e_el -2.4078%, E_fr +3.5003%, gate false tip_to_coarse .0376064; line-search + cosine dt .02; distorted 9,886/65,414 (15.1%); preserved; review 114 |
| B2 C19R4CN | 1431297 | 65,414 | 00:34:30 | 00:34:22 | n/a | n/a | n/a | donor C18 cutoff S2 inc27 u2=0.0098305 / 0.56837511 | **REJECTED_NUMERICAL_NONCONVERGENCE** Exit1: Step-1 inc1 10 cutbacks (1U..10U 60 iters), 0 accepted increments; same mesh/offline -3.8221% NOLS cosine dt .02; preserved; review 115 |
| B2 C19R3R1 | unsubmitted offline candidate | 78,206 | — | — | — | — | — | donor C18 terminal S2 inc64 u2=0.014104 / 0.1028661 | 8h walltime renewal of terminal-donor line-search recipe that reached S1 inc133 .781 before Exit -20; offline jump -69.885% (converged); awaiting Muse 115 |
| B2 C19R4D | unsubmitted offline candidate | 64,795 | — | — | — | — | — | donor C18 cutoff S2 inc27 u2=0.0098305 / 0.56837511 | L4/graded4 mesh size barely reduced (64,795); offline jump -3.8212%; not submitted |

## 5. Prepared next cycles (offline-built, locally registered VALIDATED_OK; awaiting PBS qstat recovery; do not resubmit consumed IDs)

| Lane / cycle | Package | Job base | Elems | Advance u2_adv (mm) | Offline RF2 jump % | Donor | Extent / notes |
|---|---|---|---:|---:|---:|---|---|
| A1 C08L7 | P1_case1_pa_c08l7_u011500_entryq | PK_C1_PA_C08L7_U011500 | 59,614 | 0.0115 | -1.6431 | C07 cutoff S2 inc12 | lookahead 7 (baseline) |
| A2 C06 | P1_case4_pa_c06_u009540_entryq | PK_C4_PA_C06_U009540 | 89,621 | 0.00954 | -2.6705 | POST-SNAP C05 terminal S2 inc50 u2 0.00804 | baseline; post-snap donor rule |
| B1 C08L7 | P1_case1_paimp_c08l7_u011500_entryq | PK_C1_PAIMP_C08L7_U011500 | 40,979 | 0.0115 | -0.8396 | C07 cutoff S2 inc4 | lookahead 7 / graded inner 6 |
| B2 C15L7 | P1_case2_paimp_c15l7_u010104_entryq | PK_C2_PAIMP_C15L7_U010104 | 29,071 | 0.010104 | -0.8314 | C14 cutoff S2 inc9 | lookahead 7 / graded inner 6 |
| B3 C07 | P1_case4_paimp_c07_u008665_entryq | PK_C4_PAIMP_C07_U008665 | 76,267 | 0.008665 | -1.3083 | POST-SNAP C06 terminal S2 inc50 u2 0.007165 | improved B; post-snap donor rule |

All prepared packages: frozen UEL preserved SHA256 `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`, `uel_sha256` `3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35`. Submission blocked only by PBS scheduler `qstat` outage; on recovery submit baseline-first (A1, A2) and B1/B2/B3 immediately after qstat verification, no duplicates.

### 22 Dec 06:58 update
- **A2 lane complete/severed confirmed (Muse 098):** C06 1431022, terminal RF2 0.000525823 kN = 0.071% peak (Campaign peak 0.73939271). No A2 next cycle.
- In-flight/overnight-harvested: B1 C08 (1431016) and B2 C15 (1431018) finalized/handoffs 095/096; A1 C08 (1431021) snap accepted 097; B3 C07 (1431020) major snap accepted 099.
- Submitted and waiting (PBS 3-running-job cap occupied by external jobs): **B1 C09 SOLVE 1431048 Q** (DC 1431046 sealed outage-provenance, receipt 6D60…39E5); **B2 C16 SOLVE 1431051 Q** (DC 1431047 sealed outage-provenance, receipt 6DFA…6FE; first submit transient preflight preserved); **B3 C08 DC 1431052 Q** (pkg `P1_case4_paimp_c08_u008790_entryq`, 77,895 el, u2 0.00879, offline -4.76%); **A1 C09T7** post-snap terminal donor C08 S2 inc64 u2 0.0115, pkg `P1_case1_pa_c09t7_u012000_entryq` (76,256 el, u2 0.012), offline check completed 06:59, registering/submitting.
- A1 C08 terminal RF2 0.11723262 = 12.94% peak; B1 C08 terminal 0.48736071 = 61.28%; B2 C15 terminal 0.43892604 = 73.67%; B3 C07 terminal 0.060255758 = 8.13% (nearest remaining lane to 5% threshold).
