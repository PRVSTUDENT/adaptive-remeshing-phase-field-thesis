#!/bin/bash
JOB="$1"
RUN="$2"
while qstat -f "$JOB" 2>/dev/null | grep -qE 'job_state = [RQH]'; do sleep 300; done
OUT="$RUN/harvest_auto"
mkdir -p "$OUT"
qstat -xf -F json "$JOB" > "$OUT/qstat_xf.json" 2>/dev/null
for suf in dat sta msg odb; do
  cp "$RUN/F1859_J2_C3_RERUN_R1.$suf" "$OUT/" 2>/dev/null
done
cp "$RUN/uel_energy_balance.csv" "$OUT/" 2>/dev/null
cp "$RUN/pbs_execution.log" "$OUT/" 2>/dev/null
ls -l "$RUN" > "$OUT/run_listing.txt" 2>/dev/null
echo "AUTO_HARVEST_COMPLETE $(date -u +%FT%TZ)" > "$OUT/DONE"
