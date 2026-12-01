#!/bin/bash
set -euo pipefail
cd /scratchtemp/pr21vyci/runs/case3_normal_narrow_band_odb
JID=$(qsub submit_case3_narrow_band_odb.pbs)
echo "SUBMITTED_ODB_RERUN=${JID}"
if [ -f job_notifications.sh ]; then
    source ./job_notifications.sh
    notification_load_config && notify_submitted "PK_C3_N_ODB" "${JID}" || true
fi
