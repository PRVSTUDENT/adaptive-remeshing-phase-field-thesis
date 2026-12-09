# Automated Visualization Pipeline (`visualization/`)

Regenerate benchmark meshes, spatial phase-field damage contours, computational cost comparisons, energy-balance diagnostics, and animations from either packaged reference data (`--source reference`, no Abaqus required) or newly executed working directories (`--source workdir`).

## Usage

```bash
python visualization/generate_all_visualizations.py --benchmark all --source reference --output-dir ./outputs_all
python visualization/generate_all_visualizations.py --benchmark Case_3 --source reference --output-dir ./outputs_case3 --dpi 220
```

## Notes
- Respects Q4/T3 connectivity (zero interpolation across holes or notches).
- Preserves raw physical damage ranges independently of `[0, 1]` visualization clipping.
- Explicitly logs any missing historical energy or field arrays rather than fabricating data.
