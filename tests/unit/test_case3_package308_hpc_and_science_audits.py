# -*- coding: utf-8 -*-
"""
tests/unit/test_case3_package308_hpc_and_science_audits.py
==========================================================
Pure-offline verification tests for:
  1. Bitwise freeze of Stage N implementation at commit 199a50dec (Package 307 + runners)
     and protected UELs / shared GP engine;
  2. Package 308 HPC-ready Stage N1/N2 workflow (LF-only scripts & deck, Linux ifort
     portability pass, cross-platform N0-DATACHECK-01 / N0-LICENSE-01 / N2 donor gates,
     deterministic manifest, 0 Abaqus runs, 0 HPC submissions);
  3. Quantitative reproducibility & consistency of the offline Energy, Cycle-22, and
     Literature Peak-Force audits + publication figures + thesis LaTeX draft.
"""

import importlib.util
import json
import os
import sys

import numpy as np
import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG308_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "308_method_c_case3_stage_n_hpc_ready")
BUILDER_PY = os.path.join(REPO_ROOT, "scripts", "validation", "build_case3_stage_n_hpc_package308.py")
HPC_GATE_PY = os.path.join(PKG308_DIR, "stage_n_hpc_audit_and_transfer.py")
HPC_AUDIT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_n_pkg308_hpc_offline_readiness.json")
SCI_AUDIT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_offline_science_audits_energy_c22_lit.json")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


b308 = _load("test_pkg308_builder", BUILDER_PY)
g308 = _load("test_pkg308_gate", HPC_GATE_PY)


def test_frozen_stage_n_commit_199a50dec_and_pkg304_uel_bitwise_preserved():
    """Directive 1 & 2: Frozen Package 307 + N1/N2 runners + Package 304 UEL must remain bitwise unchanged."""
    chk = b308.verify_frozen_pkg307_untouched()
    assert chk["all_match"] is True, "Frozen Package 307 files modified: %r" % (chk,)
    assert b308.sha256_file(b308.PKG304_UEL) == b308.EXPECTED_UEL_V3_R2_SHA
    assert b308.sha256_file(os.path.join(PKG308_DIR, "f42_mixed_uel_v3_r2.for")) == b308.EXPECTED_UEL_V3_R2_SHA


def test_package_308_manifest_lf_endings_and_fortran_hpc_portability():
    """Directive 3: Package 308 manifest, LF-only Linux files, PBS notifications, and ifort portability must pass."""
    man = json.load(open(os.path.join(PKG308_DIR, "PACKAGE_MANIFEST.json"), "r", encoding="utf-8"))
    assert man["telegram_notification_contract"] == "UNRESOLVED"
    assert len(man["files"]) == 9
    for fn, exp_sha in man["files"].items():
        fp = os.path.join(PKG308_DIR, fn)
        assert os.path.isfile(fp)
        assert b308.sha256_file(fp) == exp_sha
        if fn.endswith((".sh", ".pbs", ".inp", ".py")):
            assert b"\r\n" not in open(fp, "rb").read(), "CRLF found in Linux HPC file: %s" % fn

    # Verify mandatory dual-channel PBS directives in both N1 and N2 PBS scripts
    for pbs_fn in ("submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs", "submit_M1_MC_C3_STAGE_N2_C1_CONSTR.pbs"):
        txt = open(os.path.join(PKG308_DIR, pbs_fn), "r", encoding="utf-8").read()
        assert "#PBS -m abe" in txt
        assert "#PBS -M pr21vyci@mailserver.tu-freiberg.de" in txt
        assert "job_notifications.sh" in txt
        assert "notification_install_terminal_trap" in txt
        assert "notify_start" in txt
        assert "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023" in txt

    # Verify recorded HPC offline readiness audit
    aud = json.load(open(HPC_AUDIT_JSON, "r", encoding="utf-8"))
    assert aud["execution_counts"]["local_abaqus_runs"] == 0
    assert aud["execution_counts"]["hpc_pbs_submissions"] == 0
    assert aud["execution_counts"]["hpc_ssh_connections"] == 0
    assert aud["execution_counts"]["cumulative_pbs_submissions_preserved"] == 113
    assert aud["fortran_hpc_portability_audit"]["static_portability_pass"] is True
    assert len(aud["fortran_hpc_portability_audit"]["lines_exceeding_72_cols"]) == 0
    assert len(aud["fortran_hpc_portability_audit"]["windows_backslash_lines"]) == 0
    assert aud["fortran_hpc_portability_audit"]["local_ifx_compile_only_check_no_abaqus"]["returncode"] == 0
    assert aud["hpc_n1_deck_n0_deck_01_validation"]["max_dx_mm"] == 0.0
    assert aud["hpc_n1_deck_n0_deck_01_validation"]["max_dy_mm"] == 0.0


def test_package_308_cross_platform_hpc_gates_fail_closed(tmp_path):
    """Cross-platform HPC datacheck, license attribution, and N2 donor gates must fail closed on invalid inputs."""
    dat_ok = tmp_path / "J_DC.dat"
    msg_ok = tmp_path / "J_DC.msg"
    out_ok = tmp_path / "J_DC_stdout.txt"
    dat_ok.write_text("ANALYSIS DATACHECK COMPLETE\nWITH 0 FATAL ERRORS\n", encoding="utf-8")
    msg_ok.write_text("For use by TU Bergakademie Freiberg under license from Dassault Systemes.\n", encoding="utf-8")
    out_ok.write_text("Checkout from Flexnet server lic.tu-freiberg.de\nAbaqus JOB J_DC COMPLETED\n", encoding="utf-8")
    r_ok = g308.verify_hpc_datacheck_strict("J_DC", str(dat_ok), str(msg_ok), str(out_ok))
    assert r_ok["passed"] is True

    # Reject SolidSQUAD attribution even if DAT passes!
    msg_bad_lic = tmp_path / "J_DC_badlic.msg"
    msg_bad_lic.write_text("For use by Supplied by Team-SolidSQUAD under license from Dassault Systemes.\n", encoding="utf-8")
    r_bad_lic = g308.verify_hpc_datacheck_strict("J_DC", str(dat_ok), str(msg_bad_lic), str(out_ok))
    assert r_bad_lic["passed"] is False and any("SolidSQUAD" in x for x in r_bad_lic["reasons"])

    # Reject user-subroutine termination in MSG
    msg_u5 = tmp_path / "J_DC_u5.msg"
    msg_u5.write_text("For use by TU Bergakademie Freiberg\nERROR: U5 coord mismatch\nThe executable terminated from a user subroutine.\n", encoding="utf-8")
    r_u5 = g308.verify_hpc_datacheck_strict("J_DC", str(dat_ok), str(msg_u5), str(out_ok))
    assert r_u5["passed"] is False

    # N2 donor gate: reject K2 and out-of-[0,1] raw bounds
    npz_p = tmp_path / "n1.npz"
    np.savez(npz_p, d_term=np.array([0.0, 0.8, 1.0], dtype=np.float64))
    sha = g308.compute_sha256(str(npz_p))
    j_k2 = tmp_path / "k2.json"
    j_k2.write_text(json.dumps({
        "donor_source_class": "K2_HISTORICAL",
        "donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS": {"n1_endpoint_pass": True, "exact_raw_0_1_admissible": True, "n2_authorized_exact_raw": True},
        "provenance": {"terminal_donor_state_npz": str(npz_p), "terminal_donor_state_sha256": sha},
    }), encoding="utf-8")
    assert g308.check_n2_donor_gate_cross_platform(str(j_k2))["eligible"] is False


def test_offline_energy_c22_literature_audits_and_publication_artifacts():
    """Directives 4 & 5: Verify quantitative consistency of Energy, C22, Literature audits, figures, and thesis draft."""
    d = json.load(open(SCI_AUDIT_JSON, "r", encoding="utf-8"))
    assert d["execution_counts"]["local_abaqus_runs"] == 0
    assert d["execution_counts"]["hpc_pbs_submissions"] == 0
    assert d["execution_counts"]["cumulative_pbs_preserved"] == 113

    # Energy consistency check
    j2 = d["investigation_A_energy_consistency"]["j2_coupled_constrained_riks_33inc"]
    assert abs(j2["total_gap_w_minus_detot_kNmm"] - (-0.0001893023805504459)) < 1e-9
    assert abs(j2["inc1_sharp_jump"]["gap_dw_minus_detot_kNmm"] + j2["incs_2_to_33_dense_softening_tail"]["gap_dw_minus_detot_kNmm"] - j2["total_gap_w_minus_detot_kNmm"]) < 1e-12

    # C22 & post-severance waste check
    w10 = d["investigation_B_c22_rupture_and_post_severance"]["hpc_1425070_w10"]
    assert w10["first_qualifying_severance_cycle"] == 22
    assert w10["redundant_post_severance_cycles"] == 38
    assert w10["wasted_post_severance_wall_s"] == pytest.approx(2744.0, abs=1e-6)
    assert d["investigation_B_c22_rupture_and_post_severance"]["hpc_1425070_c21_c22_and_c22_c60_odb_damage_audit"]["c21_to_c22"]["same_mesh"] is True

    # Literature peak-force scaling check
    ec = d["investigation_C_literature_peak_force_discrepancy"]
    assert abs(ec["exact_4671elem_linear_elastic_fem_verification"]["python_vs_abaqus_k2_inc1_diff_pct"]) < 1e-3
    assert 5.95 < ec["exact_lefm_at2_scaling_ratios"]["sqrt_K0_fem_ratio_plane_strain"] < 6.05
    assert 0.70 <= ec["observed_vs_scaled_peaks"]["back_projected_ambati_pstrain_Fpeak_per_1mm_kN"] <= 0.73
    assert 0.70 <= ec["observed_vs_scaled_peaks"]["back_projected_ambati_pstress_Fpeak_per_1mm_kN"] <= 0.73

    # Verify all 6 figures + report + thesis LaTeX section exist and are non-empty
    for rel in (
        "results/figures/fig_case3_energy_variational_decomposition.png",
        "results/figures/fig_case3_energy_variational_decomposition.pdf",
        "results/figures/fig_case3_c22_rupture_and_post_severance_audit.png",
        "results/figures/fig_case3_c22_rupture_and_post_severance_audit.pdf",
        "results/figures/fig_case3_literature_peak_force_scaling_audit.png",
        "results/figures/fig_case3_literature_peak_force_scaling_audit.pdf",
        "docs/validation/METHOD_C_CASE3_OFFLINE_HPC_PREP_ENERGY_C22_LITERATURE_REPORT.md",
        "docs/validation/thesis_draft_case3_method_c_section.tex",
    ):
        fp = os.path.join(REPO_ROOT, rel.replace("/", os.sep))
        assert os.path.isfile(fp) and os.path.getsize(fp) > 2000, "Missing or empty deliverable: %s" % rel
