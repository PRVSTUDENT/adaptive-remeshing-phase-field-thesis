# Watchdog fix + start — 12 December 2026

Model used: muse-ember-1.1 (free), id `meta/muse-ember-1.1:free`, max effort.

Original fix commit: `6d9576e1df25236d6ce1bce399816bc2c95f1829`
(diff +348/-160). Independent review
`HND-METHODC-CASE3-WATCHDOG-FIX-HANDOFF-20261212-1810` returned
**REJECT / OPEN** (WD-R01..WD-R06). Its `next_instruction_to_antigravity`
demanded owner-controlled suspension BEFORE any unattended dispatch/relaunch
correction. That suspension was executed 18:17 (live watchdog task
`s1bdgt5g` stopped; no bridge files touched, no worker terminated).

Correction (this commit) closes WD-R01..R06:
1. Ownership = fresh repo transcript (header cwd) + live cmdc + ACTIVE_SESSION
   claim binding; flags never count. Missing leg => WAIT_AMBIGUOUS.
   Observed live: claim mismatch (op053 label vs 41e0ab7a) correctly WAITs.
2. Recovery gate: owner consent file (`watchdog_owner_consent.json`,
   allow_relaunch + future expiry) AND one validated OPEN decision AND
   DEAD_CLEAR AND bridge idle AND pre-launch revalidation (state, fresh
   task context, bridge, consent). Pending/invalid/WAIT/STOP => zero launch.
3. Instruction persisted as opaque artifact; fixed launcher reads it; no
   interpolation into code. Hostile round-trip byte-exact (90 chars).
4. Task context refreshed before review and before launch.
5. Evidence package committed (`project_coordination/watchdog_evidence/`
   with SHA-256 manifest); nothing invented.
6. Model: exit-0 + exact-line match required.

Start parameters (live run, now SUSPENDED): PID 5692, log
`watchdog_logs/watchdog_20261212_180749.log` (copy in evidence package),
window 18:07:49→06:07:49, 30-min checks. To resume unattended operation the
owner must create the consent file and a fresh APPROVE review must bind it.
Stop manually: `Stop-Process -Id 5692`.

Hard limits honored: PBS 138/142, no Abaqus/HPC/SSH, no direct
bridge_request.ready writes, no pending-transaction overwrite, no duplicate
spawns. Master goal OPEN; awaiting Muse's "stop goal completed" — explicitly
NOT received (decision was REJECT).

Addendum (19:17, second review): re-review handoff2
(HND-METHODC-CASE3-WATCHDOG-FIX-HANDOFF2-20261212-1830) returned
**REJECT / OPEN / WAIT** (WD2-01..WD2-08; WD-R05 resolved for accessibility).
Disposition: unattended recovery SUSPENDED and DEFERRED until owner reopens
after the scientific priority; consent creation NOT authorized by that
decision. Per its read-only reconciliation instruction: live watchdog
`s2kss9yr` stopped (19:17), zero further dispatches/launches authorized,
Op053 RELEASE6 separate approval explicitly preserved (not revoked/expanded),
PBS 138/142, master OPEN. Validated response archived alongside the draft.
