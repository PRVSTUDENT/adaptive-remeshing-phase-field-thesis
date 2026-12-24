#!/bin/bash
JOB="$1"
ATT="$2"
OUT="$ATT/harvest_auto"
mkdir -p "$OUT"
while qstat -f "$JOB" 2>/dev/null | grep -qE 'job_state = [RQH]'; do sleep 300; done
qstat -xf -F json "$JOB" > "$OUT/qstat_xf.json" 2>/dev/null
cp "$ATT"/PK_NORM_R3_CASE3_BAND8_EQ.dat "$OUT/" 2>/dev/null
cp "$ATT"/PK_NORM_R3_CASE3_BAND8_EQ.sta "$OUT/" 2>/dev/null
cp "$ATT"/PK_NORM_R3_CASE3_BAND8_EQ.msg "$OUT/" 2>/dev/null
ls -l "$ATT" > "$OUT/attempt_listing.txt" 2>/dev/null
if [ -f "$ATT/normal_baseline_dat_curve.py" ]; then
  python3 "$ATT/normal_baseline_dat_curve.py" "$ATT/PK_NORM_R3_CASE3_BAND8_EQ.dat" "$OUT/curve.csv" "$OUT/curve.json" "$ATT/PK_NORM_R3_CASE3_BAND8_EQ.sta" TERMINAL_PBS_AUTO > "$OUT/curve_stdout.txt" 2>"$OUT/curve_stderr.txt"
fi
echo "AUTO_HARVEST_COMPLETE $(date -u +%FT%TZ)" > "$OUT/DONE"
