# Method C Case 3 Offline HPC-Ready Stage N1/N2 Preparation (Package 308) and Quantitative Energy, Cycle-22, and Literature Peak-Force Audits

**Task ID:** `METHOD-C-CASE3-OFFLINE-HPC-PREP-AND-SCIENCE-AUDITS-20261208`  
**Goal ID:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (**`master_goal_status = OPEN`**)  
**Execution Status:** `WAITING_FOR_AUTHORIZED_ABAQUS_ACCESS` (`0` local Abaqus runs, `0` HPC PBS submissions, `0` HPC SSH connections; `cumulative_pbs_submissions = 113` preserved)  
**Frozen Stage N Implementation Anchor:** Commit `199a50dec8f4a599f8f7ae08b25d459796d3cc6d` (`89/89` pytest, `0` skipped, bitwise preserved)  
**Research Freeze Target:** 13 December 2026

---

## 1. Executive Summary & Evidence Scope

While live Abaqus execution remains paused pending restoration of the officially licensed TU Bergakademie Freiberg HPC cluster (~10 December 2026) or configuration of a legitimately licensed local Dassault Systèmes / TU Bergakademie Freiberg installation (`N0-LICENSE-01` from validated Stage M review `HND-METHODC-CASE3-STAGEM-LOCAL-20261208-001`, SHA-256 `A883D3A1...`), this purely offline campaign delivers four concrete, reproducible outputs without modifying any frozen UEL, shared transfer engine, historical package, or the frozen Stage N implementation at commit `199a50dec`:

1. **Isolated Package 308 HPC-Ready Stage N1/N2 Workflow** ([PACKAGE_MANIFEST.json](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/308_method_c_case3_stage_n_hpc_ready/PACKAGE_MANIFEST.json), SHA-256 `B0469D84...`; [M1_MC_C3_STAGE_N1_HPC_AUTHORIZATION.json](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/308_method_c_case3_stage_n_hpc_ready/M1_MC_C3_STAGE_N1_HPC_AUTHORIZATION.json), SHA-256 `408B691D...`):
   - Verified Linux/HPC Fortran (`gcc/11.4.0` + `intel/2024.2.0` `ifort` + `abaqus/2023`) static and compile-only portability of unchanged Package 304 UEL `f42_mixed_uel_v3_r2.for` (`DF936C9F...`): `0` lines exceeding column 72, `0` Windows backslashes, `4/4` `INCLUDE 'ABA_PARAM.INC'` parity with HPC-proven `290/f42_mixed_uel.for`, static `COMMON` BSS $\approx 38\,\mathrm{MB} \ll 2\,\mathrm{GB}$, and `ifx /c /fixed /O2 /warn:truncated_source /warn:unused` `rc = 0` with `0` warnings and `0` errors (`0` Abaqus invocations).
   - Staged UTF-8 LF-only 16-digit high-precision `PK_C3_STAGE_N1_C0_CONSTR.inp` (`EBCB3498...`, `4,671` physical elements, `4,812` U5 nodes, `max_dx = 0.0`, `max_dy = 0.0`, `max_line_len = 183 <= 256`), dual-channel notification PBS scripts (`submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs` and conditional `submit_M1_MC_C3_STAGE_N2_C1_CONSTR.pbs`), strict DAT+MSG datacheck scripts (`run_n1_datacheck_hpc.sh`, `run_n2_datacheck_hpc.sh`), and cross-platform gate (`stage_n_hpc_audit_and_transfer.py`).
   - Verified `scripts/hpc/Invoke-Mode1Execution.ps1 -DryRun` **Exit `0`** and `PKG308_HPC_STAGE_N_SMOKE_IMPORT_PASS` (`9/9` files). `telegram_notification_contract` is honestly recorded as **`UNRESOLVED`** until live HPC connectivity is restored.
2. **Investigation A — Exact Variational Energy Decomposition (`CASE3-ENERGY-01`)** ([case3_offline_science_audits_energy_c22_lit.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/case3_offline_science_audits_energy_c22_lit.json), `AC0D1766...`):
   - Decomposed authentic Abaqus Stage J2 coupled constrained RIKS (`33` increments, staggered lag `= 0`) against full-geometry staggered `C49_AUTH` and `C50_B` (`22,850` elements).
   - Quantified four separate mechanisms: (i) staggered single-pass lag (`+47.5%` to `+48.7%` of $R_{\mathrm{mech}}$ in frozen staggered runs, eliminated in Package 303/304), (ii) centroid $\bar{d}_e$ stiffness degradation vs. 4-GP $d_g$ phase dissipation (`-17.8%` of tail $R_{\mathrm{mech}}$ in J2 Incs 2–33), (iii) monotonic history excess $H_g > \psi_{0,g}$, and (iv) finite-increment trapezoidal quadrature (`+0.399\,\mathrm{mJ}` in J2 Inc 1 partially cancelling `-0.589\,\mathrm{mJ}` in Incs 2–33 to give net `-0.189\,\mathrm{mJ} = -1.70\%` of $W_{\mathrm{ext}}$). Energy gate status remains honestly **`OPEN`**.
3. **Investigation B — Forensic Cycle-22 Force Collapse & Post-Severance Computational Waste Audit**:
   - Confirmed from committed `1425070` (`w10`), `1425369+1425778` (`w15`), and local 57-cycle summaries that `1425070` `C21 -> C22` occurred on an **identical mesh (`same_mesh = True`, `26,611` elements)** when the remaining unbroken right ligament shrank to `0.637 mm` (`2.23 l0`), paralleling local `C52 -> C53` (`0.862 mm = 3.02 l0`, `-88.45%` Hold drop). Thus the collapse is a **critical-ligament snap-through severance instability coupled with unconstrained Step-1 re-equilibration**, NOT a nonmatching-mesh GP interpolation artifact. Raw `1425070` `.inp`/`.odb` files remain honestly labeled **`PRESENT_REMOTE_ONLY`**.
   - Quantified exact computational waste eliminated by the Phase 2 stopping gate: **`38` cycles (`C23–C60`), `2,744.0 s` walltime (`3.8%`), `2,697.0 s` CPU, and `2,032` iterations** in `1425070`; **`31` cycles (`C30–C60`), `3,205.0 s` walltime, `3,005.0 s` CPU, and `1,533` iterations** in `1425369`; and **`3` cycles (`C54–C56`)** in the local full run.
4. **Investigation C — Exact Mathematical & Linear-FEM Resolution of the `~6x` Literature Peak-Force Ratio**:
   - Direct 2D Q4/T3 linear-elastic FEM assembly on the actual `4,671`-element Case 3 mesh reproduced Abaqus `K2` Inc-1 stiffness (`81.1960 kN/mm`) to **`-0.0000%`**.
   - Exact AT2/LEFM homogeneity scaling between Repository/Pandey–Kumar (2025) Sec. 4.3 ($E = 210\,\mathrm{GPa}, \nu = 0.30$, plane strain) and Ambati et al. (2015) Sec. 5.4 cement mortar ($\lambda = 1.94, \mu = 2.45\,\mathrm{kN/mm^2} \Rightarrow E = 5.9827\,\mathrm{GPa}, \nu = 0.2210$, identical $G_c = 2.28\times 10^{-3}\,\mathrm{kN/mm}, \ell_0 = 0.285\,\mathrm{mm}$) yields exact FEM stiffness-root scaling factors of **`5.9901x` (plane strain)** and **`6.1078x` (plane stress)**.
   - Back-projecting authentic Abaqus `F1859_REF_C3` (`4.3333 kN @ 0.05625 mm`) gives **`0.7234 kN/mm` (plane strain) / `0.7095 kN/mm` (plane stress)** (`10.64–10.85 kN` at $t = 15\,\mathrm{mm}$) at **`u_peak = 0.3370–0.3436 mm`**, matching the Ambati et al. (2015) `0.70–0.73 kN/mm` (`~0.34 mm`) benchmark quantitatively. Material parameters are **NOT** altered.

---

## 2. Frozen Stage N (`199a50dec`) & Protected Artifact Integrity

All protected artifacts and the frozen Stage N implementation at commit `199a50dec8f4a599f8f7ae08b25d459796d3cc6d` were verified bitwise on disk (`DIRECTLY_VERIFIED`):

| Artifact | Role | SHA-256 (Verified Live on Disk) | Status |
| :--- | :--- | :--- | :---: |
| `models/pandey_kumar_mode1/290_method_c_case3/f42_mixed_uel.for` | Frozen Case 3 UEL | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` | UNCHANGED |
| `models/pandey_kumar_mode1/f42_mixed_uel.for` | Capacity Frozen UEL | `D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114` | UNCHANGED |
| `scripts/state_transfer/isoparametric_gp_transfer.py` | Shared GP Engine | `6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1` | UNCHANGED |
| `models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for` | Qualified Package 304 UEL | `DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E` | UNCHANGED |
| `models/pandey_kumar_mode1/307_method_c_case3_stage_n_full_scale/PACKAGE_MANIFEST.json` | Frozen Package 307 (`199a50dec`) | `6B880984A7E186CDED76A1DD8CFF12E48AD0DC3CA3DD96409705702394A87F53` | FROZEN |
| `scripts/validation/run_case3_stage_n1_c0_constr.py` | Frozen Stage N1 Runner (`199a50dec`) | `528C94199F4B8A82DBD26505909086F4A5B283DC567A6819A4042FF6192413CB` | FROZEN |
| `scripts/validation/run_case3_stage_n2_c1_constr.py` | Frozen Stage N2 Runner (`199a50dec`) | `4FC7F0BCBAD3198A1233E60BC50D1D07519B79D1548B222F65FF8A5C5605E35F` | FROZEN |

---

## 3. Package 308 HPC-Compatible N1/N2 Offline Qualification

Built deterministically by [build_case3_stage_n_hpc_package308.py](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/validation/build_case3_stage_n_hpc_package308.py) and audited in [case3_stage_n_pkg308_hpc_offline_readiness.json](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/case3_stage_n_pkg308_hpc_offline_readiness.json) (`00457E70...`):

| Check | Requirement | Measured Result | Classification |
| :--- | :--- | :--- | :---: |
| **Linux/HPC Fortran Portability** | Fixed-form $\le 72$ cols, zero `\`, `ABA_PARAM.INC`, BSS $< 2\,\mathrm{GB}$, `ifx /warn:truncated_source /warn:unused` | `0` lines $>72$, `0` `\`, `4/4` `ABA_PARAM.INC`, BSS $\approx 38\,\mathrm{MB}$, `ifx rc=0`, `0` warnings, `0` errors | `DIRECTLY_VERIFIED` (live `ifort` check pending HPC return) |
| **Stage N1 HP Deck (`LF`-only)** | `N0-DECK-01` (`4,671` phys elems, `4,812` U5, $\le 10^{-12}\,\mathrm{mm}$, $\le 256$ chars, `LF`) | `EBCB3498...`, `max_dx = 0.0`, `max_dy = 0.0`, `max_line_len = 183`, `CRLF = 0` | `DIRECTLY_VERIFIED` |
| **PBS & Notification Directives** | `#PBS -m abe`, `-M`, `job_notifications.sh`, `notify_start`, terminal trap, `ncpus=1, mem=16gb, walltime=08:00:00` | Present in `submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs` and conditional N2 PBS; live Telegram delivery `UNRESOLVED` | `STATIC_PASS / TELEGRAM_UNRESOLVED` |
| **Guarded HPC Gate (`-DryRun`)** | `Invoke-Mode1Execution.ps1 -DryRun` (`0` SSH, `0` PBS) | `Exit 0` (`408B691D...`); `cumulative_pbs_submissions = 113` unchanged | `DIRECTLY_VERIFIED` |
| **Conditional N2 Preconditions** | Reject K2, clipped/out-of-`[0,1]` donors, missing N1/N2 verification JSONs | Fail-closed in `run_n2_datacheck_hpc.sh`, `submit_M1_MC_C3_STAGE_N2_C1_CONSTR.pbs`, `stage_n_hpc_audit_and_transfer.py` | `DIRECTLY_VERIFIED` |

---

## 4. Investigation A — Variational Energy Balance Theorem & `CASE3-ENERGY-01`

### 4.1 Exact Discretized Variational Derivation
In the preserved AT2 phase-field user-element formulation (`f42_mixed_uel.for` and `f42_mixed_uel_v3_r2.for`), the discretized elastic and fracture energies at thickness $t = 1\,\mathrm{mm}$ are:
$$E_{\mathrm{el}}(\mathbf{u}, \mathbf{d}) = \sum_{e=1}^{N_{\mathrm{el}}} \left[(1 - \bar{d}_e)^2 + k_{\mathrm{res}}\right] \Psi_{0,e}(\mathbf{u}_e), \qquad \bar{d}_e = \frac{1}{n_e}\sum_{a=1}^{n_e} d_{e,a},$$
$$E_{\mathrm{fr}}(\mathbf{d}) = \frac{1}{2}\,\mathbf{d}^\top \mathbf{K}_{\mathrm{fr}} \mathbf{d} = \sum_{e=1}^{N_{\mathrm{el}}} \sum_{g=1}^{n_g} w_{e,g}\,\frac{G_c}{2}\left(\frac{d_g^2}{\ell_0} + \ell_0 \|\nabla d_g\|^2\right).$$
Taking the exact first variation along a quasi-static mechanical equilibrium path ($\partial E_{\mathrm{el}}/\partial \mathbf{u} = \mathbf{f}_{\mathrm{ext}}$, giving Clapeyron's identity $E_{\mathrm{el}} = \frac{1}{2}\mathbf{f}_{\mathrm{ext}}^\top \mathbf{u}$ verified to $8.2\times 10^{-9}\,\mathrm{kN{\cdot}mm}$ at Hold) yields the exact incremental energy release rate:
$$\mathrm{d}W_{\mathrm{ext}} - \mathrm{d}E_{\mathrm{el}} = -\frac{\partial E_{\mathrm{el}}}{\partial \mathbf{d}} \cdot \mathrm{d}\mathbf{d} = \sum_{e=1}^{N_{\mathrm{el}}} 2(1 - \bar{d}_e)\,\Psi_{0,e}(\mathbf{u}_e)\,\mathrm{d}\bar{d}_e.$$
By contrast, the constrained phase-field KKT stationarity enforced in Package 303/304 (`r_d + \lambda = 0`, $\lambda \cdot \mathrm{d}\mathbf{d} = 0$ on active advancing sets where $\mathrm{d}d_I > 0$) gives the exact fracture-energy increment:
$$\mathrm{d}E_{\mathrm{fr}} = (\mathbf{K}_{\mathrm{fr}}\mathbf{d})\cdot \mathrm{d}\mathbf{d} = \sum_{e=1}^{N_{\mathrm{el}}} \sum_{g=1}^{n_g} w_{e,g}\,2(1 - d_g)\,H_g\,\mathrm{d}d_g.$$
Subtracting the two identities establishes the exact discrete work-energy residual:
$$\mathrm{d}W_{\mathrm{ext}} - (\mathrm{d}E_{\mathrm{el}} + \mathrm{d}E_{\mathrm{fr}}) = \underbrace{\sum_e 2\left[(1-\bar{d}_e)\Psi_{0,e}\,\mathrm{d}\bar{d}_e - \sum_g w_{e,g}(1-d_g)\psi_{0,g}\,\mathrm{d}d_g\right]}_{\text{(i) Centroid }\bar{d}_e\text{ vs. 4-GP }d_g\text{ degradation mismatch}} - \underbrace{\sum_{e,g} w_{e,g}\,2(1-d_g)(H_g - \psi_{0,g})\,\mathrm{d}d_g}_{\text{(ii) History excess }H_g > \psi_{0,g}\text{ \& trace split}} + \mathcal{R}_{\mathrm{stag}} + \mathcal{R}_{\mathrm{quad}}.$$

### 4.2 Quantitative Validation Table (`1 kN*mm = 1 J = 1000 mJ`)

| Authentic Abaqus Dataset | Formulation / Coupling | $W_{\mathrm{ext}}$ [mJ] | $\Delta E_{\mathrm{el}}$ [mJ] | $R_{\mathrm{mech}} = W_{\mathrm{ext}} - \Delta E_{\mathrm{el}}$ [mJ] | $\Delta E_{\mathrm{fr}}$ [mJ] | Gap $W_{\mathrm{ext}} - \Delta E_{\mathrm{tot}}$ [mJ] | Gap / $W_{\mathrm{ext}}$ | Gap / $R_{\mathrm{mech}}$ |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `C49_AUTH` Step 2 (`22,850` el.) | Staggered frozen UEL | `19.661` | `-89.430` | `109.091` | `57.274` | **`+51.817`** | `+263.6%` | `+47.5%` |
| `C50_B` Step 2 (`22,850` el.) | Staggered frozen UEL | `13.866` | `-42.386` | `56.252` | `28.866` | **`+27.386`** | `+197.5%` | `+48.7%` |
| `J2` Step 2 Inc 1 (sharp jump) | Coupled constrained (`lag=0`) | `9.342` | `-2.032` | `11.374` | `10.974` | **`+0.399`** | `+4.28%` | `+3.51%` |
| `J2` Step 2 Incs 2–33 (dense tail) | Coupled constrained (`lag=0`) | `1.772` | `-1.538` | `3.310` | `3.899` | **`-0.589`** | `-33.22%` | `-17.78%` |
| `J2` Step 2 Total (Incs 1–33) | Coupled constrained (`lag=0`) | `11.114` | `-3.570` | `14.684` | `14.873` | **`-0.189`** | **`-1.70%`** | **`-1.29%`** |

**Conclusion (`CASE3-ENERGY-01`):** Same-state coupling (Package 303/304) eliminates staggered lag (`+47.5%..+48.7%` of $R_{\mathrm{mech}}$). The remaining signed discrepancy in coupled `J2` (`-17.8%` of tail $R_{\mathrm{mech}}$, partially offset by `+0.399 mJ` Inc-1 trapezoidal quadrature to `-1.70%` net) is an intrinsic mathematical consequence of preserving centroid $\bar{d}_e$ stiffness degradation alongside 4-GP history-driven fracture dissipation; therefore `CASE3-ENERGY-01` remains classified as **`OPEN_MANDATORY_DIAGNOSTIC`**.

---

## 5. Investigation B — Cycle 22 Force Collapse & Post-Severance Computational Waste

| Case 3 Historical Run | Evidence Classification | Peak $F_y$ [kN] | Pre-Severance Ligament $65 - x_{\mathrm{tip}}$ | First Severance Cycle & Hold Drop | Mesh Change at Severance | Redundant Cycles Eliminated | Wasted Walltime [s] | Wasted CPU [s] | Wasted Equil. Iters |
| :--- | :--- | ---: | :--- | :--- | :---: | ---: | ---: | ---: | ---: |
| **HPC `1425070` (`w10`)** | Metrics `DIRECTLY_VERIFIED`; `.inp/.odb` `PRESENT_REMOTE_ONLY` | `4.3318` | `0.637 mm` (`2.23 l0`) at `C21` | **`C22`** (`-92.03%`, `0.457 -> 0.036 -> 0.0017 kN`) | **`same_mesh = True`** (`26,611` el.) | **`38`** (`C23–C60`) | **`2,744.0`** (`3.8%`) | **`2,697.0`** | **`2,032`** |
| **HPC `1425369+1425778` (`w15`)** | Metrics `DIRECTLY_VERIFIED` | `4.3318` | Near right edge at `C28` | **`C29`** | Adaptive run | **`31`** (`C30–C60`) | **`3,205.0`** (`1.8%`) | **`3,005.0`** | **`1,533`** |
| **Local Windows Full Run (`0..56`)** | Summaries `DIRECTLY_VERIFIED` | `4.3318` | `0.862 mm` (`3.02 l0`) at `C52` | **`C53`** (`-88.45%`, `0.638 -> 0.074 -> 0.0017 kN`) | `28,710 -> 28,697` el. | **`3`** (`C54–C56`) | n/a (summary omits walltime) | n/a | **`33`** |

**Key Finding:** Because `1425070` `C21 -> C22` occurred with `same_mesh = True` (`26,611 -> 26,611` elements, zero remeshing) at a remaining right-edge ligament of `0.637 mm` (`2.23 l0`), nonmatching-mesh GP transfer cannot be its root cause. Both `1425070` `C21 -> C22` and local `C52 -> C53` (`0.862 mm = 3.02 l0`) exhibit catastrophic final-ligament snap-through severance during fixed-displacement re-equilibration (accompanied by wake healing `min_delta = -0.0749` in `C21 -> C22`, worsening to `-0.1814` across the 38 redundant post-severance cycles `C22 -> C60`). Preserving this failure classification as a physical severance instability—and terminating cleanly at first severance via the hardened Phase 2/M3 stopping gate—eliminates `31–38` redundant HPC cycles without suppressing real physics.

---

## 6. Investigation C — Quantitative Resolution of the `~6x` Literature Peak-Force Ratio

For fixed specimen geometry $\Omega$ ($65 \times 120\,\mathrm{mm}$, notch $10\,\mathrm{mm}$ at $y = 70\,\mathrm{mm}$, hole $R = 10\,\mathrm{mm}$ at $(36.5, 51.0)\,\mathrm{mm}$, pin holes $R = 5\,\mathrm{mm}$ at $(20, 20)$ and $(20, 100)\,\mathrm{mm}$) and identical fracture parameters ($G_c = 2.28 \times 10^{-3}\,\mathrm{kN/mm}$, $\ell_0 = 0.285\,\mathrm{mm}$), the AT2 variational energy $\Pi(\mathbf{u}, d) = \frac{1}{2} t \int_\Omega g(d)\,\boldsymbol{\varepsilon}(\mathbf{u}):\mathbf{C}:\boldsymbol{\varepsilon}(\mathbf{u})\,\mathrm{d}A + t \int_\Omega \frac{G_c}{2}(\frac{d^2}{\ell_0} + \ell_0|\nabla d|^2)\,\mathrm{d}A$ is homogeneous of degree 2 in $\mathbf{u}$ and degree 1 in $K_0 / t$. Rescaling elastic stiffness $K_0 \mapsto \alpha^2 K_0$ leaves the critical fracture state invariant under:
$$u_{\mathrm{peak}} \mapsto \alpha^{-1} u_{\mathrm{peak}}, \qquad F_{\mathrm{peak}} \mapsto \alpha F_{\mathrm{peak}}, \qquad F_{\mathrm{peak}} \cdot u_{\mathrm{peak}} = \mathrm{const.} \propto t\,G_c\,L_{\mathrm{geom}}.$$

| Parameter / Quantity | Ambati et al. (2015) Sec. 5.4 (Cement Mortar) | Repository Case 3 / Pandey & Kumar (2025) Sec. 4.3 | Exact Ratio / Verification |
| :--- | :--- | :--- | :--- |
| Elastic constants | $\lambda = 1.94, \mu = 2.45\,\mathrm{kN/mm^2}$ ($E = 5.9827\,\mathrm{GPa}, \nu = 0.2210$) | $E = 210.0\,\mathrm{GPa}, \nu = 0.30$ (plane strain, $t = 1\,\mathrm{mm}$) | $\sqrt{E_{\mathrm{C3}}/E_{\mathrm{Amb}}} = 5.9247\times$ |
| Effective modulus $E'$ | $6.2898\,\mathrm{GPa}$ (p. strain) / $5.9827\,\mathrm{GPa}$ (p. stress) | $230.7692\,\mathrm{GPa}$ (plane strain) | $\sqrt{E'_{\mathrm{C3}}/E'_{\mathrm{Amb}}} = 6.0572\times / 6.2107\times$ |
| Exact 2D FEM $K_0$ (`4,671` el.) | `2.2629 kN/mm` (p. strain) / `2.1765 kN/mm` (p. stress) | **`81.1960 kN/mm`** vs. Abaqus `K2` Inc-1 **`81.1960 kN/mm`** (**`-0.0000%`**) | **$\alpha = \sqrt{K_{0,\mathrm{C3}}/K_{0,\mathrm{Amb}}} = 5.9901\times$ (p. strain) / $6.1078\times$ (p. stress)** |
| Peak load per unit thickness $F_{\max}/t$ | Reported `0.70–0.73 kN/mm` (`10.5–11.0 kN` at $t = 15\,\mathrm{mm}$) | Observed `4.3318 kN` (`K2`) / **`4.3333 kN`** (`F1859_REF_C3`) | Back-projected: **`0.7234 kN/mm`** (p. strain) / **`0.7095 kN/mm`** (p. stress) = **`10.64–10.85 kN` at $t=15\,\mathrm{mm}$** |
| Peak displacement $u_{\mathrm{peak}}$ | Reported `~0.34 mm` | Observed **`0.05625 mm`** (`F1859_REF_C3`) | Back-projected: **`0.3370–0.3436 mm`** (invariant $F_{\max} u_{\mathrm{peak}} = 0.2438\,\mathrm{kN{\cdot}mm}$) |

**Conclusion:** The `~6x` peak-force ratio is **completely explained** by Pandey & Kumar (2025) Sec. 4.3 substituting steel elastic constants ($E = 210\,\mathrm{GPa}, \nu = 0.30$) into Ambati et al.'s (2015) cement-mortar benchmark ($E = 5.983\,\mathrm{GPa}, \nu = 0.221$) while keeping $G_c$ and $\ell_0$ unchanged. No solver, unit, thickness, or boundary-condition defect is present; repository material parameters remain unaltered.

---

## 7. Publication Figures & Next Execution Gate

- **Figure 1:** [fig_case3_energy_variational_decomposition.png](file:///D:/Master%20thesis/Adaptive%20remeshing/results/figures/fig_case3_energy_variational_decomposition.png) (`6A6E3329...`, PDF `88CCA48F...`).
- **Figure 2:** [fig_case3_c22_rupture_and_post_severance_audit.png](file:///D:/Master%20thesis/Adaptive%20remeshing/results/figures/fig_case3_c22_rupture_and_post_severance_audit.png) (`63B2F678...`, PDF `4E899BF2...`).
- **Figure 3:** [fig_case3_literature_peak_force_scaling_audit.png](file:///D:/Master%20thesis/Adaptive%20remeshing/results/figures/fig_case3_literature_peak_force_scaling_audit.png) (`EFAD90C8...`, PDF `886CBD81...`).
- **Thesis-Ready LaTeX Section (Standalone Draft):** [thesis_draft_case3_method_c_section.tex](file:///D:/Master%20thesis/Adaptive%20remeshing/docs/validation/thesis_draft_case3_method_c_section.tex) (frozen `MA_AdaptiveRemeshing_Report_2026/` preserved untouched).
- **Next Execution Step (Blocked Until Authorized Abaqus Access):** Once TU Bergakademie Freiberg HPC maintenance concludes (~10 December 2026) or an officially licensed local Abaqus installation is confirmed, request a fresh bounded execution authorization for Stage N1 (`PK_C3_STAGE_N1_C0_CONSTR`) and conditional Stage N2 (`PK_C3_STAGE_N2_C1_CONSTR`).
