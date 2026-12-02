#!/bin/bash
set -euo pipefail
DIR="/scratchtemp/pr21vyci/runs/post_meeting_dec2/case3_sensitivity_w15"
sed -i 's/\r$//' "${DIR}/submit_case3_sensitivity_w15.pbs"
chmod +x "${DIR}/submit_case3_sensitivity_w15.pbs"
source "${DIR}/job_notifications.sh"
notification_load_config
JID=$(qsub "${DIR}/submit_case3_sensitivity_w15.pbs")
echo "SUBMITTED_JOB=${JID}"
notify_submitted "${JID}" "PK_C3_SENS_W15" "entryq" || true
sleep 5
qstat -u pr21vyci
