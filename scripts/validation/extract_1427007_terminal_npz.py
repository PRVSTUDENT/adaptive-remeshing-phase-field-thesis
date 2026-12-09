# -*- coding: utf-8 -*-
"""Fast terminal (2, 800) state extractor & exact d_comm / core_h_max verifier for 1427007.mmaster02."""
import json, math, os, subprocess, sys
import numpy as np

AUDIT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AUDIT_ROOT)
sys.path.insert(0, os.path.join(AUDIT_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "src"))
import hpc_controller as hc

RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_312_case3_n1_res_adaptive/attempts/n2_solve_1427007.mmaster02"
INP_PATH = os.path.join(RUN_DIR, "PK_C3_N1_RES_INCR_U.inp")
FIL_PATH = os.path.join(RUN_DIR, "PK_C3_N1_RES_INCR_U.fil")
SNAP_PATH = os.path.join(RUN_DIR, "uel_rollback_snapshots.csv")
RECV_NPZ_PATH = os.path.join(AUDIT_ROOT, "PK_C3_N1_RES_INCR_U_transferred_state.npz")
MEMBERSHIP_PATH = os.path.join(AUDIT_ROOT, "n1_res_newly_refined_elements.json")

mesh = hc.sl.parse_case3_mesh_and_sets_from_inp(INP_PATH)
nodes, quads, tris, nsets = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"]
all_nids = sorted(nodes.keys())
phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
expected_gp_keys = sorted(set((e, g) for e in quads for g in range(1, 5)) | set((e, 1) for e in tris))
rp_nid = int(nsets["N_RP"][0])

rz = np.load(RECV_NPZ_PATH)
r_all_z = [int(x) for x in rz["all_nids"]]
r_p_z = [int(x) for x in rz["phase_nids"]]
u_base = {r_all_z[i]: (float(rz["u_mapped"][i, 0]), float(rz["u_mapped"][i, 1])) for i in range(len(r_all_z))}
d_base = {r_p_z[i]: float(rz["d_base"][i]) for i in range(len(r_p_z))}
lam_base = {r_p_z[i]: float(rz["lam_base"][i]) for i in range(len(r_p_z))}

# Read header and last 250,000 lines of uel_rollback_snapshots.csv for exact (2, 800) LOP2_COMMIT block
with open(SNAP_PATH, "r", encoding="utf-8") as sf:
    hdr = [h.strip() for h in sf.readline().strip().split(",")]
i_ev = hdr.index("Event"); i_st = hdr.index("Step"); i_in = hdr.index("Increment")
i_kd = hdr.index("Kind"); i_x1 = hdr.index("Idx1"); i_x2 = hdr.index("Idx2")
i_v2 = hdr.index("Val2"); i_v3 = hdr.index("Val3"); i_v6 = hdr.index("Val6")
tail_snap = subprocess.check_output(["tail", "-n", "250000", SNAP_PATH], text=True)
d_comm, lb_comm, lam_comm, h_comm = {}, {}, {}, {}
for line in tail_snap.splitlines():
    if not line.startswith("LOP2_COMMIT"):
        continue
    p = line.split(",")
    if int(p[i_st]) == 2 and int(p[i_in]) == 800:
        kd = p[i_kd].strip()
        if kd == "NODE":
            nid = int(p[i_x2])
            d_comm[nid] = float(p[i_v2])
            lb_comm[nid] = float(p[i_v3])
            lam_comm[nid] = float(p[i_v6])
        elif kd == "GP":
            h_comm[(int(p[i_x1]), int(p[i_x2]))] = float(p[i_v2])

assert len(d_comm) == len(phase_nids), f"d_comm {len(d_comm)} != {len(phase_nids)}"
assert len(h_comm) == len(expected_gp_keys), f"h_comm {len(h_comm)} != {len(expected_gp_keys)}"

# Parse last 20 MB of .fil to get exact (2, 800) nodal U and RF in <1s
fsize = os.path.getsize(FIL_PATH)
tail_fil = os.path.join(AUDIT_ROOT, "_tail_800.fil")
with open(FIL_PATH, "rb") as src, open(tail_fil, "wb") as dst:
    src.seek(max(0, fsize - 12 * 1024 * 1024))
    dst.write(src.read())
fil_incs = hc.sl.parse_ascii_fil_nodal_u_rf(tail_fil)
os.remove(tail_fil)
fil_800 = next(x for x in reversed(fil_incs) if x.get("step") == 2 and x.get("increment") == 800)

u_phys = {n: [u_base[n][0] + float(fil_800["U"][n][0]), u_base[n][1] + float(fil_800["U"][n][1])] for n in all_nids}
d_fil_rec = {n: d_base[n] + float(fil_800["U"][n][2]) for n in phase_nids}
u2_800 = float(u_phys[rp_nid][1])
rf2_800 = float(fil_800["RF"][rp_nid][1])

# Exact core_h_max and broken front-halo intersection
def _elem_h(conn):
    pts = [nodes[n] for n in conn]
    if len(pts) == 4:
        a = 0.5 * abs(sum(pts[i][0]*pts[(i+1)%4][1] - pts[(i+1)%4][0]*pts[i][1] for i in range(4)))
    else:
        a = 0.5 * abs((pts[1][0]-pts[0][0])*(pts[2][1]-pts[0][1]) - (pts[2][0]-pts[0][0])*(pts[1][1]-pts[0][1]))
    return math.sqrt(max(1e-18, a))

all_e = {**quads, **tris}
broken_800 = [eid for eid, conn in all_e.items() if max(d_comm[n] for n in conn) >= 0.5]
core_h_max_800 = max(_elem_h(all_e[e]) for e in broken_800)
with open(MEMBERSHIP_PATH, "r", encoding="utf-8") as mf:
    mem = json.load(mf)
front_halo = set(int(x) for x in mem["newly_refined_front_halo_eids"])
broken_halo_800 = sorted(set(broken_800) & front_halo)

# Save authentic committed terminal state NPZ using exact LOP2_COMMIT d_comm/lb_comm/lam_comm/h_comm!
out_npz = os.path.join(AUDIT_ROOT, "PK_C3_N1_RES_INCR_U_terminal_state_inc800.npz")
np.savez_compressed(
    out_npz,
    all_nids=np.array(all_nids, dtype=np.int64),
    phase_nids=np.array(phase_nids, dtype=np.int64),
    gp_eids=np.array([k[0] for k in expected_gp_keys], dtype=np.int64),
    gp_kpts=np.array([k[1] for k in expected_gp_keys], dtype=np.int64),
    u_term=np.array([u_phys[n] for n in all_nids], dtype=np.float64),
    d_term=np.array([d_comm[n] for n in phase_nids], dtype=np.float64),
    lb_term=np.array([lb_comm[n] for n in phase_nids], dtype=np.float64),
    lam_term=np.array([lam_comm[n] for n in phase_nids], dtype=np.float64),
    h_term=np.array([h_comm[k] for k in expected_gp_keys], dtype=np.float64),
    terminal_step=np.array(2, dtype=np.int64),
    terminal_increment=np.array(800, dtype=np.int64),
    terminal_u2_mm=np.array(u2_800, dtype=np.float64),
    terminal_rf2_kN=np.array(rf2_800, dtype=np.float64),
)

info = {
    "terminal_step_inc": [2, 800],
    "u2_mm": u2_800,
    "rf2_kN": rf2_800,
    "d_comm_min": float(min(d_comm.values())),
    "d_comm_max": float(max(d_comm.values())),
    "d_comm_exact_0_1_bounds": bool(min(d_comm.values()) >= 0.0 and max(d_comm.values()) <= 1.0),
    "d_fil_reconstructed_max": float(max(d_fil_rec.values())),
    "d_fil_vs_d_comm_max_diff": float(max(abs(d_fil_rec[n] - d_comm[n]) for n in phase_nids)),
    "broken_elems_d_ge_05": len(broken_800),
    "core_h_max_mm": float(core_h_max_800),
    "core_h_over_l0": float(core_h_max_800 / 0.285),
    "broken_newly_refined_front_halo_count": len(broken_halo_800),
}
print(json.dumps(info, indent=2))
