# Case 3 Variant A (R=4*l0) peak comparison — job 1431539

| Reference / variant | Peak RF2 (kN) | Peak u2 (mm) | vs fixed peak-so-far 4.820729 kN | Basis |
|---|---:|---:|---:|---|
| Fixed highly refined peak-so-far (BAND8) | 4.8207290 | 0.070551510 | +0.000% | highly refined fixed-mesh peak-so-far |
| Previous incremental Case 3 (R5) | 4.0531747 | 0.055365330 | -15.922% | accepted cycle 2 endpoint / thesis incremental result |
| Variant A R=4*l0 solver-increment peak | 4.5216326 | 0.063174048 | -6.204% | cycle 4 Step 2 increment 4; authentic per-increment RF-u |
| Variant A R=4*l0 accepted endpoint peak | 4.4663239 | 0.063177826 | -7.352% | accepted cycle 4 final endpoint RF2 |
| Variant A vs continuation target ~4.58 kN | 4.5216326 | 0.063174048 |  | -1.2744% vs ~4.58 kN target; target not reached |

- Variant A vs previous incremental peak 4.0531747 kN: +11.558%.
- Variant A vs continuation target ~4.58 kN: -1.2744% (~4.58 target NOT reached).
- Rejected trial endpoints reached up to 4.8421846 kN, but every rejected trial was rolled back by the coverage guard and is not an accepted state or framework peak.
- Thesis Case 3 result is not replaced.
