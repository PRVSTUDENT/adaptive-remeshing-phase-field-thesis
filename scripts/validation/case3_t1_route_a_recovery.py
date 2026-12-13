# -*- coding: utf-8 -*-
"""Case 3 T1 Route A fixed-load equilibrium recovery (ONE authorized attempt).

Authorization: HND-CASE3-T1R2-20261213135106 APPROVE/CONTINUE.
Envelope (fail-closed): wall <=1800 s, assemblies <=2000, Newton <=100,
linear solves <=200, backtracking <=20/iter & <=1000 total, 1 worker/1 thread,
0 Abaqus/PBS/remesh/forward increments.

Corrections vs diagnostics attempt (per review):
- RF2 := upper-hole vertical reaction sum condensed to RP (NOT RP-node value).
- lam0=0 documented as algorithmic guess; sign convention z=d+lam,
  Rd+lam stationarity (lower-bound lam <=0, upper-bound lam >=0 in exact KKT;
  assembler phi/jacobians already encode this - unchanged).
- Targets: mech <=1e-10 (1e-12 desirable), phase <=1e-6, proj/feas <=1e-7.
- lb := donor damage (irreversibility), H floor immutable donor history.
Sequence: fixed-damage mechanical recovery (direct Kuu solve on free DOFs,
counted as linear solves but NOT global assemblies - initial assembly reused
from Kuu of first coupled assembly), then coupled TRF/Armijo Newton.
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
WALL_MAX = 1800.0
ASM_MAX = 2000
NEWTON_MAX = 100
SOLVE_MAX = 200
BT_PER_ITER = 20
BT_TOTAL_MAX = 1000

DONOR_REL = "models/pandey_kumar_mode1/290_method_c_case3/donor_case3_step1_state.json"
DECK_REL = "models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp"
DONOR_SHA256 = "299EAB98F6881E8694C0F7231A0E42E8606D7E9899BCDF96CCFE130E15CC3050"
DECK_SHA256 = "1B3C9A62A9644E1E9FD6E8F4AD4B2DC734D69688D80E2655B0A11F8A7A7BDDC2"
REF_RF2 = 3.928812265396118
OUT_JSON = os.path.join(REPO, "results", "validation", "case3_t1_route_a_recovery.json")
OUT_NPZ = os.path.join(REPO, "results", "validation", "case3_t1_route_a_recovery_state.npz")

counters = {"asm": 0, "solves": 0, "bt": 0}


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest().upper()


def budget(tag):
    if time.monotonic() - START > WALL_MAX:
        raise RuntimeError(f"WALL_LIMIT at {tag}")
    if counters["asm"] > ASM_MAX:
        raise RuntimeError(f"ASSEMBLY_LIMIT at {tag}")


def main():
    ev = {"status": "INIT", "envelope": {"wall_s": WALL_MAX, "assemblies_max": ASM_MAX,
                                         "newton_max": NEWTON_MAX, "solves_max": SOLVE_MAX}}
    blob = subprocess.check_output(["git", "-C", REPO, "show", f"HEAD:{DONOR_REL}"])
    if sha_bytes(blob) != DONOR_SHA256:
        ev["status"] = "FAIL_DONOR_AUTHENTICATION"
        json.dump(ev, open(OUT_JSON, "w"), indent=1); print(json.dumps(ev)); return 2
    donor = json.loads(blob.decode("utf-8-sig"))
    deck_path = os.path.join(REPO, DECK_REL)
    if sha_bytes(open(deck_path, "rb").read()) != DECK_SHA256:
        ev["status"] = "FAIL_DECK_AUTHENTICATION"
        json.dump(ev, open(OUT_JSON, "w"), indent=1); print(json.dumps(ev)); return 2
    ev["donor_sha256"] = DONOR_SHA256; ev["deck_sha256"] = DECK_SHA256

    m = sl.parse_case3_mesh_and_sets_from_inp(deck_path)
    nodes, quads, tris, nsets = m["nodes"], m["quads"], m["tris"], m["nsets"]
    mod = pr.build_sparse_model(nodes, quads, tris, nsets, pr.PROPS_MAT)
    nids = mod["all_nids"]; ix = mod["nid_to_idx"]; pidx = mod["phase_idx"]
    nf_nodes = len(nids)
    # static mapping integrity (fail-closed, GAP-T1R2-03)
    if len(mod["q_eids"]) + len(mod["t_eids"]) != 4671:
        ev["status"] = "FAIL_MESH_ELEMENT_COUNT"
        json.dump(ev, open(OUT_JSON, "w"), indent=1); print(json.dumps(ev)); return 2
    hq0 = np.zeros((len(mod["q_eids"]), 4)); ht0 = np.zeros(len(mod["t_eids"]))
    qpos = {int(e): i for i, e in enumerate(mod["q_eids"])}
    tpos = {int(e): i for i, e in enumerate(mod["t_eids"])}
    for key, val in donor["h_gp"].items():
        eid_s, gp_s = key.rsplit("_", 1); eid, gp = int(eid_s), int(gp_s)
        if eid in qpos: hq0[qpos[eid], gp - 1] = float(val)
        elif eid in tpos: ht0[tpos[eid]] = float(val)
        else: raise RuntimeError(f"GP history element {eid} not in mesh")
    u0 = np.zeros((nf_nodes, 2)); d0 = np.zeros(nf_nodes)
    for nid_s, uv in donor["u_nodal"].items():
        if int(nid_s) in ix: u0[ix[int(nid_s)]] = np.asarray(uv, dtype=np.float64)[:2]
    for nid_s, dv in donor["d_nodal"].items():
        if int(nid_s) in ix: d0[ix[int(nid_s)]] = float(dv)
    lb = d0.copy(); lam = np.zeros(nf_nodes)
    upper_p = np.ones(len(pidx)); lower_p = lb[pidx].copy()
    fixed_p = np.abs(upper_p - lower_p) <= 1e-14
    fixedset = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in nsets.get(s, []):
            if int(n) in ix: fixedset.update((2 * ix[int(n)], 2 * ix[int(n)] + 1))
    free = np.array([k for k in range(2 * nf_nodes) if k not in fixedset], dtype=np.int64)
    uh_idx = [ix[int(n)] for n in nsets.get("N_UPPER_HOLE", []) if int(n) in ix]
    ev["static_checks"] = {"elements": int(len(mod["q_eids"]) + len(mod["t_eids"])),
                           "phase_dofs": int(len(pidx)), "fixed_phase_dofs": int(fixed_p.sum()),
                           "free_mech_dofs": int(len(free)), "upper_hole_nodes": int(len(uh_idx))}

    def assemble(uu, dd, ll):
        budget("assemble")
        counters["asm"] += 1
        return gf._assemble_monolithic(mod, uu, dd, ll, lb, hq0, ht0, free, pidx, include_kdu=True)

    def condensed_rf2(Ru):
        return float(sum(Ru[2 * i + 1] for i in uh_idx))

    def classify(F, Ru, Rdlam, phi):
        return pdn.classify_coupled_residual(F, Ru, Rdlam, phi, free)

    ledger = []
    # --- Initial state (assembly #1) ---
    F, J, Ru, Rdlam, phi = assemble(u0, d0, lam)
    c0 = classify(F, Ru, Rdlam, phi)
    ev["initial"] = dict(c0, rf2_condensed_kN=condensed_rf2(Ru), rf2_error_pct=100.0 * (condensed_rf2(Ru) - REF_RF2) / REF_RF2)
    ledger.append({"step": "initial", **c0, "rf2": condensed_rf2(Ru)})

    # --- Fixed-damage mechanical recovery: solve Kuu_free du = -Ru_free (reuse J blocks) ---
    # J rows [0:nf] cols [0:nf] = Kuu_free (from assembly #1; d held at donor => Kuu exact for this step)
    nf = len(free); npd = len(pidx)
    u_cur = u0.copy(); d_cur = d0.copy(); lam_cur = lam.copy()
    try:
        Kuu = J[:nf, :nf].tocsc()
        du = spla.spsolve(Kuu, -Ru[free]); counters["solves"] += 1
        if not np.all(np.isfinite(du)):
            raise RuntimeError("nonfinite fixed-damage correction")
        u_cur.ravel()[free] = u0.ravel()[free] + du
    except Exception as exc:  # noqa: BLE001
        ev["status"] = f"FAIL_FIXED_DAMAGE_MECHANICAL: {exc}"
        ev["ledger"] = ledger; ev["counters"] = dict(counters)
        json.dump(ev, open(OUT_JSON, "w"), indent=1); print(json.dumps(ev)[:800]); return 3
    # assembly #2: verify fixed-damage state
    F, J, Ru, Rdlam, phi = assemble(u_cur, d_cur, lam_cur)
    c1 = classify(F, Ru, Rdlam, phi)
    ev["after_fixed_damage"] = dict(c1, rf2_condensed_kN=condensed_rf2(Ru))
    ledger.append({"step": "fixed_damage_mechanical", **c1, "rf2": condensed_rf2(Ru)})

    # --- Coupled Newton (TRF + Armijo helpers; bounds enforce irreversibility) ---
    # Reduced state x = [u_free, d_p, lam_p]; damage bounds [lower_p, upper_p], fixed rows pinned.
    x = np.concatenate([u_cur.ravel()[free], d_cur[pidx].copy(), lam_cur[pidx].copy()])
    def scatter(xx):
        uu = u_cur.copy(); uu.ravel()[free] = xx[:nf]
        dd = d_cur.copy(); dd[pidx] = xx[nf:nf + npd]
        ll = lam_cur.copy(); ll[pidx] = xx[nf + npd:]
        return uu, dd, ll
    def resid(xx):
        uu, dd, ll = scatter(xx)
        return assemble(uu, dd, ll)
    # current residual from assembly #2 corresponds to x (fixed-damage state)
    Fcur, Jcur, Rucur, Rdcur, phicur = F, J, Ru, Rdlam, phi
    ccur = classify(Fcur, Rucur, Rdcur, phicur)
    status = "ITERATION_LIMIT"
    it_used = 0
    for it in range(1, NEWTON_MAX + 1):
        it_used = it
        budget(f"newton{it}")
        # convergence check BEFORE factorization (revised targets)
        if (ccur["mechanical_inf"] <= 1e-10 and ccur["phase_stationarity_inf"] <= 1e-6
                and ccur["projection_inf"] <= 1e-7):
            status = "COUPLED_RESIDUAL_PASS_REVISED_TARGETS"
            break
        if counters["solves"] >= SOLVE_MAX:
            status = "FAIL_SOLVE_BUDGET"; break
        dvec = x[nf:nf + npd].copy()
        # trust-region damage bounds: allow full feasible range this attempt (irreversibility via lower_p)
        dd_lo = lower_p - dvec; dd_hi = upper_p - dvec
        delta_tr = 0.5
        try:
            p, diag = pdn.trust_region_step(Jcur, Fcur, dvec, dd_lo, dd_hi, lower_p, upper_p,
                                            fixed_p, delta_tr, max_solves=1)
        except Exception as exc:  # noqa: BLE001
            status = f"FAIL_TRF_STEP: {exc}"; break
        counters["solves"] += 1
        # Directional slope with helper conventions: use F^T J p (selected-branch model)
        try:
            slope = float(Fcur @ (Jcur @ p))
        except Exception:
            slope = 0.0
        # Armijo via helper if signature matches; else manual merit backtracking (counted).
        accepted = False
        merit0 = 0.5 * float(Fcur @ Fcur)
        alpha = 1.0
        for _bt in range(BT_PER_ITER):
            if counters["bt"] >= BT_TOTAL_MAX:
                break
            counters["bt"] += 1
            x_trial = x + alpha * p
            # hard feasibility (helper bounds already enforce d; re-verify fail-closed)
            d_trial = x_trial[nf:nf + npd]
            if np.any(d_trial < lower_p - 1e-12) or np.any(d_trial > upper_p + 1e-12) or not np.all(np.isfinite(x_trial)):
                alpha *= 0.5; continue
            Ft, Jt, Rut, Rdt, phit = assemble(*scatter(x_trial))
            merit = 0.5 * float(Ft @ Ft)
            if np.isfinite(merit) and merit < merit0 and (slope >= 0 or merit <= merit0 + 0.1 * alpha * slope):
                x = x_trial; Fcur, Jcur, Rucur, Rdcur, phicur = Ft, Jt, Rut, Rdt, phit
                accepted = True; break
            alpha *= 0.5
        ccur = classify(Fcur, Rucur, Rdcur, phicur)
        ledger.append({"iter": it, "alpha": alpha, "accepted": accepted, **ccur, "rf2": condensed_rf2(Rucur)})
        if not accepted:
            status = "FAIL_NO_DESCENT_OR_ARMİJO" if False else "FAIL_NO_DESCENT"
            break
    else:
        status = "ITERATION_LIMIT"
    uu, dd, ll = scatter(x)
    # terminal classification + audits (no extra assembly: reuse last)
    rf2_fin = condensed_rf2(Rucur)
    heal_min = float(np.min(dd - d0))
    dhist_min = 0.0  # H floor immutable by construction (hq0/ht0 never advanced in diagnostics/recovery)
    ev["terminal"] = {"status": status, "newton_iterations_used": it_used,
                      "residuals": ccur, "rf2_condensed_kN": rf2_fin,
                      "rf2_error_pct_vs_ref": 100.0 * (rf2_fin - REF_RF2) / REF_RF2,
                      "min_signed_damage_change_vs_donor": heal_min,
                      "history_preservation": "IMMUTABLE_FLOOR (hq0/ht0 unchanged in recovery; hist=max(H0,psi) in assembler)"}
    ev["classification"] = {
        "mech_le_1e-10": bool(ccur["mechanical_inf"] <= 1e-10),
        "mech_target_1e-12": bool(ccur["mechanical_inf"] <= 1e-12),
        "phase_le_1e-6": bool(ccur["phase_stationarity_inf"] <= 1e-6),
        "feas_le_1e-7": bool(ccur["projection_inf"] <= 1e-7),
        "force_continuity_5pct": bool(abs(rf2_fin - REF_RF2) <= 0.05 * abs(REF_RF2)),
        "no_healing_1e-7": bool(heal_min >= -1e-7),
    }
    ev["ledger"] = ledger
    ev["counters"] = dict(counters)
    ev["elapsed_s"] = float(time.monotonic() - START)
    ev["status"] = status
    # energy at terminal state (operator quadrature, no assembly)
    try:
        ev["energy_terminal"] = _energy(mod, uu, dd, gf)
        ev["energy_donor"] = _energy(mod, u0, d0, gf)
        e_ref = ev["energy_donor"]["E_ref"]
        ev["energy_init_offset_pct"] = (100.0 * abs(ev["energy_terminal"]["E_ref"] - e_ref) / e_ref) if e_ref > 0 else None
    except Exception as exc:  # noqa: BLE001
        ev["energy_status"] = f"FAILED: {exc}"
    np.savez_compressed(OUT_NPZ, u=uu, d=dd, lam=ll, lb=lb, hq=hq0, ht=ht0,
                        all_nids=np.asarray(nids), q_eids=np.asarray(mod["q_eids"]), t_eids=np.asarray(mod["t_eids"]))
    ev["state_npz"] = OUT_NPZ
    with open(OUT_JSON, "w") as fh:
        json.dump(ev, fh, indent=1)
    print(json.dumps({"status": status, "classification": ev["classification"], "terminal": ev["terminal"],
                      "counters": counters, "elapsed_s": ev["elapsed_s"]}, indent=1)[:2500])
    return 0


def _energy(mod, u, d, gf):
    u_flat = u.ravel(); e_el = 0.0; e_fr = 0.0
    if len(mod["q_eids"]) > 0:
        qc = mod["q_conn"]
        uc_idx = np.stack([np.stack([2 * qc[:, a], 2 * qc[:, a] + 1], axis=1) for a in range(4)], axis=1).reshape(-1, 8)
        u_el = u_flat[uc_idx]; d_el = np.mean(d[qc], axis=1); deg = (1.0 - d_el) ** 2 + gf.E_K
        for _i, (_n, nv, gnx, gny, detj, B) in enumerate(mod["q_data"]):
            strain = np.einsum("eij,ej->ei", B, u_el); s0 = strain @ gf.D0.T
            e_el += float(np.sum(detj * deg * 0.5 * np.einsum("ei,ei->e", strain, s0)))
            d_pt = d[qc] @ nv
            gd_x = np.sum(gnx * d[qc], axis=1); gd_y = np.sum(gny * d[qc], axis=1)
            e_fr += float(np.sum(detj * ((gf.E_GC / (2.0 * gf.E_L0)) * d_pt ** 2 + (gf.E_GC * gf.E_L0 / 2.0) * (gd_x ** 2 + gd_y ** 2))))
    if mod["t_data"] is not None:
        tc = mod["t_conn"]; nv, gnx, gny, cj, B = mod["t_data"]
        uc_idx = np.stack([np.stack([2 * tc[:, a], 2 * tc[:, a] + 1], axis=1) for a in range(3)], axis=1).reshape(-1, 6)
        u_el = u_flat[uc_idx]; d_el = np.mean(d[tc], axis=1); deg = (1.0 - d_el) ** 2 + gf.E_K
        strain = np.einsum("eij,ej->ei", B, u_el); s0 = strain @ gf.D0.T
        e_el += float(np.sum(cj * deg * 0.5 * np.einsum("ei,ei->e", strain, s0)))
        d_pt = d[tc] @ nv
        gd_x = np.sum(gnx * d[tc], axis=1); gd_y = np.sum(gny * d[tc], axis=1)
        e_fr += float(np.sum(cj * ((gf.E_GC / (2.0 * gf.E_L0)) * d_pt ** 2 + (gf.E_GC * gf.E_L0 / 2.0) * (gd_x ** 2 + gd_y ** 2))))
    return {"E_el_kNmm": e_el, "E_fr_kNmm": e_fr, "E_ref_kNmm": e_el + e_fr}


if __name__ == "__main__":
    raise SystemExit(main())
