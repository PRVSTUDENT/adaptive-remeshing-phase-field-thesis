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

Accounting: PBS cumulative 138/142 (from ACTIVE_TASK.json); zero submissions;
no Abaqus/HPC/SSH. Unattended dispatch/relaunch SUSPENDED (live watchdog
stopped 18:17) pending owner consent file + fresh review.
