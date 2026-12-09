# Adaptive_Remeshing_PFF (Supervisor Review Candidate)

Portable Abaqus/Standard + Fortran UEL phase-field fracture and incremental adaptive remeshing framework developed for the Master's thesis at **TU Bergakademie Freiberg** (IMFD).

> **Release Status:** `SUPERVISOR_REVIEW_CANDIDATE` (pre-freeze scaffold prepared for Prof. Stephan Roth's review; final validated code and benchmark integration targeted for 2026-12-13/14).

## Quick Start

1. **Check Environment:**
   ```bash
   python run_benchmark.py --check-env
   ```
2. **Offline Verification (No Abaqus License Required):**
   ```bash
   python run_benchmark.py --benchmark Case_1 --mode verify-offline
   python run_benchmark.py --benchmark Case_3 --mode verify-offline
   ```
3. **Run Benchmark (Requires Official Abaqus/Standard + Intel Fortran `ifort`/`ifx`):**
   ```bash
   python run_benchmark.py --benchmark Case_1 --mode adaptive --workdir ./work_case1 --abaqus-cmd abaqus
   ```

## Package Layout

- `src/` — Portable mesh generation, conformal `F1852` refinement, isoparametric Gauss-point history transfer, deck serialization, and independent residual/irreversibility/energy validation.
- `uel/` — Versioned Fortran UEL subroutines (`f42_mixed_uel_v1_frozen.for`, `f42_mixed_uel_v3_r2_constrained.for`, experimental `f42_mixed_uel_v3_r2_incr_u.for`).
- `config/` — Documented benchmark parameters (`case1_mode1.json`, `case3_notch_holes.json`).
- `benchmarks/Case_1/` — Primary reproducible benchmark (Mode-I single-edge notched plate; conventional vs adaptive Method C).
- `benchmarks/Case_3/` — Supplementary advanced benchmark (notched plate with three holes; constrained PDAS formulation & incremental transfer).
- `reference_results/` — Authentic published CSV/JSON/PNG outputs pinned to source revisions.
- `manuals/` — Installation, User, and Technical manuals.
- `tests/` — Reproducible offline unit and regression checks.
- `KNOWN_LIMITATIONS.md` — Explicit scope, validated vs experimental status, and open scientific items (`CASE3-ENERGY-01`, `CASE3-PARALLEL-01`).
