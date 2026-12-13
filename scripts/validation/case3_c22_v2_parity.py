# -*- coding: utf-8 -*-
"""Cycle 22 V2 mechanical parity: element-mean degradation test (diagnostic).

Historical UEL (CE8D5EDC): phase element writes SVARS(1..4)=D_PT (GP
interpolated), SVARS(13/14)=D_AVG; trial state SV_PHASE_TRIAL=D_AVG;
mechanical elements degrade by DEG=(1-D_VAL)^2+k with D_VAL=SV_PHASE_TRIAL.
ODB SDV1 on CPE layer is replicated element-mean (spread exactly 0 verified).
Parity assembly therefore MUST use per-element degradation from SDV1 mean
directly (no nodal averaging). Isolated validation-only mechanical path:
strain/stress via mod operators with element-constant deg; Ru assembled
GP-wise with deg_e; RF2 = upper-hole reaction sum. 1 assembly (+1 solve
only if mech>1e-10, then 1 verify assembly). No shared assembler modified.
"""
from __future__ import division, print_function

import hashlib
import json
import os
import sys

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

sl = std.sl
BASE = os.path.join(REPO, "results/validation/case3_c22_parallel_investigation")
OUT_JSON = os.path.join(BASE, "CYCLE22_V2_PARITY_RESULT.json")
REF_RF2 = 0.4573776125907898


def assemble_mech(mod, u, deg_q, deg_t):
    """Mechanical residual Ru (full) with element-constant degradation."""
    n_tot = len(mod["all_nids"]); u_flat = u.ravel()
    Ru = np.zeros(2 * n_tot)
    # stiffness assembly for solve if needed: accumulate COO
    rows = []; cols = []; vals = []
    if len(mod["q_eids"]) > 0:
        qc = mod["q_conn"]
        uc = np.stack([np.stack([2*qc[:, a], 2*qc[:, a]+1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
        u_el = u_flat[uc]
        for _i, (_n, _nv, _gx, _gy, detj, B) in enumerate(mod["q_data"]):
            strain = np.einsum("eij,ej->ei", B, u_el)
            s0 = strain @ gf.D0.T
            F0 = detj[:, None] * np.einsum("eji,ej->ei", B, s0)
            np.add.at(Ru, uc, deg_q[:, None] * F0)
            DB = np.einsum("ij,ejk->eik", gf.D0, B)
            Kg = (detj * deg_q)[:, None, None] * np.einsum("eji,ejk->eik", B, DB)
            rows.append(np.broadcast_to(uc[:, :, None], Kg.shape).ravel())
            cols.append(np.broadcast_to(uc[:, None, :], Kg.shape).ravel())
            vals.append(Kg.ravel())
    if mod["t_data"] is not None:
        tc = mod["t_conn"]; _nv, _gx, _gy, cj, B = mod["t_data"]
        uc = np.stack([np.stack([2*tc[:, a], 2*tc[:, a]+1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
        u_el = u_flat[uc]
        strain = np.einsum("eij,ej->ei", B, u_el)
        s0 = strain @ gf.D0.T
        F0 = cj[:, None] * np.einsum("eji,ej->ei", B, s0)
        np.add.at(Ru, uc, deg_t[:, None] * F0)
        DB = np.einsum("ij,ejk->eik", gf.D0, B)
        Kg = (cj * deg_t)[:, None, None] * np.einsum("eji,ejk->eik", B, DB)
        rows.append(np.broadcast_to(uc[:, :, None], Kg.shape).ravel())
        cols.append(np.broadcast_to(uc[:, None, :], Kg.shape).ravel())
        vals.append(Kg.ravel())
    import scipy.sparse as sp
    Kuu = sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(2*n_tot, 2*n_tot)).tocsr() if vals else sp.csr_matrix((2*n_tot, 2*n_tot))
    return Ru, Kuu


def main():
    ev = {"status": "INIT"}
    zd = np.load(os.path.join(BASE, "case3_cycle21_donor_probe.npz"))
    deck = os.path.join(BASE, "PK_METHOD_C_CASE3_CYCLE21.inp")
    m = sl.parse_case3_mesh_and_sets_from_inp(deck)
    mod = pr.build_sparse_model(m["nodes"], m["quads"], m["tris"], m["nsets"], pr.PROPS_MAT)
    nids = mod["all_nids"]; ix = mod["nid_to_idx"]
    ex_pos = {int(n): i for i, n in enumerate(zd["all_nids"])}
    u = np.zeros((len(nids), 2))
    for i, n in enumerate(nids):
        if int(n) in ex_pos: u[i] = zd["u"][ex_pos[int(n)]][:2]
    # element-mean damage from SDV1 GP replication (verified spread==0 for quads)
    dq = zd["d_gp_quad"]; dt = zd["d_gp_tri"]
    spread_q = float(np.max(dq.max(axis=1) - dq.min(axis=1))) if dq.size else 0.0
    qpos_ex = {int(e): i for i, e in enumerate(zd["q_eids"])}
    tpos_ex = {int(e): i for i, e in enumerate(zd["t_eids"])}
    dmean_q = np.zeros(len(mod["q_eids"])); dmean_t = np.zeros(len(mod["t_eids"]))
    for i, e in enumerate(mod["q_eids"]):
        dmean_q[i] = float(np.mean(dq[qpos_ex[int(e)]])) if int(e) in qpos_ex else 0.0
    for i, e in enumerate(mod["t_eids"]):
        dmean_t[i] = float(dt[tpos_ex[int(e)]]) if int(e) in tpos_ex else 0.0
    deg_q = (1.0 - dmean_q) ** 2 + gf.E_K
    deg_t = (1.0 - dmean_t) ** 2 + gf.E_K
    ev["degradation_semantics"] = {
        "source": "f42_mixed_uel.for CE8D5EDC lines 282/576 SV_PHASE_TRIAL=D_AVG; mechanical DEG=(1-D_VAL)^2+E_K lines 408-409/680-681; phase SVARS(13/14)=D_AVG",
        "sdv1_quad_spread_max": spread_q,
        "dmean_q_range": [float(dmean_q.min()), float(dmean_q.max())],
    }
    fixedset = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in m["nsets"].get(s, []):
            if int(n) in ix: fixedset.update((2*ix[int(n)], 2*ix[int(n)]+1))
    free = np.array([k for k in range(2*len(nids)) if k not in fixedset], dtype=np.int64)
    uh_idx = [ix[int(n)] for n in m["nsets"].get("N_UPPER_HOLE", []) if int(n) in ix]
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    Ru, Kuu = assemble_mech(mod, u, deg_q, deg_t)
    mech0 = float(np.max(np.abs(Ru[free]))) if free.size else 0.0
    ev["initial"] = {"mechanical_inf": mech0, "rf2_upper_hole_sum_kN": rf2c(Ru), "assemblies": 1, "solves": 0}
    solves = 0; u_term = u; Ru_t = Ru
    if mech0 > 1e-10:
        du = spla.spsolve(Kuu[free][:, free].tocsc(), -Ru[free]); solves += 1
        u_term = u.copy(); u_term.ravel()[free] = u.ravel()[free] + du
        Ru_t, _K2 = assemble_mech(mod, u_term, deg_q, deg_t)
        ev["after_solve"] = {"mechanical_inf": float(np.max(np.abs(Ru_t[free]))) if free.size else 0.0,
                             "rf2_upper_hole_sum_kN": rf2c(Ru_t), "assemblies": 2, "solves": solves,
                             "max_du_corr": float(np.max(np.abs(du))) if du.size else 0.0}
    term = ev.get("after_solve", ev["initial"])
    ev["terminal"] = term
    ev["classification"] = {
        "mech_pass_1e-10": bool(term["mechanical_inf"] <= 1e-10),
        "force_err_pct_vs_authentic": 100.0 * (term["rf2_upper_hole_sum_kN"] - REF_RF2) / REF_RF2,
        "force_pass_5pct": bool(abs(term["rf2_upper_hole_sum_kN"] - REF_RF2) <= 0.05 * abs(REF_RF2)),
        "scope": "Historical mechanical reproduction only (element-mean degradation parity path); coupled phase qualification unavailable without authentic nodal DOF3",
    }
    ev["status"] = "V2_PARITY_COMPLETE"
    with open(OUT_JSON, "w") as fh: json.dump(ev, fh, indent=1)
    print(json.dumps({"status": ev["status"], "initial": ev["initial"], "terminal": term,
                      "classification": ev["classification"]}, indent=1)[:2200])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
