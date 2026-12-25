# F1859 Chapter 3 Case 3 Job 2 rerun R1 — solver-control diff

## Authoritative source decks
- Original Job 2: `models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/job2_adaptive_case3/PK_F1859_J2_C3.inp` (mesh 45,009 physical elements: CPE4 43,790 + CPE3 1,219; UEL `f42_native_miseseri_interface_v1.for` sha256 E5C98B6F601B1CD586571F8E24F357D15ABBD1C5D5487B52903BA249734279B2).
- BAND8 fixed-mesh reference deck: `models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_longq/case3_band8/solve/PK_NORMAL_R3_CASE3.inp` (152,876 quad band mesh; different mesh/UEL, used only as solver-control reference).

## Rerun deck
`models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/rerun_r1/solve/PK_F1859_J2_C3_RERUN.inp`
sha256 `96E8FB3CDE8596D8307211712BE31BE5CFC5B6CAA0AFD7DCCD19EC43E231AAC2`
UEL unchanged `f42_native_miseseri_interface_v1.for` sha256 `E5C98B6F601B1CD586571F8E24F357D15ABBD1C5D5487B52903BA249734279B2`

## Exact changed cards

| Block | Original Job 2 | Rerun R1 | BAND8 reference |
|---|---|---|---|
| Step-1 `*RESTART, WRITE, FREQUENCY=1` | present | **removed** | absent (removed in BAND5) |
| Step-2 `*RESTART, WRITE, FREQUENCY=1` | present | **removed** | absent |
| Step-1 `*OUTPUT, FIELD, FREQUENCY=1` | 1 | **10** | 1 (only few increments) |
| Step-2 `*OUTPUT, FIELD, FREQUENCY=1` | 1 | **10** | 100 |
| Step-2 `*STATIC` line | `0.002, 1.0, 1.0e-8, 0.002` | **`.001, 1.0, 1.0e-8, .001`** | `.001, 1.0, 1.0e-8, .001` |
| Step-2 `*CONTROLS, PARAMETERS=TIME INCREMENTATION` | absent | **`20, 20, 25, 35, 30, 15, 50, 10`** | identical |
| Step-2 `*CONTROLS, PARAMETERS=LINE SEARCH` | absent | **`4`** | identical |
| Step-2 `*STEP ... INC=` | `20000` | **`100000`** | `20000` |

Justification of increment sizes: BAND8 with `dtmin=1e-8`, initial/max `.001` and I_G=15 progressed through the softening plateau where the original `.002/.002` no-controls run stalled at u2≈0.056 mm. `.001` is retained as initial and maximum increment; `INC=100000` is ample for the unchanged 1.5 mm Step-2 target (≈1,500 increments at max size plus cutbacks).

## Unchanged (verified by mask/diff)
- Mesh: 45,009 physical elements (CPE4 43,790 + CPE3 1,219), nodes, connectivity.
- Geometry, three holes, notch, boundary conditions, prescribed displacements (Step-1 to u2=0.05 mm cosine ramp, Step-2 to 1.5 mm).
- Material parameters, phase-field formulation, UEL `f42_native_miseseri_interface_v1.for`, section/property cards.
- `*NODE PRINT, FREQ=1, NSET=N_RP` `U2, RF2` retained in both steps for every-increment RF-u from (0,0).
- Loading target and all physics cards unchanged; no remeshing.

## Submission record
- Datacheck (technical bug fix): 1431530 failed Exit 127 before Abaqus because the PBS hash-check called `python` instead of `python3`; fixed to `python3`, restaged.
- Datacheck: **1431532.mmaster02** — `Abaqus JOB F1859_J2_C3_RERUN_R1 COMPLETED`, rc=0.
- Solve: **1431533.mmaster02** — running longq (168 h, 1 CPU, 16 GB), PBS `F1859_J2_C3_RERUN_R1_SOLVE`.
- Cluster-side auto-harvest watcher installed (nohup) polling 1431533 every 300 s and copying dat/sta/msg/odb/qstat at terminal.
- Existing jobs 1431457 (BAND8) and 1431472 (Case 2 fixed rerun) untouched.
- model_used: commandcode-deepseek-v4.1-flash.
