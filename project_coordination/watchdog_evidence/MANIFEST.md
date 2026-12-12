# Watchdog evidence package (WD-R05 closure) — 12 December 2026

Model used: muse-ember-1.1 (free), id `meta/muse-ember-1.1:free`.

These are byte copies of the original runtime logs (originals remain under
`project_coordination/watchdog_logs/`, gitignored; copies committed here so
reviewers can verify at the pinned commit). No historical log is invented;
the WD-R05 MISSING verdicts applied to the `6d9576e1d` commit, which did not
contain them.

| File | SHA-256 | Proves |
|---|---|---|
| `watchdog_live_20261212_180749.log` | 1FDF976E67A533D99B0D6436AD950766ED9C453BD0A893CE0B414BB5356BAAE0 | Prior live run: HEALTHY first check bound to session 41e0ab7a (slug from disk) |
| `dryrun_healthy_20261212_180558.log` | A5B1815E7F0C7274A7C10B874C19FD06C003AADAF2D6D0E4F1943BB496E01C62 | Healthy DryRun: correct slug/session, 0 restarts, no dispatch |
| `dryrun_dead_20261212_180636.log` | 73A268585F01B7AD66A2CC5206595F969636FFCC4B3B6ED679BEDAA0C3C2F7DC | Prior simulated-dead DryRun (pre-correction behavior; superseded) |
| `watchdog_20261212_182245.log` | 27ADCBC67BB7B98223298E80F597B6F0A37377D601CF786E469EEE9CF74A2065 | Corrected: WAIT_AMBIGUOUS (claim mismatch: active session_id is the non-UUID op053_release4_dispatch label, transcript 41e0ab7a) |
| `watchdog_20261212_182250.log` | C43EF49D94AFF898974FDDA142C165AA9CEDBC75F07E72CDD0A2D456FFF85697 | Corrected: DEAD_CLEAR + no owner consent => WAIT_NO_CONSENT, zero dispatch/launch |
| `watchdog_20261212_182254.log` | 04159856F06F7AA41A0DFD78C51851F3DCC101A137907E72F236187522C2FB93 | Corrected: STALE_ONLY => log once, no review, no launch |

Additional correction verification (same session, terminal-visible):
- Opaque instruction round-trip with hostile content
  (`$(calc)`, backticks, quotes, `;`, `|`, `&&`) read back byte-exact:
  `ROUNDTRIP_EXACT=True len=90`.
- Bridge untouched by all DryRuns: `bridge_request.ready` was owned by a
  concurrent Op053 transaction throughout the tests; watchdog state mtime
  unchanged (18:07:52) across DryRuns. Zero launches, zero publications.
- Mutex: holder test printed "Another watchdog instance is already running; exiting."

Owner-requested live test (2026-12-12 19:11, main terminal = Op053 session
541dff02 idle-at-prompt, transcript 19:04, process alive):

| File | SHA-256 | Proves |
|---|---|---|
| `watchdog_20261212_191158_T1_live.log` | CB9FFEB70F532026F7DA1800601923F1A2522A069FB18C32D7121BA74F429A66 | Live: WAIT_AMBIGUOUS (ACTIVE_SESSION released), zero dispatch/launch |
| `watchdog_20261212_191203_T2_simdead.log` | AD489C09D97C5B47F5C3D1B6C0BE3B8C906938E5B06CEA73A7DA35AEFD862656 | Sim-dead+consent: DEAD_CLEAR, one WOULD publish, pre-launch gate_ok=True, exactly one WOULD launch |
| `watchdog_20261212_191207_T3_simstale.log` | E99C3D267A032D80999F20D9B95289B4537E6639E091B7050FF353BFC5729F55 | Sim-stale: STALE_ONLY, no review, no launch |

Post-test: bridge fully idle (no request/lock/response), state mtime
unchanged (18:07:52), cmdc procs still 3 (no real launch), task OPEN 138/142.

Accounting: PBS cumulative 138/142 (from ACTIVE_TASK.json); zero submissions;
no Abaqus/HPC/SSH. Unattended dispatch/relaunch SUSPENDED (live watchdog
stopped 18:17) pending owner consent file + fresh review.
