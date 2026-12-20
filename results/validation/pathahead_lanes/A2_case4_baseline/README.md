# Lane A2 — Case 4 path-ahead BASELINE (exact Case 2 recipe, 7 holes)

Owner/writer: Command Code (Muse / muse-ember-1.1), sole writer. Free subagents read-only only.

Scope: Case 4 seven-hole plate (1x1 mm; 7 holes: (0.15,0.40,r0.10), (0.50,0.55,r0.10), (0.85,0.50,r0.10), (0.30,0.60,r0.05), (0.70,0.60,r0.05), (0.40,0.35,r0.05), (0.65,0.35,r0.05); no slit/notch; E=210 GPa, nu=0.3, Gc=0.0027 kN/mm, l0=0.0080 mm, k=1e-7; Normal partial peak 0.740600 kN, longq pending — disclose).
Recipe: fresh refined virgin donor (Case 4 interpretation: damage-agnostic refinement around all 7 hole annuli to h<=l0/2, no predefined crack path; max_d~0.30 causal trigger); path-ahead hard gate with hole-annulus active when tip within 4*l0 of ANY of the 7 hole rims; BC collar 10 rings; truncate at first trigger; held-out tail; rollback half-advance on >5% hold breach; healing=0; monotonic-u2; per-cycle images + bridge handoff; loop to severance RF2<=5% peak.
