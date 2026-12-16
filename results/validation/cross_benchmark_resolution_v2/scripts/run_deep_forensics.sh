#!/bin/bash
set -euo pipefail
module purge || true
module load abaqus/2023 || true
/cluster/application/abaqus/2023/Commands/abaqus python /scratchtemp/pr21vyci/runs/mode1_case1_l1_c01_remesh/extract_c1_c2_c4_fields.py
tar -czf /scratchtemp/pr21vyci/runs/mode1_case1_l1_c01_remesh/deep_forensics_v2.tar.gz -C /scratchtemp/pr21vyci/runs/mode1_case1_l1_c01_remesh/deep_forensics_v2 .
ls -lh /scratchtemp/pr21vyci/runs/mode1_case1_l1_c01_remesh/deep_forensics_v2.tar.gz
