# -*- coding: utf-8 -*-
"""Run Agent 6 IRR-T01..T09,T13,T14 offline test matrix against EXP_V4 and EXP_V5 in isolated scratch dirs."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

REPO_ROOT = Path(__file__).resolve().parents[4]
A6_DIR = REPO_ROOT / "models" / "pandey_kumar_mode1" / "329_agent6_c00_pipeline" / "A6_IRR_EXP_OBSTACLE_V1"
SCRATCH = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\c68035a0-28a0-48d2-8d91-20afbb6718b2\scratch\exp_v5_a6_verify")


def run_a6_on_variant(label: str, for_path: Path) -> dict:
    # Copy only A6 offline harness + run_irr_exp_obstacle_v1_matrix.py into scratch/label
    work = SCRATCH / label
    if work.exists():
        shutil.rmtree(work)
    a6_copy = work / "329_agent6_c00_pipeline" / "A6_IRR_EXP_OBSTACLE_V1"
    shutil.copytree(A6_DIR / "offline_tests", a6_copy / "offline_tests")
    shutil.copytree(REPO_ROOT / "models" / "pandey_kumar_mode1" / "329_agent6_c00_pipeline" / "offline_tests",
                    work / "329_agent6_c00_pipeline" / "offline_tests")
    tgt_dir = a6_copy / "restart_variant_rc03_v4_exp_obstacle_v1"
    tgt_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(for_path, tgt_dir / "f42_mixed_uel_operative_damage_obstacle_exp_v1.for")

    # Patch only matrix script paths to point to REPO_ROOT for FROZEN/V4/V3/R5 provenance
    mat_txt = (A6_DIR / "run_irr_exp_obstacle_v1_matrix.py").read_text(encoding="utf-8")
    mat_txt = mat_txt.replace(
        'REPO = os.path.abspath(os.path.join(PKG, "..", "..", ".."))',
        f'REPO = r"{str(REPO_ROOT)}"',
    )
    (a6_copy / "run_irr_exp_obstacle_v1_matrix.py").write_text(mat_txt, encoding="utf-8")
    res = subprocess.run(["python", str(a6_copy / "run_irr_exp_obstacle_v1_matrix.py")], capture_output=True, text=True)
    res_json = a6_copy / "A6_IRR_EXP_OBSTACLE_V1_TEST_RESULTS.json"
    summary = {"returncode": res.returncode, "stdout_tail": res.stdout[-1500:], "stderr_tail": res.stderr[-1500:]}
    if res_json.is_file():
        data = json.loads(res_json.read_text(encoding="utf-8"))
        summary["counts"] = data.get("counts")
        tests = data.get("tests") or []
        if isinstance(tests, dict):
            summary["tests"] = {k: v.get("status") for k, v in tests.items()}
        else:
            summary["tests"] = {t.get("id") or t.get("test_id") or str(i): t.get("status") for i, t in enumerate(tests)}
    return summary


def main():
    dir_334 = REPO_ROOT / "models" / "pandey_kumar_mode1" / "334_crossbench_committed_obstacle_v1"
    out = {}
    for lbl, fn in [
        ("EXP_V4", "f42_mixed_uel_committed_obstacle_exp_v4.for"),
        ("EXP_V5", "f42_mixed_uel_committed_obstacle_exp_v5.for"),
    ]:
        out[lbl] = run_a6_on_variant(lbl, dir_334 / fn)
    (REPO_ROOT / "results/validation/cross_benchmark_resolution_v2/a6_irr_v4_v5_summary.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8"
    )
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
