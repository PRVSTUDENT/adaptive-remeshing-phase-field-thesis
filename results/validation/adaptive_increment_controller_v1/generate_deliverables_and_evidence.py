#!/usr/bin/env python3
"""Generate four-strategy comparison, rollback integrity evidence, manifests, and SHA-256 inventory."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import unittest

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
PKG_DIR = REPO_ROOT / "models/pandey_kumar_mode1/336_method_c_adaptive_inc_exp_v1"
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))
if str(THIS_DIR / "tests") not in sys.path:
    sys.path.insert(0, str(THIS_DIR / "tests"))

import adaptive_increment_controller as aic  # noqa: E402
import offline_solver_harness as osh  # noqa: E402


EXP_V5_R1_PATH = REPO_ROOT / "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
CASE1_INP_PATH = osh.CASE1_DONOR_INP


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def generate_proposed_manifests() -> list[Path]:
    PKG_DIR.mkdir(parents=True, exist_ok=True)
    uel_sha = _sha256(EXP_V5_R1_PATH)
    inp_sha = _sha256(CASE1_INP_PATH)
    specs = [
        ("M1_EXP_C1_INC_ORIG_5_MANIFEST.json", "PK_C1_INC_ORIG_5", "UNIFORM", 5, 0.00020, 0.00020, 0.00020),
        ("M1_EXP_C1_INC_A_20_MANIFEST.json", "PK_C1_INC_A_20", "UNIFORM", 20, 0.00005, 0.00005, 0.00005),
        ("M1_EXP_C1_INC_B_50_MANIFEST.json", "PK_C1_INC_B_50", "UNIFORM", 50, 0.00002, 0.00002, 0.00002),
        ("M1_EXP_C1_INC_C_ADAPTIVE_MANIFEST.json", "PK_C1_INC_C_ADAPTIVE", "CONVERGENCE_ADAPTIVE", None, 0.00010, 0.00002, 0.00020),
    ]
    paths: list[Path] = []
    for fname, job, mode, ext_count, du_init, du_min, du_max in specs:
        doc = {
            "schema": "METHOD_C_ADAPTIVE_INC_PROPOSED_MANIFEST_V1",
            "execution_status": "PROPOSED_OFFLINE_ONLY_ZERO_PBS",
            "max_new_pbs_submissions": 0,
            "automatic_retry": False,
            "native_dependency": "REQUIRES_AUTHENTIC_P0_DONOR_1429337_AND_INDEPENDENT_REVIEW_APPROVAL",
            "native_cross_run_rollback": aic.NATIVE_ROLLBACK_STATUS,
            "job_name": job,
            "case_id": "CASE1_EDGE_NOTCHED_PLATE",
            "branch": "exp/method-c-adaptive-increment-controller-v1",
            "interval_u2_mm": [0.008850, 0.009850],
            "interval_span_mm": 0.001000,
            "strategy": {
                "mode": mode,
                "nominal_external_advances": ext_count,
                "du_init_mm": du_init,
                "du_min_mm": du_min,
                "du_max_mm": du_max,
                "conditional_fix13_remeshing": True,
                "remesh_trigger_max_d": aic.F1852_DAMAGE_TRIGGER_MAX_D,
                "fixed_load_reequilibration_required_after_remesh": True,
            },
            "immutable_physics_pins": {
                "uel_path": str(EXP_V5_R1_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
                "uel_sha256": uel_sha,
                "base_inp_path": str(CASE1_INP_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
                "base_inp_sha256": inp_sha,
                "frozen_production_uel_preserved": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            },
            "proposed_resources_when_authorized": {
                "queue": "normal_imfdfkmq",
                "ncpus": 1,
                "mem": "16gb",
                "walltime": "02:00:00",
                "execution_mode": "serial",
            },
            "registered_acceptance_thresholds": {
                "mech_free_dof_res_kN": aic.TOL_MECH_KN,
                "global_rf_balance_kN": aic.TOL_GLOBAL_RF_KN,
                "phase_kkt_res_kNmm": aic.TOL_KKT_KNMM,
                "damage_bounds_tol": aic.TOL_DAMAGE_BOUND,
                "pointwise_irreversibility_tol": aic.TOL_IRREV,
                "history_monotonicity_tol": aic.TOL_HIST_MONOTONE,
                "work_energy_balance_kNmm": aic.TOL_ENERGY_BALANCE_KNMM,
                "matched_load_force_continuity_pct": aic.TOL_FORCE_CONTINUITY_PCT,
                "matched_load_energy_continuity_pct": aic.TOL_ENERGY_CONTINUITY_PCT,
            },
        }
        p = PKG_DIR / fname
        p.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        paths.append(p)
    return paths


def collect_rollback_evidence(base_state: aic.CommittedState) -> dict:
    scenarios = []
    init_hash = base_state.fingerprint()

    # 1. Residual violation + recovery
    cnt = {"n": 0}
    def inj_res(_p, _u, tr):
        cnt["n"] += 1
        if cnt["n"] == 1:
            tr.mech_free_res_kN = 5.0e-5
        return tr
    r1 = aic.AdaptiveIncrementController(
        aic.ControllerConfig(mode="CONVERGENCE_ADAPTIVE", du_init=1e-4, du_min=1e-5, remesh_enabled=False)
    ).run(base_state.clone(), base_state.u_ext_mm + 2e-4, osh.CalibratedCase1OfflineBackend(base_state, 0.020, fault_injector=inj_res))
    scenarios.append({"scenario": "transient_mech_residual_violation", "status": r1["status"], "rollback_events": r1["rollback_events"]})

    # 2. Damage healing while global max increases
    heal_nid = min(base_state.mesh.nodes)
    max_nid = max(base_state.d_node, key=base_state.d_node.get)
    def inj_heal(_p, _u, tr):
        tr.d_node[max_nid] = min(1.0, tr.d_node[max_nid] + 0.05)
        tr.d_node[heal_nid] = base_state.d_node[heal_nid] - 1.0e-4
        return tr
    r2 = aic.AdaptiveIncrementController(
        aic.ControllerConfig(mode="CONVERGENCE_ADAPTIVE", du_init=5e-5, du_min=2e-5, max_consecutive_rejections=2, remesh_enabled=False)
    ).run(base_state.clone(), base_state.u_ext_mm + 1e-4, osh.CalibratedCase1OfflineBackend(base_state, 0.020, fault_injector=inj_heal))
    scenarios.append({
        "scenario": "pointwise_damage_healing_global_max_up",
        "status": r2["status"],
        "committed_sha_preserved": r2["committed_state_sha256"] == init_hash,
        "rollback_events": r2["rollback_events"],
    })

    # 3. History decrease
    tgt_gp = next(k for k, v in base_state.gp_h.items() if v > 0.1)
    def inj_h(_p, _u, tr):
        tr.gp_h[tgt_gp] = base_state.gp_h[tgt_gp] - 1.0e-8
        return tr
    r3 = aic.AdaptiveIncrementController(
        aic.ControllerConfig(mode="CONVERGENCE_ADAPTIVE", du_init=5e-5, du_min=2e-5, max_consecutive_rejections=2, remesh_enabled=False)
    ).run(base_state.clone(), base_state.u_ext_mm + 1e-4, osh.CalibratedCase1OfflineBackend(base_state, 0.020, fault_injector=inj_h))
    scenarios.append({
        "scenario": "gp_history_decrease",
        "status": r3["status"],
        "committed_sha_preserved": r3["committed_state_sha256"] == init_hash,
        "rollback_events": r3["rollback_events"],
    })

    # 4. Rejected FIX-13 remesh (>5% force continuity)
    def bad_rm(ts, re):
        re.rf2_kN = ts.rf2_kN * 1.10
        re.rf2_top_kN = re.rf2_kN
        return re
    r4 = aic.AdaptiveIncrementController(
        aic.ControllerConfig(mode="CONVERGENCE_ADAPTIVE", du_init=5e-5, du_min=1e-5, du_max=5e-5, remesh_enabled=True, max_remesh_cycles=1, allowed_max_level=1)
    ).run(base_state.clone(), base_state.u_ext_mm + 5e-5, osh.CalibratedCase1OfflineBackend(base_state, 0.020, remesh_fault_injector=bad_rm))
    scenarios.append({
        "scenario": "rejected_remesh_force_jump_rollback",
        "status": r4["status"],
        "mesh_nodes_preserved": r4["final_n_nodes"] == len(base_state.mesh.nodes),
        "rollback_events": r4["rollback_events"],
    })

    return {
        "schema": "METHOD_C_ROLLBACK_INTEGRITY_EVIDENCE_V1",
        "native_cross_run_rollback": aic.NATIVE_ROLLBACK_STATUS,
        "base_state_sha256": init_hash,
        "all_rollbacks_bit_exact": all(all(ev["bit_exact_rollback"] for ev in sc["rollback_events"]) for sc in scenarios),
        "scenarios": scenarios,
    }


def make_comparison_figure(comp: dict, out_png: Path) -> None:
    strats = comp["strategies"]
    names = ["Original\n(5 unif)", "Exp A\n(20 unif)", "Exp B\n(50 unif)", "Exp C\n(Adaptive)"]
    keys = [
        "Original_5_Advances",
        "Experiment_A_20_Advances",
        "Experiment_B_50_Advances",
        "Experiment_C_Convergence_Adaptive",
    ]
    ext_adv = [strats[k]["external_advances_accepted"] for k in keys]
    int_inc = [strats[k]["cumulative_internal_increments"] for k in keys]
    statuses = [strats[k]["status"] for k in keys]

    fig, axes = plt.subplots(1, 2, figsize=(12.2, 5.0))
    fig.suptitle(
        "Case 1 Four-Strategy Comparison Over 0.001 mm Window ([0.00885, 0.00985] mm, Offline FE Harness)",
        fontsize=11.5, fontweight="bold", y=0.98,
    )
    x = range(len(names))
    w = 0.36
    b1 = axes[0].bar([i - w / 2 for i in x], ext_adv, width=w, color="#1b6ca8", label="Accepted External Advances")
    b2 = axes[0].bar([i + w / 2 for i in x], int_inc, width=w, color="#2e9f6b", label="Cumulative Internal Increments")
    for b, st in zip(b1, statuses):
        axes[0].text(b.get_x() + b.get_width() / 2, b.get_height() + 1.0, f"{int(b.get_height())}\n({st[:4]})", ha="center", va="bottom", fontsize=7.8)
    for b in b2:
        axes[0].text(b.get_x() + b.get_width() / 2, b.get_height() + 1.0, f"{int(b.get_height())}", ha="center", va="bottom", fontsize=7.8)
    axes[0].set_xticks(list(x))
    axes[0].set_xticklabels(names)
    axes[0].set_ylabel("Step / Increment Count")
    axes[0].set_title("(a) External Advances vs Internal Solver Increments", fontsize=10.0, fontweight="bold")
    axes[0].set_ylim(0, max(int_inc) * 1.28)
    axes[0].grid(axis="y", ls="--", alpha=0.4)
    axes[0].legend(fontsize=8.2)

    cuts = [strats[k]["cumulative_internal_cutbacks"] for k in keys]
    rejs = [strats[k]["rejected_load_trials"] for k in keys]
    rm_acc = [strats[k]["remesh_cycles_accepted"] for k in keys]
    axes[1].bar([i - w / 2 for i in x], cuts, width=w, color="#d9822b", label="Internal Cutbacks")
    axes[1].bar([i + w / 2 for i in x], rejs, width=w, color="#c0392b", label="Rejected External Trials (Rolled Back)")
    for i, rmc in enumerate(rm_acc):
        axes[1].text(i, max(cuts[i], rejs[i]) + 0.35, f"FIX-13 remesh: {rmc}", ha="center", fontsize=8.0, color="#1b6ca8", fontweight="bold")
    axes[1].set_xticks(list(x))
    axes[1].set_xticklabels(names)
    axes[1].set_ylabel("Cutback / Rollback Count")
    axes[1].set_title("(b) Stability: Cutbacks, Rollbacks & Causal FIX-13 Remesh", fontsize=10.0, fontweight="bold")
    axes[1].set_ylim(0, max(max(cuts), max(rejs)) + 2.0)
    axes[1].grid(axis="y", ls="--", alpha=0.4)
    axes[1].legend(fontsize=8.2)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_png, dpi=180)
    plt.close(fig)


def main() -> int:
    base_state = osh.load_case1_base_state(u0_mm=0.008850)
    comp = osh.run_four_strategy_comparison(base_state)
    comp_json = THIS_DIR / "FOUR_STRATEGY_OFFLINE_COMPARISON.json"
    comp_json.write_text(json.dumps(comp, indent=2) + "\n", encoding="utf-8")

    rb = collect_rollback_evidence(base_state)
    rb_json = THIS_DIR / "ROLLBACK_INTEGRITY_EVIDENCE.json"
    rb_json.write_text(json.dumps(rb, indent=2) + "\n", encoding="utf-8")

    fig_p = THIS_DIR / "fig_adaptive_inc_four_strategy_comparison.png"
    make_comparison_figure(comp, fig_p)

    manifest_paths = generate_proposed_manifests()

    # Run unittest suite programmatically and capture measured result counts
    loader = unittest.TestLoader()
    suite = loader.discover(str(THIS_DIR / "tests"), pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2)
    res = runner.run(suite)
    assert res.wasSuccessful(), "Unit tests did not all pass!"
    test_rep = {
        "schema": "METHOD_C_ADAPTIVE_INC_REGRESSION_REPORT_V1",
        "tests_run": res.testsRun,
        "failures": len(res.failures),
        "errors": len(res.errors),
        "skipped": len(res.skipped),
        "passed": res.wasSuccessful(),
    }
    test_json = THIS_DIR / "REGRESSION_TEST_REPORT.json"
    test_json.write_text(json.dumps(test_rep, indent=2) + "\n", encoding="utf-8")

    tracked = [
        THIS_DIR / "CAPABILITY_AND_GAP_INVENTORY.json",
        THIS_DIR / "CAPABILITY_AND_GAP_INVENTORY.md",
        THIS_DIR / "MATHEMATICAL_ALGORITHM_SPECIFICATION.md",
        THIS_DIR / "adaptive_increment_controller.py",
        THIS_DIR / "offline_solver_harness.py",
        THIS_DIR / "generate_deliverables_and_evidence.py",
        THIS_DIR / "tests/test_adaptive_increment_controller_v1.py",
        comp_json,
        rb_json,
        test_json,
        fig_p,
        *manifest_paths,
    ]
    hashes = {
        str(p.relative_to(REPO_ROOT)).replace("\\", "/"): {"bytes": p.stat().st_size, "sha256": _sha256(p)}
        for p in tracked
    }
    hash_json = THIS_DIR / "ARTIFACT_HASHES_SHA256.json"
    hash_json.write_text(json.dumps({"schema": "METHOD_C_ADAPTIVE_INC_HASHES_V1", "files": hashes}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"comparison": comp["strategies"], "all_rollbacks_bit_exact": rb["all_rollbacks_bit_exact"], "tests": test_rep, "file_count": len(hashes)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
