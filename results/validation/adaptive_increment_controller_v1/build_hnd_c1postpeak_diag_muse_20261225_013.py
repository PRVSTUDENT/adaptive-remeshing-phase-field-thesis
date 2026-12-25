#!/usr/bin/env python3
"""Build HND-AUTODRV-C1POSTPEAK-DIAG-MUSE-20261225-013 handoff draft with HTTP-200 verified URLs."""
import hashlib
import json
import subprocess
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

R = Path(r"D:\Master thesis\autonomous-driver-v1")
FULL_COMMIT = subprocess.check_output(["git", "-C", str(R), "rev-parse", "HEAD"], text=True).strip()
HND = "HND-AUTODRV-C1POSTPEAK-DIAG-MUSE-20261225-013"
TASK = "AUTODRV_C1POSTPEAK_DIAG_MUSE_20261225_013"
BASE = f"https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/{FULL_COMMIT}/"
CMP = json.loads((R / "results/validation/adaptive_increment_controller_v1/C1_POSTPEAK_COMPARISON_20261225.json").read_text(encoding="utf-8"))


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def art(case: str, rel: str, kind: str, mime: str = "image/png"):
    p = R / rel
    return {
        "case_id": case, "path": rel, "repository_path": rel,
        "github_blob_url": BASE + rel, "sha256": sha(p),
        "artifact_kind": kind, "mime_type": mime,
        "mesh_source_revision": f"V21DISC4L0 disc donor R=4*l0; commit {FULL_COMMIT}",
    }


a = CMP["artifacts"]
images = [
    art("C1", a["overlay_png"]["path"], "C1_POSTPEAK_RF_u_overlay_3way"),
    art("C1", a["final_mesh_only_png"]["path"], "C1_POSTPEAK_final_c22_mesh_only"),
    art("C1", a["final_damage_only_png"]["path"], "C1_POSTPEAK_final_c22_damage_only_inferno_d0_1"),
]
report_rels = [
    a["rf_u_csv"]["path"],
    a["donor_rf_u_csv"]["path"],
    "results/validation/adaptive_increment_controller_v1/C1_POSTPEAK_COMPARISON_20261225.json",
    "results/validation/adaptive_increment_controller_v1/C1_POSTPEAK_COMPARISON_20261225.md",
    "results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_POSTPEAK_SNAP_DIAGNOSIS_20261225.json",
    "results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_POSTPEAK_SNAP_DIAGNOSIS_20261225.md",
]


def check(url):
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        return urllib.request.urlopen(req, timeout=30).status
    except Exception as ex:
        return str(ex)


urls = [im["github_blob_url"] for im in images] + [BASE + r for r in report_rels]
with ThreadPoolExecutor(max_workers=4) as ex:
    st = list(ex.map(check, urls))
bad = [(u, s) for u, s in zip(urls, st) if s != 200]
if bad:
    print("BAD_URLS", bad)
    raise SystemExit(1)
print(f"verified {len(urls)} URLs HTTP 200 at {FULL_COMMIT}")

sr = CMP["steps_and_resources"]
payload = {
    "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
    "correlation_id": HND,
    "task_id": TASK,
    "title": "25 Dec 2026 C1 POSTPEAK 1431513 diagnostic completed Exit0: peak 0.753305 kN (+0.029% vs original, -5.03% vs fixed); stopped at invariant c23 hold snap (25.85% peak, no complete fracture); post-peak matching worsened; clean full run not justified",
    "branch": "exp/autonomous-driver-v1",
    "commit_sha": FULL_COMMIT,
    "model_used": "Command Code coordinator (DeepSeek-authored session); local Abaqus Python 2023 for fixed-ODB energy extraction; guarded SSH and bridge publisher.",
    "case": "C1 V21DISC4L0 POSTPEAK diagnostic (job 1431513.mmaster02; same disc donor R=4*l0, no radius change)",
    "resume": CMP["resume"],
    "changed_settings": CMP["settings"],
    "steps_snaps_healing_elements_time": sr,
    "peak": CMP["peak"],
    "terminal": CMP["terminal"],
    "post_peak_comparison": {
        "crossings_displacement_at_pct_peak": CMP["crossings_displacement_at_pct_peak"],
        "diagnostic_crossings_indicative_with_rejected_c23_h0": CMP["diagnostic_crossings_indicative_with_rejected_c23_h0"],
        "curve_area_work": CMP["curve_area_work"],
        "largest_snap_drops": CMP["largest_snap_drops"],
        "energy_balance_residual": {
            "definition": CMP["energy_balance_residual"]["definition"],
            "original_1431138": {"peak_c12_pct_W": CMP["energy_balance_residual"]["original_1431138"]["peak_c12"]["energy_residual_pct_W"],
                                 "terminal_c21_pct_W": CMP["energy_balance_residual"]["original_1431138"]["terminal_c21"]["energy_residual_pct_W"]},
            "diagnostic_1431513": {"peak_c12_pct_W": CMP["energy_balance_residual"]["diagnostic_1431513"]["peak_c12"]["energy_residual_pct_W"],
                                   "terminal_c22_pct_W": CMP["energy_balance_residual"]["diagnostic_1431513"]["terminal_c22"]["energy_residual_pct_W"],
                                   "rejected_c23_h0_est_pct_W": CMP["energy_balance_residual"]["diagnostic_1431513"]["rejected_c23_h0_estimate"]["energy_residual_est_pct_W"]},
            "fixed_1430160_receiver_formula_pct_W": {k: v["energy_residual_pct_W"] for k, v in CMP["energy_balance_residual"]["fixed_1430160_receiver_formula"].items()},
        },
    },
    "assessment": CMP["assessment"],
    "governance_status": {
        "master_goal_status": "OPEN",
        "tolerances_unchanged": "hold gate +-5%, canonical severance 5% peak, healing==0, max_halvings 3, snap_exception disabled; no gate weakening; thesis results not replaced; no new PBS job submitted.",
        "no_new_pbs_job": True,
    },
    "image_manifest": images,
    "report_artifacts": {
        "base_url": BASE,
        "rf_u_csv_url": BASE + a["rf_u_csv"]["path"],
        "donor_rf_u_csv_url": BASE + a["donor_rf_u_csv"]["path"],
        "comparison_json_url": BASE + "results/validation/adaptive_increment_controller_v1/C1_POSTPEAK_COMPARISON_20261225.json",
        "comparison_md_url": BASE + "results/validation/adaptive_increment_controller_v1/C1_POSTPEAK_COMPARISON_20261225.md",
        "snap_diagnosis_json_url": BASE + "results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_POSTPEAK_SNAP_DIAGNOSIS_20261225.json",
        "snap_diagnosis_md_url": BASE + "results/validation/adaptive_increment_controller_v1/C1_V21DISC4L0_POSTPEAK_SNAP_DIAGNOSIS_20261225.md",
        "evidence_dir": a["evidence_dir"],
    },
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "normal_baseline_diagnosis_and_rerun",
        "numerical_uncertainty": "Fixed-frame energy residual uses receiver Gauss-point formulas on ODB U/SDV1 with nodal-damage averaging disclosure (+0.118% peak, +5.607% terminal); diagnostic energy residual uses exact donor Step-1 inc0-99 plus accepted endpoint trapezoids; rejected c23 h0 W_ext is an endpoint estimate (18.905%).",
        "expected_numerical_result": "Independent review of C1 POSTPEAK 1431513 diagnostic (Exit0, c22 0.194755 kN = 25.85% peak, c23 h0-h3 hold-gate rejections) confirming peak essentially unchanged vs original / -5.03% vs fixed, post-peak matching worsened, no complete fracture, no new PBS job, and no clean full Case 1 run justified under these generic settings.",
        "indicator_type": "METHOD_C_COMBINED_DRIVER",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "MISSING",
    },
    "requested_review": {
        "decision_type_B_scientific_acceptance": "Review C1 POSTPEAK 1431513 diagnostic harvest, comparison metrics vs original incremental 1431138 and fixed Normal 1430160, 3-way overlay, final mesh/damage images, RF-u CSV from (0,0), and energy residuals; assess whether peak/post-peak matching improved or worsened.",
        "decision_type_C_overall_goal": "Master OPEN; confirm whether one clean full Case 1 run from the initial coarse/disc mesh with the same generic settings is justified (evidence assessment: NO; resolve invariant Step-1 hold snap / matching defect first; no new PBS job submitted).",
    },
}
out = R / "project_coordination/bridge_thesis_review" / f"{HND}.request-draft.txt"
out.write_text(f"[BRIDGE_HANDOFF_ID={HND}]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
print(out, out.stat().st_size, "images", len(images))
