# Mathematical Algorithm Specification — Experimental Adaptive Increment Controller (V1)

## 1. Purpose and Scope

This document defines the mathematical formulation of the isolated experimental external adaptive increment controller (`METHOD_C_ADAPTIVE_INCREMENT_CONTROLLER_EXPERIMENT_V1`), extending the Method C workflow without altering `EXP_V5_R1` (`40D3803C...`), `FIX-13` (`donor_space_refiner_v2.py`), `F1852`, or the live execution controller (`Invoke-Mode1Execution.ps1`).

## 2. Two-Level Time/Load Discretization

Let $[u_0, u_{\mathrm{target}}]$ be an external loading interval ($\Delta u_{\mathrm{interval}} = u_{\mathrm{target}} - u_0 > 0$).

- **External controller advance ($k = 1, 2, \dots$)**: The controller proposes an external boundary displacement increment $\Delta u_k \in [\Delta u_{\min}, \Delta u_{\max}]$ clamped by $u_{\mathrm{rem}} = u_{\mathrm{target}} - u_k^{\mathrm{ext}}$ (with final-step tail tolerance so $u_{k+1}^{\mathrm{ext}} \le u_{\mathrm{target}}$).
- **Internal solver increments ($m = 1, \dots, M_k^{\mathrm{int}}$)**: Within a single external step $[u_k^{\mathrm{ext}}, u_k^{\mathrm{ext}} + \Delta u_k]$, Abaqus (or an offline solver backend) may perform $M_k^{\mathrm{int}} \ge 1$ internal increments, cumulative Newton/staggered iterations $I_k^{\mathrm{int}}$, and internal cutbacks $C_k^{\mathrm{int}}$. Internal increments are reported separately and never conflated with external controller advance count $K_{\mathrm{ext}}$.

## 3. Immutable Committed State and Transactional Rollback

At external step index $k$, the sole authoritative committed state is:

$$\mathcal{S}_k = \left(u_k^{\mathrm{ext}}, \mathbf{u}_k, d_k^{\mathrm{node}}, d_k^{\mathrm{elem}}, H_k^{\mathrm{GP}}, d_k^{\mathrm{LB}}, d_k^{\mathrm{UB}}, \mathcal{M}_k, E_k^{\mathrm{el}}, E_k^{\mathrm{frac}}, R_{F,k}\right)$$

protected by an immutable cryptographic digest $\mathrm{SHA256}(\mathcal{S}_k)$.

Every load-advance trial or remesh transition operates strictly on a deep copy $\mathcal{T} = \mathrm{clone}(\mathcal{S}_k)$:
1. If any convergence failure, non-finite value, residual breach, bound breach, irreversibility violation, history decrease, or energy imbalance occurs during a trial, $\mathcal{T}$ is discarded, $\mathcal{S}_k$ is asserted bit-identical via $\mathrm{SHA256}(\mathcal{S}_k)$, and $\Delta u$ is reduced:
   $$\Delta u^{\mathrm{next}} = \gamma_{\mathrm{cut}} \, \Delta u^{\mathrm{tried}}, \quad \gamma_{\mathrm{cut}} = 0.5.$$
2. If $\Delta u^{\mathrm{next}} < \Delta u_{\min}$ while $u_{\mathrm{rem}} > 10^{-12}$, the controller terminates fail-closed with `MIN_INCREMENT_EXHAUSTED` preserving $\mathcal{S}_k$.

### Explicit Native Rollback Classification
Within-run Abaqus retry rollback (`EXP_V5_R1` `LOP=1` `ITRIAL_RESET`) operates only inside one running job, whereas native cross-run Abaqus `*RESTART, READ` rollback remains **UNQUALIFIED** pending `EXP_V5_R1` native restart parity. `verify_native_rollback_qualification` enforces an empty authoritative allowlist (`AUTHORITATIVE_NATIVE_RESTART_ALLOWLIST = {}`) and unconditionally fails closed (`NATIVE_ROLLBACK_UNQUALIFIED`) against fabricated local certificates or arbitrary caller hashes.

### Hybrid Driving-Energy Formulation Provenance (R1-GAP-09)
The offline physical backend reproduces the exact `EXP_V5_R1` (`40D3803C...`) hybrid driving-energy split in `f42_mixed_uel_committed_obstacle_exp_v5_r1.for` (lines 1122–1123 & 1413–1414):
$$\psi_M^+(\boldsymbol{\varepsilon}) = \frac{1}{2} C_{12}^0 \langle \mathrm{tr}(\boldsymbol{\varepsilon}) \rangle_+^2 + C_{33}^0 (\varepsilon_{11}^2 + \varepsilon_{22}^2 + 2 \varepsilon_{12}^2), \qquad g(d_{\mathrm{elem}}) = (1 - \bar{d}_{\mathrm{elem}})^2 + k,$$
paired with element-centroid isotropic stiffness degradation rather than a principal-strain spectral split. Because $\psi_M^+$ and centroid degradation are hybrid-coupled rather than derived from one common variational potential, signed work–energy discrepancies decompose into external work quadrature ($\Delta W_{\mathrm{ext}}^{\mathrm{int}} - \Delta W_{\mathrm{ext}}^{\mathrm{outer}}$), staggered final-state equilibrium residual, irreversibility dissipation, and the hybrid constitutive residual.

## 4. Registered Admissibility Gates (Unchanged Tolerances)

A candidate trial state $\mathcal{T}$ produced from $\mathcal{S}_k$ over displacement advance $\Delta u = u^{\mathrm{trial}} - u_k^{\mathrm{ext}}$ is admissible iff ALL of:
1. **Finiteness & Convergence**: solver reports converged, all field/scalar outputs finite (`math.isfinite`).
2. **Mechanical Equilibrium**: free-DOF residual $\| \mathbf{T}_u^T \mathbf{K}(d^{\mathrm{elem}}) \mathbf{u} \|_{\infty} \le 10^{-7}\text{ kN}$ and global reaction balance $|R_F^{\mathrm{top}} + R_F^{\mathrm{bot}}| \le 10^{-7}\text{ kN}$.
3. **Constrained Phase-Field KKT**: $\| \mathbf{r}_{\mathrm{KKT}} \|_{\infty} \le 10^{-6}\text{ kN}\cdot\text{mm}$.
4. **Damage Bounds & Obstacle**: $-10^{-7} \le d_i \le 1 + 10^{-7}$ and $d_i \ge d_i^{\mathrm{LB}} - 10^{-7}$ for all nodes $i$.
5. **Pointwise Damage Irreversibility**: $\min_i (d_i^{\mathrm{trial}} - d_i^{(k)}) \ge -10^{-7}$ (not global max damage).
6. **GP History Monotonicity**: $\min_q (H_q^{\mathrm{trial}} - H_q^{(k)}) \ge -10^{-12}$ (all active Q4/T3 points).
7. **Chronological Work–Energy Accounting**:
   When a backend provides accepted internal substeps $\{(u_{k,j}, R_{F,k,j})\}_{j=1}^{M_k^{\mathrm{int}}}$, chronological external work is integrated piecewise over accepted substeps and compared directly with single-trapezoid endpoint work:
   $$\Delta W_{\mathrm{ext}}^{\mathrm{int}} = \sum_{j=1}^{M_k^{\mathrm{int}}} \frac{1}{2}\left(R_{F,k,j-1} + R_{F,k,j}\right)(u_{k,j} - u_{k,j-1}), \quad \left| (E_{\mathrm{el}}^{\mathrm{trial}} + E_{\mathrm{frac}}^{\mathrm{trial}} - E_{\mathrm{el},k} - E_{\mathrm{frac},k}) - \Delta W_{\mathrm{ext}} \right| \le 10^{-7}\text{ kN}\cdot\text{mm}.$$

**Matched-Load Continuity Distinction**: Across a genuine nonzero load advance ($\Delta u > 0$), force & energy continuity thresholds ($\pm 5\%$) are **NOT** applied because $\Delta R_F$ is physical response. Across a **matched-load remesh & fixed-load re-equilibration transition** ($\Delta u = 0$), the controller additionally enforces:
- 100% hierarchical parent-child continuum certification (`certify_hierarchical_continuum_preservation == CERTIFIED`, area fraction `1.0`),
- Fixed-load re-equilibration at held $u_{k+1}^{\mathrm{ext}}$ satisfying Gates 1–7, AND
- $\left| (R_{F,\mathrm{re\text{-}eq}} - R_{F,\mathrm{don}}) / R_{F,\mathrm{don}} \right| \times 100 \le 5.0\%$, $\left| (E_{\mathrm{el},\mathrm{re\text{-}eq}} - E_{\mathrm{el},\mathrm{don}}) / E_{\mathrm{el},\mathrm{don}} \right| \times 100 \le 5.0\%$, $\left| (E_{\mathrm{frac},\mathrm{re\text{-}eq}} - E_{\mathrm{frac},\mathrm{don}}) / E_{\mathrm{frac},\mathrm{don}} \right| \times 100 \le 5.0\%$.

If a conditional remesh fails re-equilibration or any matched-load gate, the remesh transaction rolls back to the already-committed pre-remesh state $\mathcal{S}_{k+1}$ (`REMESH_ROLLED_BACK`), retains raw failed receiver diagnostics in `rejected_diagnostics`, and explicitly flags `remesh_required_but_unresolved` if subsequent same-mesh fallback policy defers further remeshing while $d_{\max} \ge 0.50$.

## 5. Convergence-Controlled External Step Adaptation

After an accepted load advance (evaluated from $\mathcal{S}_{k+1}$ only):
- **Easy step**: internal cutbacks $C_k^{\mathrm{int}} = 0$, measured maximum internal iterations per increment $I_k^{\max} \le I_{\mathrm{easy}}$, and $\max|\Delta d_k| \le \Delta d_{\mathrm{easy}}$; after $p_{\mathrm{grow}}$ consecutive easy steps, expand $\Delta u_{k+1} = \min(\Delta u_{\max}, \gamma_{\mathrm{grow}} \Delta u_k)$.
- **Difficult step**: $C_k^{\mathrm{int}} > 0$ or $I_k^{\max} > I_{\mathrm{tight}}$ or $\max|\Delta d_k| > \Delta d_{\mathrm{tight}}$; tighten $\Delta u_{k+1} = \max(\Delta u_{\min}, \gamma_{\mathrm{shrink}} \Delta u_k)$ and reset easy streak to $0$.
- **Otherwise**: retain $\Delta u_{k+1} = \Delta u_k$.

Tail clamping ensures exact arrival at $u_{\mathrm{target}}$ (including splitting the penultimate step if needed so the final increment does not fall artificially below $\Delta u_{\min}$ unless $u_{\mathrm{rem}} < \Delta u_{\min}$ initially).

## 6. Decoupled Conditional Damage-Driven Remeshing

Only AFTER $\mathcal{S}_{k+1}$ is committed: evaluate `should_remesh(S_{k+1})` strictly from accepted $\mathcal{S}_{k+1}$ fields:
- Active damage trigger (`max(d_{k+1}) >= 0.50` F1852 envelope) AND unrefined candidate set $\Omega_{\mathrm{mark}}(\mathcal{S}_{k+1}) = \text{select\_causal\_refinement\_eids}(\mathcal{S}_{k+1}) \neq \emptyset$ (bounded by `max_remesh_cycles` and `allowed_max_level`), reusing `donor_space_refiner_v2.py` (`FIX-13`).
- Trial state is NEVER used to mark elements or alter committed $\mathcal{S}_k$.

## 7. Proposed Case 1 Experimental Settings (Not Universal Parameters)

For the Case 1 experimental campaign (`EXP-01`), the initial controller parameterisation is:
- $\Delta u_{\mathrm{init}} = 5.0 \times 10^{-5}\text{ mm}$ ($0.00005\text{ mm}$)
- $\Delta u_{\max} = 2.0 \times 10^{-4}\text{ mm}$ ($0.0002\text{ mm}$)
- $\Delta u_{\min} = 1.0 \times 10^{-6}\text{ mm}$ ($0.000001\text{ mm}$)
- Reduction factor $\gamma_{\mathrm{shrink}} = \gamma_{\mathrm{cut}} = 0.5$
- Growth factor $\gamma_{\mathrm{grow}} = 1.25$ triggered after $p_{\mathrm{grow}} = 3$ consecutive easy accepted advances.

These values are proposed experimental settings for Case 1 over `[0.00885, 0.00985] mm`, not validated universal parameters across benchmarks. Case 2 and canonical seven-hole Case 4 intervals and initial step sizes are justified individually against their respective donor step transitions and snap-back/localization scales.

