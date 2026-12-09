# Work-directory visualization input

Run a single case with the package's visualization entrypoint:

```bash
python visualization/generate_all_visualizations.py --benchmark Case_3 --source workdir --results-dir ./extracted_results --output-dir ./plots
```

The selected results directory must contain `raw_data/frame_manifest.json`. Its `case_id` must match the requested release benchmark. Each frame has integer `cycle`, `step`, `increment`, a `kind`, and source-relative file paths. Supported kinds are `cycle_json`, `inp_npz_state`, and `historical_png_frame`; see the reference manifests for examples. `cycle_json` requires `node_coords`, `elements` and `d_nodal`; `inp_npz_state` requires an Abaqus input mesh, a named NPZ damage array and `phase_nids`. The pipeline validates the available data and does not synthesize missing states.

For a reaction curve, supply `load_displacement/curve.csv` with columns `u2_rp_mm,rf2_rp_kN`, one measured sample per row in solver chronology. Signs are preserved and the points are not sorted or interpolated. The same columns are recognized in an energy-balance CSV. Any energy, cost, or frame data not supplied are reported as missing. At least two frames are needed to create an animation.

This is a visualization input format, not a solver extractor or a claim that the package can yet generate these files from an Abaqus run. The adaptive production adapters and authentic live result export are still unqualified. Scientific gates are separate from visualization success.
