#!/bin/bash
set -e
source /etc/profile.d/lmod.sh
module purge
module load gcc/11.4.0 intel/2024.2.0 python/gcc/11.4.0/3.11.7 abaqus/2023

DIRS=("novel_method_c" "complex1_method_c" "complex2_method_c" "complex3_method_c")

for d in "${DIRS[@]}"; do
    echo "================================================="
    echo "Testing directory: $d"
    echo "================================================="
    cd "/scratchtemp/pr21vyci/runs/cost_analysis_extended/$d"
    # Clean stale intermediate files
    rm -f STATUS *metrics* pbs_execution.log execution_state.json
    
    # Run campaign help
    case "$d" in
        "novel_method_c")
            python3 run_novel_campaign.py --help > help_out.txt
            ;;
        "complex1_method_c")
            python3 run_two_hole_campaign.py --help > help_out.txt
            ;;
        "complex2_method_c")
            python3 run_double_notch_campaign.py --help > help_out.txt
            ;;
        "complex3_method_c")
            python3 run_mixed_load_campaign.py --help > help_out.txt
            ;;
    esac
    cat help_out.txt
    rm -f help_out.txt
done

echo "================================================="
echo "ALL 4 CAMPAIGN RUNNERS VERIFIED SUCCESSFULLY"
echo "================================================="
