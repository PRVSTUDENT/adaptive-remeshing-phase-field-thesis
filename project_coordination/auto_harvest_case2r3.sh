#!/bin/bash
JOB="$1"
ATT="$2"
OUT="$ATT/harvest_auto"
mkdir -p "$OUT"
while qstat -f "$JOB" 2>/dev/null | grep -qE 'job_state = [RQH]'; do sleep 300; done
qstat -xf -F json "$JOB" > "$OUT/qstat_xf.json" 2>/dev/null
cp "$ATT"/PK_NORM_R3_CASE2R3_LONGQ_EQ.dat "$OUT/" 2>/dev/null
cp "$ATT"/PK_NORM_R3_CASE2R3_LONGQ_EQ.sta "$OUT/" 2>/dev/null
cp "$ATT"/PK_NORM_R3_CASE2R3_LONGQ_EQ.msg "$OUT/" 2>/dev/null
cp "$ATT"/PK_NORM_R3_CASE2R3_LONGQ_EQ.odb "$OUT/" 2>/dev/null
ls -l "$ATT" > "$OUT/attempt_listing.txt" 2>/dev/null
echo "AUTO_HARVEST_COMPLETE $(date -u +%FT%TZ)" > "$OUT/DONE"
