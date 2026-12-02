#!/bin/bash
set -euo pipefail
SRC="/scratchtemp/pr21vyci/runs/post_meeting_dec2/case1_final_stage"
DIR="/scratchtemp/pr21vyci/runs/post_meeting_dec2/case1_final_stage_entryq"
mkdir -p "${DIR}"
cp "${SRC}/f42_mixed_uel.for" "${SRC}/job_notifications.sh" \
   "${SRC}/PK_METHOD_C_CASE1_COARSE_JOB1.inp" "${SRC}/PK_METHOD_C_CASE1_COARSE_PHYS.inp" \
   "${SRC}/case1_single_job_orchestrator.py" "${SRC}/generate_case1_adaptive_corridor_mesh.py" "${DIR}/"
sed -i 's/\r$//' "${DIR}/submit_case1_final_stage.pbs"
chmod +x "${DIR}/submit_case1_final_stage.pbs"
source "${DIR}/job_notifications.sh"
notification_load_config
JID=$(qsub "${DIR}/submit_case1_final_stage.pbs")
echo "SUBMITTED_JOB=${JID}"
notify_submitted "${JID}" "PK_C1_MC_FIN2" "entryq" || true
sleep 5
qstat -u pr21vyci
