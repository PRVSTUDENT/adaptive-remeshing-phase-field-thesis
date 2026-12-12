# Command Code watchdog — 12 December 2026 (owner-requested)

Script: `scripts/validation/Invoke-CommandCodeWatchdog.ps1`
Window: 2026-12-12 18:00 → 2026-12-13 06:00 local (12 h), check every 30 min,
stale threshold 45 min. Background task `s0cf5lwh` (PID 13168 at start).
Logs: `project_coordination/watchdog_logs/` (per-run log + `watchdog_state.json`).

Health = a live `node.exe ... command-code/dist/index.mjs` process AND the
newest transcript in `~/.commandcode/projects/d-master-thesis-adaptive-remeshing/`
updated within 45 min. On death/staleness with no live process it opens a new
terminal in this repo, sets `CMD_ZDR=1`, runs `cmdc --yolo -c "resume"`
(`-c` = continue most recent session; docs-verified). It never spawns a
duplicate while a process is alive.

Bridge: on restart it calls the ONLY sanctioned publisher
`.agents/scripts/Invoke-ChatGPTBridge.ps1` (never writes
`bridge_request.ready` directly — AGENTS.md prohibits that). It skips
dispatch while a transaction is pending, archives an unconsumed
`bridge_response.ready` before dispatching, and treats only a validated
`master_goal_status=COMPLETE` inner response as goal achieved. Transport
failure preserves the transaction and keeps the goal OPEN. The watchdog runs
no PBS/Abaqus/HPC work; PBS stays 138/142.

DryRun verified 17:56: session healthy (live=3, transcript age 0 min), zero
restarts, bridge untouched except the pre-existing stale response.
