# F1859 Chapter 3 Case 3 Job 2 — rerun R2 solver-control diff

Authorised by independent review of R1: "Perform exactly one further bounded solver-control retry R2 on the unchanged 45,009-element Chapter 3 Case 3 Job 2 model. Change only Step-2 solver controls from R1: initial time increment 1e-4, maximum time increment 2.5e-4, dtmin 1e-12, retain BAND8 time-increment controls and LINE SEARCH=4, retain every-increment U2/RF2 history and sufficient field frames."

## Source and identity
- Original source deck: `models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/job2_adaptive_case3/PK_F1859_J2_C3.inp`
- R1 deck: `.../rerun_r1/solve/PK_F1859_J2_C3_RERUN.inp` (sha `96E8FB3C…`)
- R2 deck: `.../rerun_r2/solve/PK_F1859_J2_C3_RERUN.inp`, sha256 `AC2A3EF8C817BC9501B2890DFC8886309C9824CE82D386211CE354CEDA708E7C`
- UEL unchanged: `f42_native_miseseri_interface_v1.for`, sha256 `E5C98B6F601B1CD586571F8E24F357D15ABBD1C5D5487B52903BA249734279B2`
- Physical elements: 45,009 (CPE4 43,790 + CPE3 1,219); geometry, holes, notch, boundary conditions, prescribed displacements, material parameters, phase-field formulation and loading history unchanged.

## Exact changed card from R1 to R2

| Card | Original Job 2 | R1 | R2 |
|---|---|---|---|
| Step-2 `*STATIC` line | `0.002, 1.0, 1.0e-8, 0.002` | `.001, 1.0, 1.0e-8, .001` | **`0.0001, 1.0, 1.0e-12, 0.00025`** |
| Step-2 `*CONTROLS, PARAMETERS=TIME INCREMENTATION` | absent | `20, 20, 25, 35, 30, 15, 50, 10` | unchanged from R1 |
| Step-2 `*CONTROLS, PARAMETERS=LINE SEARCH` | absent | `4` | unchanged from R1 |
| `*RESTART, WRITE` both steps | present | removed | removed |
| FIELD output frequency both steps | 1 | 10 | 10 |
| Step-2 `INC` | 20000 | 100000 | 100000 |
| `*NODE PRINT, FREQ=1, NSET=N_RP` U2/RF2 | present | kept | kept |

No other card differs. Step-1 controls, boundary values and targets (Step-1 u2=0.05 mm, Step-2 u2=1.5 mm) are unchanged.

## Submission plan
- One datacheck (`F1859_J2_C3_RERUN_R2_DC`), then if it passes one 168 h longq solve (`F1859_J2_C3_RERUN_R2_SOLVE`) with cluster-side auto-harvest watcher.
- No other PBS job submitted, stopped or modified; BAND8 1431457 and Case 2 1431472 untouched.
- model_used: commandcode-deepseek-v4.1-flash.
