# -*- coding: utf-8 -*-
"""Case 3 T3 V7 checkpoint staggered continuation (ONE authorized attempt).

Authorization: HND-CASE3-T3R7-20261213151913 APPROVE/DIAGNOSE->CONTINUE.
Envelope: <=1800 s, <=400 assemblies (reserve 2 terminal), <=160 sweeps,
<=600 phase QP iters total (<=40/sweep), <=800 physical solves (+12 synth),
<=1200 QP LS evals (<=10/iter), 1 thread, 0 PBS/Abaqus/meshgen/transfer/
PDAS/forward-beyond-0.051. Start: sweep-59 checkpoint C65F825D...
Floors: lb := accepted T2 terminal d; H := T2 hq1/ht1. Phase QP via
direct_active_set_qp with inner tol parameterized to 1e-6-compatible
(KKT target 1e-9 numerical aid allowed, acceptance stays 1e-6).
~2 assemblies/sweep: fresh asm at sweep start (raw Rd+Kdd+Ru) -> QP ->
fresh asm at new d -> mech solve -> fresh asm verify (reused as next
sweep start when state unchanged since). Stagnation: 20 sweeps no
material change in (d, RF2, phase) within documented precision.
"""
from __future__ import division, print_function

import hashlib
import json
import os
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
from scripts.validation.case3_t1_direct_kdd_recovery import direct_active_set_qp  # noqa: E402

sl = std.sl
START = time.monotonic()
WALL_MAX = 1800.0; ASM_MAX = 400; RESERVE = 2; SWEEP_MAX = 160
PHASE_IT_MAX = 600; PHASE_PER = 40; SOLVE_MAX = 812; SYNTH_MAX = 12
LS_PER = 10; LS_MAX = 1200
CKPT_NPZ = os.path.join(REPO, "results/validation/case3_t3_v3_checkpoint.npz")
CKPT_SHA256 = "C65F825DF1E8D594CDA89202E40811D7459AB1311329C985649D5D7D8F2B2B67"
TERM_NPZ = os.path.join(REPO, "results/validation/case3_t2_v2_terminal_state.npz")
TERM_SHA256 = "698BAD2049B7F548BB44EECD30D4A9DF238C99256DE103DC4A586E1BC9D1F7BA"
DONOR_DECK = os.path.join(REPO, "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp")
RECV_REL = "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
OUT_JSON = os.path.join(REPO, "results/validation/case3_t3_v7_continuation.json")
OUT_NPZ = os.path.join(REPO, "results/validation/case3_t3_v7_terminal_state.npz")
LEDGER = os.path.join(REPO, "results/validation/case3_t3_v7_ledger.jsonl")
counters = {"asm": 0, "solves": 0, "synth": 0, "phase_iters": 0, "ls": 0}


def sha_bytes(b): return hashlib.sha256(b).hexdigest().upper()
def sha_file(p): return sha_bytes(open(p, "rb").read())


class BudgetExhausted(RuntimeError):
    pass


def budget_pre(tag, reserve=0):
    if time.monotonic() - START > WALL_MAX: raise BudgetExhausted(f"WALL {tag}")
    if counters["asm"] + reserve >= ASM_MAX: raise BudgetExhausted(f"ASM {tag}")
    if counters["solves"] + counters["synth"] >= SOLVE_MAX: raise BudgetExhausted(f"SOLVE {tag}")
    if counters["ls"] > LS_MAX: raise BudgetExhausted(f"LS {tag}")
    if counters["phase_iters"] > PHASE_IT_MAX: raise BudgetExhausted(f"PHASE {tag}")


def ledger_write(rec):
    rec = dict(rec); rec["elapsed_s"] = float(time.monotonic() - START); rec["counters"] = dict(counters)
    with open(LEDGER, "a") as fh: fh.write(json.dumps(rec) + "\n"); fh.flush(); os.fsync(fh.fileno())


def energy(mod, u, d):
    u_flat = u.ravel(); e_el = 0.0; e_fr = 0.0
    if len(mod["q_eids"]) > 0:
        qc = mod["q_conn"]
        uc = np.stack([np.stack([2*qc[:, a], 2*qc[:, a]+1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
        u_el = u_flat[uc]; d_el = np.mean(d[qc], axis=1); deg = (1-d_el)**2 + gf.E_K
        for _i, (_n, nv, gnx, gny, detj, B) in enumerate(mod["q_data"]):
            st = np.einsum("eij,ej->ei", B, u_el); s0 = st @ gf.D0.T
            e_el += float(np.sum(detj * deg * 0.5 * np.einsum("ei,ei->e", st, s0)))
            d_pt = d[qc] @ nv; gx = np.sum(gnx * d[qc], axis=1); gy = np.sum(gny * d[qc], axis=1)
            e_fr += float(np.sum(detj * ((gf.E_GC/(2*gf.E_L0))*d_pt**2 + (gf.E_GC*gf.E_L0/2)*(gx**2+gy**2))))
    if mod["t_data"] is not None:
        tc = mod["t_conn"]; nv, gnx, gny, cj, B = mod["t_data"]
        uc = np.stack([np.stack([2*tc[:, a], 2*tc[:, a]+1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
        u_el = u_flat[uc]; d_el = np.mean(d[tc], axis=1); deg = (1-d_el)**2 + gf.E_K
        st = np.einsum("eij,ej->ei", B, u_el); s0 = st @ gf.D0.T
        e_el += float(np.sum(cj * deg * 0.5 * np.einsum("ei,ei->e", st, s0)))
        d_pt = d[tc] @ nv; gx = np.sum(gnx * d[tc], axis=1); gy = np.sum(gny * d[tc], axis=1)
        e_fr += float(np.sum(cj * ((gf.E_GC/(2*gf.E_L0))*d_pt**2 + (gf.E_GC*gf.E_L0/2)*(gx**2+gy**2))))
    return {"E_el_kNmm": e_el, "E_fr_kNmm": e_fr, "E_ref_kNmm": e_el + e_fr}


def crack_front(mod, d_nodes):
    from collections import defaultdict, deque
    xy = mod["xy"]; node_to_elems = defaultdict(list); elems = {}
    for ii, e in enumerate(mod["q_eids"]):
        conn = [int(x) for x in mod["q_conn"][ii]]; elems[int(e)] = conn
        for nn in conn: node_to_elems[nn].append(int(e))
    for ii, e in enumerate(mod["t_eids"]):
        conn = [int(x) for x in mod["t_conn"][ii]]; elems[int(e)] = conn
        for nn in conn: node_to_elems[nn].append(int(e))
    def emax(e): return float(np.max(d_nodes[elems[e]]))
    def cent(e): return xy[elems[e]].mean(axis=0)
    seeds = [e for e in elems if abs(cent(e)[0]-10.0) < 2.0 and abs(cent(e)[1]-70.0) < 2.0 and emax(e) >= 0.5]
    if not seeds: return {"front_x_mm": None, "connected_elements": 0}
    seen = set(seeds); q = deque(seeds)
    while q:
        e = q.popleft()
        for nn in elems[e]:
            for nb in node_to_elems[nn]:
                if nb not in seen and emax(nb) >= 0.5:
                    seen.add(nb); q.append(nb)
    return {"front_x_mm": float(max(cent(e)[0] for e in seen)), "connected_elements": int(len(seen))}


def main():
    ev = {"status": "INIT"}
    ledger_write({"event": "ledger_open"})
    # prospective guard self-test at cap (no consumption)
    saved = counters["asm"]; counters["asm"] = ASM_MAX - RESERVE
    try:
        budget_pre("selftest", reserve=RESERVE); ev["selftest"] = "FAIL_GUARD"
    except BudgetExhausted:
        ev["selftest"] = "PASS_GUARD_RESERVE"
    finally:
        counters["asm"] = saved
    # synthetic QP qualification (<=12 synth solves): reuse direct solver on toy SPD box QP
    synth = {"status": "not_run"}
    try:
        rng = np.random.default_rng(3)
        A = rng.normal(size=(5, 5)); K5 = __import__("scipy.sparse", fromlist=["csr_matrix"]).csr_matrix(A @ A.T + 5*np.eye(5))
        ga = np.array([2.0, -3.0, 0.0, 1.0, -1.0]); da = np.full(5, 0.5)
        d_opt, info = direct_active_set_qp(K5, ga, da, np.zeros(5), np.ones(5), np.zeros(5, dtype=bool), 40, {"solves": 0, "ls": 0})
        counters["synth"] += 1
        synth = {"kkt_residual_inf": info["kkt_residual_inf"], "pass": bool(info["kkt_residual_inf"] <= 1e-9)}
    except Exception as exc:  # noqa: BLE001
        synth = {"status": f"ERROR {exc}"}
    ev["synthetic_qp"] = synth
    ledger_write({"event": "synthetic_qp", "status": str(synth)[:300]})
    if sha_file(CKPT_NPZ) != CKPT_SHA256 or sha_file(TERM_NPZ) != TERM_SHA256:
        ev["status"] = "FAIL_AUTH"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    zk = np.load(CKPT_NPZ); zt = np.load(TERM_NPZ)
    u_cur, d_cur, lam_cur = zk["u"].copy(), zk["d"].copy(), zk["lam"].copy()
    d_T2 = zt["d"].copy(); hq1_T2, ht1_T2 = zt["hq1"].copy(), zt["ht1"].copy()
    lb_r = d_T2.copy(); hq_r, ht_r = hq1_T2.copy(), ht1_T2.copy()
    # checkpoint lb verification (must equal T2 terminal d)
    ev["checkpoint_lb_equals_T2d"] = bool(np.array_equal(zk["lb"], d_T2))
    ev["checkpoint_H_equals_T2H1"] = bool(np.array_equal(zk["hq"], zt["hq"]) or np.array_equal(zk["hq"], hq1_T2))
    md = sl.parse_case3_mesh_and_sets_from_inp(DONOR_DECK)
    mod_d = pr.build_sparse_model(md["nodes"], md["quads"], md["tris"], md["nsets"], pr.PROPS_MAT)
    mr = sl.parse_case3_mesh_and_sets_from_inp(os.path.join(REPO, RECV_REL))
    mod_r = pr.build_sparse_model(mr["nodes"], mr["quads"], mr["tris"], mr["nsets"], pr.PROPS_MAT)
    nids_r, ix_r, pidx = mod_r["all_nids"], mod_r["nid_to_idx"], mod_r["phase_idx"]
    fixedset = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in mr["nsets"].get(s, []):
            if int(n) in ix_r: fixedset.update((2*ix_r[int(n)], 2*ix_r[int(n)]+1))
    free = np.array([k for k in range(2*len(nids_r)) if k not in fixedset], dtype=np.int64)
    nf = len(free); npd = len(pidx)
    upper_p = np.ones(npd); lower_p = lb_r[pidx].copy()
    fixed_p = np.abs(upper_p - lower_p) <= 1e-14
    uh_idx = [ix_r[int(n)] for n in mr["nsets"].get("N_UPPER_HOLE", []) if int(n) in ix_r]
    def assemble(uu, dd, ll):
        budget_pre("assemble", reserve=RESERVE); counters["asm"] += 1
        return gf._assemble_monolithic(mod_r, uu, dd, ll, lb_r, hq_r, ht_r, free, pidx, include_kdu=True)
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    def cls(F, Ru, Rdlam, phi): return pdn.classify_coupled_residual(F, Ru, Rdlam, phi, free)
    def kkt_lam(d_p, Rd_raw):
        lam_p = np.zeros(npd)
        at_lo = np.abs(d_p - lower_p) <= 1e-14; at_ub = np.abs(d_p - upper_p) <= 1e-14
        lam_p[at_lo] = -np.maximum(Rd_raw[at_lo], 0.0)
        lam_p[at_ub] = -np.minimum(Rd_raw[at_ub], 0.0)
        return lam_p
    # Step 2: reproduce checkpoint (assembly 1, lam from checkpoint)
    F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam_cur)
    ev["reproduction"] = dict(cls(F, Ru, Rdlam, phi), rf2=rf2c(Ru))
    ledger_write({"event": "reproduction", **ev["reproduction"]})
    ev["front_before"] = crack_front(mod_r, d_T2)
    ev["energy_baseline_T2"] = energy(mod_r, zt["u"].copy(), d_T2)
    sweeps = []
    status = "SWEEP_LIMIT"
    best = None  # (phase_inf, sweep, state copies)
    stagnant = 0; prev_sig = None
    try:
        for sweep in range(1, SWEEP_MAX + 1):
            budget_pre(f"sweep{sweep}", reserve=RESERVE)
            # fresh assembly at current state lam=0 -> raw Rd + Kuu + Kdd (reuse for QP + mech)
            F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
            mech0 = float(np.max(np.abs(Ru[free]))) if nf else 0.0
            if mech0 > 1e-10:
                Kuu = J[:nf, :nf].tocsc()
                budget_pre("mech_solve", reserve=RESERVE)
                du = spla.spsolve(Kuu, -Ru[free]); counters["solves"] += 1
                if not np.all(np.isfinite(du)): raise RuntimeError("FAIL_MECH_NONFINITE")
                u_cur = u_cur.copy(); u_cur.ravel()[free] = u_cur.ravel()[free] + du
                F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
            g_anchor = Rdlam.copy(); d_anchor = d_cur[pidx].copy()
            Kdd = J[nf:nf+npd, nf:nf+npd].tocsc()
            remaining = PHASE_IT_MAX - counters["phase_iters"]
            if remaining <= 0: raise BudgetExhausted("PHASE_BUDGET")
            cnt_ref = {"solves": 0, "ls": 0}
            d_opt, info = direct_active_set_qp(Kdd, g_anchor, d_anchor, lower_p, upper_p, fixed_p,
                                               min(PHASE_PER, remaining), cnt_ref)
            counters["phase_iters"] += info["iterations"]
            counters["solves"] += cnt_ref["solves"]; counters["ls"] += cnt_ref["ls"]
            d_candidate = d_cur.copy(); d_candidate[pidx] = d_opt
            if float(np.min(d_candidate[pidx] - d_T2[pidx])) < -1e-12:
                status = "FAIL_IRREVERSIBILITY"; break
            d_changed = float(np.max(np.abs(d_candidate - d_cur))) if d_cur.size else 0.0
            d_cur = d_candidate
            # fresh assembly at new damage -> mech restore with FRESH Kuu from THIS assembly
            F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
            mech_after_dmg = float(np.max(np.abs(Ru[free]))) if nf else 0.0
            if mech_after_dmg > 1e-10:
                Kuu2 = J[:nf, :nf].tocsc()
                budget_pre("mech2_solve", reserve=RESERVE)
                du2 = spla.spsolve(Kuu2, -Ru[free]); counters["solves"] += 1
                if not np.all(np.isfinite(du2)): status = "FAIL_MECH2_NONFINITE"; break
                u_cur = u_cur.copy(); u_cur.ravel()[free] = u_cur.ravel()[free] + du2
                F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
            Rd_raw = Rdlam.copy()
            lam_p = kkt_lam(d_cur[pidx], Rd_raw)
            lam_cur = np.zeros(len(nids_r)); lam_cur[pidx] = lam_p
            # stationarity via identity lam block (verified in V3/V5): Rd+lam without extra assembly
            cc = {"mechanical_inf": float(np.max(np.abs(Ru[free]))) if nf else 0.0,
                  "phase_stationarity_inf": float(np.max(np.abs(Rd_raw + lam_p))) if npd else 0.0,
                  "projection_inf": float(np.max(np.abs(phi))) if phi.size else 0.0,
                  "combined_inf": 0.0}
            cc["combined_inf"] = max(cc["mechanical_inf"], cc["phase_stationarity_inf"], cc["projection_inf"])
            rec = {"event": "sweep", "sweep": sweep, "mech_before": mech0, "mech_after_damage": mech_after_dmg,
                   "qp_kkt": info["kkt_residual_inf"], "d_change_max": d_changed, **cc, "rf2": rf2c(Ru)}
            sweeps.append(rec); ledger_write(rec)
            if best is None or cc["phase_stationarity_inf"] < best[0]:
                best = (cc["phase_stationarity_inf"], sweep, u_cur.copy(), d_cur.copy(), lam_cur.copy(), dict(cc))
            # stagnation: no material change in (d, rf2, phase) within precision for 20 consecutive
            sig = (round(float(np.max(np.abs(d_cur - d_T2[pidx][0:0]))) if False else d_changed, 12),
                   round(rf2c(Ru), 9), round(cc["phase_stationarity_inf"], 12))
            if prev_sig is not None and abs(sig[0]-prev_sig[0]) <= 1e-12 and abs(sig[1]-prev_sig[1]) <= 1e-9 and abs(sig[2]-prev_sig[2]) <= 1e-12:
                stagnant += 1
            else:
                stagnant = 0
            prev_sig = sig
            if cc["mechanical_inf"] <= 1e-10 and cc["phase_stationarity_inf"] <= 1e-6 and cc["projection_inf"] <= 1e-7:
                status = "PASS_T3_NUMERICAL_CONVERGENCE_CANDIDATE"; break
            if stagnant >= 20:
                status = "FAIL_T3_STAGNATION"; break
    except BudgetExhausted as exc:
        status = f"FAIL_T3_RESOURCE_LIMIT: {exc}"
        ledger_write({"event": "resource_limit", "detail": str(exc)})
    # terminal verification (reserved assemblies): fresh assemble at current state with lam_cur
    try:
        budget_pre("terminal_verify")
        F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam_cur)
        term = cls(F, Ru, Rdlam, phi); rf2_fin = rf2c(Ru)
        ev["terminal_verification"] = "fresh_assembly"
    except BudgetExhausted:
        term = {"mechanical_inf": sweeps[-1]["mechanical_inf"] if sweeps else None,
                "phase_stationarity_inf": sweeps[-1]["phase_stationarity_inf"] if sweeps else None,
                "projection_inf": sweeps[-1]["projection_inf"] if sweeps else None,
                "combined_inf": sweeps[-1]["combined_inf"] if sweeps else None}
        rf2_fin = sweeps[-1]["rf2"] if sweeps else None
        ev["terminal_verification"] = "UNVERIFIED_BUDGET_EXHAUSTED_last_sweep"
    ev["status"] = status
    ev["terminal"] = dict(term, rf2=rf2_fin)
    ev["best_phase"] = {"value": best[0], "sweep": best[1]} if best else None
    ev["front_after"] = crack_front(mod_r, d_cur)
    ev["front_advance_mm"] = (None if ev["front_before"]["front_x_mm"] is None or ev["front_after"]["front_x_mm"] is None
                              else float(ev["front_after"]["front_x_mm"] - ev["front_before"]["front_x_mm"]))
    ev["classification"] = {
        "mech_le_1e-10": bool(term["mechanical_inf"] is not None and term["mechanical_inf"] <= 1e-10),
        "phase_le_1e-6": bool(term["phase_stationarity_inf"] is not None and term["phase_stationarity_inf"] <= 1e-6),
        "feas_le_1e-7": bool(term["projection_inf"] is not None and term["projection_inf"] <= 1e-7),
        "no_healing_vs_T2": bool(float(np.min(d_cur[pidx] - d_T2[pidx])) >= -1e-7),
        "crack_advance_positive": bool(ev["front_advance_mm"] is not None and ev["front_advance_mm"] > 0),
    }
    ev["sweeps"] = sweeps
    ev["energy_terminal"] = energy(mod_r, u_cur, d_cur)
    ev["counters"] = dict(counters)
    ev["elapsed_s"] = float(time.monotonic() - START)
    ev["ledger_sha256"] = sha_file(LEDGER)
    hq1_r = hq_r.copy(); ht1_r = ht_r.copy()
    u_flat = u_cur.ravel()
    if len(mod_r["q_eids"]) > 0:
        qc = mod_r["q_conn"]
        uc = np.stack([np.stack([2*qc[:, a], 2*qc[:, a]+1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
        u_el = u_flat[uc]
        for gi, (_n, _nv, _gx, _gy, _dj, B) in enumerate(mod_r["q_data"]):
            st = np.einsum("eij,ej->ei", B, u_el)
            tr = np.maximum(st[:,0]+st[:,1], 0.0); e12 = 0.5*st[:,2]
            psi = 0.5*gf.C12_0*tr**2 + gf.C33_0*(st[:,0]**2+st[:,1]**2+2*e12**2)
            hq1_r[:, gi] = np.maximum(hq_r[:, gi], psi)
    if mod_r["t_data"] is not None:
        tc = mod_r["t_conn"]; _nv, _gx, _gy, _cj, B = mod_r["t_data"]
        uc = np.stack([np.stack([2*tc[:, a], 2*tc[:, a]+1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
        u_el = u_flat[uc]
        st = np.einsum("eij,ej->ei", B, u_el)
        tr = np.maximum(st[:,0]+st[:,1], 0.0); e12 = 0.5*st[:,2]
        psi = 0.5*gf.C12_0*tr**2 + gf.C33_0*(st[:,0]**2+st[:,1]**2+2*e12**2)
        ht1_r = np.maximum(ht_r, psi)
    np.savez_compressed(OUT_NPZ, u=u_cur, d=d_cur, lam=lam_cur, lb=lb_r, hq=hq_r, ht=ht_r, hq1=hq1_r, ht1=ht1_r,
                        all_nids=np.asarray(nids_r), q_eids=np.asarray(mod_r["q_eids"]), t_eids=np.asarray(mod_r["t_eids"]))
    ev["state_npz"] = "results/validation/case3_t3_v7_terminal_state.npz"
    ev["state_npz_sha256"] = sha_file(OUT_NPZ)
    ev["state_npz_bytes"] = int(os.path.getsize(OUT_NPZ))
    with open(OUT_JSON, "w") as fh: json.dump(ev, fh, indent=1)
    print(json.dumps({"status": status, "classification": ev["classification"], "terminal": ev["terminal"],
                      "front_advance_mm": ev["front_advance_mm"], "best_phase": ev["best_phase"],
                      "counters": counters, "elapsed_s": ev["elapsed_s"]}, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
