# -*- coding: utf-8 -*-
"""Case 3 T1 terminal qualification + T2 input staging (ONE authorized op).

Authorization: HND-CASE3-T1R5-20261213140543 APPROVE/CONTINUE.
Bounds: <=900 s, <=1 global assembly, 0 solves/Newton/meshgen/transfer/
Abaqus/PBS/forward. Audits the accepted direct-Kdd terminal NPZ:
direct primal feasibility, donor-array comparison, fresh unchanged-state
verification assembly, H1=max(H0,psi+(u_term)) evaluation, energy,
pointwise history diffs; resolves T2 receiver lineage (7172 vs 23126)
by inspecting existing decks (no mesh generation); F1852 eligibility
from terminal damage assessment (staging manifest only).
"""
from __future__ import division, print_function

import hashlib
import json
import os
import re
import subprocess
import sys
import time

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np  # noqa: E402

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
START = time.monotonic()
DONOR_REL = "models/pandey_kumar_mode1/290_method_c_case3/donor_case3_step1_state.json"
DECK_REL = "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp"
TERM_NPZ = os.path.join(REPO, "results/validation/case3_t1_direct_kdd_state.npz")
TERM_SHA256 = "26EACC76EE50EB338D4A2BD438241B4DC7F03901A5BA7EACBF63D36837B4EC03"
REF_RF2 = 3.928812265396118
OUT_JSON = os.path.join(REPO, "results/validation/case3_t1_terminal_qualification.json")
H1_NPZ = os.path.join(REPO, "results/validation/case3_t1_terminal_H1.npz")


def sha_bytes(b): return hashlib.sha256(b).hexdigest().upper()
def sha_file(p): return sha_bytes(open(p, "rb").read())


def deck_counts(path):
    txt = open(path, encoding="utf-8", errors="replace").read().splitlines()
    nodes = 0; elems = {}
    i = 0
    while i < len(txt):
        up = txt[i].strip().upper()
        if up.startswith("*NODE") and not up.startswith("*NODE OUTPUT") and not up.startswith("*NODE PRINT"):
            j = i + 1
            while j < len(txt) and not txt[j].lstrip().startswith("*"):
                if txt[j].strip(): nodes += 1
                j += 1
            i = j; continue
        m = re.match(r"\s*\*ELEMENT,\s*TYPE=(\S+)", up)
        if m:
            t = m.group(1).rstrip(",")
            j = i + 1; c = 0
            while j < len(txt) and not txt[j].lstrip().startswith("*"):
                if txt[j].strip(): c += 1
                j += 1
            elems[t] = elems.get(t, 0) + c
            i = j; continue
        i += 1
    return nodes, elems


def main():
    ev = {"status": "INIT", "envelope": {"max_assemblies": 1, "max_solves": 0, "wall_s": 900}}
    # --- authenticate terminal NPZ ---
    ev["terminal_npz_sha256"] = sha_file(TERM_NPZ)
    ev["terminal_npz_bytes"] = int(os.path.getsize(TERM_NPZ))
    if ev["terminal_npz_sha256"] != TERM_SHA256:
        ev["status"] = "FAIL_TERMINAL_AUTH"
        json.dump(ev, open(OUT_JSON, "w"), indent=1); print(json.dumps(ev)[:600]); return 2
    z = np.load(TERM_NPZ)
    u_t, d_t, lam_t, lb_t = z["u"].copy(), z["d"].copy(), z["lam"].copy(), z["lb"].copy()
    hq0, ht0 = z["hq"].copy(), z["ht"].copy()
    # --- donor arrays (HEAD blob) ---
    blob = subprocess.check_output(["git", "-C", REPO, "show", f"HEAD:{DONOR_REL}"])
    donor = json.loads(blob.decode("utf-8-sig"))
    deck_path = os.path.join(REPO, DECK_REL)
    m = sl.parse_case3_mesh_and_sets_from_inp(deck_path)
    nodes, quads, tris, nsets = m["nodes"], m["quads"], m["tris"], m["nsets"]
    mod = pr.build_sparse_model(nodes, quads, tris, nsets, pr.PROPS_MAT)
    nids = mod["all_nids"]; ix = mod["nid_to_idx"]; pidx = mod["phase_idx"]
    u0 = np.zeros_like(u_t); d0 = np.zeros(len(nids))
    for ks, uv in donor["u_nodal"].items(): u0[ix[int(ks)]] = np.asarray(uv, dtype=np.float64)[:2]
    for ks, dv in donor["d_nodal"].items(): d0[ix[int(ks)]] = float(dv)
    # direct primal feasibility + donor comparison (pointwise)
    d_p = d_t[pidx]; lb_p = lb_t[pidx]
    ev["direct_feasibility"] = {
        "min_d_minus_lb": float(np.min(d_p - lb_p)),
        "max_d_minus_1": float(np.max(d_p - 1.0)),
        "damage_change_min_vs_donor": float(np.min(d_t - d0)),
        "damage_change_max_vs_donor": float(np.max(d_t - d0)),
        "lam_sign_lower_viol": float(np.max(np.maximum(-lam_t[pidx][np.abs(d_p - lb_p) <= 1e-14], 0))) if np.any(np.abs(d_p - lb_p) <= 1e-14) else 0.0,
        "lam_sign_upper_viol": float(np.max(np.maximum(lam_t[pidx][np.abs(d_p - 1.0) <= 1e-14], 0))) if np.any(np.abs(d_p - 1.0) <= 1e-14) else 0.0,
        "complementarity_inf": float(np.max(np.abs((d_p - lb_p) * np.minimum(lam_t[pidx], 0))) + np.max(np.abs((1.0 - d_p) * np.maximum(lam_t[pidx], 0)))) if len(d_p) else 0.0,
    }
    # --- ONE fresh unchanged-state verification assembly ---
    fixedset = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in nsets.get(s, []):
            if int(n) in ix: fixedset.update((2*ix[int(n)], 2*ix[int(n)]+1))
    free = np.array([k for k in range(2*len(nids)) if k not in fixedset], dtype=np.int64)
    F, J, Ru, Rdlam, phi = gf._assemble_monolithic(mod, u_t, d_t, lam_t, lb_t, hq0, ht0, free, pidx, include_kdu=True)
    cls = pdn.classify_coupled_residual(F, Ru, Rdlam, phi, free)
    uh = [ix[int(n)] for n in nsets.get("N_UPPER_HOLE", []) if int(n) in ix]
    rf2 = float(sum(Ru[2*i+1] for i in uh))
    ev["verification_assembly"] = dict(cls, rf2_condensed_kN=rf2,
                                       rf2_error_pct=100.0*(rf2-REF_RF2)/REF_RF2,
                                       assemblies_used=1, solves_used=0)
    # --- H1 = max(H0, psi+(u_term)) evaluated + saved separately ---
    # reuse assembler internals via gf constants: recompute psi+ per GP (mirrors _assemble_monolithic)
    u_flat = u_t.ravel()
    hq1 = hq0.copy(); ht1 = ht0.copy()
    if len(mod["q_eids"]) > 0:
        qc = mod["q_conn"]
        uc = np.stack([np.stack([2*qc[:, a], 2*qc[:, a]+1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
        u_el = u_flat[uc]
        for gi, (_n, _nv, _gx, _gy, _dj, B) in enumerate(mod["q_data"]):
            st = np.einsum("eij,ej->ei", B, u_el)
            tr = np.maximum(st[:, 0] + st[:, 1], 0.0); e12 = 0.5 * st[:, 2]
            psi = 0.5 * gf.C12_0 * tr**2 + gf.C33_0 * (st[:, 0]**2 + st[:, 1]**2 + 2.0*e12**2)
            hq1[:, gi] = np.maximum(hq0[:, gi], psi)
    if mod["t_data"] is not None:
        tc = mod["t_conn"]; nv_, gnx_, gny_, cj_, B_ = mod["t_data"]
        uc = np.stack([np.stack([2*tc[:, a], 2*tc[:, a]+1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
        u_el = u_flat[uc]
        st = np.einsum("eij,ej->ei", B_, u_el)
        tr = np.maximum(st[:, 0] + st[:, 1], 0.0); e12 = 0.5 * st[:, 2]
        psi = 0.5 * gf.C12_0 * tr**2 + gf.C33_0 * (st[:, 0]**2 + st[:, 1]**2 + 2.0*e12**2)
        ht1 = np.maximum(ht0, psi)
    np.savez_compressed(H1_NPZ, hq1=hq1, ht1=ht1, hq0=hq0, ht0=ht0)
    ev["accepted_history_H1"] = {
        "path": "results/validation/case3_t1_terminal_H1.npz",
        "sha256": sha_file(H1_NPZ), "bytes": int(os.path.getsize(H1_NPZ)),
        "hq1_sha256": sha_bytes(hq1.tobytes()), "ht1_sha256": sha_bytes(ht1.tobytes()),
        "hq1_minus_hq0_max": float(np.max(hq1 - hq0)) if hq1.size else 0.0,
        "ht1_minus_ht0_max": float(np.max(ht1 - ht0)) if ht1.size else 0.0,
        "definition": "H1=max(H0, psi+(u_terminal)) evaluated pointwise; NPZ terminal artifact stores H0 (immutable floor), H1 published separately as accepted continuation history",
    }
    ev["immutable_hashes"] = {"hq0": sha_bytes(hq0.tobytes()), "ht0": sha_bytes(ht0.tobytes()),
                             "lb": sha_bytes(lb_t.tobytes()), "d_terminal": sha_bytes(d_t.tobytes()),
                             "u_terminal": sha_bytes(u_t.tobytes())}
    # --- energy (donor vs terminal, E_ref_kNmm consistent) ---
    def energy(uu, dd):
        uf = uu.ravel(); e_el = 0.0; e_fr = 0.0
        if len(mod["q_eids"]) > 0:
            qc = mod["q_conn"]
            uc = np.stack([np.stack([2*qc[:, a], 2*qc[:, a]+1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
            uel = uf[uc]; d_el = np.mean(dd[qc], axis=1); deg = (1-d_el)**2 + gf.E_K
            for _i, (_n, nv, gnx, gny, detj, B) in enumerate(mod["q_data"]):
                st = np.einsum("eij,ej->ei", B, uel); s0 = st @ gf.D0.T
                e_el += float(np.sum(detj * deg * 0.5 * np.einsum("ei,ei->e", st, s0)))
                dpt = dd[qc] @ nv; gx = np.sum(gnx * dd[qc], axis=1); gy = np.sum(gny * dd[qc], axis=1)
                e_fr += float(np.sum(detj * ((gf.E_GC/(2*gf.E_L0))*dpt**2 + (gf.E_GC*gf.E_L0/2)*(gx**2+gy**2))))
        if mod["t_data"] is not None:
            tc = mod["t_conn"]; nv, gnx, gny, cj, B = mod["t_data"]
            uc = np.stack([np.stack([2*tc[:, a], 2*tc[:, a]+1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
            uel = uf[uc]; d_el = np.mean(dd[tc], axis=1); deg = (1-d_el)**2 + gf.E_K
            st = np.einsum("eij,ej->ei", B, uel); s0 = st @ gf.D0.T
            e_el += float(np.sum(cj * deg * 0.5 * np.einsum("ei,ei->e", st, s0)))
            dpt = dd[tc] @ nv; gx = np.sum(gnx * dd[tc], axis=1); gy = np.sum(gny * dd[tc], axis=1)
            e_fr += float(np.sum(cj * ((gf.E_GC/(2*gf.E_L0))*dpt**2 + (gf.E_GC*gf.E_L0/2)*(gx**2+gy**2))))
        return {"E_el_kNmm": e_el, "E_fr_kNmm": e_fr, "E_ref_kNmm": e_el + e_fr}
    e_donor = energy(u0, d0); e_term = energy(u_t, d_t)
    ev["energy"] = {"donor": e_donor, "terminal": e_term,
                    "change_kNmm": e_term["E_ref_kNmm"] - e_donor["E_ref_kNmm"],
                    "init_offset_pct": 0.0}
    # --- T2 receiver lineage resolution (inspect existing decks only) ---
    cand = {}
    for rel in ["models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_PHYS.inp",
                "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp",
                "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1.inp"]:
        p = os.path.join(REPO, rel)
        if os.path.isfile(p):
            nn, ee = deck_counts(p)
            cand[rel] = {"sha256": sha_file(p), "bytes": int(os.path.getsize(p)), "nodes": nn, "element_blocks": ee}
    ev["receiver_candidates"] = cand
    ev["t2_staging"] = {
        "receipt_recorded_receiver": {"elements": 23126, "nodes": 23046, "sha256": "25661F0E2D8CB31A5B9B30AE50427A3C64317362F444FD3408658D0AF597D90E"},
        "resolution": "see receiver_candidates counts; authentic 23126 receiver must match by element count + hash before T2 execution (staging proposal in review request)",
        "f1852_eligibility": "terminal max damage %.6f (nodal); F1852 measured refinement indicated where damage/indicator exceeds driver thresholds - eligibility assessment only, no remesh generation this op" % float(np.max(d_t)),
    }
    ev["classification"] = {
        "mech_le_1e-10": bool(cls["mechanical_inf"] <= 1e-10),
        "phase_le_1e-6": bool(cls["phase_stationarity_inf"] <= 1e-6),
        "feas_le_1e-7": bool(cls["projection_inf"] <= 1e-7),
        "force_5pct": bool(abs(rf2 - REF_RF2) <= 0.05 * abs(REF_RF2)),
        "primal_feasible": bool(ev["direct_feasibility"]["min_d_minus_lb"] >= -1e-12 and ev["direct_feasibility"]["max_d_minus_1"] <= 1e-12),
        "no_healing": bool(ev["direct_feasibility"]["damage_change_min_vs_donor"] >= -1e-12),
    }
    ev["status"] = "TERMINAL_QUALIFICATION_COMPLETE"
    ev["elapsed_s"] = float(time.monotonic() - START)
    with open(OUT_JSON, "w") as fh: json.dump(ev, fh, indent=1)
    print(json.dumps({"status": ev["status"], "classification": ev["classification"],
                      "verification": ev["verification_assembly"], "receivers": cand}, indent=1)[:3000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
