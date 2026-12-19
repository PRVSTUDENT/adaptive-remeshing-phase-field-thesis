# Autonomous Driver v1 Multi-Case Comparison Table

| Run | Job ID | Exit | Status | Acc/Rej | Elems (C0 -> End) | Peak RF2 [kN] | Final RF2 (% Peak) | Max abs(Hold Jump) [%] | Heal (d/H) | Ties | Walltime | Peak Mem |
|---|---|---:|---|---|---|---:|---:|---:|---|---:|---|---|
| Case 2 V5 (1-hole) | `1430233.mmaster02` | 0 | `COMPLETED_SEVERANCE` | 23/0 | 2906 -> 3310 | 0.6404 | 0.0313 (4.89%) | 4.899% | 0/0 | 0 | 01:30:04 | 9094448kb |
| Case 1 V1 (SENP, preserved snap stop) | `1430241.mmaster02` | 0 | `STOPPED_PHYSICAL_SNAP_EVENT` | 7/4 | 2906 -> 3264 | 1.0348 | 0.7116 (68.76%) | 3.158% | 0/0 | 0 | 00:59:42 | 5788688kb |
| Case 4 V1 (7-hole, preserved OOM) | `1430242.mmaster02` | 137 | `FAILED_OOM_EXIT_137` | 0/0 | — | — | — | — | — | — | 00:40:55 | 16777220kb |
| Case 4 V2 (7-hole) | `1430272.mmaster02` | 0 | `STOPPED_PHYSICAL_SNAP_EVENT` | 2/4 | 2566 -> 5888 | 0.7630 | 0.4982 (65.29%) | 2.796% | 0/0 | 0 | 00:54:01 | 7446300kb |
