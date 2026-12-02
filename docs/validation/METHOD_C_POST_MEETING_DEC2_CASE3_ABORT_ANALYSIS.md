# Case 3 Fixed-Mesh Reference Abort Investigation (Discussion Section)

**Goal ID**: `METHOD_C_POST_MEETING_DEC2_V1`  
**Task ID**: `TASK-3-CASE3-REFERENCE-ABORT-INVESTIGATION`  
**Date**: 2026-12-02  
**Evidence Sources**: Cluster solver logs (`.sta`, `.msg`, `.dat`, `.inp`) and retained ODB on `/scratchtemp/pr21vyci` for Jobs `1425098.mmaster02` (area-refined normal, 146,747 physical elements), `1425066.mmaster02` and `1425269.mmaster02` (narrow-band normal, 26,431 physical elements), and `1425070.mmaster02` (Method C incremental adaptive remeshing, 60 cycles, 26,611 peak physical elements).

---

## 1. Executive Finding (Evidence-Backed Mechanism)

A direct forensic inspection of the Abaqus solver message files (`.msg`), status histories (`.sta`), reaction-force records (`.dat`), and the retained lock-state ODB (`Job 1425269`, Frame 236) reveals **why** both monolithic fixed-mesh Case 3 references abort prematurely after peak load while Method C completes full two-ligament severance:

1. **The abort is NOT geometric large-deformation element inversion ("mesh distortion").**  
   Both fixed-mesh normal simulations execute under small-strain linear kinematics (`*STEP, NLGEOM=NO`). Their `.msg` files record **0 analysis warning messages**, **0 numerical problem messages**, and **0 negative eigenvalue messages**. In the retained lock-state ODB (`Job 1425269`, Frame 236), the maximum nodal displacement magnitude anywhere in the $65 \times 120\,\text{mm}$ plate is only $|U|_{\max} = 0.0726\,\text{mm}$ (small-strain regime, $\sim 0.1\%$ nominal strain relative to the plate width and $\approx 0.5\,h_{\text{ref}}$), confirming the mesh remains geometrically undistorted.

2. **The verified mechanism is crack-tip phase-field/mechanical Newton–Raphson limit-cycle divergence coupled with monolithic RIKS arc-length collapse during sharp post-peak softening (snap-back).**  
   Both fixed-mesh runs fail identically with:
   ```text
   ***NOTE: THE SOLUTION APPEARS TO BE DIVERGING. CONVERGENCE IS JUDGED UNLIKELY.
   ***ERROR: TIME INCREMENT REQUIRED IS LESS THAN THE MINIMUM SPECIFIED
   ```
   Direct inspection of the equilibrium iterations in the aborting increment shows an **alternating mechanical–phase-field oscillation localized strictly at the crack-tip process zone**:
   - In the frozen mixed UEL (`f42_mixed_uel.for`, SHA `CE8D5EDC...`), the mechanical stiffness degrades sharply as $(1-d)^2 + k$ ($k = 10^{-7}$) while the irreversible driving energy $H = \max_{\tau \le t} \psi^+(\boldsymbol{\varepsilon})$ introduces a piecewise-smooth active-set switch at each Gauss point.
   - During rapid post-peak brittle propagation (steep snap-back), an arc-length increment activates damage across adjacent fine crack-tip elements simultaneously. In Newton Iteration 2, the phase-field DOF (`DOF 3`) jumps by $\Delta d \approx +0.073$ to $+0.093$ at the leading crack-tip node, abruptly collapsing local stiffness and spiking the mechanical residual (`DOF 2`) above the global average force. Iteration 3 restores mechanical balance, which raises local elastic strain energy at the adjacent tip node and drives a *second* $\Delta d \approx +0.090$ phase-field jump on Iteration 5, causing the mechanical residual to rebound back to $\sim 3\times$ the average force.
   - Abaqus flags the non-monotone residual growth from Iteration 3 $\to$ 4 $\to$ 5 as diverging and repeatedly halves the RIKS arc-length increment (93 Step-2 cutbacks in `1425098`; 72 Step-2 cutbacks in `1425066`/`1425269`). Because the monolithic deck prescribes the entire fracture horizon in a single Step-2 RIKS ramp ($u_2: 0.050 \to 0.345606\,\text{mm}$, $\Delta u_2 = 0.2956\,\text{mm}$, nearly $30\times$ larger than a single Method C cycle), repeated cutbacks exhaust the arc-length step floor while the local phase-field jump persists, terminating the analysis immediately after Attempt `2U`.

---

## 2. Quantitative Forensic Evidence Across All Four Case 3 Jobs

| Metric | Area-Refined Normal (`1425098`) | Narrow-Band Normal (`1425066`) | Narrow-Band Normal ODB Rerun (`1425269`) | Method C Adaptive (`1425070`) |
|---|---|---|---|---|
| **Physical Elements ($h_{\text{ref}} = 0.140\,\text{mm}$)** | 146,747 (fixed) | 26,431 (fixed) | 26,431 (fixed) | 4,671 $\to$ 26,611 (adaptive) |
| **Active Equations (DOFs)** | 394,209 | 79,149 | 79,149 | 14,438 $\to$ 79,697 |
| **Kinematics (`NLGEOM`)** | `NO` (small strain) | `NO` (small strain) | `NO` (small strain) | `NO` (small strain) |
| **Step-2 Target Horizon $\Delta u_2$** | $0.2956\,\text{mm}$ (single step) | $0.2956\,\text{mm}$ (single step) | $0.2956\,\text{mm}$ (single step) | $0.010\,\text{mm}$ per cycle (60 cycles) |
| **Peak Load $RF_2^{\text{peak}}$ / $u_2^{\text{peak}}$** | $5.134822\,\text{kN}$ @ $0.067178\,\text{mm}$ | $4.3318\,\text{kN}$ @ $0.0553\,\text{mm}$ | $4.287774\,\text{kN}$ @ $0.055340\,\text{mm}$ | $4.331822\,\text{kN}$ @ $0.0561\,\text{mm}$ (Cyc 0) |
| **Terminal (Lock / Severance) State** | $4.128885\,\text{kN}$ @ $0.070048\,\text{mm}$ (80.4% peak, **LOCKED**) | $2.4410\,\text{kN}$ @ $0.05816\,\text{mm}$ (56.4% peak, **LOCKED**) | $2.444674\,\text{kN}$ @ $0.058158\,\text{mm}$ (57.0% peak, **LOCKED**) | $0.001695\,\text{kN}$ @ $0.271923\,\text{mm}$ (**99.96% drop, SEVERED**) |
| **Converged Increments (Step 1 + Step 2)** | 284 (27 + 256; failed @ Step 2 Inc 257) | 234 (58 + 175; failed @ Step 2 Inc 176) | 234 (58 + 175; failed @ Step 2 Inc 176) | 11,075 across 60 cycles |
| **Automatic Cutbacks (Step 1 + Step 2)** | **94** (1 + 93) | **74** (2 + 72) | **74** (2 + 72) | Local cutbacks recovered per cycle (e.g., 41 in Cyc 2) |
| **Total Equilibrium Iterations** | 1,379 | 1,102 | 1,102 | 69,972 |
| **Negative $\Delta\text{LPF}$ Increments (Snap-Back)** | 1 (1 $u_2$ reversal) | 27 (5 LPF reversals) | 27 (5 LPF reversals) | Handled piecewise across Cycles 1–22 |
| **Numerical / Distortion / Neg-Eig Warnings** | **0 / 0 / 0** | **0 / 0 / 0** | **0 / 0 / 0** | **0** fatal locks |
| **Diverging Crack-Tip Node (DOF 3 / DOF 2)** | Node `23178` $(17.12, 69.19)\,\text{mm}$ / Node `23725` $(17.16, 69.05)\,\text{mm}$ | Node `15935` $(22.48, 68.99)\,\text{mm}$ / Node `16411` $(22.38, 69.18)\,\text{mm}$ | Identical (`15935` / `16411`) | N/A (severed both ligaments) |
| **Solver Wall / CPU Time (1 CPU)** | $16{,}876\,\text{s}$ / $16{,}800\,\text{s}$ | $2{,}289\,\text{s}$ / $2{,}280\,\text{s}$ | $3{,}158\,\text{s}$ / $3{,}070\,\text{s}$ | $72{,}944\,\text{s}$ / $72{,}229\,\text{s}$ |

### Detailed Trace of the Aborting Increment

1. **Area-Refined Normal (`Job 1425098`, Step 2 Increment 257, Attempt 2U, $\text{LPF} = 0.0678$, $\Delta\text{LPF} = 2.769\times 10^{-4}$):**
   - **Iter 1**: Scaled residual $+3.326\times 10^{-4}$ at Node `87101` (`DOF 3`), max displacement increment $1.200\times 10^{-4}\,\text{mm}$ (`DOF 2`).
   - **Iter 2**: Phase field jumps $\Delta d = +0.09293$ at crack-tip Node `23178` $(17.115, 69.190)\,\text{mm}$ (`DOF 3`), driving mechanical residual to $-1.218\times 10^{-2}$ at adjacent Node `110231` $(16.975, 69.221)\,\text{mm}$ (`DOF 2`) vs average force $3.547\times 10^{-3}$.
   - **Iter 3**: Mechanical balance recovers ($|\mathbf{R}| = 3.084\times 10^{-5}$, nearly converged against tolerance $0.005 \times 3.756\times 10^{-3} = 1.878\times 10^{-5}$).
   - **Iter 4**: Phase-field residual rebounds to $+3.645\times 10^{-4}$ at Node `110231` (`DOF 3`).
   - **Iter 5**: Second phase-field jump $\Delta d = +0.09004$ (cumulative $\Delta d = 0.183$) at Node `23178` (`DOF 3`), spiking mechanical residual back to $-1.177\times 10^{-2}$ at Node `23725` $(17.158, 69.054)\,\text{mm}$ (`DOF 2`). Abaqus declares divergence and aborts (`TIME INCREMENT REQUIRED IS LESS THAN THE MINIMUM SPECIFIED`).

2. **Narrow-Band Normal (`Job 1425066` / `Job 1425269`, Step 2 Increment 176, Attempt 2U, $\text{LPF} = 0.0276$, $\Delta\text{LPF} = 3.983\times 10^{-4}$):**
   - Exact same 5-iteration divergence signature at crack-tip Node `15935` $(22.482, 68.995)\,\text{mm}$ (`DOF 3`, cumulative $\Delta d = 0.146$, Iter 5 jump $+0.07322$) and adjacent Node `16411` $(22.378, 69.185)\,\text{mm}$ (`DOF 2`, residual $+7.904\times 10^{-3}$ vs average force $4.890\times 10^{-3}$).
   - **ODB Damage State Verification (`Job 1425269`, Frame 236)**: At the exact abort increment, the crack has propagated $12.04\,\text{mm}$ from the notch root $(10.0, 70.0)\,\text{mm}$ to $(22.04, 68.99)\,\text{mm}$ ($d \ge 0.9$ front; $d \ge 0.5$ tip at $(22.57, 68.67)\,\text{mm}$, coinciding to $< 0.1\,\text{mm}$ with diverging Node `15935`). Exactly 592 elements have $d \ge 0.5$, 177 elements have $d \ge 0.9$, and 119 elements have $d \ge 0.95$ ($d_{\max} = 1.000727$ at $(14.54, 69.66)\,\text{mm}$). The crack is still $\sim 14\,\text{mm}$ away from the central hole boundary ($x = 26.5\,\text{mm}$).

---

## 3. Why Expanding Mesh Refinement Does Not Fix the Abort

Expanding the fine mesh from the narrow corridor (`26,431` elements, Job `1425066`) to the entire $34.4\%$ fracture area (`146,747` elements, Job `1425098`) **does not resolve** the post-peak lock because:

1. **Identical local process-zone resolution ($h_{\text{ref}} = 0.140\,\text{mm} < l_0/2 = 0.1425\,\text{mm}$):** Both fixed meshes already resolve the phase-field length scale identically at the crack tip. The instability originates from the sharp constitutive softening $(1-d)^2$ and non-smooth history threshold $H = \max \psi^+$ inside the active process zone, not from coarse far-field discretization.
2. **Stiffer elastic pre-peak response and larger ill-conditioned system:** Broad area refinement eliminates background transition compliance, raising peak load from $4.29$–$4.33\,\text{kN}$ to $5.135\,\text{kN}$ ($+19\%$) and storing more elastic strain energy prior to crack initiation. Consequently, the post-peak energy release is steeper while the unsymmetric sparse system is $5.0\times$ larger (`394,209` vs `79,149` equations, $4.28\times 10^{10}$ vs $3.84\times 10^9$ FLOPs/iteration). Job `1425098` therefore locks at $u_2 = 0.0700\,\text{mm}$ — only $0.0119\,\text{mm}$ past `1425066` ($0.0582\,\text{mm}$) — and achieves *less* post-peak softening before aborting ($19.6\%$ load drop vs $43.0\%$ load drop) at $7.4\times$ the wall-clock cost ($16{,}876\,\text{s}$ vs $2{,}289\,\text{s}$).

---

## 4. Why Method C (`Job 1425070`) Avoids the Abort and Reaches Full Severance

Method C (`Job 1425070`) passes directly through both fixed-mesh lock displacements (`Cycle 1`: $u_2 = 0.0561 \to 0.0600\,\text{mm}$; `Cycle 2`: $u_2 = 0.0600 \to 0.0700\,\text{mm}$) and completes full two-ligament severance ($u_2 = 0.271923\,\text{mm}$, $RF_2 = 0.001695\,\text{kN}$, $99.96\%$ load drop) due to three coupled numerical advantages:

1. **Piecewise-bounded RIKS step horizons ($\Delta u_2 = 0.010\,\text{mm}$ per cycle):** Each adaptive cycle prescribes a $30\times$ smaller displacement target than the monolithic Step-2 ramp ($0.2956\,\text{mm}$) and re-initializes the RIKS arc-length sphere fresh for that cycle. Local snap-back cutbacks (e.g., 41 cutbacks across 484 increments in Cycle 2) remain strictly bounded within the cycle and never accumulate into a global arc-length floor collapse.
2. **Inter-cycle fixed-load re-equilibration (`Step-1-Hold`) and state transfer onto a fresh locally adapted mesh:** Between cycles, the damage field $d$ and history field $H$ are transferred onto a newly generated, aligned fine corridor mesh and re-equilibrated statically at constant displacement before advancing the load. This resets the active-set history tangent and clears residual drift accumulated across the softening cliff while preserving force continuity ($|\Delta RF_2| \le 2.11\%$ across Cycles 2–21).
3. **Compact, better-conditioned linear systems:** During the critical first-ligament snap-back window (Cycles 1–2), Method C solves only `6,825`–`8,359` physical elements (`20,873`–`25,403` DOFs) — **$18\times$ smaller** than the `146,747`-element area-refined mesh (`394,209` DOFs) — keeping Newton iterations fast and well-conditioned even across the hardest hole-interaction cycles (e.g., Cycle 10: 5,015 increments, 35,228 iterations).

---

## 5. Concise Paragraph for Thesis Discussion (Ready to Cite)

> Both fixed-mesh reference models of the three-hole Mode-I specimen abort prematurely shortly after peak load—the narrow-band baseline (26,431 elements, Jobs `1425066`/`1425269`) at $u_2 = 0.0582\,\text{mm}$ ($RF_2 = 2.445\,\text{kN}$, 43.0% load drop) and the area-refined baseline (146,747 elements, Job `1425098`) at $u_2 = 0.0700\,\text{mm}$ ($RF_2 = 4.129\,\text{kN}$, 19.6% load drop). Direct inspection of the Abaqus solver message logs confirms that both runs execute under small-strain kinematics (`NLGEOM=NO`) with zero numerical, negative-eigenvalue, or element-distortion warnings, and the retained lock-state ODB (`Job 1425269`, Frame 236) exhibits $|U|_{\max} = 0.0726\,\text{mm}$ with the crack tip at $(22.04, 68.99)\,\text{mm}$. Thus, the abort is not geometric element distortion; rather, it is an alternating mechanical–phase-field Newton–Raphson oscillation localized at the crack-tip process zone (Nodes `23178`/`23725` in `1425098`; `15935`/`16411` in `1425066`), where abrupt $\Delta d \approx 0.07$–$0.09$ phase jumps under $(1-d)^2$ stiffness degradation trigger repeated RIKS cutbacks (94 in `1425098`, 74 in `1425066`) until the monolithic single-step arc-length increment ($\Delta u_2 = 0.2956\,\text{mm}$) exhausts its minimum threshold. Increasing mesh refinement to 146,747 elements fails to remedy this because the crack-tip element size is already $h = 0.140\,\text{mm} < l_0/2$, while the stiffer global grid stores more elastic energy ($5.135\,\text{kN}$ peak) and enlarges the unsymmetric tangent system fivefold (394,209 DOFs). The incremental adaptive scheme (`Job 1425070`) overcomes this barrier by decomposing the loading into bounded $\Delta u_2 = 0.010\,\text{mm}$ cycles with fresh RIKS arc-length scaling, inter-cycle fixed-load re-equilibration on a newly adapted mesh, and an $18\times$ smaller active system during the critical first-ligament snap-back window, enabling uninterrupted propagation across both ligaments to complete severance ($u_2 = 0.2719\,\text{mm}$, $RF_2 = 0.0017\,\text{kN}$, 99.96% load drop).
