# Session — Local vs HPC lineage reconciliation (2026-12-14, command-code)

Executor model: muse-ember-1.1. HEAD at start 309dc26ac. HOLD_AT_V3 preserved; 0 PBS/solves; read-only only.
Parallel PDF session files/claim untouched (unstaged Short-report modifications left in working tree).

## Findings (record: 325_c22_restart_investigation/LINEAGE_RECONCILIATION_LOCAL_vs_HPC.json, sha256 EF81A00F...)
- Video provenance VERIFIED: render_case3_adaptive_progression.py renders local_windows_full_run state JSONs (reconstructed d_nodal) + D:/mc3_local decks @REV 1d50f6a5; C53 labelled revised stop in script L116.
- IDENTICAL Cycle 0 (deck sha 1B3C9A62 both; outputs identical to all digits). Near-identical C1.
- DIVERGE at C2: local actual u2 frozen 0.060021 for C2-C20 (cutbacks=10/cycle, cutback-terminated; crack creeps by relaxation, tip 17->29mm) vs HPC nominal advance, cutbacks=0. Mechanism: orchestrator actual-target advance semantics + local solver cutback floor.
- Matched-u: at u=0.272 LOCAL RF=2.3027 tip arrested 37.96mm (hole) vs HPC RF=0.4574 near-severed. Local severance C53 u=0.345606 (+27% displacement vs HPC 0.2719). Local RF *rises* C31-C48 (hole arrest + reloading) - path-dependent branch, not a reference.
- Stopping: both loops continue past severance to cycle budget (local C54-56 tail; HPC C23-60 frozen tail, meshes frozen 26,611). Completion criteria exist (tip>=64 / RF<5% peak) but do not halt execution.
- Cycle-22 reassessment: consequence-amplified, not sole cause; earliest demonstrable inconsistency = Cycle 2 both lineages. C22R-C1 remains a valid component but insufficient alone; deterministic-branch reproduction (pinned orchestrator+solver, documented advance semantics, severance-aware stop) should precede/accompany it. Neither lineage validates Method C.

## Bridge
Handoff HND-C22R-LINEAGE-20261214-001 DryRun-validated (16,558 chars), NOT published: two PAD.AutomationServer instances still live (1848/30232, unchanged PIDs); no pending transaction. Packet preserved in session scratchpad. Prior Iter1 packet also preserved unpublished.

## Resume condition
Reconcile PAD to single consumer -> publish lineage packet -> execute validated next_instruction. No experiments before Decision A.
