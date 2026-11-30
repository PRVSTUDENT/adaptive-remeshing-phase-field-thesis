#!/bin/bash
set -e

RECEIPT_FILE="/scratchtemp/pr21vyci/runs/cost_analysis_extended/resubmit_job_ids.txt"
rm -f "$RECEIPT_FILE"

echo "Submitting novel_method_c..."
ID1=$(/opt/pbs/bin/qsub /scratchtemp/pr21vyci/runs/cost_analysis_extended/novel_method_c/submit_novel_method_c.pbs)
echo "novel_method_c: $ID1" >> "$RECEIPT_FILE"

echo "Submitting complex1_method_c..."
ID2=$(/opt/pbs/bin/qsub /scratchtemp/pr21vyci/runs/cost_analysis_extended/complex1_method_c/submit_complex1_method_c.pbs)
echo "complex1_method_c: $ID2" >> "$RECEIPT_FILE"

echo "Submitting complex2_method_c..."
ID3=$(/opt/pbs/bin/qsub /scratchtemp/pr21vyci/runs/cost_analysis_extended/complex2_method_c/submit_complex2_method_c.pbs)
echo "complex2_method_c: $ID3" >> "$RECEIPT_FILE"

echo "Submitting complex3_method_c..."
ID4=$(/opt/pbs/bin/qsub /scratchtemp/pr21vyci/runs/cost_analysis_extended/complex3_method_c/submit_complex3_method_c.pbs)
echo "complex3_method_c: $ID4" >> "$RECEIPT_FILE"

cat "$RECEIPT_FILE"
