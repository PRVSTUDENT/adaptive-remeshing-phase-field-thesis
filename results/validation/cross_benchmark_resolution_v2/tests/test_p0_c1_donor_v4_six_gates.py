#!/usr/bin/env python3
"""Targeted offline positive and negative regression suite for audit_p0_c1_donor_v4_six_gates.py (P0-V4-AUDIT-R05)."""
from __future__ import annotations

import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from scipy import sparse
from scipy.sparse import linalg as spla

THIS_DIR = Path(__file__).resolve().parent
V2_DIR = THIS_DIR.parent
if str(V2_DIR) not in sys.path:
    sys.path.insert(0, str(V2_DIR))

import audit_g0_r1_1429277_seven_groups as g0a  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as audit  # noqa: E402


INP_PATH = audit.PKG_SOLVE_DIR / "PK_C1_C00_EXP5R1_DONOR_V3.inp"
OBS_PATH = audit.PKG_SOLVE_DIR / "cb_obstacle_v1.txt"


def _fmt_e8(val: float) -> str:
    """Format float in Abaqus 8-significant-digit scientific notation (1PE15.7/1PE14.7 style)."""
    return f"{val: .7E}"


def _write_seq_record(buf: bytearray, payload: bytes) -> None:
    hdr = struct.pack("<i", len(payload))
    buf.extend(hdr)
    buf.extend(payload)
    buf.extend(hdr)


def _compute_snapshot_digests(
    nnode: int,
    maxi: int,
    wstep: int,
    winc: int,
    sv_h: dict[int, list[float]],
    sv_phase: list[float],
    sv_efrac: list[float],
    sv_eelas: list[float],
    sv_psif: list[float],
    sv_psie: list[float],
    rl_etype: list[int],
    rl_cdig: list[int],
    dn_c: list[float],
    d_lb: list[float],
    d_ub: list[float],
    act_l: list[int],
    act_u: list[int],
    conn: dict[int, list[int]],
    jtype_e: list[int],
    ob_artdig: int,
) -> tuple[int, int, int]:
    ih2 = 0
    ih2 = g0a.imix8(ih2, 4321)
    ih2 = g0a.imix8(ih2, nnode)
    ih2 = g0a.imix8(ih2, maxi)
    for i in range(nnode):
        ih2 = g0a.imix8(ih2, g0a.f64_to_i64(dn_c[i]))
        ih2 = g0a.imix8(ih2, g0a.f64_to_i64(d_lb[i]))
        ih2 = g0a.imix8(ih2, g0a.f64_to_i64(d_ub[i]))
        ih2 = g0a.imix8(ih2, act_l[i])
        ih2 = g0a.imix8(ih2, act_u[i])
        ih2 = g0a.imix8(ih2, i + 1)

    ih3 = 0
    ih3 = g0a.imix8(ih3, 7654)
    ih3 = g0a.imix8(ih3, maxi)
    for e in range(1, maxi + 1):
        jt = jtype_e[e - 1]
        nloc = 4 if jt == 1 else 3
        ih3 = g0a.imix8(ih3, jt)
        ih3 = g0a.imix8(ih3, nloc)
        for kpt in range(4):
            ih3 = g0a.imix8(ih3, conn[e][kpt])

    ih = 0
    ih = g0a.imix8(ih, 12347)
    ih = g0a.imix8(ih, maxi)
    ih = g0a.imix8(ih, nnode)
    ih = g0a.imix8(ih, wstep)
    ih = g0a.imix8(ih, winc)
    ih = g0a.imix8(ih, 4)
    ih = g0a.imix8(ih, maxi)
    for kpt in range(4):
        for e in range(1, maxi + 1):
            ih = g0a.imix8(ih, g0a.f64_to_i64(sv_h[e][kpt]))
    for i in range(maxi):
        ih = g0a.imix8(ih, g0a.f64_to_i64(sv_phase[i]))
    for i in range(maxi):
        ih = g0a.imix8(ih, g0a.f64_to_i64(sv_efrac[i]))
        ih = g0a.imix8(ih, g0a.f64_to_i64(sv_eelas[i]))
        ih = g0a.imix8(ih, g0a.f64_to_i64(sv_psif[i]))
        ih = g0a.imix8(ih, g0a.f64_to_i64(sv_psie[i]))
    for i in range(maxi):
        ih = g0a.imix8(ih, rl_etype[i])
        ih = g0a.imix8(ih, rl_cdig[i])
        ih = g0a.imix8(ih, i + 1)
        ih = g0a.imix8(ih, jtype_e[i])
    ih = g0a.imix8(ih, ih2)
    ih = g0a.imix8(ih, ih3)
    ih = g0a.imix8(ih, ob_artdig)
    return ih, ih2, ih3


def _build_canonical_fixture(ev_dir: Path) -> dict[str, object]:
    """Create a complete synthetic mixed Q4/T3 non-zero-damage donor checkpoint passing G_CKPT_01..06."""
    mesh = audit.parse_case1_inp_mesh(INP_PATH)
    obs_hdr = g0a.parse_receipt_manifest(OBS_PATH)
    ob_artdig = audit.ihash_str(0, audit._sha256_upper(OBS_PATH))
    nn = len(mesh["nodes"])
    all_eids = sorted(list(mesh["quads"]) + list(mesh["tris"]))
    maxi = len(all_eids)
    assert all_eids == list(range(1, maxi + 1))

    # Build nonzero localized driving history ahead of crack tip (x <= 0.62, |y - 0.5| <= 0.03)
    sv_h: dict[int, list[float]] = {e: [0.0, 0.0, 0.0, 0.0] for e in all_eids}
    nodes = mesh["nodes"]
    for eid in sorted(mesh["quads"]):
        conn = mesh["quads"][eid]
        cx = sum(nodes[n][0] for n in conn) / 4.0
        cy = sum(nodes[n][1] for n in conn) / 4.0
        if cx <= 0.62 and abs(cy - 0.5) <= 0.03:
            sv_h[eid] = [0.60, 0.60, 0.60, 0.60]
    for eid in sorted(mesh["tris"]):
        conn = mesh["tris"][eid]
        cx = sum(nodes[n][0] for n in conn) / 3.0
        cy = sum(nodes[n][1] for n in conn) / 3.0
        if cx <= 0.62 and abs(cy - 0.5) <= 0.03:
            # T3 uses ONLY slot 1 (slot 0 in 0-based); slots 2..4 MUST stay strictly 0.0
            sv_h[eid] = [0.60, 0.0, 0.0, 0.0]

    # Exact active-set solve for box-constrained phase-field KKT: 0 <= d <= 1, (Kd d - fd) KKT optimal
    Kd, fd = audit.assemble_mixed_phase_system_sparse(mesh, sv_h)
    act_l_set: set[int] = set()
    act_u_set: set[int] = set()
    d_vec = np.zeros(nn, dtype=float)
    Kd_csc = Kd.tocsc()
    for _ in range(15):
        fixed_p = act_l_set | act_u_set
        free_p = [i for i in range(nn) if i not in fixed_p]
        d_new = np.zeros(nn, dtype=float)
        for i in act_u_set:
            d_new[i] = 1.0
        if free_p:
            rhs_p = fd[free_p] - (Kd_csc[free_p, :] @ d_new)
            d_new[free_p] = spla.spsolve(Kd_csc[free_p, :][:, free_p], rhs_p)
        res_p = Kd_csc @ d_new - fd
        viol_l = {i for i in free_p if d_new[i] < 0.0} | {i for i in act_l_set if res_p[i] < -1e-12}
        next_l = {i for i in range(nn) if (i in act_l_set and res_p[i] >= -1e-12) or (i in free_p and d_new[i] <= 0.0)}
        next_u = {i for i in range(nn) if (i in act_u_set and res_p[i] <= 1e-12) or (i in free_p and d_new[i] >= 1.0)}
        d_vec = np.clip(d_new, 0.0, 1.0)
        if next_l == act_l_set and next_u == act_u_set and not viol_l:
            break
        act_l_set, act_u_set = next_l, next_u
    assert float(d_vec.max()) >= 0.50
    dn_c = [float(d_vec[i]) for i in range(nn)]
    d_lb = list(dn_c)
    d_ub = [1.0] * nn
    act_l = [1 if i in act_l_set else 0 for i in range(nn)]
    act_u = [1 if i in act_u_set else 0 for i in range(nn)]

    sv_phase: list[float] = []
    conn: dict[int, list[int]] = {}
    jtype_e: list[int] = []
    for eid in all_eids:
        if eid in mesh["quads"]:
            c = mesh["quads"][eid]
            conn[eid] = list(c)
            jtype_e.append(1)
            sv_phase.append(sum(dn_c[n - 1] for n in c) / 4.0)
        else:
            c = mesh["tris"][eid]
            conn[eid] = [c[0], c[1], c[2], 0]
            jtype_e.append(3)
            sv_phase.append(sum(dn_c[n - 1] for n in c) / 3.0)

    sv_phase_map = {eid: sv_phase[eid - 1] for eid in all_eids}
    K_mech = audit.assemble_mixed_mech_K_sparse(mesh, d_elem_by_eid=sv_phase_map)

    # Solve static mechanical equilibrium at u2 = 0.008850 mm
    u2_ckpt = 0.008850
    fixed_vals: dict[int, float] = {}
    for n in mesh["n_bottom"]:
        fixed_vals[2 * (n - 1) + 1] = 0.0
    for n in mesh["n_pin"]:
        fixed_vals[2 * (n - 1)] = 0.0
    for n in mesh["n_top"]:
        fixed_vals[2 * (n - 1)] = 0.0
        fixed_vals[2 * (n - 1) + 1] = u2_ckpt

    free_dofs = [d for d in range(2 * nn) if d not in fixed_vals]
    u_fixed_vec = np.zeros(2 * nn, dtype=float)
    for d, v in fixed_vals.items():
        u_fixed_vec[d] = v
    rhs_free = -(K_mech @ u_fixed_vec)[free_dofs]
    K_ff = K_mech[free_dofs, :][:, free_dofs].tocsc()
    u_free = spla.spsolve(K_ff, rhs_free)
    u_full = u_fixed_vec.copy()
    u_full[free_dofs] = u_free
    f_full = K_mech @ u_full
    rf2_ckpt = float(sum(f_full[2 * (n - 1) + 1] for n in mesh["n_top"]))
    assert rf2_ckpt > 0.20

    # Linear displacement history across 4 increments:
    # Step 1, Inc 1 (t=0.50, ramp), Step 1, Inc 2 (t=0.90, ramp end),
    # Step 1, Inc 3 (t=0.95, hold), Step 1, Inc 4 (t=1.00, hold/ckpt), Step 2, Inc 1 (t=0.05, cont)
    increments = [
        (1, 1, 0.50, 0.50, 0.004425, 0.5 * rf2_ckpt, 0.0, 0.0, 0.25 * 0.5 * rf2_ckpt * 0.008850, 0.0),
        (1, 2, 0.90, 0.90, 0.008850, rf2_ckpt, 0.0, 0.0, 0.5 * rf2_ckpt * u2_ckpt, 0.0),
        (1, 3, 0.95, 0.95, 0.008850, rf2_ckpt, 0.4, 0.4, 0.5 * rf2_ckpt * u2_ckpt - 1e-4, 1e-4),
        (1, 4, 1.00, 1.00, 0.008850, rf2_ckpt, 1.0, 1.0, 0.5 * rf2_ckpt * u2_ckpt - 1e-4, 1e-4),
        (2, 1, 1.05, 0.05, 0.008900, rf2_ckpt, 1.0, 1.0, 0.5 * rf2_ckpt * u2_ckpt - 1e-4 + rf2_ckpt * (0.008900 - u2_ckpt), 1e-4),
    ]

    # Write cb_committed_state_v3.bin for checkpoint (1, 4)
    wstep, winc = 1, 4
    sv_efrac = [0.0] * maxi
    sv_eelas = [0.0] * maxi
    sv_psif = [0.0] * maxi
    sv_psie = [0.0] * maxi
    rl_etype = [2 if e in mesh["quads"] else 4 for e in all_eids]
    rl_cdig = [0] * maxi
    ih, ih2, ih3 = _compute_snapshot_digests(
        nn, maxi, wstep, winc, sv_h, sv_phase, sv_efrac, sv_eelas, sv_psif, sv_psie,
        rl_etype, rl_cdig, dn_c, d_lb, d_ub, act_l, act_u, conn, jtype_e, ob_artdig,
    )

    bin_buf = bytearray()
    job_bytes = "PK_C1_C00_EXP5R1_DONOR_V4".ljust(64).encode("ascii")
    r0 = (
        "A6COMMITv3".ljust(16).encode("ascii")
        + struct.pack("<8i", 3, nn, maxi, maxi, wstep, winc, 4, maxi)
        + struct.pack("<2d", 1.0, 1.0)
        + job_bytes
        + struct.pack("<3q", ih2, ih3, ob_artdig)
    )
    _write_seq_record(bin_buf, r0)
    h_flat = [sv_h[e][kpt] for kpt in range(4) for e in all_eids]
    _write_seq_record(bin_buf, struct.pack(f"<{4 * maxi}d", *h_flat))
    _write_seq_record(bin_buf, struct.pack(f"<{maxi}d", *sv_phase))
    _write_seq_record(bin_buf, struct.pack(f"<{maxi}d", *sv_efrac))
    _write_seq_record(bin_buf, struct.pack(f"<{maxi}d", *sv_eelas))
    _write_seq_record(bin_buf, struct.pack(f"<{maxi}d", *sv_psif))
    _write_seq_record(bin_buf, struct.pack(f"<{maxi}d", *sv_psie))
    _write_seq_record(bin_buf, struct.pack(f"<{maxi}i", *all_eids))
    _write_seq_record(bin_buf, struct.pack(f"<{maxi}i", *rl_etype))
    _write_seq_record(bin_buf, struct.pack(f"<{maxi}q", *rl_cdig))
    _write_seq_record(bin_buf, struct.pack(f"<{nn}d", *dn_c))
    _write_seq_record(bin_buf, struct.pack(f"<{nn}d", *d_lb))
    _write_seq_record(bin_buf, struct.pack(f"<{nn}d", *d_ub))
    _write_seq_record(bin_buf, struct.pack(f"<{nn}i", *act_l))
    _write_seq_record(bin_buf, struct.pack(f"<{nn}i", *act_u))
    conn_flat = [conn[e][kpt] for kpt in range(4) for e in all_eids]
    _write_seq_record(bin_buf, struct.pack(f"<{4 * maxi}i", *conn_flat))
    _write_seq_record(bin_buf, struct.pack(f"<{maxi}i", *jtype_e))
    r17 = "A6COMMITEND".ljust(16).encode("ascii") + struct.pack("<iqiq", maxi, ih, 10, ih2)
    _write_seq_record(bin_buf, r17)
    (ev_dir / "cb_committed_state_v3.bin").write_bytes(bytes(bin_buf))

    def _write_signed_receipt(dig: int, dig2: int, art_dig: int) -> None:
        rec_lines = [
            "A6HOLD_RECEIPT v3",
            "snapshot=cb_committed_state_v3.bin",
            "hold_job=PK_C1_C00_EXP5R1_DONOR_V4",
            f"nrec={maxi:12d}",
            f"nnode={nn:12d}",
            f"nphys_decl={maxi:12d}",
            f"step={wstep:12d}",
            f"inc={winc:12d}",
            "step_time=  1.0000000000000000E+00",
            "total_time=  1.0000000000000000E+00",
            f"file_bytes={len(bin_buf):12d}",
            "marker_bytes=           4",
            f"digest={dig}",
            f"obstacle_digest={dig2}",
            f"obstacle_artifact_digest={art_dig}",
            f"dir={ev_dir}",
            f"snapshot_path={ev_dir / 'cb_committed_state_v3.bin'}",
            "wrote_at_lop=           6",
        ]
        mdig = 0
        for ln in rec_lines:
            mdig = audit.ihash_str(mdig, ln)
        rec_lines.append(f"manifest_digest={mdig}")
        rec_lines.append("ENDOFRECEIPT")
        (ev_dir / "cb_hold_receipt_v3.manifest").write_text("\n".join(rec_lines) + "\n", encoding="utf-8")

    _write_signed_receipt(ih, ih2, ob_artdig)

    # Write .sta
    sta_lines = [
        " Abaqus/Standard 2023",
        " SUMMARY OF JOB INFORMATION:",
        " STEP  INC ATT SEVERE EQUIL TOTAL TOTAL STEP INC OF",
    ]
    for st, inc, tt, st_t, _u2, _rf2, _sc, _hc, _eel, _efr in increments:
        inc_t = 0.45 if st == 1 else 0.05
        sta_lines.append(f" {st:4d} {inc:4d}   1     0     2     2  {tt:8.4f} {st_t:8.4f} {inc_t:8.4f}")
    sta_lines.append(" THE ANALYSIS HAS COMPLETED SUCCESSFULLY")
    (ev_dir / "PK_C1_C00_EXP5R1_DONOR_V3_DC_OR_SOLVE.sta").write_text("\n".join(sta_lines) + "\n", encoding="utf-8")

    # Write .msg with 100% matching native EXP_V5_R1 accepted-increment telemetry
    msg_lines = []
    for st, inc, _tt, _st_t, _u2, _rf2, sc, _hc, _eel, _efr in increments:
        msg_lines.append(
            f"A6-EXP_V1: accepted increment committed, step={st:6d} inc={inc:8d} "
            f"nnode={nn:8d} nelem={maxi:8d} d_lb_viol=  0.00000000E+00 d_ub_viol=  0.00000000E+00"
        )
    (ev_dir / "PK_C1_C00_EXP5R1_DONOR_V3_DC_OR_SOLVE.msg").write_text("\n".join(msg_lines) + "\n", encoding="utf-8")

    # Write .dat (Step 1 inc 4 ckpt + Step 2 inc 1 terminal)
    dat_lines = [" S T E P       1     S T A T I C   A N A L Y S I S"]
    for st, inc, _tt, _st_t, u2_v, rf2_v, sc, _hc, _eel, _efr in [increments[2], increments[3], increments[4]]:
        if st == 2 and inc == 1:
            dat_lines.append(" S T E P       2     S T A T I C   A N A L Y S I S")
        dat_lines.append(f" INCREMENT     {inc} SUMMARY")
        dat_lines.append("   NODE OUTPUT FOR NODE SET N_RP")
        dat_lines.append(f"    999999 {_fmt_e8(u2_v)} {_fmt_e8(rf2_v)}")
        dat_lines.append(" MAXIMUM")
        dat_lines.append("   NODE OUTPUT FOR NODE SET N_PHYS")
        u_scale = u2_v / u2_ckpt
        for nid in range(1, nn + 1):
            u1_v = float(u_full[2 * (nid - 1)]) * u_scale
            u2_n = float(u_full[2 * (nid - 1) + 1]) * u_scale
            u3_n = dn_c[nid - 1] * sc
            dat_lines.append(f" {nid:8d} {_fmt_e8(u1_v)} {_fmt_e8(u2_n)} {_fmt_e8(u3_n)}")
        dat_lines.append(" MAXIMUM")
    (ev_dir / "PK_C1_C00_EXP5R1_DONOR_V3_DC_OR_SOLVE.dat").write_text("\n".join(dat_lines) + "\n", encoding="utf-8")

    # Write odb_extract.json matching real schema (rp_u / rp_rf and SDV1/SDV2 for 11,360 active GPs)
    p2u = {pe_kind[0]: ue for ue, pe_kind in mesh["umat_to_phase"].items()}
    steps_odb = []
    for st_num in (1, 2):
        frames = []
        for st, inc, _tt, st_t, u2_v, rf2_v, sc, hc, _eel, _efr in increments:
            if st != st_num:
                continue
            sdv1 = []
            sdv2 = []
            for pe in all_eids:
                ue = p2u[pe]
                n_gp = 4 if pe in mesh["quads"] else 1
                for gp in range(1, n_gp + 1):
                    sdv1.append([ue, gp, sv_phase[pe - 1] * sc])
                    sdv2.append([ue, gp, sv_h[pe][gp - 1] * hc])
            frames.append({
                "increment": inc,
                "frame_value": st_t,
                "rp_u": {"999999": [0.0, u2_v]},
                "rp_rf": {"999999": [0.0, rf2_v]},
                "sdvs": {"SDV1": sdv1, "SDV2": sdv2},
            })
        steps_odb.append({"step_name": f"Step-{st_num}", "frames": frames})
    (ev_dir / "odb_extract.json").write_text(json.dumps({"steps": steps_odb}), encoding="utf-8")

    # Write uel_energy_balance.csv
    eb_lines = ["Step,Increment,TotalTime,StepTime,E_elastic_kNmm,E_fracture_kNmm,E_total_kNmm"]
    for st, inc, tt, st_t, _u2, _rf2, _sc, _hc, eel, efr in increments:
        eb_lines.append(f" {st:4d}, {inc:4d}, {tt:.10E}, {st_t:.10E}, {eel:.12E}, {efr:.12E}, {(eel + efr):.12E}")
    (ev_dir / "uel_energy_balance.csv").write_text("\n".join(eb_lines) + "\n", encoding="utf-8")

    return {
        "mesh": mesh,
        "nn": nn,
        "maxi": maxi,
        "sv_h": sv_h,
        "sv_phase": sv_phase,
        "sv_efrac": sv_efrac,
        "sv_eelas": sv_eelas,
        "sv_psif": sv_psif,
        "sv_psie": sv_psie,
        "rl_etype": rl_etype,
        "rl_cdig": rl_cdig,
        "dn_c": dn_c,
        "d_lb": d_lb,
        "d_ub": d_ub,
        "act_l": act_l,
        "act_u": act_u,
        "conn": conn,
        "jtype_e": jtype_e,
        "ob_artdig": ob_artdig,
        "ih": ih,
        "ih2": ih2,
        "ih3": ih3,
        "rf2_ckpt": rf2_ckpt,
        "u2_ckpt": u2_ckpt,
        "obs_conn_digest": obs_hdr["conn_digest"],
        "write_signed_receipt": _write_signed_receipt,
        "increments": increments,
    }


class TestP0C1DonorV4SixGates(unittest.TestCase):
    def test_01_positive_nonzero_damage_mixed_q4_t3_pass_and_strict_exit_0(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ev_dir = Path(td)
            fx = _build_canonical_fixture(ev_dir)
            out_json = ev_dir / "audit_out.json"
            res = audit.audit_donor_solve(ev_dir, INP_PATH, obs_path=OBS_PATH, out_json=out_json, require_step2=True)
            self.assertEqual(res["overall_scientific_disposition"], "PASS")
            self.assertTrue(res["overall_pass"])
            self.assertEqual(res["specimen_counts"]["active_physical_history_points"], 11360)
            self.assertEqual(res["specimen_counts"]["additional_t3_storage_slots"], 264)
            self.assertEqual(res["G_CKPT_01_newly_committed_mechanical_equilibrium"]["governing_operator"], "SV_PHASE_COMMITTED")
            self.assertEqual(res["G_CKPT_01_newly_committed_mechanical_equilibrium"]["disposition"], "PASS")
            self.assertEqual(res["G_CKPT_02_committed_phase_kkt_stationarity"]["disposition"], "PASS")
            self.assertEqual(res["G_CKPT_03_100pct_accepted_increment_irreversibility_and_bounds"]["disposition"], "PASS")
            self.assertEqual(res["G_CKPT_04_authenticated_64bit_snapshot_provenance"]["disposition"], "PASS")
            self.assertEqual(res["G_CKPT_04_authenticated_64bit_snapshot_provenance"]["odb_11360_sdv2_matched_count"], 11360)
            self.assertTrue(res["G_CKPT_04_authenticated_64bit_snapshot_provenance"]["t3_264_storage_slots_strict_zero"])
            self.assertEqual(res["G_CKPT_05_causal_damage_trigger_and_incomplete_fracture"]["disposition"], "PASS")
            self.assertEqual(res["G_CKPT_06_explicit_incremental_energy_accounting"]["disposition"], "PASS")
            proc = subprocess.run(
                [sys.executable, str(V2_DIR / "audit_p0_c1_donor_v4_six_gates.py"),
                 "--ev-dir", str(ev_dir), "--inp", str(INP_PATH), "--obs", str(OBS_PATH),
                 "--out-json", str(ev_dir / "cli.json"), "--require-step2", "--strict-gate"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertGreater(float(fx["rf2_ckpt"]), 0.20)

    def test_02_g_ckpt_01_sv_phase_governs_and_dat_rounding_unverified_vs_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ev_dir = Path(td)
            fx = _build_canonical_fixture(ev_dir)
            mesh = fx["mesh"]
            nn = fx["nn"]
            K_sv = audit.assemble_mixed_mech_K_sparse(mesh, d_elem_by_eid={i + 1: fx["sv_phase"][i] for i in range(fx["maxi"])})
            dat_incs = g0a.parse_dat_increments(ev_dir / "PK_C1_C00_EXP5R1_DONOR_V3_DC_OR_SOLVE.dat")
            dat_ckpt = dat_incs[(1, 4)]

            # Case A: DAT rounding perturbation inside max_abs_dat_rounding_floor_bound_kN (> 1e-7, <= bound) -> UNVERIFIED
            # Scale equilibrium solution 20x (K(d) linear -> equilibrium residual still 0 while 1PE14.7 half_ulp scales ~20x > 1e-7)
            u_base = np.zeros(2 * nn, dtype=float)
            dat_phys_scaled = {}
            for nid, (u1, u2, u3) in dat_ckpt["phys"].items():
                u_base[2 * (nid - 1)] = 20.0 * u1
                u_base[2 * (nid - 1) + 1] = 20.0 * u2
                dat_phys_scaled[nid] = (20.0 * u1, 20.0 * u2, u3)
            g_base = audit.evaluate_free_mech_residual(mesh, K_sv, u_base, dat_phys_scaled)
            free_nid = next(n for n in range(1, nn + 1) if n not in mesh["n_top"] and n not in mesh["n_bottom"] and n not in mesh["n_pin"])
            free_dof = 2 * (free_nid - 1)
            k_diag = float(K_sv[free_dof, free_dof])
            u_unv = u_base.copy()
            # Residual ~ 3e-7 > 1e-7 while within g_base bound (~2e-6)
            u_unv[free_dof] += 3.0e-7 / k_diag
            g_unv = audit.evaluate_free_mech_residual(mesh, K_sv, u_unv, dat_phys_scaled)
            self.assertGreater(g_unv["max_abs_free_dof_residual_kN"], audit.TOL_MECH_KN)
            self.assertLessEqual(g_unv["max_abs_free_dof_residual_kN"], g_unv["max_abs_dat_rounding_floor_bound_kN"])
            self.assertEqual(g_unv["disposition"], "UNVERIFIED")
            self.assertFalse(g_unv["pass_tol_1e7"])
            self.assertGreater(g_base["max_abs_dat_rounding_floor_bound_kN"], audit.TOL_MECH_KN)

            # Case B: Perturbation >> bound -> FAIL
            u_fail = u_base.copy()
            u_fail[free_dof] += 5.0e-4
            g_fail = audit.evaluate_free_mech_residual(mesh, K_sv, u_fail, dat_phys_scaled)
            self.assertGreater(g_fail["max_abs_free_dof_residual_kN"], g_fail["max_abs_dat_rounding_floor_bound_kN"])
            self.assertEqual(g_fail["disposition"], "FAIL")

            # Case C: Verify SV_PHASE_COMMITTED (not dn_c) governs G_CKPT_01 in audit_donor_solve
            snap_p = ev_dir / "cb_committed_state_v3.bin"
            # Modify SV_PHASE_COMMITTED on damaged elements while keeping dn_c exact so dn_c passes and sv_phase fails
            mod_sv_phase = [0.1 if x > 0.3 else x for x in fx["sv_phase"]]
            ih, ih2, ih3 = _compute_snapshot_digests(
                nn, fx["maxi"], 1, 4, fx["sv_h"], mod_sv_phase, fx["sv_efrac"], fx["sv_eelas"],
                fx["sv_psif"], fx["sv_psie"], fx["rl_etype"], fx["rl_cdig"], fx["dn_c"],
                fx["d_lb"], fx["d_ub"], fx["act_l"], fx["act_u"], fx["conn"], fx["jtype_e"], fx["ob_artdig"],
            )
            # Rewrite only records 0 (digests), 2 (sv_phase), 17 (trailer) cleanly via full rebuild
            buf = bytearray()
            job_bytes = "PK_C1_C00_EXP5R1_DONOR_V4".ljust(64).encode("ascii")
            _write_seq_record(buf, "A6COMMITv3".ljust(16).encode("ascii") + struct.pack("<8i", 3, nn, fx["maxi"], fx["maxi"], 1, 4, 4, fx["maxi"]) + struct.pack("<2d", 1.0, 1.0) + job_bytes + struct.pack("<3q", ih2, ih3, fx["ob_artdig"]))
            all_eids = list(range(1, fx["maxi"] + 1))
            _write_seq_record(buf, struct.pack(f"<{4 * fx['maxi']}d", *[fx["sv_h"][e][kpt] for kpt in range(4) for e in all_eids]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}d", *mod_sv_phase))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}d", *fx["sv_efrac"]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}d", *fx["sv_eelas"]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}d", *fx["sv_psif"]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}d", *fx["sv_psie"]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}i", *all_eids))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}i", *fx["rl_etype"]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}q", *fx["rl_cdig"]))
            _write_seq_record(buf, struct.pack(f"<{nn}d", *fx["dn_c"]))
            _write_seq_record(buf, struct.pack(f"<{nn}d", *fx["d_lb"]))
            _write_seq_record(buf, struct.pack(f"<{nn}d", *fx["d_ub"]))
            _write_seq_record(buf, struct.pack(f"<{nn}i", *fx["act_l"]))
            _write_seq_record(buf, struct.pack(f"<{nn}i", *fx["act_u"]))
            _write_seq_record(buf, struct.pack(f"<{4 * fx['maxi']}i", *[fx["conn"][e][kpt] for kpt in range(4) for e in all_eids]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}i", *fx["jtype_e"]))
            _write_seq_record(buf, "A6COMMITEND".ljust(16).encode("ascii") + struct.pack("<iqiq", fx["maxi"], ih, 10, ih2))
            snap_p.write_bytes(bytes(buf))
            fx["write_signed_receipt"](ih, ih2, fx["ob_artdig"])
            res = audit.audit_donor_solve(ev_dir, INP_PATH, obs_path=OBS_PATH)
            self.assertTrue(res["G_CKPT_01_newly_committed_mechanical_equilibrium"]["dn_c_centroid_operator"]["pass_tol_1e7"])
            self.assertFalse(res["G_CKPT_01_newly_committed_mechanical_equilibrium"]["pass"])
            self.assertEqual(res["G_CKPT_01_newly_committed_mechanical_equilibrium"]["disposition"], "FAIL")

    def test_03_missing_odb_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ev_dir = Path(td)
            _build_canonical_fixture(ev_dir)
            (ev_dir / "odb_extract.json").unlink()
            res = audit.audit_donor_solve(ev_dir, INP_PATH, obs_path=OBS_PATH)
            self.assertFalse(res["overall_pass"])
            self.assertEqual(res["overall_scientific_disposition"], "MISSING")
            self.assertEqual(res["G_CKPT_03_100pct_accepted_increment_irreversibility_and_bounds"]["disposition"], "MISSING")
            self.assertEqual(res["G_CKPT_04_authenticated_64bit_snapshot_provenance"]["disposition"], "MISSING")

    def test_04_incomplete_msg_vs_sta_coverage_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ev_dir = Path(td)
            _build_canonical_fixture(ev_dir)
            msg_p = ev_dir / "PK_C1_C00_EXP5R1_DONOR_V3_DC_OR_SOLVE.msg"
            lines = msg_p.read_text(encoding="utf-8").splitlines()
            msg_p.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
            res = audit.audit_donor_solve(ev_dir, INP_PATH, obs_path=OBS_PATH)
            self.assertFalse(res["overall_pass"])
            self.assertEqual(res["overall_scientific_disposition"], "FAIL")
            g3 = res["G_CKPT_03_100pct_accepted_increment_irreversibility_and_bounds"]
            self.assertFalse(g3["pass"])
            self.assertFalse(g3["sta_vs_msg_reconciliation"]["exact_100pct_coverage"])
            self.assertEqual(g3["sta_vs_msg_reconciliation"]["missing_in_msg"], [(2, 1)])

    def test_05_mismatched_receipt_digest_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ev_dir = Path(td)
            fx = _build_canonical_fixture(ev_dir)
            fx["write_signed_receipt"](fx["ih"], fx["ih2"] + 123, fx["ob_artdig"])
            res = audit.audit_donor_solve(ev_dir, INP_PATH, obs_path=OBS_PATH)
            self.assertFalse(res["overall_pass"])
            self.assertEqual(res["overall_scientific_disposition"], "FAIL")
            g4 = res["G_CKPT_04_authenticated_64bit_snapshot_provenance"]
            self.assertFalse(g4["receipt_matches_snapshot"])
            self.assertFalse(g4["pass"])

    def test_06_wrong_checkpoint_u2_or_step_time_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ev_dir = Path(td)
            _build_canonical_fixture(ev_dir)
            dat_p = ev_dir / "PK_C1_C00_EXP5R1_DONOR_V3_DC_OR_SOLVE.dat"
            txt = dat_p.read_text(encoding="utf-8").replace(_fmt_e8(0.008850), _fmt_e8(0.008910))
            dat_p.write_text(txt, encoding="utf-8")
            res = audit.audit_donor_solve(ev_dir, INP_PATH, obs_path=OBS_PATH)
            self.assertFalse(res["overall_pass"])
            self.assertFalse(res["G_CKPT_04_authenticated_64bit_snapshot_provenance"]["checkpoint_identity_pass"])

    def test_07_nonfinite_nan_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ev_dir = Path(td)
            _build_canonical_fixture(ev_dir)
            eb_p = ev_dir / "uel_energy_balance.csv"
            lines = eb_p.read_text(encoding="utf-8").splitlines()
            parts = lines[1].split(",")
            parts[4] = " NaN"
            lines[1] = ",".join(parts)
            eb_p.write_text("\n".join(lines) + "\n", encoding="utf-8")
            res = audit.audit_donor_solve(ev_dir, INP_PATH, obs_path=OBS_PATH)
            self.assertFalse(res["overall_pass"])
            self.assertEqual(res["overall_scientific_disposition"], "FAIL")
            self.assertFalse(res["G_CKPT_06_explicit_incremental_energy_accounting"]["finite"])

    def test_08_cumulative_energy_failure_with_passing_per_inc_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ev_dir = Path(td)
            _build_canonical_fixture(ev_dir)
            eb_p = ev_dir / "uel_energy_balance.csv"
            lines = eb_p.read_text(encoding="utf-8").splitlines()
            # Hold has 2 increments (rows 3 and 4, 1-indexed): perturb E_total by +0.7e-7 per step
            # so per-step inc_err <= 0.7e-7 (passes inc) while cum_err = 1.4e-7 (> 1e-7, FAILS cum)!
            r3 = lines[3].split(",")
            r4 = lines[4].split(",")
            e_el3 = float(r3[4]) + 7.0e-8
            e_fr3 = float(r3[5])
            e_el4 = float(r4[4]) + 1.4e-7
            e_fr4 = float(r4[5])
            r3[4], r3[6] = f" {e_el3:.12E}", f" {(e_el3 + e_fr3):.12E}"
            r4[4], r4[6] = f" {e_el4:.12E}", f" {(e_el4 + e_fr4):.12E}"
            lines[3] = ",".join(r3)
            lines[4] = ",".join(r4)
            eb_p.write_text("\n".join(lines) + "\n", encoding="utf-8")
            res = audit.audit_donor_solve(ev_dir, INP_PATH, obs_path=OBS_PATH)
            self.assertFalse(res["overall_pass"])
            hold = res["G_CKPT_06_explicit_incremental_energy_accounting"]["step1_hold"]
            self.assertTrue(hold["pass_inc_1e7"])
            self.assertFalse(hold["pass_cum_1e7"])
            self.assertFalse(hold["pass"])

    def test_09_nonzero_t3_storage_slot_fails_g_ckpt_04(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ev_dir = Path(td)
            fx = _build_canonical_fixture(ev_dir)
            first_t3 = min(fx["mesh"]["tris"])
            fx["sv_h"][first_t3][2] = 0.05  # Pollute inactive T3 storage slot 3
            all_eids = list(range(1, fx["maxi"] + 1))
            ih, ih2, ih3 = _compute_snapshot_digests(
                fx["nn"], fx["maxi"], 1, 4, fx["sv_h"], fx["sv_phase"], fx["sv_efrac"], fx["sv_eelas"],
                fx["sv_psif"], fx["sv_psie"], fx["rl_etype"], fx["rl_cdig"], fx["dn_c"],
                fx["d_lb"], fx["d_ub"], fx["act_l"], fx["act_u"], fx["conn"], fx["jtype_e"], fx["ob_artdig"],
            )
            buf = bytearray()
            job_bytes = "PK_C1_C00_EXP5R1_DONOR_V4".ljust(64).encode("ascii")
            _write_seq_record(buf, "A6COMMITv3".ljust(16).encode("ascii") + struct.pack("<8i", 3, fx["nn"], fx["maxi"], fx["maxi"], 1, 4, 4, fx["maxi"]) + struct.pack("<2d", 1.0, 1.0) + job_bytes + struct.pack("<3q", ih2, ih3, fx["ob_artdig"]))
            _write_seq_record(buf, struct.pack(f"<{4 * fx['maxi']}d", *[fx["sv_h"][e][kpt] for kpt in range(4) for e in all_eids]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}d", *fx["sv_phase"]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}d", *fx["sv_efrac"]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}d", *fx["sv_eelas"]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}d", *fx["sv_psif"]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}d", *fx["sv_psie"]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}i", *all_eids))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}i", *fx["rl_etype"]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}q", *fx["rl_cdig"]))
            _write_seq_record(buf, struct.pack(f"<{fx['nn']}d", *fx["dn_c"]))
            _write_seq_record(buf, struct.pack(f"<{fx['nn']}d", *fx["d_lb"]))
            _write_seq_record(buf, struct.pack(f"<{fx['nn']}d", *fx["d_ub"]))
            _write_seq_record(buf, struct.pack(f"<{fx['nn']}i", *fx["act_l"]))
            _write_seq_record(buf, struct.pack(f"<{fx['nn']}i", *fx["act_u"]))
            _write_seq_record(buf, struct.pack(f"<{4 * fx['maxi']}i", *[fx["conn"][e][kpt] for kpt in range(4) for e in all_eids]))
            _write_seq_record(buf, struct.pack(f"<{fx['maxi']}i", *fx["jtype_e"]))
            _write_seq_record(buf, "A6COMMITEND".ljust(16).encode("ascii") + struct.pack("<iqiq", fx["maxi"], ih, 10, ih2))
            (ev_dir / "cb_committed_state_v3.bin").write_bytes(bytes(buf))
            fx["write_signed_receipt"](ih, ih2, fx["ob_artdig"])
            res = audit.audit_donor_solve(ev_dir, INP_PATH, obs_path=OBS_PATH)
            self.assertFalse(res["overall_pass"])
            self.assertFalse(res["G_CKPT_04_authenticated_64bit_snapshot_provenance"]["t3_264_storage_slots_strict_zero"])


if __name__ == "__main__":
    unittest.main()
