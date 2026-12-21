# SUPERVISOR STATUS — 2026-12-21 15:35 CET

- Branch `exp/method-c-adaptive-increment-controller-v1-r3`; master goal **OPEN** (no lane severed yet). Latest commit `21623a80c` (+ next commit).
- **PBS scheduler outage since ~14:04 CET**: SSH login nodes work, `qstat` returns `Connection refused` / `mmaster errno=15010`. Running compute jobs were unaffected and completed; we harvested completed solves via explicit outage provenance (exit from attempt `_exec_record.json` returncode=0 + `.sta` completion; walltime from exec_record wall_s; cput null; no fabricated qstat fields). Muse accepted qstat-less harvest provenance (089/090). We retry qstat with backoff and will submit approved next cycles immediately on recovery; no PBS IDs are re-used.

## Reviews 077–093 (all APPROVE/CONTINUE)
077 A2 C03R1 snap accepted; 078 B2 C11; 079 B3 C04; 080 B1 C05 (extent flag); 081 A1 C05; 082 extended extent lookahead 5/graded inner 5; 083 B2 C12; 084 A2 C04; 085 B1 C06 (extent L7/graded 6); 086 B3 C05 major snap accepted; 087 A1 C06; 088 B2 C13; 089 A2 C05 clean + outage provenance; 090 B1 C07 clean; 091 A1 C07 marginal snap accepted (-5.1998%, heal 0/0, E_fr +9.52%); 092 B3 C06 major snap accepted BUT donor flaw (C05 pre-snap cutoff S1 inc2 repeated snap) → post-snap donor rule all lanes; 093 B2 C14 accepted (healing roundoff; gate dd<-1e-6 implemented + tests); C14R1 CANCELED do-not-submit.

## Completed cycle results (last accepted/recorded)
- A1 C07L7 1430879: 53,848 el, hold RF2 -5.1998% (marginal snap accepted), heal 0/0, E_fr +9.52%, cutoff S2 inc12 u2=0.008086875, terminal RF2 0.34571 (38.16% peak); peak 0.905956 (+14.211% Normal/+10.707% Method A).
- A2 C05A8 1430874: 84,313 el, hold -0.4169%, heal 0/0, cutoff S2 inc33 u2=0.007615 tip moved left boundary, terminal RF2 0.12734 (17.22% peak); peak 0.739393.
- B1 C07L7 1430878: 39,392 el, hold -2.7166%, heal 0/0, cutoff S2 inc4 u2=0.0070228125, terminal RF2 0.56770; peak 0.795250 (+0.254% Normal/-2.821% Method A).
- B2 C14L7 1430902: 27,923 el, hold -2.1706%, heal min_dd=-2.98e-8 roundoff (effective 0/0; gate dd<-1e-6), E_fr +12.807%, cutoff S2 inc9 u2=0.0062972812; peak 0.595787 (+9.376% Normal); C14R1 canceled.
- B3 C06 1430881: 73,301 el, hold -29.8115% major snap accepted, heal 0/0, E_fr +6.2174%, repeated S1 inc2 snap due pre-snap donor; cutoff S1 inc2 u2=0.00704, terminal RF2 0.105107 (14.18% peak); peak 0.741213.

## Offline-prebuilt next cycles (all approved via reviews above; waiting PBS qstat recovery)
- B2 C15L7 `P1_case2_paimp_c15l7_u010104_entryq` (29,071 el, offline -0.83%, u2 0.010104, from C14 cutoff S2 inc9) — registered VALIDATED_OK.
- B3 C07 `P1_case4_paimp_c07_u008665_entryq` (76,267 el, offline -1.31%, u2 0.008665, POST-SNAP donor C06 terminal S2 inc50) — registered VALIDATED_OK.
- A2 C06 `P1_case4_pa_c06_u009540_entryq` (89,621 el, offline -2.67%, u2 0.00954, POST-SNAP donor C05 terminal S2 inc50) — registered VALIDATED_OK.
- B1 C08L7 `P1_case1_paimp_c08l7_u011500_entryq` (40,979 el, u2 0.0115, from C07 cutoff S2 inc4) — build offline running, registration pending.
- A1 C08L7 `P1_case1_pa_c08l7_u011500_entryq` (59,614 el, u2 0.0115, from C07 cutoff S2 inc12) — build offline running, registration pending.

## Snap exceptions to disclose in thesis table
A1 C07 marginal snap (-5.1998%, E_el -5.1592%, E_fr +9.5227%, heal 0/0); A2 C03R1 snap (-8.5613%, E_fr +17.6416%, heal 0/0); B3 C03 (-8.7383%, E_fr +18.1901%), B3 C05 major (-32.0514%, E_el -31.3542%, E_fr +7.7583%, energy imbalance disclosed, do not claim gate pass), B3 C06 major (-29.8115%, E_el -28.5662%, E_fr +6.2174%, repeated due pre-snap donor, post-snap donor rule applied). B2 C14 original healing_d=1 reclassified accepted under Muse 093 epsilon; preserve original metrics + reclassification record.

## Next actions
1. Retry qstat (backoff); when scheduler returns, launch all five prepared drivers immediately (baseline priority irrelevant if capacity ample; verify no duplicates/consumed IDs).
2. Continue cycle-by-cycle reviews/figures/handoffs to severance RF2<=5% peak; prebuild offline while scheduler unavailable.
3. Use free subagents read-only for audits/qstat/image checks; coordinator sole writer/verifier.
