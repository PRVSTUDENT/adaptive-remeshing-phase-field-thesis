# Watchdog V3 verification — 12 December 2026

Model used: muse-ember-1.1 (free), id `meta/muse-ember-1.1:free`.

Package: `Downloads/CommandCode_Watchdog_v3.zip`
SHA-256 `B8BABB8983636D7F6BFA43548DA1C702E910AE785FE5FFF058103C8625334D44`
Extracted to `C:\Users\pruth\watchdog-v3\` (outside repo). All 8 entries in
`SHA256SUMS.txt` match recomputed hashes. Launcher defaults to read-only
`monitor`; `Publish-WatchdogReview.ps1` only calls the existing guarded
publisher and never touches ready files itself.

Windows verification (this machine, Python 3.13):
- `py_compile` watchdog.py / test_watchdog.py / verify_native_delivery.py — OK.
- `python -m unittest -v test_watchdog` — **21/21 passed** (0.249s).
- `verify_native_delivery.py --node ...` — **PASS** (argv boundaries +
  opaque artifact SHA-256; no cmdc launch).
- Read-only monitor (background task s3i9a9m5, then stopped): two
  `OBSERVED_ONLY` cycles listing live cmdc PIDs 15636/15296/23836,
  `bridge_idle=True`, transcript age 2s/18s as unbound telemetry.
  Log `project_coordination/watchdog_v3/monitor-f1a70d71d7fb4a58a658465c1b6465e6.log`
  SHA-256 `1EAD9F488D319874B813177E32CE23A02D6B23D5FCF6AFCDE584F3698249E5A2`.
  Note: short foreground runs vanished through the shell wrapper; background
  execution is the reliable way to run it here.

NOT done (by design): no `supervise` mode, no managed relaunch, no live
bridge publication, no interference with the running Op053 session.
Unattended recovery remains SUSPENDED/DEFERRED per handoff2 REJECT/WAIT
(WD2-01..06); V3 managed mode requires a fresh matching APPROVE and
exclusive writer ownership from an idle machine. Scientific priority
(Op053 RELEASE6) untouched. PBS 138/142; master OPEN.
