# EXECUTION_REQUIREMENTS

1. C00 init = DC + SOLVE (2 launches).
2. Fixed-load equilibration is inside the same solve (Step-1 hold + Step-2 advance).
3. Each adaptive cycle = 2 PBS (DC + SOLVE).
4. 8 cycles = 16 PBS.
5. 16 PBS plus C00 init (2 launches).
