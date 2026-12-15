#!/bin/bash
# Agent3 compute-node simulation inner script. Runs INSIDE the chroot (dispatched
# via remote_dispatch pattern with __SANDBOX_WSL__ baked in by the harness).
# Copies the staged payload from /work/seed_private/compute/ into the genuine
# RUN_DIR, stages an offline-path receipt (artifact path strings only; hashes
# unchanged) at the RUN receipt path, adapts ONLY the EXPECTED_DC_RECEIPT_SHA256
# pin line in a body COPY, then executes the PBS body verbatim. The abaqus shim
# (/work/shims/abaqus) writes SENTINEL_MARKER in the attempt dir; count echoed.
set +e
RUN=/scratchtemp/pr21vyci/runs/mode1_325_prosp/p1_final_runtime
mkdir -p "$RUN/attempts"
cp -a /work/seed_private/compute/. "$RUN/" 2>/dev/null
export HOME=/home/pruth_ubuntu
export PATH=/work/shims:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export PBS_JOBID=9999991.mmaster02 PBS_JOBNAME=P1_F11_SOLVE PBS_QUEUE=entry_imfdfkmq
export NOTIFICATION_MOCK_TELEGRAM=1 NOTIFICATION_CONFIG="$HOME/.config/adaptive-remeshing/notifications.env"
# Offline receipt at RUN path (chroot-local artifact paths; same hashes).
/usr/bin/python3 - <<'PYEOF'
import json, pathlib
run = pathlib.Path("/scratchtemp/pr21vyci/runs/mode1_325_prosp/p1_final_runtime")
rcpt = json.loads(pathlib.Path("/work/seed_private/compute/N2_DATACHECK_RECEIPT_P1_F11.json").read_text())
rcpt["dc_dat_path"] = "/work/seed_private/dc_P1_F11_DC.dat"
rcpt["dc_msg_path"] = "/work/seed_private/dc_P1_F11_DC.msg"
rcpt["dc_stdout_path"] = "/work/seed_private/dc_P1_F11_DC_stdout.log"
rcpt["exec_record_path"] = "/work/seed_private/dc_P1_F11_DC_exec_record.json"
attempt = run / "attempts" / "p1_f11_solve_9999991.mmaster02"
rcpt["attempt_inp_path"] = str(attempt / "PK_METHOD_C_CASE3_P1_F11.inp")
rcpt["attempt_uel_path"] = str(attempt / "f42_mixed_uel.for")
(run / "N2_DATACHECK_RECEIPT_P1_F11.json").write_text(json.dumps(rcpt, indent=2) + "\n")
print("OFFLINE_RECEIPT_STAGED")
PYEOF
LOCAL_SHA=$(/usr/bin/python3 -c 'import hashlib; print(hashlib.sha256(open("/scratchtemp/pr21vyci/runs/mode1_325_prosp/p1_final_runtime/N2_DATACHECK_RECEIPT_P1_F11.json","rb").read()).hexdigest().upper())')
echo "OFFLINE_RECEIPT_SHA=$LOCAL_SHA"
sed "s/^EXPECTED_DC_RECEIPT_SHA256=\".*\"/EXPECTED_DC_RECEIPT_SHA256=\"$LOCAL_SHA\"/" "$RUN/submit_P1_F11_SOLVE.pbs" > /tmp/pbs_offline.sh
echo "PBS_BODY_LINES=$(wc -l < /tmp/pbs_offline.sh)"
bash /tmp/pbs_offline.sh > /work/state/compute_stdout.log 2>&1
RC=$?
echo "PBS_BODY_RC=$RC"
cat /work/state/compute_stdout.log
N=$(find "$RUN/attempts" -name SENTINEL_MARKER 2>/dev/null | wc -l)
echo "SENTINEL_COUNT=$N"
if [ "$RC" -ne 0 ]; then
  if grep -q "job_notifications.sh SHA-256 mismatch" /work/state/compute_stdout.log || grep -q "n2_execution_guard.py SHA-256 mismatch" /work/state/compute_stdout.log; then echo "LAUNCH_BLOCKED_B04"; fi
  if grep -q "FATAL: staged solve manifest" /work/state/compute_stdout.log; then echo "LAUNCH_BLOCKED_ANCHOR"; fi
  if grep -q "binding" /work/state/compute_stdout.log; then echo "LAUNCH_BLOCKED_BINDING"; fi
fi
echo "SIM_DONE rc=$RC sentinel=$N"
