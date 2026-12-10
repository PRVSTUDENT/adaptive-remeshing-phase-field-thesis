# PRV Adaptive Remeshing — Claude Code

@AGENTS.md

The canonical project state is maintained in project_coordination/.

Before taking any action, follow the startup and ownership protocol:
read project_coordination/START_HERE.md, CURRENT_STATE.md, ACTIVE_SESSION.json,
ACTIVE_TASK.json, TASK_LEDGER.csv, HPC_JOB_LEDGER.csv, ARTIFACT_REGISTRY.csv
and docs/project/PROJECT_PHASE_CHECKLIST.md; verify no other agent owns the
session; claim it with the exact task, starting commit and allowed write scope;
preserve every pre-existing dirty path.

Claude is registered as execution agent identity `claude` in
project_coordination/PROTOCOL_VERSION.json and AGENT_PROTOCOL.md (added 2026-12-10
by user takeover directive; codex, grok and gemini-antigravity are preserved).

Claude must use the existing independent ChatGPT/Muse review bridge
(.agents/scripts/Invoke-ChatGPTBridge.ps1, .agents/scripts/bridge_rules.txt,
bridge_research_policy.json) and the HPC execution controller
scripts/hpc/Invoke-Mode1Execution.ps1.

A completed local task is not a completed master research goal.

Never declare research completion without the validated final independent review
(decision=APPROVE, master_goal_status=COMPLETE, action=STOP from the matching
bridge response). Never emit <!-- GOAL_COMPLETE --> for a subtask, a blocked
state or a local assessment.

Strict local/offline work during the active bounded diagnostic: zero additional
PBS submissions (cumulative count preserved at 138), frozen UEL and production
input deck immutable, no tolerance relaxation, no remeshing, no load-target
change.
