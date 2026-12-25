# Case 1 V21DISC4L0 post-peak snap diagnosis (cycle 21-22)

Evidence: `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v21disc4l0_tail/full_history.json` plus fixed Normal Case 1 1430160 (`normal_case1_1430160_rf_u.csv`).

## Fixed reference (Normal Case 1, 1430160)
- Peak: RF2 = 0.79323279 kN at u2 = 0.0062445714 mm
- Terminal: RF2 = 0.0019597322 kN (0.2471% peak) at u2 = 0.009734 mm
- RF-u area (full, 1001 states): 0.004128 kN*mm

## Old V21DISC4L0 disc run (same donor, R=4*l0, no radius change)
- Peak: RF2 = 0.75308335 kN at u2 = 0.005850 mm (cycle 12) = 94.939% of fixed peak
- Terminal (cycle 40 tail): RF2 = 0.0019199938 kN (0.255% peak) at u2 = 0.008350 mm
- RF-u area over common u2 range [0, 0.00835]: disc 0.000950 vs fixed 0.004031 kN*mm (ratio 0.2356)
- RF-u area from origin (linear donor ramp): 0.002578 kN*mm vs fixed 0.004128 kN*mm

## Snap diagnosis (cycle 20 pre-snap, cycle 21 snap, cycle 22 tail restart)
| cycle | advance mm | u2 end mm | max_d | tip x mm | tip-to-right-boundary mm | RF2 end kN (% peak) | hold jump % | status |
|---|---|---|---|---|---|---|---|---|
| 20 | 3.75e-05 | 0.006412 | 1.000 | 0.905936 | 0.094064 | 0.21800167 (28.948) | -3.7616 | ACCEPTED |
| 21 | 3.75e-05 | 0.006450 | 1.000 | 1.000000 | 0.000000 | 0.0038705299 (0.514) | -6.2115 | ACCEPTED_SNAP_EXCEPTION |
| 22 | 0.0001 | 0.006550 | 1.000 | 1.000000 | 0.000000 | 0.0033560009 (0.446) | -10.9983 | ACCEPTED_SNAP_EXCEPTION |

- Trigger max_d: causal-cutoff trigger threshold 0.3 (donor cutoff max_d 0.300301); max_d saturated at 1.0 from cycle 13 onward; early-intervention trigger 0.20 already exceeded at cycle 11 (donor max_d 0.6164).
- Cycle 21 Step-2 inc1 transfer jump -0.8280%; hold jump -6.2115% vs ±5% gate; accepted only via snap_exception.
- Cycle 22 tail restart: transfer inc1 jump 98.5124%, hold jump -10.9983%.

## Energy residual (W_ext from origin linear donor ramp minus (E_el + E_fr))
| cycle | u2 mm | RF2 kN | W_ext kN*mm | E_el+E_fr kN*mm | residual kN*mm | residual % W |
|---|---|---|---|---|---|---|
| 1 | 0.005025 | 0.66565663 | 0.00167759 | 0.00170954 | -3.1952e-05 | -1.905 |
| 11 | 0.005775 | 0.75084616 | 0.00220964 | 0.00224162 | -3.1984e-05 | -1.447 |
| 12 | 0.005850 | 0.75308335 | 0.00226603 | 0.00229753 | -3.1495e-05 | -1.390 |
| 13 | 0.005925 | 0.70895998 | 0.00232086 | 0.00233427 | -1.3404e-05 | -0.578 |
| 19 | 0.006375 | 0.32189440 | 0.00255829 | 0.00238322 | 1.7508e-04 | 6.843 |
| 20 | 0.006412 | 0.21800167 | 0.00256841 | 0.00233210 | 2.3632e-04 | 9.201 |
| 21 | 0.006450 | 0.00387053 | 0.00257258 | 0.00206917 | 5.0341e-04 | 19.568 |
| 22 | 0.006550 | 0.00335600 | 0.00257294 | 0.00207921 | 4.9372e-04 | 19.189 |
| 40 | 0.008350 | 0.00191999 | 0.00257751 | 0.00208205 | 4.9546e-04 | 19.222 |

## Diagnosis
The cycle21 snap is a physical drop from 28.95% to 0.514% of peak RF2 at fixed advance 3.75e-5 mm with max_d already saturated at 1.0 and the damage tip at the right boundary (x=1.0, 0.0 mm to boundary; it was 0.0941 mm away at cycle20). Step-1 hold continuity jumped -6.2115% (outside +/-5%), and the run only passed because snap_exception accepted it. The cycle22 tail restart (advance 1.0e-4 mm) then jumped +98.5124% on Step-2 inc1 transfer and -10.9983% hold, again snap-exception accepted. The energy residual jumps from ~-1.4% of external work at the peak to +19.6% after the snap, i.e., the snap breaks the energy balance. RF-u area over the common u2 range is only 23.6% of the fixed Normal Case 1 curve (76.4% below): the disc run loses essentially all load capacity at u2=0.00645 mm while the fixed curve still carries 0.37 kN at u2=0.0085 mm. Terminal RF2 is reached 0.00138 mm earlier in u2.

## Rerun (job 1431513.mmaster02)
- Contract `AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_POSTPEAK`, config `results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v18.json`
- Formal checkpoint-resume from accepted cycle 11 (u2 0.005775 mm, RF2 0.750846 kN, donor max_d 0.616436), before peak.
- Early intervention: trigger max_d >= 0.20 halves advance 7.5e-5 -> 3.75e-5 mm.
- Stricter rollback: snap_exception disabled; halve on hold breach (/2,/4,/8 max 3); no gate weakening (hold 5%, severance 5% peak, healing zero unchanged).
