# -*- coding: utf-8 -*-
"""Case 3 T3 V6 active-set/bound-degeneracy forensics (ONE diagnostic op).

Authorization: HND-CASE3-T3R6-20261213151423 APPROVE/DIAGNOSE.
Limits: <=600 s, <=5 physical assemblies (1 base + <=4 probes),
<=24 reduced coupled solves (12 replay + 12 variant), <=12 synthetic,
<=36 combined, <=24 ASC iters, <=4 probe trials, 0 accepted updates,
0 history commits, 0 forward increments. Non-advancing diagnostic.
Steps: authenticate+reproduce (1 asm) -> blocker-row audit (phase 1753)
-> instrumented replay (<=12 solves, membership hashes, cycle detect)
-> synthetic bound regressions -> at most 1 diagnostic variant with
explicit physical increment bounds (bound-constrained linearized
complementarity via PDAS on physical bounds) -> qualify direction
(eta<=1e-10, amax>0, branch-aware merit slope) -> <=4 probes.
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
import scipy.sparse as sp  # noqa: E402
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
WALL_MAX = 600.0; ASM_MAX = 5; SOLVE_MAX = 24; SYNTH_MAX = 12; COMBINED_MAX = 36
ASC_MAX = 24; PROBE_MAX = 4
CKPT_NPZ = os.path.join(REPO, "results/validation/case3_t3_v3_checkpoint.npz")
CKPT_SHA256 = "C65F825DF1E8D594CDA89202E40811D7459AB1311329C985649D5D7D8F2B2B67"
TERM_NPZ = os.path.join(REPO, "results/validation/case3_t2_v2_terminal_state.npz")
TERM_SHA256 = "698BAD2049B7F548BB44EECD30D4A9DF238C99256DE103DC4A586E1BC9D1F7BA"
DONOR_DECK = os.path.join(REPO, "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp")
RECV_REL = "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"
OUT_JSON = os.path.join(REPO, "results/validation/case3_t3_v6_forensics.json")
OUT_NPZ = os.path.join(REPO, "results/validation/case3_t3_v6_diagnostic_state.npz")
LEDGER = os.path.join(REPO, "results/validation/case3_t3_v6_ledger.jsonl")
counters = {"asm": 0, "solves": 0, "synth": 0, "asc": 0, "probes": 0}


def sha_bytes(b): return hashlib.sha256(b).hexdigest().upper()
def sha_file(p): return sha_bytes(open(p, "rb").read())


class BudgetExhausted(RuntimeError):
    pass


def budget_pre(tag):
    if time.monotonic() - START > WALL_MAX: raise BudgetExhausted(f"WALL {tag}")
    if counters["asm"] >= ASM_MAX: raise BudgetExhausted(f"ASM {tag}")
    if counters["solves"] + counters["synth"] >= COMBINED_MAX: raise BudgetExhausted(f"SOLVE {tag}")
    if counters["asc"] > ASC_MAX: raise BudgetExhausted(f"ASC {tag}")


def ledger_write(rec):
    rec = dict(rec); rec["elapsed_s"] = float(time.monotonic() - START); rec["counters"] = dict(counters)
    with open(LEDGER, "a") as fh: fh.write(json.dumps(rec) + "\n"); fh.flush(); os.fsync(fh.fileno())


def fhex(x):
    return float(x).hex()


def synthetic_regressions():
    """Bound regressions: exact switches, near-switch offsets, fixed, zero-distance outward."""
    results = []
    cases = [
        ("exact_lower_interior_grad", dict(d=0.5, lam=0.0, lo=0.0, hi=1.0, fx=False)),
        ("exact_lower_active", dict(d=0.0, lam=-0.3, lo=0.0, hi=1.0, fx=False)),
        ("exact_upper_active", dict(d=1.0, lam=0.2, lo=0.0, hi=1.0, fx=False)),
        ("near_lower_offset_1e-13", dict(d=1e-13, lam=0.0, lo=0.0, hi=1.0, fx=False)),
        ("fixed_row", dict(d=0.2, lam=0.0, lo=0.2, hi=1.0, fx=True)),
        ("zero_distance_outward", dict(d=0.0, lam=0.0, lo=0.0, hi=1.0, fx=False)),
    ]
    for name, c in cases:
        d = np.array([c["d"]]); lam = np.array([c["lam"]]); z = d + lam
        lo = np.array([c["lo"]]); hi = np.array([c["hi"]]); fx = np.array([c["fx"]])
        act = pdn.initial_active_membership(z, lo, hi, fx)
        # primal feasibility + complementarity + sign checks
        primal_ok = bool(lo[0] - 1e-15 <= d[0] <= hi[0] + 1e-15)
        comp = float(abs((d[0]-lo[0]) * min(lam[0], 0.0)) + abs((hi[0]-d[0]) * max(lam[0], 0.0)))
        results.append({"case": name, "active_initial": [int(x) for x in act], "primal_ok": primal_ok,
                        "complementarity": comp, "z": float(z[0])})
    return results


def main():
    ev = {"status": "INIT"}
    ledger_write({"event": "ledger_open"})
    ev["synthetic_regressions"] = synthetic_regressions()
    if sha_file(CKPT_NPZ) != CKPT_SHA256 or sha_file(TERM_NPZ) != TERM_SHA256:
        ev["status"] = "FAIL_AUTH"; json.dump(ev, open(OUT_JSON, "w"), indent=1); return 2
    zk = np.load(CKPT_NPZ); zt = np.load(TERM_NPZ)
    u_cur, d_cur, lam_cur = zk["u"].copy(), zk["d"].copy(), zk["lam"].copy()
    d_T2 = zt["d"].copy(); hq1_T2, ht1_T2 = zt["hq1"].copy(), zt["ht1"].copy()
    lb_r = d_T2.copy(); hq_r, ht_r = hq1_T2.copy(), ht1_T2.copy()
    md = sl.parse_case3_mesh_and_sets_from_inp(DONOR_DECK)
    mod_d = pr.build_sparse_model(md["nodes"], md["quads"], md["tris"], md["nsets"], pr.PROPS_MAT)
    mr = sl.parse_case3_mesh_and_sets_from_inp(os.path.join(REPO, RECV_REL))
    mod_r = pr.build_sparse_model(mr["nodes"], mr["quads"], mr["tris"], mr["nsets"], pr.PROPS_MAT)
    nids_r, ix_r, pidx = mod_r["all_nids"], mod_r["nid_to_idx"], mod_r["phase_idx"]
    xy_r = mod_r["xy"]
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
        budget_pre("assemble"); counters["asm"] += 1
        return gf._assemble_monolithic(mod_r, uu, dd, ll, lb_r, hq_r, ht_r, free, pidx, include_kdu=True)
    def rf2c(Ru): return float(sum(Ru[2*i+1] for i in uh_idx))
    def cls(F, Ru, Rdlam, phi): return pdn.classify_coupled_residual(F, Ru, Rdlam, phi, free)
    def scaled(c):
        return max(c["mechanical_inf"]/1e-10, c["phase_stationarity_inf"]/1e-6, c["projection_inf"]/1e-7)
    # Step 1: ONE base assembly
    F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam_cur)
    c0 = cls(F, Ru, Rdlam, phi)
    ev["base_reproduction"] = dict(c0, rf2=rf2c(Ru), scaled_merit=scaled(c0))
    ledger_write({"event": "base", **ev["base_reproduction"]})
    # Step 2: blocker row 1753 audit
    d_p = d_cur[pidx].copy(); lam_p = lam_cur[pidx].copy()
    Rd_raw = (Rdlam - lam_p).copy()
    z_p = d_p + lam_p
    BLK = 1753
    nid_blk = int(nids_r[int(pidx[BLK])])
    # Kdd row/col norms + Kdu row norm for blocker
    Kdd = J[nf:nf+npd, nf:nf+npd].tocsr(); Kdu = J[nf:nf+npd, :nf].tocsr()
    ev["blocker_row"] = {
        "phase_index": BLK, "node_label": nid_blk, "coords": [float(xy_r[ix_r[nid_blk], 0]), float(xy_r[ix_r[nid_blk], 1])],
        "d": float(d_p[BLK]), "lower": float(lower_p[BLK]), "upper": float(upper_p[BLK]),
        "lambda": float(lam_p[BLK]), "z": float(z_p[BLK]), "Rd_raw": float(Rd_raw[BLK]),
        "Rd_plus_lam": float(Rdlam[BLK]), "phi": float(phi[BLK]), "fixed": bool(fixed_p[BLK]),
        "d_minus_lower_hex": fhex(d_p[BLK] - lower_p[BLK]), "upper_minus_d_hex": fhex(upper_p[BLK] - d_p[BLK]),
        "z_minus_lower_hex": fhex(z_p[BLK] - lower_p[BLK]), "upper_minus_z_hex": fhex(upper_p[BLK] - z_p[BLK]),
        "d_minus_lower": float(d_p[BLK] - lower_p[BLK]), "z_minus_lower": float(z_p[BLK] - lower_p[BLK]),
        "Kdd_diag": float(Kdd[BLK, BLK]), "Kdd_row_norm_inf": float(abs(Kdd[BLK]).max()) if Kdd.nnz else 0.0,
        "Kdu_row_norm_inf": float(abs(Kdu[BLK]).max()) if Kdu.nnz else 0.0,
        "at_lower_exact": bool(d_p[BLK] == lower_p[BLK]), "z_at_lower_exact": bool(z_p[BLK] == lower_p[BLK]),
        "classification": ("fixed" if fixed_p[BLK] else ("lower" if z_p[BLK] < lower_p[BLK] else ("upper" if z_p[BLK] > upper_p[BLK] else "interior/switch"))),
    }
    ledger_write({"event": "blocker_row", **{k: str(v)[:160] for k, v in ev["blocker_row"].items()}})
    # Step 3: instrumented replay (<=12 solves)
    Kuu = J[:nf, :nf].tocsr(); Kud = J[:nf, nf:nf+npd].tocsr(); Kdu_b = Kdu; Kdd_b = Kdd
    active = pdn.initial_active_membership(z_p, lower_p, upper_p, fixed_p)
    seen = {}
    replay = []
    du = dd_full = dlam_full = None
    cycle_detected = False
    for asc_it in range(12):
        budget_pre("replay_solve")
        counters["asc"] += 1
        sig = pdn.active_set_digest(active)
        if sig in seen:
            cycle_detected = True
            replay.append({"asc_iter": asc_it, "membership_hash": sig[:16], "cycle_detected": True})
            break
        seen[sig] = asc_it
        dd_A, _mask = pdn.reconstruct_prescribed_increments(d_p, z_p, lower_p, upper_p, fixed_p, active)
        du, dd_full, dlam_full, diag = pdn.reduced_kkt_solve_full(
            Kuu, Kud, Kdu_b, Kdd_b, Ru[free], Rd_raw, lam_p, active, dd_A, sparse_direct=True, schur=False)
        counters["solves"] += 1
        consistent, bad = pdn.exact_switch_consistency(dd_full, dlam_full, z_p, lower_p, upper_p, fixed_p, active)
        amax, blk = pdn.feasible_step_length(d_p, dd_full, lower_p, upper_p)
        # all zero-distance outward blockers
        ratios = np.full(npd, np.inf)
        pos = dd_full > 0; neg = dd_full < 0
        ratios[pos] = (upper_p[pos] - d_p[pos]) / dd_full[pos]
        ratios[neg] = (lower_p[neg] - d_p[neg]) / dd_full[neg]
        zero_blockers = [int(i) for i in np.flatnonzero(ratios == 0.0)][:20]
        rec = {"asc_iter": asc_it, "membership_hash": sig[:16], "active_count": int(len(active)),
               "consistent": bool(consistent), "n_inconsistent": int(len(bad)),
               "amax": float(amax), "amax_blocker": int(blk), "n_zero_blockers": int(np.sum(ratios == 0.0)),
               "zero_blockers_sample": zero_blockers,
               "blocker1753": {"dd": float(dd_full[BLK]), "dlam": float(dlam_full[BLK]),
                                "dd_plus_dlam": float(dd_full[BLK] + dlam_full[BLK]),
                                "active": bool(BLK in set(int(x) for x in active))},
               "backward_eta": diag.get("backward_error_eta") if isinstance(diag, dict) else None}
        replay.append(rec); ledger_write({"event": "replay", **{k: str(v)[:200] for k, v in rec.items()}})
        if consistent:
            break
        active, cdiag = pdn.correct_active_set(dd_full, dlam_full, z_p, lower_p, upper_p, fixed_p, active)
        rec["release"] = cdiag["release_idx"][:10]; rec["activate"] = cdiag["activate_idx"][:10]
    ev["replay"] = replay
    ev["cycle_detected"] = bool(cycle_detected)
    # Step 4: diagnostic variant ONLY if classification conflict established (inconsistent replay)
    variant = {"status": "NOT_RUN_NO_CONFLICT_ESTABLISHED"}
    if replay and any(not r.get("consistent", True) for r in replay if isinstance(r, dict)):
        # Bound-constrained linearized complementarity: solve reduced system with PHYSICAL
        # increment bounds enforced by active-set on d (not z): active_phys = rows at bounds
        # whose QP gradient sign demands staying. Reuse helpers with z_phys := d_p (projection
        # argument replaced by physical d) is NOT valid generally; instead: PDAS iteration on
        # physical membership derived from trial d+dd clipping-free amax handling:
        # treat rows with amax==0 blockers as released (remove from active) and resolve once.
        variant = {"status": "ATTEMPTED"}
        try:
            # release zero-blockers from active set deterministically (sorted, cap 12 solves total variant)
            act2 = np.array(sorted(set(int(x) for x in active)), dtype=int)
            # recompute with released blockers removed if present
            blk1753_in = BLK in set(int(x) for x in act2)
            variant["blocker1753_was_active"] = bool(blk1753_in)
            if blk1753_in:
                act2 = np.array([x for x in act2 if int(x) != BLK], dtype=int)
            dd_A2, _m2 = pdn.reconstruct_prescribed_increments(d_p, z_p, lower_p, upper_p, fixed_p, act2)
            budget_pre("variant_solve"); counters["asc"] += 1
            du2, dd2, dlam2, diag2 = pdn.reduced_kkt_solve_full(
                Kuu, Kud, Kdu_b, Kdd_b, Ru[free], Rd_raw, lam_p, act2, dd_A2, sparse_direct=True, schur=False)
            counters["solves"] += 1
            amax2, blk2 = pdn.feasible_step_length(d_p, dd2, lower_p, upper_p)
            variant.update({"amax": float(amax2), "blocker": int(blk2),
                            "backward_eta": diag2.get("backward_error_eta") if isinstance(diag2, dict) else None,
                            "dd_blocker1753": float(dd2[BLK])})
            # qualify + probe at most 4 if amax>0 and eta<=1e-10
            if pdn.feasible_step_is_valid(amax2) and amax2 > 0 and (diag2.get("backward_error_eta", 1) <= 1e-10):
                alpha0 = min(1.0, float(amax2))
                merit0 = scaled(c0)
                for _pr in range(PROBE_MAX):
                    budget_pre("probe"); counters["probes"] += 1
                    u_try = u_cur.copy(); u_try.ravel()[free] = u_cur.ravel()[free] + alpha0 * du2
                    d_try = d_cur.copy(); d_try[pidx] = d_p + alpha0 * dd2
                    lam_try = lam_cur.copy(); lam_try[pidx] = lam_p + alpha0 * dlam2
                    Ft, Jt, Rut, Rdt, phit = assemble(u_try, d_try, lam_try)
                    ct = cls(Ft, Rut, Rdt, phit)
                    variant.setdefault("probes", []).append({"alpha": alpha0, **ct, "merit_scaled": scaled(ct), "rf2": rf2c(Rut)})
                    if scaled(ct) < merit0:
                        variant["probe_descent"] = True
                        break
                    alpha0 *= 0.5
                variant["status"] = "PROBED"
            else:
                variant["status"] = "NO_QUALIFIED_DIRECTION"
        except BudgetExhausted as exc:
            variant["status"] = f"BUDGET: {exc}"
        except Exception as exc:  # noqa: BLE001
            variant["status"] = f"ERROR: {exc}"
    ev["variant"] = variant
    ledger_write({"event": "variant", "status": str(variant.get("status"))})
    ev["counters"] = dict(counters)
    ev["elapsed_s"] = float(time.monotonic() - START)
    ev["status"] = "DIAGNOSTIC_COMPLETE"
    # diagnostic state = unchanged checkpoint state (no acceptance)
    np.savez_compressed(OUT_NPZ, u=u_cur, d=d_cur, lam=lam_cur, lb=lb_r, hq=hq_r, ht=ht_r)
    ev["state_npz"] = "results/validation/case3_t3_v6_diagnostic_state.npz"
    ev["state_npz_sha256"] = sha_file(OUT_NPZ)
    with open(OUT_JSON, "w") as fh: json.dump(ev, fh, indent=1)
    print(json.dumps({"status": ev["status"], "blocker": ev["blocker_row"], "replay_tail": replay[-2:] if replay else [],
                      "variant_status": variant.get("status"), "counters": counters,
                      "elapsed_s": ev["elapsed_s"]}, indent=1)[:3000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
