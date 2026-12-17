# Method C Improvements (Priorities 1-6) Verification Report — HND-020

- **Date**: 2026-12-17 | **Model**: `Gemini 4 Hydrogen (High)` | **Master Goal**: `OPEN`
- **Thesis Table**: `THESIS_COMPARISON_TABLE_20261217.csv` (SHA-256 `F187F83DD2DEB2852650A36A557612EC863D74490B9C55D7C947127303036A76`)

## Priority 1 — Case 2 Conforming Multi-Cycle Closed-Loop (EXP_V5_R2)
| Cycle | Job ID | Trigger Provenance | Elems (Q4/T3, Ties) | u2 (mm) | max_d (before -> end) | Transfer RF2/E_el/E_fr Continuity | H Heal | Tip (x, y) mm | Rim Dist (mm) | Exit (Walltime) |
|---|---|---|---:|---:|---|---|---:|---|---:|---|
| C00 | 1429595.mmaster02 (Inc 190) | NONE_BASELINE_CAUSAL_CUTOFF | 2906 (2801/105, 0) | 0.005501 | 0.000 -> 0.3045 | N/A | 0 | (0.5000, 0.5000) | 0.112132 | 0 (N/A (Prefix Inc 190 of 500)) |
| C01 | 1429847.mmaster02 (DC 1429846) | RECOVERED_STRESS_FALLBACK_OFFLINE_ZZ_PROXY (donor max_d=0.3045; Abaqus dummy MISESERI=0.0) | 3687 (3381/306, 0) | 0.005501->0.005800 | 0.3045->0.6931 | Inc1 RF2 -0.916%; HoldEnd -1.843% / -1.855% / +27.822% | 0 | (0.5000, 0.5010) | 0.111426 | 0 (00:04:32) |
| C02 | 1429873.mmaster02 (DC 1429871) | DAMAGE_ENVELOPE (donor max_d=0.6931 >= 0.50) | 4635 (4153/482, 0) | 0.005800->0.006100 | 0.6931->1.0000 | Inc1 RF2 -0.423%; HoldEnd -7.192% / -7.330% / +115.838% | 0 | (0.5526, 0.5133) | 0.067830 | 0 (00:06:28) |
| C03 | 1429886.mmaster02 (DC 1429885) | DAMAGE_ENVELOPE (donor max_d=1.0000 >= 0.50) | 6623 (5799/824, 0) | 0.006100 (Hold) | 1.0000 -> FAILED | Offline SP -0.811%; Coupled FAIL (-23.56%) | N/A | (0.5526, 0.5133) | 0.067830 | 1 (00:03:31) |

## Priority 2-5 Offline Summaries (0 Unapproved PBS)
- **Priority 2**: 1.25x recommended (`|RF2 jump|=0.242%`, `E_fr +12.85%`, `max_d 0.3045->0.3909`) vs 1.50x (`-0.473%, +22.04%`) & 2.00x (`-0.408%, +15.64%`).
- **Priority 3**: Smooth C2 cosine ramp cuts peak G_CKPT_06 error from `1.179e-6 -> 2.843e-8 kN*mm` (Case 2, 0 exceedances) and `1.004e-6 -> 1.940e-8 kN*mm` (Case 4, 0 exceedances); offline V6 package `7626FEC2...` ready for review.
- **Priority 4**: Under-relaxed `alpha: 0.5->1.0` preserves stepwise monotonicity (`0` heal) on Case 1 `1429623`, but converges to the `-17.5% RF2` broken state (`conv=False`, `kkt=1.17e-5`) — motivating Priority 1 earlier trigger.
- **Priority 5**: Energy-consistent H projection (`H >= POS_M`) cuts SP `E_fr` jump `8.940% -> 6.925%` (Case 2) and `3.671% -> 2.785%` (Case 1) while maintaining zero healing.
