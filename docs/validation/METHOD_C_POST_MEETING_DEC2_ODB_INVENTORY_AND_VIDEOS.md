# Scratchtemp `.odb` Inventory and Side-by-Side Damage Comparison Videos

**Goal ID**: `METHOD_C_POST_MEETING_DEC2_V1`  
**Task ID**: `TASK-2-DAMAGE-COMPARISON-VIDEOS`  
**Date**: 2026-12-02  
**Audit Scope**: Read-only inspection of `/scratchtemp/pr21vyci` across Cases 1, 2, 3, and 5 (no missing `.odb` files were regenerated, per directive).  
**Machine-Readable Inventory**: [`results/validation/post_meeting_dec2/odb_inventory_scratchtemp.json`](../../results/validation/post_meeting_dec2/odb_inventory_scratchtemp.json)

---

## 1. Complete Read-Only `.odb` Inventory on `/scratchtemp/pr21vyci`

Because the computational cost campaign PBS wrappers intentionally purged bulky solver binaries (`.odb`, `.res`, `.pac`, `.stt`) immediately after metric extraction to maintain `/scratchtemp` capacity, most historical `.odb` files are no longer present. Table 1 reports the exact read-only inventory verified directly on the cluster.

| Case | Run Type | PBS Job ID | Checked Path on `/scratchtemp/pr21vyci` | Status | Size | Verified Frames | SDV1 / U Present | Video Status |
|---|---|---|---|---|---|---|---|---|
| **Case 1** | Method C Adaptive | `1425061.mmaster02` | `runs/cost_analysis/case1_method_c/*.odb` | **MISSING** (purged) | 0 B | 0 | N/A | **STOPPED** — both `.odb`s missing |
| **Case 1** | Fully Refined Normal (Area, 30,056 el) | `1425082.mmaster02` | `runs/cost_analysis_extended/case1_normal/PK_COST_CASE1_NORMAL.odb` | **MISSING** (purged) | 0 B | 0 | N/A | **STOPPED** — both `.odb`s missing |
| **Case 2** | Method C Adaptive | `1425064.mmaster02` | `runs/cost_analysis/case2_method_c/*.odb` | **MISSING** (purged) | 0 B | 0 | N/A | **STOPPED** — both `.odb`s missing |
| **Case 2** | Fully Refined Normal (Area, 33,085 el) | `1425097.mmaster02` | `runs/cost_analysis_extended/case2_normal/PK_COST_CASE2_NORMAL.odb` | **MISSING** (purged) | 0 B | 0 | N/A | **STOPPED** — both `.odb`s missing |
| **Case 3** | Method C Adaptive (60 cycles, 26,611 peak el) | `1425070.mmaster02` | `runs/cost_analysis_extended/case3_method_c/PK_METHOD_C_CASE3_*.odb` (61 files) | **PRESENT** | 17.97 GB | 2,288 | Yes / Yes | Paired with `1425269` (narrow-band normal) |
| **Case 3** | Fully Refined Normal (Area, 146,747 el) | `1425098.mmaster02` | `runs/cost_analysis_extended/case3_normal/PK_COST_CASE3_NORMAL.odb` | **MISSING** (purged) | 0 B | 0 | N/A | **MISSING** — area-refined comparison cannot be rendered |
| **Case 3** | Narrow-Band Pre-Refined Normal (26,431 el, $h_{\text{ref}}=0.140\,\text{mm}$) | `1425269.mmaster02` (rerun of `1425066`) | `runs/case3_normal_narrow_band_odb/PK_COST_CASE3_NORMAL_SDV1.odb` | **PRESENT** | 2.41 GB | 236 (59 + 177) | Yes / Yes | **EXPORTED** (explicitly labeled as narrow-band normal, not area-refined `1425098`) |
| **Case 5** | Method C Adaptive (15,708 peak el) | `1425158.mmaster02` | `runs/cost_analysis_extended/case5_method_c/*.odb` | **MISSING** (purged) | 0 B | 0 | N/A | **STOPPED** — both `.odb`s missing |
| **Case 5** | Fully Refined Normal (Area, 155,054 el) | `1425228.mmaster02` | `runs/cost_analysis_extended/case5_normal/PK_COST_CASE5_NORMAL.odb` | **MISSING** (purged) | 0 B | 0 | N/A | **STOPPED** — both `.odb`s missing |

*(Additional non-production ODBs observed on `/scratchtemp`: partial Cycle 0 + Cycle 1 ODBs from failed batch Job `1425067` in `runs/cost_analysis/case3_method_c/`, 150.1 MB total; qualification ODB `PK_COST_CASE3_NORMAL_SDV1_QUAL.odb` from Job `1425267` in `runs/case3_normal_narrow_band_odb/qual/`, 156.0 MB, 15 frames.)*

---

## 2. Explicit Missing-ODB Disclosure

- **Zero cases** currently possess **both** the Method C adaptive `.odb` and the **area-refined** fully fine normal `.odb` (`1425082`, `1425097`, `1425098`, `1425228`) on `/scratchtemp/pr21vyci`.
- In strict accordance with the goal instructions, **no comparison video is claimed or fabricated** for Cases 1, 2, or 5, nor for Case 3 against the missing 146,747-element area-refined normal (`1425098`), and no missing `.odb` was regenerated.
- If the supervisor requires adaptive-vs-area-refined ODB comparison videos for Cases 1, 2, or 5, regenerating those normal `.odb`s is a separate authorized step.

---

## 3. Exported Comparison Video from Retained Authentic Case 3 ODBs

Because both the **Case 3 Method C Adaptive** ODBs (`Job 1425070`, 61 ODBs, 2,288 frames) and the **Case 3 Narrow-Band Pre-Refined Normal** ODB (`Job 1425269`, 26,431 elements with identical crack-band resolution $h_{\text{ref}} = 0.140\,\text{mm}$, 236 verified `SDV1`+`U` frames) are present on `/scratchtemp`, one authentic side-by-side ODB damage comparison video was rendered and explicitly labeled as **Method C Adaptive vs. Narrow-Band Pre-Refined Normal**:

- **File**: `docs/meetings/2026-12-02/videos/video_case3_adaptive_vs_narrow_normal_odb_comparison.mp4`
- **Format**: 1920×1080, H.264 (`libx264`, `yuv420p`), 10 fps, 37.5 s (25 matched key frames), 1,153,150 bytes
- **SHA-256**: `F31A362D1085E029AFCC2E7EE23AA2E257B6787D4F1BE2FE26EDA76022067AA0`
- **Key Still Snapshot**: `results/figures/fig_case3_odb_comparison_adaptive_vs_narrow_normal.png`
- **Extractor & Renderer**: `scripts/cost_analysis/extract_case3_odb_comparison_frames.py` and `scripts/cost_analysis/render_case3_odb_comparison_video.py`

### Crack-Path Agreement Statement
- **Pre-lock common window ($u_2 \le 0.0582\,\text{mm}$):** Both the adaptive Method C run (`1425070`) and the fixed narrow-band normal run (`1425269`) nucleate damage at the notch root $(10.0, 70.0)\,\text{mm}$ and propagate along the **same downward-curving crack trajectory** directed toward the central void $(36.5, 51.0)\,\text{mm}$ (reaching $(22.04, 68.99)\,\text{mm}$ at the fixed-mesh lock frame $u_2 = 0.0582\,\text{mm}$, $RF_2 = 2.445\,\text{kN}$).
- **Post-lock divergence ($u_2 > 0.0582\,\text{mm}$):** The fixed narrow-band normal terminates at Step 2 Increment 176 (frozen in the right panel with an explicit lock banner), whereas Method C (`1425070`) continues smoothly across the first ligament into the central hole, re-initiates on the far side of the void, and severs the second ligament to complete load drop ($u_2 = 0.2719\,\text{mm}$, $RF_2 = 0.0017\,\text{kN}$, 99.96% load drop).
