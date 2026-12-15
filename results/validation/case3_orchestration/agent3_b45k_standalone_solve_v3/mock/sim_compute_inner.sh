#!/bin/bash
# Compute-node simulation for the B45K standalone SOLVE qualification: executes
# the STAGED submit_C3_B45K_RIKS_SOLVE.pbs body VERBATIM against the persistent
# mock RUN_DIR (mockfs/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1)
# with PATH shims. The abaqus shim writes SENTINEL_MARKER in the attempt stage
# dir; its count is echoed as SENTINEL_COUNT. The producer-deployed
# M1_MC_C3_SOLVE_BINDING.json bytes are read by the real verifier verbatim.
set +e
RUN=/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1
export HOME=/home/pruth_ubuntu
export PATH=/work/shims:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export PBS_JOBID=9999991.mmaster02 PBS_JOBNAME=C3_B45K_RIKS_SOLVE PBS_QUEUE=entry_imfdfkmq
export NOTIFICATION_MOCK_TELEGRAM=1 NOTIFICATION_CONFIG="$HOME/.config/adaptive-remeshing/notifications.env"
cd "$RUN"
bash "$RUN/submit_C3_B45K_RIKS_SOLVE.pbs" > /work/state/compute_stdout.log 2>&1
RC=$?
echo "PBS_BODY_RC=$RC"
cat /work/state/compute_stdout.log
N=$(find "$RUN/attempts" -name SENTINEL_MARKER 2>/dev/null | wc -l)
echo "SENTINEL_COUNT=$N"
if grep -q "C3_STANDALONE_SOLVE_BINDING_VERIFIED" /work/state/compute_stdout.log; then echo "VERIFIER_VERIFIED"; fi
if [ "$RC" -ne 0 ]; then
  if grep -q "C3_STANDALONE_SOLVE_BINDING_REJECTED" /work/state/compute_stdout.log; then echo "LAUNCH_BLOCKED_BINDING"; fi
  if grep -q "STAGING_NOT_EXCLUSIVE" /work/state/compute_stdout.log; then echo "LAUNCH_BLOCKED_STAGE"; fi
fi
echo "SIM_DONE rc=$RC sentinel=$N"
