# -*- coding: utf-8 -*-
"""Cycle 22 Test A: fixed-damage mechanical reconstruction on C21 donor mesh.

Conditional on authenticity gates (see results JSON): true nodal damage is
NOT available as nodal DOF3 (U is 2-component); donor nodal d here is the
disclosed GP-mean reconstruction. This test therefore classifies the
mechanical reconstruction with reconstructed damage, reported separately
from authentic-donor qualification. 1 assembly + optional 1 solve + 1 verify.
"""
from __future__ import division, print_function

import hashlib
import json
import os
import sys
import time

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np  # noqa: E402
import scipy.sparse.linalg as spla  # noqa: E402

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO not in sys.path:
    sys.path.insert(0, REPO)
PKG312_SRC = os.path.join(REPO, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "src")
if PKG312_SRC not in sys.path:
    sys.path.insert(0, PKG312_SRC)

import state_transfer_and_deck as std  # noqa: E402
from scripts.validation import probe_case3_stage_n2_physics as pr  # noqa: E402
from scripts.validation import generate_1427139_forensics_and_figure as gf  # noqa: E402
from scripts.validation import reduced_space_pdas_newton as pdn  # noqa: E402

sl = std.sl
BASE = os.path.join(REPO, "results/validation/case3_c22_parallel_investigation")
OUT_JSON = os.path.join(BASE, "CYCLE22_TEST_A_RESULT.json")


def sha_file(p): return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()


def main():
    ev = {"status": "INIT"}
    zd = np.load(os.path.join(BASE, "case3_cycle21_donor_probe.npz"))
    deck_donor = os.path.join(BASE, "PK_METHOD_C_CASE3_CYCLE21.inp")
    m = sl.parse_case3_mesh_and_sets_from_inp(deck_donor)
    nodes, quads, tris, nsets = m["nodes"], m["quads"], m["tris"], m["nsets"]
    mod = pr.build_sparse_model(nodes, quads, tris, nsets, pr.PROPS_MAT)
    nids = mod["all_nids"]; ix = mod["nid_to_idx"]; pidx = mod["phase_idx"]
    ev["mesh"] = {"nodes": int(len(nids)), "quads": int(len(mod["q_eids"])), "tris": int(len(mod["t_eids"]))}
    # align extracted arrays to assembler ordering by node/element labels
    ex_nids = zd["all_nids"]; u_ex = zd["u"]
    ex_pos = {int(n): i for i, n in enumerate(ex_nids)}
    u = np.zeros((len(nids), 2))
    for i, n in enumerate(nids):
        if int(n) in ex_pos:
            u[i] = u_ex[ex_pos[int(n)]][:2]
    d_ex = zd["d_nodal"]
    d = np.zeros(len(nids))
    for i, n in enumerate(nids):
        if int(n) in ex_pos:
            d[i] = float(d_ex[ex_pos[int(n)]])
    # GP history aligned by element labels
    ex_q = [int(x) for x in zd["q_eids"]]; ex_t = [int(x) for x in zd["t_eids"]]
    qpos_ex = {e: i for i, e in enumerate(ex_q)}; tpos_ex = {e: i for i, e in enumerate(ex_t)}
    hq = np.zeros((len(mod["q_eids"]), 4)); ht = np.zeros(len(mod["t_eids"]))
    for i, e in enumerate(mod["q_eids"]):
        if int(e) in qpos_ex: hq[i] = zd["hq"][qpos_ex[int(e)]]
    for i, e in enumerate(mod["t_eids"]):
        if int(e) in tpos_ex: ht[i] = float(zd["ht"][tpos_ex[int(e)]])
    lb = d.copy(); lam = np.zeros(len(nids))
    fixedset = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in nsets.get(s, []):
            if int(n) in ix: fixedset.update((2*ix[int(n)], 2*ix[int(n)]+1))
    free = np.array([k for k in range(2*len(nids)) if k not in fixedset], dtype=np.int64)
    uh_idx = [ix[int(n)] for n in nsets.get("N_UPPER_HOLE", []) if int(n) in ix]
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    # Assembly 1: initial donor state (reconstructed damage, disclosed)
    F, J, Ru, Rdlam, phi = gf._assemble_monolithic(mod, u, d, lam, lb, hq, ht, free, pidx, include_kdu=True)
    c0 = pdn.classify_coupled_residual(F, Ru, Rdlam, phi, free)
    ev["initial"] = dict(c0, rf2_upper_hole_sum_kN=rf2c(Ru), assemblies=1, solves=0)
    nf = len(free)
    solves = 0
    if c0["mechanical_inf"] > 1e-10:
        Kuu = J[:nf, :nf].tocsc()
        du = spla.spsolve(Kuu, -Ru[free]); solves += 1
        u2 = u.copy(); u2.ravel()[free] = u.ravel()[free] + du
        F, J, Ru, Rdlam, phi = gf._assemble_monolithic(mod, u2, d, lam, lb, hq, ht, free, pidx, include_kdu=True)
        c1 = pdn.classify_coupled_residual(F, Ru, Rdlam, phi, free)
        ev["after_fixed_damage_solve"] = dict(c1, rf2_upper_hole_sum_kN=rf2c(Ru), assemblies=2, solves=solves,
                                             max_du_corr=float(np.max(np.abs(du))) if du.size else 0.0)
        ev["terminal"] = ev["after_fixed_damage_solve"]; u, Ru_final = u2, Ru
    else:
        ev["terminal"] = ev["initial"]; Ru_final = Ru
    ev["classification"] = {
        "mech_pass_1e-10": bool(ev["terminal"]["mechanical_inf"] <= 1e-10),
        "phase_diagnostic_le_1e-6": bool(ev["terminal"]["phase_stationarity_inf"] <= 1e-6),
        "force_vs_authentic_0.4573776125907898_pct": 100.0*(ev["terminal"]["rf2_upper_hole_sum_kN"] - 0.4573776125907898)/0.4573776125907898,
        "damage_representation": "RECONSTRUCTED GP-mean nodal average (true nodal DOF3 unavailable in ODB U field, dim=2) - Test A is diagnostic, not authentic-donor qualification",
        "damage_unchanged": True, "history_unchanged": True,
    }
    ev["status"] = "TEST_A_COMPLETE_DIAGNOSTIC_ONLY"
    with open(OUT_JSON, "w") as fh: json.dump(ev, fh, indent=1)
    print(json.dumps({"status": ev["status"], "initial": ev["initial"], "terminal": ev["terminal"],
                      "classification": ev["classification"]}, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
