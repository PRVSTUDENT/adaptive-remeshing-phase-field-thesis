# Lane A1 — Case 1 path-ahead BASELINE (exact Case 2 recipe)

Owner/writer: Command Code (Muse / muse-ember-1.1), sole writer. Free subagents read-only only.

Scope: Case 1 (single edge slit x<=0.5 at y=0.5, no holes; E=210 GPa, nu=0.3, Gc=0.0027 kN/mm, l0=0.0075 mm, k=1e-7; Normal peak 0.793233 kN).
Recipe: fresh refined virgin donor (notch band h<=l0/2, max_d~0.30 causal trigger); path-ahead hard gate every increment (tip within 2*l0 of coarse edge OR h>l0/2 within 4*l0 ahead OR hole-annulus n/a); BC collar 10 rings; truncate at first trigger; held-out tail; rollback half-advance on >5% hold breach; healing=0; monotonic-u2; anti-hardcoding (damage-derived ROI only, no predefined path); per-cycle GitHub images + bridge handoff; loop to severance RF2<=5% peak.

Existing assets: Case 1 V8 refined donor package `P0_case1_c00_exp5_r2_donor_v8_h05_entryq` (3367 el, 3335 nodes, notch band h<=l0/2, offline-prep manifests) and old Case 1 cycle builders (R125 recipe) — path-ahead baseline stack to be built in this lane folder.
