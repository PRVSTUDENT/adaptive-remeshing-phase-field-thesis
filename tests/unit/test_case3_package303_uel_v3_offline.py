# -*- coding: utf-8 -*-
"""Offline unit and mathematical verification tests for Package 303 (Stage J0)."""

import csv
import json
import os
import sys

import numpy as np
import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG303_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "303_method_c_case3_uel_v3_r1")
if PKG303_DIR not in sys.path:
    sys.path.insert(0, PKG303_DIR)

import case3_uel_v3_r1 as pkg303


def _patch_9node():
    nodes = {}
    nid = 1
    for j, y in enumerate([0.0, 0.5, 1.0]):
        for i, x in enumerate([0.0, 0.5, 1.0]):
            nodes[nid] = (x, y)
            nid += 1
    quads = {1: (1, 2, 5, 4), 2: (4, 5, 8, 7)}
    tris = {3: (2, 3, 6), 4: (2, 6, 5), 5: (5, 6, 9), 6: (5, 9, 8)}
    props = (0.015, 0.0027, 210.0, 0.3, 1.0e-7)
    return nodes, quads, tris, props


def test_protected_hashes_and_prospective_criteria():
    frozen = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "f42_mixed_uel.for")
    cap = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "f42_mixed_uel.for")
    gp = os.path.join(REPO_ROOT, "scripts", "state_transfer", "isoparametric_gp_transfer.py")
    assert pkg303.compute_sha256(frozen) == "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
    assert pkg303.compute_sha256(cap) == "D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114"
    assert pkg303.compute_sha256(gp) == "6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1"
    crit = json.load(open(pkg303.CRITERIA_PATH, encoding="utf-8"))
    assert crit["schema"] == "METHOD_C_CASE3_PACKAGE303_PROSPECTIVE_CRITERIA_V1"
    assert crit["J1_constrained_STATIC_reference"]["stationarity_inf_max_kNmm"] == 1.0e-7
    assert crit["J2_pre_equilibrated_continuous_RIKS"]["minimum_accepted_RIKS_increments"] == 5


def test_combined_q4_and_t3_full_coupled_fd_tangents():
    props = (0.015, 0.0027, 210.0, 0.3, 1.0e-7)
    coords4 = np.array([[0.0, 0.0], [0.12, 0.01], [0.11, 0.13], [-0.01, 0.12]], dtype=np.float64)
    coords3 = np.array([[0.12, 0.01], [0.25, 0.05], [0.11, 0.13]], dtype=np.float64)
    eps = 1.0e-6

    # Q4 (12x12) active tr>0, active tr<0, inactive H
    cases_q4 = [
        ("active_pos", np.array([1e-4, -2e-4, 2e-3, 1e-3, 1.5e-3, 3e-3, -3e-4, 2.5e-3]), np.array([0.22, 0.31, 0.45, 0.18]), np.full(4, 1e-4)),
        ("active_neg_tr", np.array([0.0, 0.0, -4e-3, -1e-3, -2e-3, -3e-3, 1e-3, -2e-3]), np.array([0.22, 0.31, 0.45, 0.18]), np.full(4, 1e-4)),
        ("inactive_H", np.array([1e-5, 0.0, 2e-4, 1e-4, 1e-4, 2e-4, 0.0, 1.5e-4]), np.array([0.22, 0.31, 0.45, 0.18]), np.full(4, 100.0)),
    ]
    for name, u, d, hc in cases_q4:
        base = pkg303.combined_q4_t3_residual_and_tangent(coords4, u, d, hc, props)
        jac = np.block([[base["k_uu"], base["k_ud"]], [base["k_du"], base["k_dd"]]])
        x0 = np.concatenate([u, d])
        fd = np.zeros_like(jac)
        for j in range(12):
            xp = x0.copy(); xp[j] += eps
            xm = x0.copy(); xm[j] -= eps
            rp = pkg303.combined_q4_t3_residual_and_tangent(coords4, xp[:8], xp[8:], hc, props)
            rm = pkg303.combined_q4_t3_residual_and_tangent(coords4, xm[:8], xm[8:], hc, props)
            fd[:, j] = (np.concatenate([rp["r_u"], rp["r_d"]]) - np.concatenate([rm["r_u"], rm["r_d"]])) / (2.0 * eps)
        err = float(np.max(np.abs(jac - fd)))
        assert err < 1.0e-6, "%s Q4 FD tangent mismatch: %g" % (name, err)

    # T3 (9x9) active and inactive
    u3 = np.array([2e-3, 1e-3, 3e-3, 5e-4, 1.5e-3, 3e-3])
    d3 = np.array([0.31, 0.15, 0.45])
    for name, hc in [("active", np.array([1e-4])), ("inactive", np.array([100.0]))]:
        base = pkg303.combined_q4_t3_residual_and_tangent(coords3, u3, d3, hc, props)
        jac = np.block([[base["k_uu"], base["k_ud"]], [base["k_du"], base["k_dd"]]])
        x0 = np.concatenate([u3, d3])
        fd = np.zeros_like(jac)
        for j in range(9):
            xp = x0.copy(); xp[j] += eps
            xm = x0.copy(); xm[j] -= eps
            rp = pkg303.combined_q4_t3_residual_and_tangent(coords3, xp[:6], xp[6:], hc, props)
            rm = pkg303.combined_q4_t3_residual_and_tangent(coords3, xm[:6], xm[6:], hc, props)
            fd[:, j] = (np.concatenate([rp["r_u"], rp["r_d"]]) - np.concatenate([rm["r_u"], rm["r_d"]])) / (2.0 * eps)
        err = float(np.max(np.abs(jac - fd)))
        assert err < 1.0e-6, "%s T3 FD tangent mismatch: %g" % (name, err)


def test_build_v3_probe_deck_and_units(tmp_path):
    nodes, quads, tris, props = _patch_9node()
    lb = np.array([0.85, 0.72, 0.10, 0.85, 0.55, 0.10, 0.20, 0.20, 0.20])
    ub = np.ones(9)
    h_init = {}
    for eid in quads:
        for g in range(1, 5):
            h_init[(eid, g)] = 0.0
    for eid in tris:
        h_init[(eid, 1)] = 0.0
    inp = tmp_path / "probe_v3.inp"
    step_lines = [
        "*STEP, NAME=HOLD, NLGEOM=NO",
        "*STATIC",
        "1.0, 1.0, 1e-5, 1.0",
        "*BOUNDARY",
        "N_BOT, 1, 2, 0.0",
        "N_TOP, 1, 1, 0.0",
        "N_TOP, 2, 2, 0.01",
        "*END STEP",
    ]
    meta = pkg303.write_small_uel_v3_probe_deck(
        str(inp), nodes, quads, tris, props, h_init, step_lines, lb, ub, pen_c=1.0, commit_stat_tol=1.0e-7
    )
    txt = inp.read_text(encoding="utf-8")
    assert "TYPE=U11, PROPERTIES=7, COORDINATES=2, VARIABLES=22" in txt
    assert "TYPE=U13, PROPERTIES=7, COORDINATES=2, VARIABLES=22" in txt
    assert "TYPE=U5, PROPERTIES=10, COORDINATES=2, VARIABLES=22" in txt
    assert "3, 4\n" in txt
    assert "1, 2, 3\n" in txt
    assert meta["u5_offset"] == 18
    assert len(meta["u5_entries"]) == 9
    assert pkg303.PHYSICAL_UNITS["force"] == "kN"
    assert "kN/mm^2" in pkg303.PHYSICAL_UNITS["youngs_modulus"]
    assert "kN*mm" in pkg303.PHYSICAL_UNITS["energy_thickness_t1mm"]


def test_audit_fixes_v302_energy_and_failed_lb_freeze(tmp_path):
    # V302-AUDIT-02: missing energy CSV or missing row must raise ValueError (no 0.0 default)
    missing_csv = tmp_path / "uel_energy_balance.csv"
    with pytest.raises(ValueError):
        pkg303.parse_energy_csv_strict(str(missing_csv), required_keys=[(1, 1)])

    with open(missing_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Step", "Increment", "TotalTime", "StepTime", "E_elastic_kNmm", "E_fracture_kNmm", "E_total_kNmm"])
        w.writerow([1, 1, 0.5, 0.5, 1.0, 2.0, 3.0])
    with pytest.raises(ValueError):
        pkg303.parse_energy_csv_strict(str(missing_csv), required_keys=[(1, 1), (1, 2)])
    parsed = pkg303.parse_energy_csv_strict(str(missing_csv), required_keys=[(1, 1)])
    assert parsed[(1, 1)]["e_total_kNmm"] == pytest.approx(3.0)


def test_riks_authoritative_lpf_parsing(tmp_path):
    sta = tmp_path / "riks.sta"
    sta.write_text(
        " SUMMARY OF JOB INFORMATION:\n"
        " STEP  INC ATT SEVERE EQUIL TOTAL  TOTAL      STEP       INC OF       DOF    IF\n"
        "               DISCON ITERS ITERS  TIME/LPF   TIME/LPF   TIME/LPF     MONITOR RIKS\n"
        "     1    1   1    0     5     5   1.00       1.00       1.000\n"
        "     2    1   1U   0    10    10              0.00       0.03946              R\n"
        "     2    1   2    0     9     9              0.141      0.1411               R\n"
        "     2    2   1    0     3     3              0.143      0.001496             R\n"
        " THE ANALYSIS HAS COMPLETED SUCCESSFULLY\n",
        encoding="utf-8",
    )
    dat = tmp_path / "riks.dat"
    dat.write_text(
        " S T E P   2   S T A T I C   A N A L Y S I S\n"
        " INCREMENT   1 SUMMARY\n"
        " CURRENT LOAD PROPORTIONALITY FACTOR =  1.234500\n"
        " INCREMENT   2 SUMMARY\n"
        " CURRENT LOAD PROPORTIONALITY FACTOR =  0.875000\n",
        encoding="utf-8",
    )
    sta_parsed = pkg303.parse_authoritative_sta_rows(str(sta))
    assert sta_parsed["completed_successfully"] is True
    assert len(sta_parsed["rows"]) == 3
    assert len(sta_parsed["all_attempts"]) == 4
    assert sta_parsed["rows"][1]["lpf"] == pytest.approx(0.141)
    assert sta_parsed["rows"][2]["lpf"] == pytest.approx(0.143)
    dat_lpfs = pkg303.parse_riks_lpf_from_dat(str(dat))
    assert [r["lpf"] for r in dat_lpfs] == pytest.approx([1.2345, 0.875])


def test_v302_audit01_freezes_lb_on_failed_increment(tmp_path):
    # Minimal 1-quad 4-node run where Inc 1 passes and Inc 2 violates stationarity; Inc 3 must see frozen lb_cur!
    nodes = {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0)}
    quads = {1: (1, 2, 3, 4)}
    tris = {}
    props = (0.015, 0.0027, 210.0, 0.3, 1.0e-7)
    h_init = {(1, g): 0.0 for g in range(1, 5)}
    lb_init = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}
    ub_init = {1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0}

    # Trivial zero state u=0, d=0, lam=0 passes exactly at Inc 1; bad state d=0.5, lam=0 fails at Inc 2; Inc 3 recovers d=0, lam=0
    e_zero = pkg303.combined_q4_t3_residual_and_tangent(
        np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=float), np.zeros(8), np.zeros(4), np.zeros(4), props
    )
    e_bad = pkg303.combined_q4_t3_residual_and_tangent(
        np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=float), np.zeros(8), np.full(4, 0.5), np.zeros(4), props
    )

    (tmp_path / "job.sta").write_text(
        "     1    1   1    0     1     1   0.5   0.5   0.5\n"
        "     1    2   1    0     1     1   0.8   0.8   0.3\n"
        "     1    3   1    0     1     1   1.0   1.0   0.2\n"
        " THE ANALYSIS HAS COMPLETED SUCCESSFULLY\n",
        encoding="utf-8",
    )
    with open(tmp_path / "uel_energy_balance.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Step", "Increment", "TotalTime", "StepTime", "E_elastic_kNmm", "E_fracture_kNmm", "E_total_kNmm"])
        w.writerow([1, 1, 0.5, 0.5, e_zero["e_elas"], e_zero["e_frac"], e_zero["e_elas"] + e_zero["e_frac"]])
        w.writerow([1, 2, 0.8, 0.8, e_bad["e_elas"], e_bad["e_frac"], e_bad["e_elas"] + e_bad["e_frac"]])
        w.writerow([1, 3, 1.0, 1.0, e_zero["e_elas"], e_zero["e_frac"], e_zero["e_elas"] + e_zero["e_frac"]])
    with open(tmp_path / "uel_u5_state_audit.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "Step", "Increment", "TotalTime", "ActiveLower", "ActiveUpper", "FreeCount", "EqBoundCount",
            "MinD", "MaxD", "MinSlackL", "MinSlackU", "MaxPhiAbs", "MaxAssembledRdAbs",
            "MinLam", "MaxLam", "MaxHistTrial", "MaxHistCommitted", "MinDeltaDCommitted", "AttemptCount", "RollbackCount",
        ])
        for inc, dval, rd in [(1, 0.0, 0.0), (2, 0.5, 0.5), (3, 0.0, 0.0)]:
            w.writerow([1, inc, 0.1 * inc, 0, 0, 4, 0, dval, dval, 0.0, 1.0, 0.0, rd, 0.0, 0.0, 0.0, 0.0, 0.0, 1, 0])

    def _blk(inc, val):
        rows = "\n".join(f"  {n} {val:.10e} {val:.10e}" for n in range(1, 5))
        return f" INCREMENT {inc} SUMMARY\n NODE U1 U2\n{rows}\n NODE U3 UR1\n{rows}\n"

    (tmp_path / "job.dat").write_text(
        " S T E P   1   S T A T I C   A N A L Y S I S\n" + _blk(1, 0.0) + _blk(2, 0.5) + _blk(3, 0.0),
        encoding="utf-8",
    )
    # Use U3=0.5/UR1=0 for block 2, fix U1/U2=0 in dat
    (tmp_path / "job.dat").write_text(
        " S T E P   1   S T A T I C   A N A L Y S I S\n"
        " INCREMENT 1 SUMMARY\n NODE U1 U2\n" + "\n".join(f" {n} 0.0 0.0" for n in range(1, 5)) + "\n"
        " NODE U3 UR1\n" + "\n".join(f" {n} 0.0 0.0" for n in range(1, 5)) + "\n"
        " INCREMENT 2 SUMMARY\n NODE U1 U2\n" + "\n".join(f" {n} 0.0 0.0" for n in range(1, 5)) + "\n"
        " NODE U3 UR1\n" + "\n".join(f" {n} 0.5 0.0" for n in range(1, 5)) + "\n"
        " INCREMENT 3 SUMMARY\n NODE U1 U2\n" + "\n".join(f" {n} 0.0 0.0" for n in range(1, 5)) + "\n"
        " NODE U3 UR1\n" + "\n".join(f" {n} 0.0 0.0" for n in range(1, 5)) + "\n",
        encoding="utf-8",
    )

    rep = pkg303.audit_chronological_v3_run(
        str(tmp_path), "job", nodes, quads, tris, props, h_init, lb_init, ub_init
    )
    assert rep["all_passed"] is False
    assert rep["increments"][0]["pass"] is True
    assert rep["increments"][1]["pass"] is False
    assert rep["increments"][2]["lb_frozen"] is True
    assert all(v == 0.0 for v in rep["increments"][2]["lb_used"].values())
