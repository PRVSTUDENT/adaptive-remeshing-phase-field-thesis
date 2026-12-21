# Method C Path-Ahead 5-Lane A/B, Snap, Cost and Prepared-Queue Tables — 2026-12-21

Status: master goal **OPEN**, no lane severed yet. PBS scheduler outage since ~14:04 CET (qstat `Connection refused` to mmaster); SSH works and completed solves were harvested with explicit outage provenance (attempt `_exec_record.json` returncode=0 + `.sta` completion; walltime from exec_record wall_s; cput null; no fabricated qstat fields). All values below are coordinator-verified against committed finalize/metrics artifacts.

## 1. A/B comparison (latest accepted cycle per lane)

| Lane | Case / recipe | Latest accepted | Elems | Campaign peak RF2 (kN) | vs Normal partial | vs Method A | Cutoff u2 (mm) / RF2 (kN) | Latest terminal RF2 (kN) | % peak at terminal | 5% peak threshold (kN) | Severed? |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| A1 | Case 1 baseline (Case-2 recipe; L7 extent) | C07L7 (1430879, snap) | 53,848 | 0.90595569 | +14.211% | +10.707% | 0.008086875 / 0.58678868 | 0.34571465 | 38.16% | 0.04529778 | No |
| B1 | Case 1 improved | C07L7 (1430878) | 39,392 | 0.79525023 | +0.254% | -2.821% | 0.0070228125 / 0.69133732 | 0.56769808 | 71.38% | 0.03976251 | No |
| A2 | Case 4 baseline | C05A8 (1430874) | 84,313 | 0.73939271 | -0.163% | +1.859% | 0.007615 / 0.21829630 | 0.12734428 | 17.22% | 0.03696964 | No |
| B2 | Case 2 improved (L7 extent) | C14L7 (1430902, reclassified accepted) | 27,923 | 0.59578681 | +9.376% | -2.058% | 0.0062972812 / 0.57236376 | 0.52065064 | 87.39% | 0.02978934 | No |
| B3 | Case 4 improved | C06 (1430881, major snap) | 73,301 | 0.74121286 | +0.083% | +2.109% | 0.007040 / 0.20877020 | 0.10510723 | 14.18% | 0.03706064 | No |

Notes: Normal partial peaks: Case 1 0.793233 kN; Case 2 0.54471624 kN; Case 4 0.740600 kN (longq pending, disclosed). Method A peaks: Case 1 0.818335 kN; Case 2 0.60830435 kN; Case 4 0.725900 kN. A1 coarse-donor peak +14.211% disclosed; B2 improved-lane peak drift +9.376% vs Normal disclosed (improved peak advantage lost); A2/B3 Case 4 longq comparison pending.

## 2. Documented snap exceptions (all healing 0/0, Exit0 converged; disclose in thesis table)

| Lane / cycle | Hold RF2 % | E_el % | E_fr % | Healing d/h | Cutoff | Tip / note | Terminal RF2 (kN) [% peak] | Review | Disposition |
|---|---:|---:|---:|---|---|---|---|---|---|
| A1 C07L7 | -5.1998 | -5.1592 | +9.5227 | 0/0 | S2 inc12 u2 0.008086875 | tip (0.73296, 0.49554) | 0.34571465 [38.16%] | Muse 091 | Accepted documented marginal snap (-5.20% just over ±5% gate); E_fr rise > elastic drop |
| A2 C03R1 | -8.5613 | -9.7653 | +17.6416 | 0/0 | S2 inc50 u2 0.00654 | tip (1.0, 0.4825) right boundary | 0.26977035 (cutoff) | Muse 077 | Accepted post-snap continuing smaller advance |
| B3 C03 | -8.7383 | -10.0738 | +18.1901 | 0/0 | S2 inc50 u2 0.00679 | tip x=1.0 right boundary | 0.27610836 (cutoff) | Muse 076 (user-provided) | Accepted |
| B3 C05 | -32.0514 | -31.3542 | +7.7583 | 0/0 | S1 inc2 u2 0.00704 | tip (0.00865, 0.39893) left boundary; crack path traversed seven holes | 0.10674023 [14.40%] | Muse 086 | Accepted MAJOR snap; energy imbalance disclosed; do NOT claim gate pass |
| B3 C06 | -29.8115 | -28.5662 | +6.2174 | 0/0 | S1 inc2 u2 0.00704 | tip (0.0, 0.3925) left boundary; repeated S1 inc2 due pre-snap donor | 0.10510723 [14.18%] | Muse 092 | Accepted MAJOR snap; donor-selection flaw identified; post-snap donor rule enforced from C07 |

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

## 5. Prepared next cycles (offline-built, locally registered VALIDATED_OK; awaiting PBS qstat recovery; do not resubmit consumed IDs)

| Lane / cycle | Package | Job base | Elems | Advance u2_adv (mm) | Offline RF2 jump % | Donor | Extent / notes |
|---|---|---|---:|---:|---:|---|---|
| A1 C08L7 | P1_case1_pa_c08l7_u011500_entryq | PK_C1_PA_C08L7_U011500 | 59,614 | 0.0115 | -1.6431 | C07 cutoff S2 inc12 | lookahead 7 (baseline) |
| A2 C06 | P1_case4_pa_c06_u009540_entryq | PK_C4_PA_C06_U009540 | 89,621 | 0.00954 | -2.6705 | POST-SNAP C05 terminal S2 inc50 u2 0.00804 | baseline; post-snap donor rule |
| B1 C08L7 | P1_case1_paimp_c08l7_u011500_entryq | PK_C1_PAIMP_C08L7_U011500 | 40,979 | 0.0115 | -0.8396 | C07 cutoff S2 inc4 | lookahead 7 / graded inner 6 |
| B2 C15L7 | P1_case2_paimp_c15l7_u010104_entryq | PK_C2_PAIMP_C15L7_U010104 | 29,071 | 0.010104 | -0.8314 | C14 cutoff S2 inc9 | lookahead 7 / graded inner 6 |
| B3 C07 | P1_case4_paimp_c07_u008665_entryq | PK_C4_PAIMP_C07_U008665 | 76,267 | 0.008665 | -1.3083 | POST-SNAP C06 terminal S2 inc50 u2 0.007165 | improved B; post-snap donor rule |

All prepared packages: frozen UEL preserved SHA256 `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`, `uel_sha256` `3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35`. Submission blocked only by PBS scheduler `qstat` outage; on recovery submit baseline-first (A1, A2) and B1/B2/B3 immediately after qstat verification, no duplicates.
