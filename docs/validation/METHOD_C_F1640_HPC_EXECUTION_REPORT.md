# Method C `F1640` HPC Qualification & Execution Report (`1426465.mmaster02`)

- **Task ID:** `METHOD-C-F1640-HPC-EXECUTION-20261207`
- **Operation:** `method_c_c5_c6_f1640_hpc_datacheck_and_single_job`
- **Goal ID:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`master_goal_status = OPEN`)
- **PBS Job ID:** `1426465.mmaster02` (`M1_C6_CP02_HELD_LOAD_R1`, queue `normal_imfdfkmq`, host `mnode098/0`, `1` CPU serial, `16` GB, `8` h limit)
- **Scheduler Accounting:** `job_state = F`, `Exit_status = 0`, `walltime = 01:23:50`, `cput = 01:02:12`, `mem = 3006188kb`
- **Execution Verdict:** **Scheduler Exit 0 / All 4 Datachecks PASS / All 280 Abaqus Subproblems Completed (`0` Abaqus errors, `0` rollbacks, `KKT PASS`), but SCIENTIFICALLY `NONCONVERGED` at `Outer 140` — Spontaneous Crack Propagation Across `C6` at Held `CP02` Load (`0.0 nm` advance)**
- **Provenance:** Package `294_f1640_c6_cp02_held_load_r1`, `PACKAGE_MANIFEST.json` `C744201F73BEC4F9B31930AE82394918B508E9E233499540F4267041E931E7CB`, `M1_C6_CP02_HELD_LOAD_R1_AUTHORIZATION.json` `B30FD4F7C85520390398244C3531D146B6E0480DA04AAC017D6D0A8C67AC935E`, frozen UEL `f42_mixed_uel.for` `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` (unchanged), `driver_f1640_cp02_c6_coupled_pdas.py` `7C6FB26D4F65B71C39178AAF741187AAF78609672F1149F21A72AF4312B5254A`.

---

## 1. Pre-Submission Datachecks & Technical Preflight

All 4 staged Abaqus datachecks executed on the cluster via `run_datacheck.sh` passed cleanly (`0` errors):

| Datacheck Deck | Verdict | `***ERROR` | `***WARNING` | `.dat` SHA-256 (prefix) |
| :--- | :--- | :---: | :---: | :--- |
| `F1640_ITER1_MECH` | `AUTHENTIC_DATACHECK_PASS` | `0` | `3` | `D57C60B743DCA138...` |
| `F1640_ITER1_PHASE` | `AUTHENTIC_DATACHECK_PASS` | `0` | `3` | `85C74A3D09F40FDA...` |
| `F1640_MECHANICAL_DC` | `AUTHENTIC_DATACHECK_PASS` | `0` | `3` | `37C36CDC5F1E0AC1...` |
| `F1640_PHASE_DC` | `AUTHENTIC_DATACHECK_PASS` | `0` | `3` | `59641CE43B4D3CD7...` |

- `scripts/hpc/Invoke-Mode1Execution.ps1` passed `TECHNICAL_PREFLIGHT_PASS` (`active_job_count = 0`, `datacheck_verified = PASS_BOTH`, `telegram_notification_contract = PASS_LOGIN_NODE`, `compute_node_delivery = UNRESOLVED`), reserved once-only accounting for authorization `B30FD4F7...`, and submitted exactly **1** PBS job (`1426465.mmaster02`).
- **Governance Gap `GAP-F1640-10` Preserved Truthfully:** `review_dispatcher --check-review` remains unsatisfiable through the unsigned UI bridge; no receipt or placeholder provenance was fabricated. This single bounded execution proceeded through `scripts/hpc/Invoke-Mode1Execution.ps1` based on the two committed validated independent reviews (`HND-METHODC-F1640-PKG-20261207-001` `F9B0EA76...` and `HND-METHODC-F1640-GAPS-20261207-001` `979BD99D...`).
- **Ledger Count Clarification (`GAP-F1640-09`):** Confirmed Muse's diagnosis — committed `416b68c0` held `261` keys (`MODE1_BATCH_SUBMISSIONS.json`) and `263` batches (`MODE1_EXECUTION_LEDGER.json`), while the local working tree carried `2` pre-existing uncommitted entries (`263` / `265` pre-submission); after recording single submission `1426465.mmaster02` under `b30fd4f7...`, live working-tree counts are `264` / `266` (preserved without touching unrelated entries).

---

## 2. Outer 1..140 Coupled Trajectory & Predeclared Threshold Evaluation

Donor reference (`CP02`, Job `1419499.mmaster02`, strictly stationary `0` PDAS free nodes at `u_y = 0.0018653125442191958` mm, `0.0 nm` advance):
- `RF2 = 0.17944329` kN, `E_el = 1.673588e-4` kN·mm, `E_frac = 5.814179e-5` kN·mm, `E_tot = 2.255006e-4` kN·mm.

### Key Outer Iterations

| Outer | Stage | `RF2` [kN] (vs CP02) | `E_el` [kN·mm] | `E_frac` [kN·mm] | `E_tot` [kN·mm] (vs CP02) | `Delta d` | `Delta u` [mm] | `Delta H` [kN/mm²] | `d_max` | `x_max(d>=0.5 / 0.9)` [mm] | Free Nodes |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | S1 | 0.180096 (+0.36%) | 1.678915e-04 | 5.820087e-05 | 2.260923e-04 (+0.26%) | 9.339e-03 | n/a | n/a | 0.6910 | 0.048 / n/a | 1314 |
| 10 | S1 | 0.179338 (-0.06%) | 1.670797e-04 | 5.899611e-05 | 2.260758e-04 (+0.26%) | 2.680e-03 | 1.877e-06 | 4.896e-01 | 0.7234 | 0.048 / n/a | 2098 |
| 25 | S1 | 0.177704 (-0.97%) | 1.654889e-04 | 6.059725e-05 | 2.260862e-04 (+0.26%) | 2.012e-03 | 1.469e-06 | 3.883e-01 | 0.7473 | 0.049 / n/a | 4932 |
| 50 | S1 | 0.170843 (-4.79%) | 1.583007e-04 | 6.777168e-05 | 2.260723e-04 (+0.25%) | 7.668e-03 | 8.207e-06 | 3.726e+00 | 0.8472 | 0.051 / n/a | 11375 |
| 100 | S1 | 0.126255 (-29.64%) | 1.167195e-04 | 1.050982e-04 | 2.218176e-04 (-1.63%) | 9.393e-03 | 7.121e-05 | 4.258e+02 | 0.9982 | 0.0622179 / 0.0535 | 15217 |
| 103 | S2 | 0.124534 (-30.60%) | 1.151563e-04 | 1.065103e-04 | 2.216666e-04 (-1.70%) | 1.549e-02 | 7.010e-05 | 4.227e+02 | 0.9983 | 0.0632897 / 0.054 | 15241 |
| 140 | S2 | 0.101721 (-43.31%) | 9.440142e-05 | 1.255797e-04 | 2.199811e-04 (-2.45%) | 8.293e-03 | 5.856e-05 | 3.425e+02 | 0.9986 | 0.0704875 / 0.0612436 | 15456 |

### Predeclared Threshold Audit (Outer 140 Final State)

| Criterion | Predeclared Threshold | Measured (Outer 140 / All 140) | Verdict |
| :--- | :--- | :--- | :---: |
| Phase residual `Delta d` | `<= 1.0e-5` | `8.2927e-03` (min `1.9441e-03` @ Outer 21) | **FAIL** |
| Displacement residual `Delta u` | `<= 1.0e-9` mm | `5.8561e-05` mm (min `1.3481e-06` @ Outer 18) | **FAIL** |
| History residual `Delta H` | `<= 1.0e-4` kN/mm² | `3.4254e+02` kN/mm² (min `3.4081e-01` @ Outer 18) | **FAIL** |
| Post-solve KKT error | `<= 1.0e-6` | `5.9113e-08` (worst all 140: `4.5551e-07`) | **PASS** |
| Damage irreversibility / healing | `>= -1.0e-6` | Final Outer 140: `min(d_140 - d_0) = -7.987e-10` (`0` violations); transient raw phase subproblem undershoots in Outers 27, 28, 29, 36 (`min = -2.714e-06`, `14` node-iter instances `< -1e-6`, projected back by PDAS); intermediate outer-to-outer `min(d_k - d_{k-1}) = -4.082e-03` (above `d_0`) | **PASS (final Outer 140) / TRANSIENT RAW EXCURSION (Outers 27–29, 36)** |
| Reaction force continuity `|Delta RF2|` | `<= 2.0%` vs CP02 | Outer 1: `+0.363%` (PASS); Outer 140: `-43.31%` (`0.101721` kN) | **FAIL** |
| Total energy continuity `|Delta E_tot|` | `<= 2.0%` vs CP02 | Outer 1: `+0.262%` (PASS); Outer 140: `-2.45%` (`2.199811e-04` kN·mm) | **FAIL** |

---

## 3. Direct ODB `SDV1` Irreversibility & Crack-Path Symmetry

- Direct ODB probe (`abaqus python audit_f1640_odb_sdv1.py` on `M1_C6_CP02_R1_PHASE_O01.odb`) confirmed `frame.fieldOutputs.keys() = ['RF', 'U']` — the Package `171-R12` / `F1640` subproblem decks do not request element-IP `SDV1` ODB field output (energies come from `uel_energy_balance.csv` and nodal phase field `d = U3` comes from `.dat` `*Node Print` / `endpoint.json`). Damage irreversibility is therefore verified across all `15,559` physical nodes × `140` outer iterations: `min(d_k - d_0) = -2.714e-06`, `min(d_k - d_{k-1}) = -4.082e-03`, and driver `min(raw_healing_min) = -2.714e-06` (`14` violations `<-1e-6`).
- **Clarification of Irreversibility Metrics:** Within a single fixed-load re-equilibration step, the lower-bound constraint enforced by PDAS is `d >= d_0` (not monotonic `d_k >= d_{k-1}` between unconverged staggered iterates). At Outer 140, `min(d_140 - d_0) = -7.987e-10` (`0` violations vs `-1e-6`). Across all 140 intermediate raw Abaqus phase solves (2,178,260 node-iterations), 14 node-iteration instances in Outers 27 (`1`, `-1.052e-6`), 28 (`4`, `-2.714e-6`), 29 (`8`, `-2.686e-6`), and 36 (`1`, `-1.313e-6`) dipped slightly below `-1e-6` before PDAS clamping restored `d >= d_0`. Intermediate iterate-to-iterate adjustments reached `min(d_k - d_{k-1}) = -4.082e-03` (Outer 76) while remaining above `d_0`.
- **Crack Path Trajectory:** Propagation remains tightly centered on the horizontal Mode-I symmetry plane `y = 0.050` mm: at Outer 140, the `d >= 0.90` crack front reaches `x_max = 0.06124` mm (`y = 0.05000` mm, max `|y - 0.05| = 0.00125` mm across `352` nodes), and `d >= 0.95` reaches `x_max = 0.06036` mm (`d_max = 0.998558`).

---

## 4. Decisive Scientific Interpretation (Separating Observed Fact from Hypothesis)

1. **Observed Fact — `CP03` Non-Stationarity Was NOT the Sole Cause of `C5 -> C6` Non-Convergence:**
   Replacing retired non-stationary donor `CP03` (`1419566`, `195` free nodes, `+5 nm` advance) with strictly stationary donor `CP02` (`1419499`, `0` free nodes) at **zero load advance (`0.0 nm`)** did **NOT** stabilize `C6`. At **Outer 1**, both force (`+0.36%`) and total energy (`+0.26%`) sit well inside the `±2%` continuity bands, with `Delta d = 9.339e-03` initially dipping to `1.9441e-03` at Outer `21` — and then **re-accelerating** as the active set progressively releases from `1,301` free nodes (`t_0`) to `15456/15,559` free nodes (Outer 140).
2. **Observed Fact — Variational Energy Descent During Spontaneous Held-Load Crack Propagation:**
   Across Outer 1..140 at fixed `u_y = 0.0018653125442191958` mm, total UEL energy `E_tot = E_el + E_frac` decreases by `-6.111260e-06` kN·mm (`-2.70%`; with only `~1e-9` kN·mm floating-point fluctuations in early Stage 1, max single-step increase `+1.110e-09` kN·mm across `32`/139 steps), while elastic strain energy drops `-43.77%` (`1.6789e-04 -> 9.4401e-05` kN·mm), fracture energy more than doubles (`+115.77%`, `5.8201e-05 -> 1.2558e-04` kN·mm), reaction force drops `-43.52%` (`0.1801 -> 0.1017` kN, `-43.31%` vs `CP02`), and the crack advances horizontally along `y = 0.05` mm from `d_max = 0.6910` (`t_0`) to `d_max = 0.9986` (`x(d>=0.90) = 0.0612` mm).
3. **Hypothesis (Not Yet Proven) for Follow-Up Analysis:**
   The `C5 -> C6` refinement (finer `C6` mesh around the crack tip + first-tied-node shift `0.0405 -> 0.04025` mm + nonmatching `t_0` energy jump `+0.837%` / `E_el +1.127%`) appears to push the system past the brittle snap-through / unstable crack-growth threshold on `C6` at `u_y = 0.00186531` mm — i.e., `u_y = 0.00186531` mm may already lie in or right at the unstable softening / snap-back regime on the finer `C6` discretization, so alternating minimization faithfully descends the variational energy landscape toward a fractured lower-energy equilibrium rather than staying near the metastable pre-peak `C5` state. Testing whether `C6` admits a stationary unpropagated equilibrium at `u_y = 0.00186531` mm (e.g., via Options B/C, an earlier pre-peak donor `CP01`, or a fixed-`C6` monotonic curve) requires independent review first; **no additional HPC job was submitted**.
4. **Contextual Records Preserved Separately:**
   Historical `1420429.mmaster02` (`P171-R12`, `CP03` `+5 nm`) and `1420353.mmaster02` (`P173`, `CP03` same-mesh) are contextual records only (different donor & load, NOT comparators). Historical `1419269.mmaster02` (`C4 -> C5`: `RF2 -1.33%`, `E_tot +0.16%`, no healing) is preserved separately.

---

## 5. Figures Produced

- [fig_f1640_1426465_outer1_140_trajectory.png](file:///D:/Master%20thesis/Adaptive%20remeshing/results/figures/f1640_cp02_c6_held_load_r1/fig_f1640_1426465_outer1_140_trajectory.png) (`SHA256 B740AA3A5B75FC1353AD563B89C537BBD749443AB7DB85994B95BE2F0D17C712`)
- [fig_f1640_1426465_damage_evolution_panels.png](file:///D:/Master%20thesis/Adaptive%20remeshing/results/figures/f1640_cp02_c6_held_load_r1/fig_f1640_1426465_damage_evolution_panels.png) (`SHA256 A81522AB339B9F14FF4A83253FF5D8BEFE6B79FF998A17E5CFC4221EE17C0673`)
- [fig_f1640_1426465_corridor_zoom_before_after.png](file:///D:/Master%20thesis/Adaptive%20remeshing/results/figures/f1640_cp02_c6_held_load_r1/fig_f1640_1426465_corridor_zoom_before_after.png) (`SHA256 6FD30434F550EE321E4DB0BAEA9D47067283AEE4E042192864166428B9EABA0F`)
