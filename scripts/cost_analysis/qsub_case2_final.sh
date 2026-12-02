#!/bin/bash
set -euo pipefail
DIR="/scratchtemp/pr21vyci/runs/post_meeting_dec2/case2_final_stage"
sed -i 's/\r$//' "${DIR}/submit_case2_final_stage.pbs"
chmod +x "${DIR}/submit_case2_final_stage.pbs"
source "${DIR}/job_notifications.sh"
notification_load_config
JID=$(qsub "${DIR}/submit_case2_final_stage.pbs")
echo "SUBMITTED_JOB=${JID}"
notify_submitted "${JID}" "PK_C2_MC_FINAL" "entryq" || true
sleep 5
qstat -u pr21vyci
