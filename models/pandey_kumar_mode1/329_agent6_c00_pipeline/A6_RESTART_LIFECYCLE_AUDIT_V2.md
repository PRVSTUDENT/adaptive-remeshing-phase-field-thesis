# A6_RESTART_LIFECYCLE_AUDIT_V2 — notes

Operation `A6_CASE3_HOLD_GATE_AND_RESTART_VARIANT_COMPARISON_V1` (AGENT 06), 0 PBS, no solver run.
Machine-readable record: `A6_RESTART_LIFECYCLE_AUDIT_V2.json`.
Supersedes the mechanism statements in `A6_C07_RESTART_FEASIBILITY_EVIDENCE.json`.

## 1. Subject

Frozen production UEL `f42_mixed_uel.for`, sha256 `CE8D5EDC…ACDD6`, 907 lines, **unmodified**.

## 2. What the Abaqus 2024 callback contract actually says

`SUBROUTINE UEXTERNALDB(LOP,LRESTART,TIME,DTIME,KSTEP,KINC)`

| LOP | meaning (documented) |
|---|---|
| 0 | start of the analysis |
| 1 | start of the current increment — *"can be called multiple times at the beginning of an analysis increment if the increment fails to converge and a smaller time increment is required"* |
| 2 | end of the accepted increment; *"all information that you need to restart the analysis should be written to external files"* |
| 3 | end of the analysis |
| **4** | **beginning of a restart analysis**; open/position files and read everything needed for the restart |
| 5 | start of a step (`KSTEP` = current step) |
| 6 | end of a step (`KSTEP` = current step) |

`LRESTART` is **not** "this job is a restart":

| value | meaning (documented) |
|---|---|
| 0 | no analysis restart file is being written for this increment |
| 1 | an analysis restart file **is being written** for this increment |
| 2 | restart file is being written **and only one increment per step is retained** (`OVERLAY`) |

Source of this knowledge: the public mirror of the Abaqus User Subroutine Reference Guide page for
`UEXTERNALDB` (2025 English edition, wording unchanged since 6.9 — cross-checked against the archived
v6.9 and v2016 copies) and the `*RESTART` keyword / "Restarting an Analysis" pages. Abaqus 2024 is
installed on this machine (`C:\SIMULIA\Commands\abq2024.bat`) but **no HTML/PDF documentation is
installed locally**. The one local header,
`C:\SIMULIA\EstProducts\2024\SMAUsubs\PublicInterfaces\SMAuexternaldb.h`, independently documents
`lrestart` as *"whether restart file is being written in this increment"*, which matches.

## 3. Corrections to the previous finding (ORCH43-A6-02/03/04)

* **Withdrawn:** *"a restart job necessarily starts with LOP=0 and re-zeroes the COMMON state."*
  Not established. The documentation defines LOP=4 as the restart-specific event and is silent on
  whether LOP=0 is also delivered.
  **Corrected, sequence-independent statement:** the frozen UEL contains **no restoration path at
  all**. If LOP=0 is delivered the arrays are zeroed; if only LOP=4 is delivered the
  `IF (LOP .EQ. 0)` branch never runs and the arrays hold whatever the new process memory contains
  (undefined). Neither outcome reconstructs the accepted hold history. The feasibility verdict is
  unchanged; only the mechanism wording was wrong.
  **Design consequence:** the variant must be invariant to the LOP=0/LOP=4 order — it zeroes
  deterministically on both and restores explicitly. Offline test `T43-03` runs both orders and
  obtains bit-identical restored state.
* **Rejected patch (skip zeroing when `LRESTART==1`)** is not merely unsafe, it is wrong: with
  `*RESTART, WRITE` active (the hold-only deck of this operation) `LRESTART=1` is delivered in a
  **fresh, non-restart** job.
* **Rejected patch (global `restart_first_increment` flag)** cannot express "once per element":
  LOP=1 is re-delivered on cutback and an element is re-evaluated on every Newton iteration. The
  variant replaces it with a per-element ledger `RL_SEEN(PHYSIDX)` that only performs an idempotent
  one-time validation/seeding and never reloads values after the element has been used.
* **New (previously unused) events:** LOP=5/LOP=6 (start/end of step, with `KSTEP`) are the natural
  boundaries for writing the accepted terminal hold snapshot and for evaluating an in-process gate.
  The frozen UEL ignores them.
* **Step numbering:** a `*RESTART, READ, STEP=1` continuation defines its next `*STEP` as Step 2
  (documented example in "Restarting an Analysis"), so the frozen `KSTEP==1 .AND. KINC<=1` SVARS
  load gate can never fire in the forward restart job.

## 4. Frozen source facts (1-based line numbers)

* `LOP=0` 88-110 zero + open CSV; `LOP=1` 112-119 trial=committed; `LOP=2` 121-150 commit + CSV row;
  `LOP=3` 152-156 close. No branch for `LOP=4/5/6`. `LRESTART` unused (63, 81).
* Single SVARS→COMMON load: lines 248-262, gated on `KSTEP .EQ. 1 .AND. KINC .LE. 1`.
* Triangle asymmetry (ORCH43-A6-05): init reads `SVARS(7..9)`, terminal write stores
  `SVARS(7)=D_AVG` (line 662) — see `A6_CASE3_STATE_ABI_TABLE_V1.json`.

## 5. Open questions (first items of the proposed qualification experiment)

1. Does an Abaqus 2024 `*RESTART, READ` job deliver LOP=0 before LOP=4?
2. Is `UEXTERNALDB` invoked at all in a datacheck run? (the variant aborts fail-closed if the UEL
   is entered before a deterministic lifecycle — deliberate, and it must be confirmed.)
3. Is LOP=6 delivered for a one-step job? (the variant has a LOP=3 fallback.)
4. Are UEL SVARS restored by Abaqus across a restart for this UEL?
5. Is the sequential-unformatted snapshot layout byte-compatible between the Abaqus Intel Fortran
   build and the gfortran build used for the offline tests?

No solver, datacheck or PBS job was run for this audit.
