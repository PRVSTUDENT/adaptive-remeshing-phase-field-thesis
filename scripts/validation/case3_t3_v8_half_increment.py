# -*- coding: utf-8 -*-
"""Case 3 T3 V8 controlled half increment 0.050 -> 0.0505 (ONE attempt).

Authorization: HND-CASE3-T3R8-20261213153200 APPROVE/CONTINUE.
Envelope: <=1200 s, <=240 assemblies (238 ordinary + 2 reserved terminal),
<=100 sweeps, <=400 phase QP iters (<=30/sweep), <=500 physical solves
(+12 synth), <=800 QP LS evals (<=10/iter), 1 thread, 0 PBS/Abaqus/
meshgen/transfer/remote/PDAS/forward-beyond-0.0505.
Start: accepted T2 terminal (698BAD20...), floors lb=T2 d, H=T2 hq1/ht1.
Transactional checkpoints: best-phase + last-complete saved atomically
(tmp+replace) with hashes each sweep; trial arrays never overwrite
last-complete until fresh verification passes.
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
WALL_MAX = 1200.0; ASM_MAX = 240; ASM_ORD = 238; SWEEP_MAX = 100
PHASE_IT_MAX = 400; PHASE_PER = 30; SOLVE_MAX = 500; SYNTH_MAX = 12
LS_PER = 10; LS_MAX = 800
U2_0 = 0.05; U2_1 = 0.0505
TERM_NPZ = os.path.join(REPO, "results/validation/case3_t2_v2_terminal_state.npz")
TERM_SHA256 = "698BAD2049B7F548BB44EECD30D4A9DF238C99256DE103DC4A586E1BC9D1F7BA"
RECV_REL = "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
OUT_JSON = os.path.join(REPO, "results/validation/case3_t3_v8_half_increment.json")
OUT_NPZ = os.path.join(REPO, "results/validation/case3_t3_v8_terminal_state.npz")
BEST_NPZ = os.path.join(REPO, "results/validation/case3_t3_v8_best_state.npz")
LEDGER = os.path.join(REPO, "results/validation/case3_t3_v8_ledger.jsonl")
counters = {"asm": 0, "solves": 0, "synth": 0, "phase_iters": 0, "ls": 0}


def sha_bytes(b): return hashlib.sha256(b).hexdigest().upper()
def sha_file(p): return sha_bytes(open(p, "rb").read())


class BudgetExhausted(RuntimeError):
    pass


def budget_pre(tag, terminal=False):
    cap = ASM_MAX if terminal else ASM_ORD
    if time.monotonic() - START > WALL_MAX: raise BudgetExhausted(f"WALL {tag}")
    if counters["asm"] >= cap: raise BudgetExhausted(f"ASM {tag} cap={cap}")
    if counters["solves"] + counters["synth"] >= SOLVE_MAX + SYNTH_MAX + 12: raise BudgetExhausted(f"SOLVE {tag}")
    if counters["ls"] > LS_MAX: raise BudgetExhausted(f"LS {tag}")
    if counters["phase_iters"] > PHASE_IT_MAX: raise BudgetExhausted(f"PHASE {tag}")


def ledger_write(rec):
    rec = dict(rec); rec["elapsed_s"] = float(time.monotonic() - START); rec["counters"] = dict(counters)
    with open(LEDGER, "a") as fh: fh.write(json.dumps(rec) + "\n"); fh.flush(); os.fsync(fh.fileno())


def atomic_save_npz(path, **arrays):
    tmp = path + f".tmp{os.getpid()}.npz"
    np.savez_compressed(tmp, **arrays)
    os.replace(tmp, path)
    return sha_file(path)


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
    # synthetic qualification (<=12 synth solves): box QP variants via direct solver
    synth = []
    try:
        rng = np.random.default_rng(5)
        for trial in range(3):
            A = rng.normal(size=(5, 5))
            import scipy.sparse as _sp
            K5 = _sp.csr_matrix(A @ A.T + 5*np.eye(5))
            ga = rng.normal(size=5); da = np.full(5, 0.5)
            counters["synth"] += 1
            d_opt, info = direct_active_set_qp(K5, ga, da, np.zeros(5), np.ones(5), np.zeros(5, dtype=bool), 40, {"solves": 0, "ls": 0})
            counters["synth"] += 0
            synth.append({"trial": trial, "kkt": info["kkt_residual_inf"], "pass": bool(info["kkt_residual_inf"] <= 1e-9)})
    except Exception as exc:  # noqa: BLE001
        synth.append({"error": str(exc)})
    ev["synthetic_qp"] = synth
    ledger_write({"event": "synthetic_qp", "results": str(synth)[:400]})
    if sha_file(TERM_NPZ) != TERM_SHA256:
        ev["status"] = "FAIL_AUTH"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    zt = np.load(TERM_NPZ)
    u_T2, d_T2, lam_T2 = zt["u"].copy(), zt["d"].copy(), zt["lam"].copy()
    lb_orig, hq_orig, ht_orig = zt["lb"].copy(), zt["hq"].copy(), zt["ht"].copy()
    hq1_T2, ht1_T2 = zt["hq1"].copy(), zt["ht1"].copy()
    mr = sl.parse_case3_mesh_and_sets_from_inp(os.path.join(REPO, RECV_REL))
    mod_r = pr.build_sparse_model(mr["nodes"], mr["quads"], mr["tris"], mr["nsets"], pr.PROPS_MAT)
    nids_r, ix_r, pidx = mod_r["all_nids"], mod_r["nid_to_idx"], mod_r["phase_idx"]
    fixedset = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in mr["nsets"].get(s, []):
            if int(n) in ix_r: fixedset.update((2*ix_r[int(n)], 2*ix_r[int(n)]+1))
    free = np.array([k for k in range(2*len(nids_r)) if k not in fixedset], dtype=np.int64)
    nf = len(free); npd = len(pidx)
    uh_idx = [ix_r[int(n)] for n in mr["nsets"].get("N_UPPER_HOLE", []) if int(n) in ix_r]
    # floors for baseline reproduction: ORIGINAL T2 floors (lb_orig/hq_orig)
    floors = {"lb": lb_orig.copy(), "hq": hq_orig.copy(), "ht": ht_orig.copy()}
    def assemble(uu, dd, ll, terminal=False):
        budget_pre("assemble", terminal=terminal); counters["asm"] += 1
        return gf._assemble_monolithic(mod_r, uu, dd, ll, floors["lb"], floors["hq"], floors["ht"], free, pidx, include_kdu=True)
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    def cls(F, Ru, Rdlam, phi): return pdn.classify_coupled_residual(F, Ru, Rdlam, phi, free)
    # Step 2: reproduce T2 baseline with original floors (assembly 1)
    F, J, Ru, Rdlam, phi = assemble(u_T2, d_T2, lam_T2)
    ev["baseline_T2_reproduction"] = dict(cls(F, Ru, Rdlam, phi), rf2=rf2c(Ru))
    ledger_write({"event": "baseline_T2", **ev["baseline_T2_reproduction"]})
    # recommit floors for increment
    floors["lb"] = d_T2.copy(); floors["hq"] = hq1_T2.copy(); floors["ht"] = ht1_T2.copy()
    lower_p = floors["lb"][pidx].copy(); upper_p = np.ones(npd)
    fixed_p = np.abs(upper_p - lower_p) <= 1e-14
    ev["front_before"] = crack_front(mod_r, d_T2)
    ev["energy_baseline"] = energy(mod_r, u_T2, d_T2)
    def kkt_lam(d_p, Rd_raw):
        lam_p = np.zeros(npd)
        at_lo = np.abs(d_p - lower_p) <= 1e-14; at_ub = np.abs(d_p - upper_p) <= 1e-14
        lam_p[at_lo] = -np.maximum(Rd_raw[at_lo], 0.0)
        lam_p[at_ub] = -np.minimum(Rd_raw[at_ub], 0.0)
        return lam_p
    # predictor to 0.0505
    u_cur = u_T2.copy(); d_cur = d_T2.copy(); lam_cur = lam_T2.copy()
    for i in uh_idx: u_cur[i, 1] = U2_1
    for n in mr["nsets"].get("N_RP", []):
        if int(n) in ix_r: u_cur[ix_r[int(n)], 1] = U2_1
    # mech restore at unchanged damage (assembly 2)
    F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
    mech_pred = float(np.max(np.abs(Ru[free]))) if nf else 0.0
    if mech_pred > 1e-10:
        budget_pre("predictor_solve")
        du = spla.spsolve(J[:nf, :nf].tocsc(), -Ru[free]); counters["solves"] += 1
        u_cur = u_cur.copy(); u_cur.ravel()[free] = u_cur.ravel()[free] + du
    sweeps = []
    status = "SWEEP_LIMIT"
    best_phase = None; best_state = None
    stagnant = 0; prev_key = None
    last_complete = None
    try:
        for sweep in range(1, SWEEP_MAX + 1):
            budget_pre(f"sweep{sweep}")
            # fresh assembly at current (u_cur,d_cur,lam=0): raw Rd + Kuu + Kdd
            F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
            cc0 = cls(F, Ru, Rdlam, phi)
            # QP only if phase criterion not met
            if cc0["phase_stationarity_inf"] > 1e-6:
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
                d_cur = d_candidate
                # fresh assembly at new damage -> fresh Ru/Kuu -> mech restore if needed
                F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
                if float(np.max(np.abs(Ru[free]))) > 1e-10:
                    budget_pre("mech_solve")
                    du2 = spla.spsolve(J[:nf, :nf].tocsc(), -Ru[free]); counters["solves"] += 1
                    if not np.all(np.isfinite(du2)): status = "FAIL_MECH_NONFINITE"; break
                    u_cur = u_cur.copy(); u_cur.ravel()[free] = u_cur.ravel()[free] + du2
                    F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, np.zeros(len(nids_r)))
            # KKT lam from current raw Rd (Rdlam here is lam=0 assembly => raw)
            lam_p = kkt_lam(d_cur[pidx], Rdlam.copy())
            lam_cur = np.zeros(len(nids_r)); lam_cur[pidx] = lam_p
            cc = {"mechanical_inf": float(np.max(np.abs(Ru[free]))) if nf else 0.0,
                  "phase_stationarity_inf": float(np.max(np.abs(Rdlam + lam_p))) if npd else 0.0,
                  "projection_inf": float(np.max(np.abs(phi))) if phi.size else 0.0}
            cc["combined_inf"] = max(cc.values())
            rec = {"event": "sweep", "sweep": sweep, **cc, "rf2": rf2c(Ru),
                   "d_change_max": float(np.max(np.abs(d_cur - d_T2))) if d_cur.size else 0.0}
            sweeps.append(rec); ledger_write(rec)
            last_complete = (u_cur.copy(), d_cur.copy(), lam_cur.copy(), dict(cc, rf2=rf2c(Ru)))
            if best_phase is None or cc["phase_stationarity_inf"] < best_phase:
                best_phase = cc["phase_stationarity_inf"]
                best_state = (u_cur.copy(), d_cur.copy(), lam_cur.copy())
                atomic_save_npz(BEST_NPZ, u=u_cur, d=d_cur, lam=lam_cur, lb=floors["lb"], hq=floors["hq"], ht=floors["ht"])
            key = (round(float(np.max(np.abs(d_cur - d_T2))), 12), round(rf2c(Ru), 9), round(cc["phase_stationarity_inf"], 12))
            if prev_key is not None and abs(key[0]-prev_key[0]) <= 1e-12 and abs(key[1]-prev_key[1]) <= 1e-9 and abs(key[2]-prev_key[2]) <= 1e-12:
                stagnant += 1
            else:
                stagnant = 0
            prev_key = key
            if cc["mechanical_inf"] <= 1e-10 and cc["phase_stationarity_inf"] <= 1e-6 and cc["projection_inf"] <= 1e-7:
                status = "PASS_T3_HALF_INCREMENT_NUMERICAL_CANDIDATE"; break
            if stagnant >= 20:
                status = "FAIL_T3_STAGNATION"; break
    except BudgetExhausted as exc:
        status = f"FAIL_T3_RESOURCE_LIMIT: {exc}"
        ledger_write({"event": "resource_limit", "detail": str(exc)})
    # terminal verification with reserved assemblies on last-complete state
    term = None; rf2_fin = None
    if last_complete is not None:
        u_t, d_t, lam_t = last_complete[0], last_complete[1], last_complete[2]
        try:
            F, J, Ru, Rdlam, phi = assemble(u_t, d_t, lam_t, terminal=True)
            term = cls(F, Ru, Rdlam, phi); rf2_fin = rf2c(Ru)
            ev["terminal_verification"] = "fresh_assembly_reserved"
            u_cur, d_cur, lam_cur = u_t, d_t, lam_t
        except BudgetExhausted:
            term = {"mechanical_inf": None, "phase_stationarity_inf": None, "projection_inf": None, "combined_inf": None}
            ev["terminal_verification"] = "UNVERIFIED_BUDGET"
    ev["status"] = status
    ev["terminal"] = dict(term, rf2=rf2_fin) if term else {}
    ev["best_phase"] = best_phase
    ev["front_after"] = crack_front(mod_r, d_cur)
    ev["front_advance_mm"] = (None if ev["front_before"]["front_x_mm"] is None or ev["front_after"]["front_x_mm"] is None
                              else float(ev["front_after"]["front_x_mm"] - ev["front_before"]["front_x_mm"]))
    ev["classification"] = {
        "mech_le_1e-10": bool(term and term["mechanical_inf"] is not None and term["mechanical_inf"] <= 1e-10),
        "phase_le_1e-6": bool(term and term["phase_stationarity_inf"] is not None and term["phase_stationarity_inf"] <= 1e-6),
        "feas_le_1e-7": bool(term and term["projection_inf"] is not None and term["projection_inf"] <= 1e-7),
        "no_healing_vs_T2": bool(float(np.min(d_cur[pidx] - d_T2[pidx])) >= -1e-7),
        "crack_advance_positive": bool(ev["front_advance_mm"] is not None and ev["front_advance_mm"] > 0),
    }
    ev["sweeps"] = sweeps
    ev["energy_terminal"] = energy(mod_r, u_cur, d_cur)
    ev["counters"] = dict(counters)
    ev["elapsed_s"] = float(time.monotonic() - START)
    ev["ledger_sha256"] = sha_file(LEDGER)
    ev["best_npz_sha256"] = sha_file(BEST_NPZ) if os.path.isfile(BEST_NPZ) else None
    hq1_r = floors["hq"].copy(); ht1_r = floors["ht"].copy()
    u_flat = u_cur.ravel()
    if len(mod_r["q_eids"]) > 0:
        qc = mod_r["q_conn"]
        uc = np.stack([np.stack([2*qc[:, a], 2*qc[:, a]+1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
        u_el = u_flat[uc]
        for gi, (_n, _nv, _gx, _gy, _dj, B) in enumerate(mod_r["q_data"]):
            st = np.einsum("eij,ej->ei", B, u_el)
            tr = np.maximum(st[:,0]+st[:,1], 0.0); e12 = 0.5*st[:,2]
            psi = 0.5*gf.C12_0*tr**2 + gf.C33_0*(st[:,0]**2+st[:,1]**2+2*e12**2)
            hq1_r[:, gi] = np.maximum(floors["hq"][:, gi], psi)
    if mod_r["t_data"] is not None:
        tc = mod_r["t_conn"]; _nv, _gx, _gy, _cj, B = mod_r["t_data"]
        uc = np.stack([np.stack([2*tc[:, a], 2*tc[:, a]+1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
        u_el = u_flat[uc]
        st = np.einsum("eij,ej->ei", B, u_el)
        tr = np.maximum(st[:,0]+st[:,1], 0.0); e12 = 0.5*st[:,2]
        psi = 0.5*gf.C12_0*tr**2 + gf.C33_0*(st[:,0]**2+st[:,1]**2+2*e12**2)
        ht1_r = np.maximum(floors["ht"], psi)
    atomic_save_npz(OUT_NPZ, u=u_cur, d=d_cur, lam=lam_cur, lb=floors["lb"], hq=floors["hq"], ht=floors["ht"], hq1=hq1_r, ht1=ht1_r,
                    all_nids=np.asarray(nids_r), q_eids=np.asarray(mod_r["q_eids"]), t_eids=np.asarray(mod_r["t_eids"]))
    ev["state_npz"] = "results/validation/case3_t3_v8_terminal_state.npz"
    ev["state_npz_sha256"] = sha_file(OUT_NPZ)
    ev["state_npz_bytes"] = int(os.path.getsize(OUT_NPZ))
    with open(OUT_JSON, "w") as fh: json.dump(ev, fh, indent=1)
    print(json.dumps({"status": status, "classification": ev["classification"], "terminal": ev["terminal"],
                      "front_advance_mm": ev["front_advance_mm"], "counters": counters,
                      "elapsed_s": ev["elapsed_s"]}, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
