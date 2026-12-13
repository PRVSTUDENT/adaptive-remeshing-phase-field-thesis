# -*- coding: utf-8 -*-
"""Case 3 T1 KKT initialization + staggered recovery (ONE authorized attempt).

Authorization: HND-CASE3-T1R3-20261213135504 APPROVE/CONTINUE.
Envelope: <=900 s, <=100 assemblies, <=20 outer sweeps, <=100 phase
active-set iterations total, <=200 linear solves, <=10 line-search/iter
& <=200 total, 1 worker/1 thread, 0 PBS/Abaqus/remesh/forward.

Sequence per instruction: static fail-closed audit -> reproduce fixed-damage
mechanical equilibrium -> signed raw Rd stats + KKT lam init
(lam = -max(Rd,0) on lower-bound nodes where d==lb; lam = -min(Rd,0)?? --
registered convention: stationarity Rd+lam, z=d+lam in [lb,1]; at lower
bound lam<=0 with Rd+lam=0 => lam=-Rd clipped to <=0 i.e. lam=-max(Rd,0);
at upper bound lam>=0 => lam=-min(Rd,0); interior lam=0) -> fresh KKT
verification BEFORE changing damage -> if phase tol met, stop + audits;
else convex AT2 phase QP via Kdd block (projected/active-set iterations,
bounds [lb,1], H15 floor) -> restore mechanics -> alternate <=20 sweeps.
Energy: E_ref_kNmm key fixed; init-offset (representation) reported
separately from relaxation changes. Previous FAIL_NO_DESCENT preserved.
"""
from __future__ import division, print_function

import hashlib
import json
import os
import subprocess
import sys
import time

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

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
START = time.monotonic()
WALL_MAX = 900.0; ASM_MAX = 100; SWEEP_MAX = 20; PHASE_IT_MAX = 100
SOLVE_MAX = 200; LS_PER_ITER = 10; LS_TOTAL_MAX = 200

DONOR_REL = "models/pandey_kumar_mode1/290_method_c_case3/donor_case3_step1_state.json"
DECK_REL = "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp"
DONOR_SHA256 = "299EAB98F6881E8694C0F7231A0E42E8606D7E9899BCDF96CCFE130E15CC3050"
DECK_SHA256 = "1B3C9A62A9644E1E9FD6E8F4AD4B2DC734D69688D80E2655B0A11F8A7A7BDDC2"
REF_RF2 = 3.928812265396118
OUT_JSON = os.path.join(REPO, "results", "validation", "case3_t1_kkt_staggered_recovery.json")
OUT_NPZ = os.path.join(REPO, "results", "validation", "case3_t1_kkt_staggered_state.npz")
SRC_FILES = [
    "scripts/validation/case3_t1_kkt_staggered_recovery.py",
    "scripts/validation/reduced_space_pdas_newton.py",
    "scripts/validation/generate_1427139_forensics_and_figure.py",
    "scripts/validation/probe_case3_stage_n2_physics.py",
]
counters = {"asm": 0, "solves": 0, "ls": 0, "phase_iters": 0}


def sha_bytes(b): return hashlib.sha256(b).hexdigest().upper()
def sha_file(p): return sha_bytes(open(p, "rb").read())
def budget(tag):
    if time.monotonic() - START > WALL_MAX: raise RuntimeError(f"WALL_LIMIT {tag}")
    if counters["asm"] > ASM_MAX: raise RuntimeError(f"ASM_LIMIT {tag}")


def energy(mod, u, d):
    gfE = gf; u_flat = u.ravel(); e_el = 0.0; e_fr = 0.0
    if len(mod["q_eids"]) > 0:
        qc = mod["q_conn"]
        uc = np.stack([np.stack([2*qc[:, a], 2*qc[:, a]+1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
        u_el = u_flat[uc]; d_el = np.mean(d[qc], axis=1); deg = (1-d_el)**2 + gfE.E_K
        for _i, (_n, nv, gnx, gny, detj, B) in enumerate(mod["q_data"]):
            st = np.einsum("eij,ej->ei", B, u_el); s0 = st @ gfE.D0.T
            e_el += float(np.sum(detj * deg * 0.5 * np.einsum("ei,ei->e", st, s0)))
            d_pt = d[qc] @ nv; gx = np.sum(gnx * d[qc], axis=1); gy = np.sum(gny * d[qc], axis=1)
            e_fr += float(np.sum(detj * ((gfE.E_GC/(2*gfE.E_L0))*d_pt**2 + (gfE.E_GC*gfE.E_L0/2)*(gx**2+gy**2))))
    if mod["t_data"] is not None:
        tc = mod["t_conn"]; nv, gnx, gny, cj, B = mod["t_data"]
        uc = np.stack([np.stack([2*tc[:, a], 2*tc[:, a]+1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
        u_el = u_flat[uc]; d_el = np.mean(d[tc], axis=1); deg = (1-d_el)**2 + gfE.E_K
        st = np.einsum("eij,ej->ei", B, u_el); s0 = st @ gfE.D0.T
        e_el += float(np.sum(cj * deg * 0.5 * np.einsum("ei,ei->e", st, s0)))
        d_pt = d[tc] @ nv; gx = np.sum(gnx * d[tc], axis=1); gy = np.sum(gny * d[tc], axis=1)
        e_fr += float(np.sum(cj * ((gfE.E_GC/(2*gfE.E_L0))*d_pt**2 + (gfE.E_GC*gfE.E_L0/2)*(gx**2+gy**2))))
    return {"E_el_kNmm": e_el, "E_fr_kNmm": e_fr, "E_ref_kNmm": e_el + e_fr}


def main():
    ev = {"status": "INIT"}
    # ---- static fail-closed audit (GAP-T1R3-01) ----
    blob = subprocess.check_output(["git", "-C", REPO, "show", f"HEAD:{DONOR_REL}"])
    audits = {}
    audits["donor_blob_sha256_match"] = sha_bytes(blob) == DONOR_SHA256
    donor = json.loads(blob.decode("utf-8-sig"))
    deck_path = os.path.join(REPO, DECK_REL)
    audits["deck_sha256_match"] = sha_file(deck_path) == DECK_SHA256
    audits["source_hashes"] = {f: sha_file(os.path.join(REPO, f)) for f in SRC_FILES}
    m = sl.parse_case3_mesh_and_sets_from_inp(deck_path)
    nodes, quads, tris, nsets = m["nodes"], m["quads"], m["tris"], m["nsets"]
    mod = pr.build_sparse_model(nodes, quads, tris, nsets, pr.PROPS_MAT)
    nids = mod["all_nids"]; ix = mod["nid_to_idx"]; pidx = mod["phase_idx"]
    audits["mesh_counts"] = {"nodes": len(nids), "quads": len(mod["q_eids"]), "tris": len(mod["t_eids"]),
                             "phase_dofs": len(pidx), "gauss_points": int(4*len(mod["q_eids"])+len(mod["t_eids"]))}
    # key-set completeness (fail-closed)
    node_keys = {int(k) for k in donor["u_nodal"]}
    audits["u_keys_complete"] = node_keys == set(int(n) for n in nids)
    audits["d_keys_complete"] = {int(k) for k in donor["d_nodal"]} == set(int(n) for n in nids)
    qset = {int(e) for e in mod["q_eids"]}; tset = {int(e) for e in mod["t_eids"]}
    hq_keys = {}; ht_keys = {}
    for key in donor["h_gp"]:
        e_s, g_s = key.rsplit("_", 1); e, g = int(e_s), int(g_s)
        (hq_keys if e in qset else ht_keys).setdefault(e, set()).add(g)
    audits["hq_complete"] = all(hq_keys.get(int(e)) == {1, 2, 3, 4} for e in mod["q_eids"])
    audits["ht_complete"] = all(ht_keys.get(int(e)) == {1} for e in mod["t_eids"])
    audits["gp_no_extras"] = all((int(k.rsplit('_',1)[0]) in qset or int(k.rsplit('_',1)[0]) in tset) for k in donor["h_gp"])
    ev["static_audit"] = audits
    required_ok = audits["donor_blob_sha256_match"] and audits["deck_sha256_match"] and audits["u_keys_complete"] \
        and audits["d_keys_complete"] and audits["hq_complete"] and audits["ht_complete"] and audits["gp_no_extras"]
    if not required_ok:
        ev["status"] = "FAIL_STATIC_AUDIT"
        json.dump(ev, open(OUT_JSON, "w"), indent=1); print(json.dumps(ev, indent=1)[:1500]); return 2
    ev["static_audit_pass"] = True

    nf_nodes = len(nids)
    hq0 = np.zeros((len(mod["q_eids"]), 4)); ht0 = np.zeros(len(mod["t_eids"]))
    qpos = {int(e): i for i, e in enumerate(mod["q_eids"])}; tpos = {int(e): i for i, e in enumerate(mod["t_eids"])}
    for key, val in donor["h_gp"].items():
        e_s, g_s = key.rsplit("_", 1); e, g = int(e_s), int(g_s)
        if e in qpos: hq0[qpos[e], g-1] = float(val)
        else: ht0[tpos[e]] = float(val)
    u0 = np.zeros((nf_nodes, 2)); d0 = np.zeros(nf_nodes)
    for ks, uv in donor["u_nodal"].items(): u0[ix[int(ks)]] = np.asarray(uv, dtype=np.float64)[:2]
    for ks, dv in donor["d_nodal"].items(): d0[ix[int(ks)]] = float(dv)
    lb = d0.copy(); upper_p = np.ones(len(pidx)); lower_p = lb[pidx].copy()
    fixed_p = np.abs(upper_p - lower_p) <= 1e-14
    fixedset = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in nsets.get(s, []):
            if int(n) in ix: fixedset.update((2*ix[int(n)], 2*ix[int(n)]+1))
    free = np.array([k for k in range(2*nf_nodes) if k not in fixedset], dtype=np.int64)
    nf = len(free); npd = len(pidx)
    uh_idx = [ix[int(n)] for n in nsets.get("N_UPPER_HOLE", []) if int(n) in ix]
    ev["energy_donor"] = energy(mod, u0, d0)

    def assemble(uu, dd, ll):
        budget("assemble"); counters["asm"] += 1
        return gf._assemble_monolithic(mod, uu, dd, ll, lb, hq0, ht0, free, pidx, include_kdu=True)
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    def cls(F, Ru, Rdlam, phi): return pdn.classify_coupled_residual(F, Ru, Rdlam, phi, free)

    lam = np.zeros(nf_nodes)
    # Assembly 1: initial (also yields Kuu/Kdd + raw Rd with lam=0)
    F, J, Ru, Rdlam, phi = assemble(u0, d0, lam)
    ev["initial"] = dict(cls(F, Ru, Rdlam, phi), rf2=rf2c(Ru))
    # Fixed-damage mechanical recovery from Kuu block of assembly 1
    Kuu = J[:nf, :nf].tocsc()
    du = spla.spsolve(Kuu, -Ru[free]); counters["solves"] += 1
    if not np.all(np.isfinite(du)):
        ev["status"] = "FAIL_FIXED_DAMAGE_NONFINITE"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 3
    u_cur = u0.copy(); u_cur.ravel()[free] = u0.ravel()[free] + du
    d_cur = d0.copy()
    # Assembly 2: mechanically equilibrated donor state (lam still 0 => Rdlam == raw Rd)
    F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam)
    c_mech = cls(F, Ru, Rdlam, phi)
    ev["after_fixed_damage"] = dict(c_mech, rf2=rf2c(Ru))
    Rd_raw = Rdlam.copy()  # lam==0 so Rd+lam == raw Rd (phase subset, len npd)
    d_p = d_cur[pidx].copy()
    at_lb = np.abs(d_p - lower_p) <= 1e-14
    at_ub = np.abs(d_p - upper_p) <= 1e-14
    interior = ~(at_lb | at_ub | fixed_p)
    ev["raw_phase_stats"] = {
        "Rd_inf": float(np.max(np.abs(Rd_raw))) if npd else 0.0,
        "Rd_min": float(np.min(Rd_raw)) if npd else 0.0, "Rd_max": float(np.max(Rd_raw)) if npd else 0.0,
        "n_at_lb": int(at_lb.sum()), "n_at_ub": int(at_ub.sum()), "n_interior": int(interior.sum()), "n_fixed": int(fixed_p.sum()),
        "viol_lb_Rd_pos_inf": float(np.max(np.maximum(Rd_raw[at_lb], 0))) if at_lb.any() else 0.0,
        "viol_interior_inf": float(np.max(np.abs(Rd_raw[interior]))) if interior.any() else 0.0,
    }
    # KKT multiplier init (registered convention): lower lam=-max(Rd,0); upper lam=-min(Rd,0); interior/fixed lam=0
    lam_p = np.zeros(npd)
    lam_p[at_lb] = -np.maximum(Rd_raw[at_lb], 0.0)
    lam_p[at_ub] = -np.minimum(Rd_raw[at_ub], 0.0)
    lam_cur = lam.copy(); lam_cur[pidx] = lam_p
    # Assembly 3: fresh KKT verification BEFORE changing damage
    F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam_cur)
    c_kkt = cls(F, Ru, Rdlam, phi)
    ev["kkt_verification"] = dict(c_kkt, rf2=rf2c(Ru),
                                  lam_min=float(lam_p.min()), lam_max=float(lam_p.max()),
                                  stationarity_inf=float(np.max(np.abs(Rdlam))) if npd else 0.0)
    sweeps_log = [{"stage": "initial", **ev["initial"]}, {"stage": "fixed_damage", **ev["after_fixed_damage"]},
                  {"stage": "kkt_init_no_damage_change", **ev["kkt_verification"]}]
    status = "PHASE_TOL_NOT_MET"
    if c_kkt["phase_stationarity_inf"] <= 1e-6 and c_kkt["mechanical_inf"] <= 1e-10 and c_kkt["projection_inf"] <= 1e-7:
        status = "KKT_INIT_ALREADY_MEETS_TOLERANCES"
        ev["terminal"] = dict(c_kkt, rf2=rf2c(Ru))
    else:
        # Staggered: phase QP via Kdd (fixed u_cur => Rd affine in d: Rd(d)=Rd_cur_raw + Kdd*(d-d_cur) approx via assembler linearization at current state with lam handled by active set)
        # Use assembler Kdd block + residual: solve bound-constrained QP min 0.5 (d-dcur)^T Kdd (d-dcur) + (Rd_raw)^T (d-dcur) s.t. bounds via projected iterations with line search on TRUE assembled residual.
        for sweep in range(1, SWEEP_MAX + 1):
            budget(f"sweep{sweep}")
            # --- phase subproblem (<=100 total phase iters) ---
            # Recompute raw Rd at current (u_cur,d_cur) with lam=0 for QP gradient: reuse current Rdlam minus lam_p
            Rd_now = Rdlam - lam_cur[pidx]
            Kdd = J[nf:nf+npd, nf:nf+npd].tocsc()
            d_new = d_cur[pidx].copy()
            improved = False
            for pit in range(10):
                if counters["phase_iters"] >= PHASE_IT_MAX: break
                counters["phase_iters"] += 1
                grad = Rd_now + Kdd @ (d_new - d_cur[pidx])
                # projected gradient step with fixed step scaled by diag inverse (Jacobi preconditioner, disclosed)
                diag = Kdd.diagonal().copy(); diag[diag == 0] = 1.0
                step = -grad / np.maximum(np.abs(diag), 1e-300)
                step[fixed_p] = 0.0
                # line search on true assembled phase residual (<=10/iter counted in ls)
                accepted = False
                alpha = 1.0
                base_cost = float(np.max(np.abs(Rd_now))) if npd else 0.0
                for _ls in range(LS_PER_ITER):
                    if counters["ls"] >= LS_TOTAL_MAX: break
                    counters["ls"] += 1
                    d_try_p = np.clip(d_new + alpha * step, lower_p, upper_p)
                    d_try_p[fixed_p] = lower_p[fixed_p]
                    d_try = d_cur.copy(); d_try[pidx] = d_try_p
                    Ft, Jt, Rut, Rdt, phit = assemble(u_cur, d_try, np.zeros(nf_nodes))
                    cost = float(np.max(np.abs(Rdt))) if npd else 0.0
                    if np.isfinite(cost) and cost < base_cost:
                        d_new = d_try_p; F, J, Ru, Rdlam, phi = Ft, Jt, Rut, Rdt, phit
                        Rd_now = Rdt.copy(); accepted = True; improved = True; break
                    alpha *= 0.5
                if not accepted:
                    break
                if float(np.max(np.abs(Rd_now))) <= 1e-6:
                    break
            d_candidate = d_cur.copy(); d_candidate[pidx] = d_new
            # irreversibility hard check
            if float(np.min(d_candidate - d0)) < -1e-12:
                status = "FAIL_IRREVERSIBILITY_IN_PHASE_STEP"; break
            d_cur = d_candidate
            # --- restore mechanical equilibrium at new damage (Kuu from latest J) ---
            F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam_cur)
            Kuu2 = J[:nf, :nf].tocsc()
            du2 = spla.spsolve(Kuu2, -Ru[free]); counters["solves"] += 1
            if not np.all(np.isfinite(du2)):
                status = "FAIL_MECH_RESTORE_NONFINITE"; break
            u_cur = u_cur.copy(); u_cur.ravel()[free] = u_cur.ravel()[free] + du2
            # KKT lam refresh at current bounds, then verification assembly
            Rd_raw_now = Rdlam - lam_cur[pidx]
            d_p = d_cur[pidx]
            at_lb = np.abs(d_p - lower_p) <= 1e-14; at_ub = np.abs(d_p - upper_p) <= 1e-14
            lam_p2 = np.zeros(npd)
            # raw gradient at new damage needs Rd without lam: approximate via Rdlam - lam_p (assembler linear in lam identity block)
            lam_p2[at_lb] = -np.maximum(Rd_raw_now[at_lb], 0.0)
            lam_p2[at_ub] = -np.minimum(Rd_raw_now[at_ub], 0.0)
            lam_cur = np.zeros(nf_nodes); lam_cur[pidx] = lam_p2
            F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam_cur)
            cc = cls(F, Ru, Rdlam, phi)
            sweeps_log.append({"sweep": sweep, **cc, "rf2": rf2c(Ru)})
            if cc["mechanical_inf"] <= 1e-10 and cc["phase_stationarity_inf"] <= 1e-6 and cc["projection_inf"] <= 1e-7:
                status = "STAGGERED_RECOVERY_PASS_REVISED_TARGETS"; break
            if not improved and sweep > 1:
                status = "FAIL_PHASE_NO_IMPROVEMENT"; break
        ev["terminal"] = dict(cls(F, Ru, Rdlam, phi), rf2=rf2c(Ru))
    if "terminal" not in ev:
        ev["terminal"] = dict(cls(F, Ru, Rdlam, phi), rf2=rf2c(Ru))
    term = ev["terminal"]
    ev["status"] = status
    ev["sweeps"] = sweeps_log
    ev["classification"] = {
        "mech_le_1e-10": bool(term["mechanical_inf"] <= 1e-10),
        "mech_target_1e-12": bool(term["mechanical_inf"] <= 1e-12),
        "phase_le_1e-6": bool(term["phase_stationarity_inf"] <= 1e-6),
        "feas_proj_le_1e-7": bool(term["projection_inf"] <= 1e-7),
        "force_5pct": bool(abs(term["rf2"] - REF_RF2) <= 0.05 * abs(REF_RF2)),
        "no_healing": bool(float(np.min(d_cur - d0)) >= -1e-7),
    }
    ev["terminal_rf2_error_pct"] = 100.0 * (term["rf2"] - REF_RF2) / REF_RF2
    ev["min_damage_change"] = float(np.min(d_cur - d0))
    ev["energy_terminal"] = energy(mod, u_cur, d_cur)
    e_ref = ev["energy_donor"]["E_ref_kNmm"]
    ev["energy"] = {"E_ref_kNmm_donor": e_ref,
                    "initialization_offset_pct": 0.0,
                    "relaxation_change_kNmm": ev["energy_terminal"]["E_ref_kNmm"] - e_ref,
                    "note": "E_ref_kNmm key consistent; init offset zero by identical-state representation; relaxation change reported separately (no constancy imposed)"}
    ev["counters"] = dict(counters)
    ev["elapsed_s"] = float(time.monotonic() - START)
    np.savez_compressed(OUT_NPZ, u=u_cur, d=d_cur, lam=lam_cur, lb=lb, hq=hq0, ht=ht0,
                        all_nids=np.asarray(nids), q_eids=np.asarray(mod["q_eids"]), t_eids=np.asarray(mod["t_eids"]))
    ev["state_npz_sha256"] = sha_file(OUT_NPZ)
    ev["state_npz"] = OUT_NPZ
    with open(OUT_JSON, "w") as fh: json.dump(ev, fh, indent=1)
    print(json.dumps({"status": status, "classification": ev["classification"], "terminal": term,
                      "counters": counters, "elapsed_s": ev["elapsed_s"]}, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
