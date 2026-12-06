# Method C Offline Audit: Pointwise State Transfer, Damage Irreversibility, Cross-Cycle Energy Continuity, and Case 3 Model Reconciliation

- **Audit ID**: `METHOD-C-TRANSFER-IRREVERSIBILITY-ENERGY-OFFLINE-AUDIT-20261206`
- **Task / Goal**: `THESIS-TRANSFER-ENERGY-GAP-AUDIT-20261206` (`THESIS_TRANSFER_ENERGY_GAP_CLOSURE_V1`)
- **Primary Script**: [`scripts/validation/audit_method_c_transfer_irreversibility_energy.py`](../../scripts/validation/audit_method_c_transfer_irreversibility_energy.py)
- **Machine Audit Output**: [`results/validation/method_c_transfer_irreversibility_energy_audit.json`](../../results/validation/method_c_transfer_irreversibility_energy_audit.json) (`88,971` bytes)
- **Unit Tests**: [`tests/unit/test_method_c_transfer_irreversibility_energy_audit.py`](../../tests/unit/test_method_c_transfer_irreversibility_energy_audit.py) (`4/4` PASS in `0.70 s`)
- **Execution Mode**: Purely offline (`0` new HPC jobs, `0` solver edits). Preserved UEL hashes:
  - Case 3 / baseline frozen `f42_mixed_uel.for` (`models/pandey_kumar_mode1/290_method_c_case3/f42_mixed_uel.for`): `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` (`N_CAPACITY = 150,000`)
  - Extended root `f42_mixed_uel.for` (`models/pandey_kumar_mode1/f42_mixed_uel.for`, used in Case 4 / repo Case 5 fixed runs): `D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114` (`N_CAPACITY = 200,000`)

---

## 1. Prior Timeout Diagnosis (`task-148`) and Bounded Optimization

In the prior CLI session (`aa559602-1d9e-494f-985e-8eb24fc24006`), `task-119` (`34 s`, Exit `1`) and `task-136` (`33 s`, Exit `1`) exposed `*INITIAL CONDITIONS, TYPE=SOLUTION` header (`umatelem`) and 18-value multiline card parsing errors in `parse_inp_with_ic`. After fixing the parser, `task-148` timed out (>300 s) with a `0`-byte `task-148.log`.

Diagnostic profiling identified four deterministic bottlenecks (no solver or threshold change):
1. Stdout was buffered until `main()` exited, leaving `task-148.log` empty while running.
2. `slit_guarded_nearest_map` allocated chunked `1000 x N` dense distance matrices in NumPy (~`30.58 s` for Cases 1/2/5 regen ODBs plus ~`25 s` for `1425070`). Replacing it with `scipy.spatial.cKDTree` yields exact Euclidean nearest centroids in `< 1 s`.
3. `eval_donor_d_and_h_at_points` used `bin_size = 2.5 mm` (~`18x` `h_ref = 0.140 mm`, producing ~1,000–2,000 candidates per `3x3` bin), built donor bins twice per transition across `>1,000,000` query points (`JOB1..JOB5`), and fell back to an $O(N_{\mathrm{elem}})$ full-mesh scan if any point were uncontained. Switching to a `(bx, by)` direct-bin fast path (`bin_size = 0.35 mm`), combining centroid and GP evaluations into one call per transition, and replacing the brute-force fallback with a bounded `k=32` `cKDTree` query matched `bin_size = 2.5` to `0.0` max difference (`max_dd = 0.0`, `max_dh = 0.0`) on a 1,000-point benchmark.
4. `c3_orch.transfer_nodal_fields` / `transfer_gp_history` used `bin_size = 2.5 mm` across `C48..C52`; passing `bin_size = 0.4 mm` preserved the exact production transfer routines while reducing `C48 -> C49` runtime to `6.24 s`.

With these speedups and two `np.bool_` JSON serialization fixes, the full audit (`task-140`) completed cleanly in **1m17s** (Exit `0`) with **0 uncontained centroids and 0 uncontained Gauss points** across all five `JOB1..JOB5` transitions.

---

## 2. Evidence Inventory, Availability, and Limitations

| Dataset / Lineage | Authentic Repository / Scratch Artifacts | Available Fields | Explicit Missing Data & Limitations |
| :--- | :--- | :--- | :--- |
| **Cases 1, 2, 4 (repo Case 5) Regen ODBs** | `results/validation/damage_odb_regen/case{1,2,5}_odb_damage_data.json.gz` (SHA `12C380DF...`, `C655DC8D...`, `FA79CF1C...`) | Normal baselines (`1425932`, `1425934`, `1425936`) + Method C (`1425933`, `1426087`, `1425937`) element centroids, Step-1-Hold + Step-2 sparse `SDV1`, `u2`, `rf2`, `max_d` | Element-averaged `SDV1 >= 0.01` only, rounded to `1e-4` and clamped to `[0, 1]`; no nodal `U`/`U3`, no GP `H`, no `.inp` `*INITIAL CONDITIONS`, and no `uel_energy_balance.csv` in Git. |
| **Case 3 Early 5-Job HPC Sequence** | `models/pandey_kumar_mode1/290_method_c_case3/`: `PK_METHOD_C_CASE3_{COARSE_JOB1,CYCLE1,CYCLE1_REFINED_JOB2,CYCLE2_REFINED_JOB3,CYCLE3_REFINED_JOB4,CYCLE4_REFINED_JOB5}.{inp,dat}`, `*_uel_energy_balance.csv`, `donor_case3_{step1,cycle1,cycle2,cycle3}_state.json` | Complete donor meshes/states, exact receiver `*INITIAL CONDITIONS, TYPE=SOLUTION` (`SVARS 1..18`), Step-1 & Step-2 `uel_energy_balance.csv`, `.dat` `RF2` | Early broad-corridor series terminated by Step-2 `dt_min` cutback (`u2 = 0.0500..0.0576 mm`) prior to severance; provides exact pre-severance transfer and energy audit data across 4 sequential remesh cycles. |
| **Case 3 `phase1b` (`C48..C52`)** | `290_method_c_case3/phase1d_hold_force_investigation/PK_METHOD_C_CASE3_CYCLE48_PHYS.inp`, `local_windows_full_run/PK_METHOD_C_CASE3_CYCLE48_state.json`, `phase1b_wake_preserving_validation/PK_METHOD_C_CASE3_CYCLE{49..52}_{PHYS.inp,state.json}` | Full nodal `(u_nodal, d_nodal)` and GP `h_gp` across `C48 -> C52`, enabling exact execution of `c3_orch.transfer_nodal_fields` and `transfer_gp_history` | Saved Step-2-Advance terminal states without Step-1-Hold ODB snapshots or `uel_energy_balance.csv`; measures operator conservation and net cross-cycle (`Step-1 + Step-2`) irreversibility. |
| **Case 3 HPC Production (`1425070`)** | Local scratch ODB extract `C:\Users\pruth\.gemini\antigravity-cli\brain\d88ecaeb-b136-418d-8457-b755a4321a47\scratch\case3_odb_comparison_data.json.gz` (SHA `D71F4B13...`) | 18 saved cycles (`0..6, 8, 10, 12, 14, 16, 18..22, 60`), element centroids, sparse `SDV1` | Subset of 18 cycles (missing `7, 9, 11, 13, 15, 17, 23..59`); no Step-1-Hold frames and no `uel_energy_balance.csv` stored in Git; scratch path outside repository. |

---

## 3. Primary Findings

### 3.1 Pointwise Transfer Conservation (`JOB1..JOB5` Seeded Decks & `C48..C52` Operators)

- **GP History $\hist$ (`JOB1..JOB5`)**: Exact isoparametric bilinear reconstruction with `convex_clamp` (`SVARS(9..12)` quads, `SVARS(7)` tris) reproduced the donor field at all receiver Gauss points (`90,659` to `253,527` GPs, `0` uncontained) with **`mae_active = 0.0 MPa`**, **`rmse_active = 0.0 MPa`**, `min_delta_h = 0.0`, `max_delta_h = 0.0`, and `donor_h_max == recv_seed_h_max` (`0.016731`, `1.105856`, `11.561777`, `19.165562 MPa`). Domain integral $\int H\,dA$ changed by `-0.3550%` to `+1.9506%`.
- **Element-Averaged Seeded Damage $\bar{d}$ (`SVARS(13)`, `JOB1..JOB5`)**: Because the deck writer sets `SVARS(13) = d_elem_avg` from the 4 mapped corner nodes, comparing `SVARS(13)` at receiver centroids against continuous donor $d_h(\boldsymbol{x}_c)$ reflects expected cell-averaging smoothing (`mae_active` `2.9e-5` to `1.15e-4`, `min_delta` `-0.0116` to `-0.0350`), while domain integral $\int \bar{d}\,dA$ varied by `+0.1131%` to `+0.1423%` and local bulk AT2 integral $\frac{G_c}{2 l_0}\int \bar{d}^2\,dA$ varied by `-0.1314%` to `-0.7548%`.
- **Pure Production Operators (`C48..C52`)**: `transfer_nodal_fields` and `transfer_gp_history` conserved domain integrals to $\Delta \int d\,dA \in [+0.3974\%, +0.8746\%]$, $\Delta \int H\,dA \in [-0.3850\%, +0.0632\%]$, and `h_max_ratio` $\in [0.997637, 1.000000]$.

### 3.2 Cross-Cycle Step-1 Energy Continuity (`JOB1..JOB5`)

| Transition | $u_2^{\mathrm{hold}}$ (mm) | $\Delta \rf_2$ (%) | $\Delta E_{\mathrm{el}}$ (%) | $\Delta E_{\mathrm{frac}}$ (%) | $\Delta E_{\mathrm{tot}}$ (%) | Step-2 $E_{\mathrm{frac}}$ Monotone |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `JOB1_Step1 -> JOB2 (1424772)` | `0.050000` | `-0.3891` | `-0.3875` | `-0.2147` | `-0.3845` | Yes (`min_de = 0.0`) |
| `JOB1_Step1 -> CYCLE1_ALT` | `0.050000` | `-0.3916` | `-0.3900` | `-2.0622` | `-0.4189` | Yes (`min_de = 0.0`) |
| `JOB2 (1424772) -> JOB3 (1424778)` | `0.052451` | `+0.3754` | `+0.3759` | `+0.9625` | `+0.3944` | Yes (`min_de = 0.0`) |
| `JOB3 (1424778) -> JOB4 (1424780)` | `0.056073` | `-0.2897` | `-0.2895` | `+0.9251` | `-0.1552` | Yes (`min_de = 0.0`) |
| `JOB4 (1424780) -> JOB5 (1424783)` | `0.056835` | `-0.9501` | `-0.9502` | **`-6.7542`** | `-1.6783` | Yes (`min_de = 0.0`) |

**Key Diagnostic**: Across the first four transitions, $\Delta E_{\mathrm{el}}$, $\Delta E_{\mathrm{frac}}$, and $\Delta E_{\mathrm{tot}}$ stayed within `[-2.06%, +0.96%]`. At `JOB4 -> JOB5`, however, **`E_frac` dropped by `-6.7542%`** (`0.015925 -> 0.014849 kN*mm`, $\Gamma$: `6.9845 -> 6.5128 mm`), exceeding the $\pm 5\%$ band even though Step-1 $\Delta \rf_2$ (`-0.9501%`) and $\Delta E_{\mathrm{tot}}$ (`-1.6783%`) passed and the pre-solve seeded local bulk term $\frac{G_c}{2l_0}\int \bar{d}^2\,dA$ changed by only `-0.7548%`. Because Abaqus solves the Step-1 phase-field PDE unconstrained by $d \ge d_{\mathrm{old}}$, Step-1 re-equilibration on the refined post-peak mesh relaxed the damage gradient energy term.

### 3.3 Global $d_{\max}$ Proxy vs. Pointwise Damage & History Irreversibility

1. **Within single fixed-mesh normal runs (`1425932`, `1425934`, `1425936`) and within-cycle Step-2**: Sparse `SDV1` (`1e-4` quantized) shows negligible excursions (`worst_min_delta`: `-0.0012` Case 1, `-0.0009` Case 2, `-0.0006` Case 4 normal; `-0.0028`, `-0.0003`, `-0.0003` Method C Step-2).
2. **Identical-mesh cross-cycle transitions without rupture**: Cases 1 (`C1->C2`), 2 (`C1->C2`, `C2->C3`), and 4 (`C1->C2`, `C2->C3`, `C3->C4`) show zero pointwise `SDV1` healing (`min_delta` `0.0` to `-0.0001`).
3. **Identical-mesh cross-cycle transitions across rupture (`Case 3 1425070`)**: Even on identical `26,611`-element meshes (zero mapping error), `C21 -> C22` (Step-1 hold rupture) exhibits `min_delta = -0.0749` (`811` elements `< -1e-3`, `40` `< -1e-2`) and `C22 -> C60` exhibits `min_delta = -0.1814` (`460` elements `< -1e-3`, `66` `< -1e-2`, e.g., `0.9432 -> 0.7618` at `(64.894, 52.802) mm`). This proves **real elastic-unloading wake damage reduction** across cycles because `f42_mixed_uel.for` enforces $\hist \leftarrow \max(\psi_M^+, \hist_{\mathrm{trial}})$ without a unilateral lower bound on $d$.
4. **Full nodal $d$ vs. GP $\hist$ in `C48 -> C52` (`phase1b`)**: GP history $\hist$ is **strictly monotone across remeshing** (`min_delta_h >= -8e-6 MPa`, `0` drops `> 1e-2 MPa` across `89,924`–`103,909` GPs), whereas `13.9%`–`17.5%` of active nodes (`d >= 0.01`) show net nodal $d$ drops `> 1e-3` (worst `-0.1018` to `-0.1065` in the crack wake/flank, e.g., `(30.78, 67.51) mm`).
5. **Case 4 `C0 -> C1` Step-1 Hold Global $d_{\max}$ Failure**: In `case5_odb_damage_data.json.gz`, Step-1 Hold on `C0 -> C1` (`2,566 -> 15,708` elements) actually **failed the global $d_{\max}$ non-healing proxy** (`0.14437 -> 0.11658`, `delta = -0.02779 < -1e-4`), with `78.71%` (`10,088 / 12,817`) of active centroids lower at Step-1 Hold (`min_delta = -0.1444`). It recovered to `0.3039` by Cycle 1 terminal, masking the Step-1 Hold drop in cycle-terminal-only checks.
6. **Methodological Caveat on Nonmatching `damage_odb_regen` Pointwise Deltas**: On nonmatching transitions in Cases 1, 2, and `1425070` (`C0->C1`, `C2->C3`, `C3->C4`), element-centroid nearest-neighbor mapping (`max_centroid_map_dist` up to `0.0357 mm` in Case 1 `C2->C3`) introduces substantial spatial offset error across steep `h_bg -> h_ref` damage gradients (e.g., `-0.6095` in Case 1 `C3->C4`), so those nonmatching sparse `SDV1` deltas combine physical relaxation with nearest-centroid gradient sampling offset rather than isolating physical healing alone.

---

## 4. Verified Case 3 Model Differences vs. Pandey & Kumar (2025) Sec. 4.3

The primary validation comparison in this thesis is against our own standard highly refined fixed-mesh simulations (`1425082`, `1425704`, `1425098`/`1425269`, `1425705`) using the same frozen UEL. Against Pandey & Kumar (2025) Sec. 4.3 (`~0.7 kN` vs. our `4.3318 kN` Cycle 0 / `5.1348 kN` fixed `1425098`), verified textual and input-deck differences are:
1. **Unstated thickness and plane-stress/plane-strain choice**: Pandey & Kumar Sec. 4.3 do not state out-of-plane thickness $t$ or whether plane stress or plane strain is used (unlike Sec. 4.4 L-panel where $t = 100\,\mathrm{mm}$ is stated); our Case 3 decks enforce 2D plane-strain `CPE4`/`CPE3` with $t = 1.0\,\mathrm{mm}$.
2. **Constitutive split and stiffness degradation**: Pandey & Kumar Sec. 4.3 state they use Miehe's anisotropic spectral strain split; `f42_mixed_uel.for` (`CE8D5EDC`) implements a hybrid positive-trace Lamé plus full quadratic-strain driving energy with isotropic stiffness degradation $g(d) = (1-d)^2 + k$.
3. **Loading protocol & incrementation**: Pandey & Kumar Sec. 4.3 apply two monotonic steps ($\Delta u_1 = 5\times 10^{-4}$ for 2,000 increments, $\Delta u_2 = 2\times 10^{-4}$ for 4,000 increments); our adaptive framework uses Step-1 fixed-displacement hold (`u2 = 0.0500 mm`) + Step-2 `*STATIC, RIKS` ($\Delta u_2 \approx 0.010\,\mathrm{mm}$/cycle).
4. **Discretization**: Pandey & Kumar use $\sim 86{,}000$ linear tri/quad elements (`h_ref = 0.143 mm`, `h_bg = 2 mm`) for standard PFM and one-shot `MISESERI` pre-refinement from `1.5 mm` for proposed PFM; our Cycle 0 uses `4,671` elements (`h_bg = 2.0 mm`, `h_ref = 0.140 mm` in Cycles 1+, vs. `146,747` fixed `1425098`).
5. **Pin boundary condition detail**: Our Case 3 decks constrain `N_LOWER_HOLE` in `(u1, u2)=0` and `N_UPPER_HOLE` in `u1=0` around the entire pin-hole perimeter with `u2` coupled to `N_RP` via `*EQUATION`.

**Scope discipline**: These verified differences preclude treating Pandey & Kumar's `~0.7 kN` curve as an equal-model validation target, and **without a controlled spectral-split / thickness / BC ablation on matching meshes, it is not established that these differences quantitatively explain the entire sixfold force gap**.

---

## 5. Remaining Data and Technical Blockers

1. **Missing raw energy & Step-1-Hold ODBs for production runs**: `uel_energy_balance.csv` and Step-1-Hold full `(d_nodal, h_gp, u_nodal)` frames are not archived in Git for production `1425914`, `1425915`, `1425070`, `1425158`, or `phase1b` (`C49..C52`). Cross-cycle energy continuity and isoparametric GP-level audits therefore cover the complete early Case 3 `JOB1..JOB5` lineage (`1424711..1424783`), not all 60 production cycles of `1425070`.
2. **Unverified full-field Step-1 $\uvec$ equivalence**: Mapped $\uvec$ is not written to `.inp` (`*INITIAL CONDITIONS, TYPE=DISPLACEMENT` aborts), and Step-1-Hold nodal `U` fields are not archived for nonmatching comparisons.
3. **No unilateral nodal lower bound on $d$**: `f42_mixed_uel.for` enforces $\hist$ monotonicity (`SV_H_TRIAL`) but leaves $d$ unconstrained across remeshing/unloading, causing the observed wake nodal $d$ drops (`-0.10` to `-0.18`) and the `JOB4->JOB5` `-6.7542%` Step-1 $\Delta E_{\mathrm{frac}}$ relaxation.
4. **Unresolved Case 3 peak-force discrepancy & thesis declarations**: Deferred per user directive (`0` new HPC runs, declarations require user input).
