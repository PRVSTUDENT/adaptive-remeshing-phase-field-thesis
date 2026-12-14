# -*- coding: utf-8 -*-
"""P1 PRECHECKS (i)-(iv) — zero PBS, read-only except r2_extended/ outputs.

(i) recompute SHA256 of prep_p1_f11 files vs V2 manifest.
(ii) mesh-quality: max aspect 5.42437 vs EXISTING repo gates (grep evidence is
     recorded in the record-builder step; this script recomputes aspectation
     distributionally and checks detJ signs from the receiver PHYS inp).
(iii) coverage of C21 damaged wake + right ligament: receiver GPs contained in
     donor C21 mesh (wake bbox x>=26.5mm, ligament band near crack path);
     recomputed containment vs donor C21 (data/cycle21_audit.npz) + receiver
     mesh (prep PHYS inp) using factorial_offline HostLocator, cross-checked
     against P1_STAGE2_DIAG coverage record.
(iv) local parent-max amplification: from prep transferred-fields NPZ
     (h_B1_vals/h_B0_vals keyed by receiver element/GP) compute GP-wise
     B1/B0 ratio stats (max where B0>eps, RMS of (B1-B0)/... ), documenting
     local amplification despite global max ratio 1.0. Cross-checks DIAG.
"""
import hashlib, json, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
PREP = REPO / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11"
V2 = PREP / "P1_F11_DC_AUTHORIZATION_V2.json"
DIAG = PREP / "P1_STAGE2_DIAG.json"
NPZ = PREP / "P1_F11_transferred_fields.npz"
PHYS = PREP / "PK_METHOD_C_CASE3_P1_F11_PHYS.inp"
C21NPZ = REPO / "docs/supervisor_reports/2026-12-14_case3_method_c_detailed/data/cycle21_audit.npz"
sys.path.insert(0, str(REPO / "results/validation/case3_factorial_campaign"))
import factorial_offline as fo  # campaign transfer functions (read-only import)

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

out = {}
# (i)
man = json.loads(V2.read_text(encoding="utf-8"))
chk = {}
for name, exp in man["files"].items():
    act = sha(PREP / name)
    chk[name] = {"expected": exp, "actual": act, "match": act.lower() == exp.lower()}
out["i_hashes_vs_manifest"] = {"manifest": str(V2), "manifest_sha256": sha(V2), "files": chk,
    "all_match": all(v["match"] for v in chk.values()),
    "extra_prep_files": {p.name: sha(p) for p in sorted(PREP.iterdir()) if p.name not in man["files"]}}
diag = json.loads(DIAG.read_text(encoding="utf-8"))
out["i_crosschecks"] = {"deck_sha_diag_vs_actual": (diag.get("deck_sha256"), chk["PK_METHOD_C_CASE3_P1_F11.inp"]["actual"]),
    "recv_phys_sha_diag_vs_actual": (diag.get("recv_phys_sha256"), out["i_hashes_vs_manifest"]["extra_prep_files"].get("PK_METHOD_C_CASE3_P1_F11_PHYS.inp")),
    "npz_sha256": sha(NPZ)}

# parse receiver PHYS inp -> nodes/elements
nodes = {}; quads = []; tris = []; mode = None
for line in PHYS.read_text(encoding="utf-8", errors="replace").splitlines():
    s = line.strip()
    if s.startswith("*NODE"): mode = "n"; continue
    if s.startswith("*ELEMENT"):
        mode = "t" if "CPE3" in s.upper() else "q"; continue
    if s.startswith("*"): mode = None; continue
    if not s or s.startswith("**"): continue
    parts = [p.strip() for p in s.split(",") if p.strip() != ""]
    if mode == "n" and len(parts) >= 3:
        try: nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
        except ValueError: pass
    elif mode in ("q", "t"):
        try:
            ids = [int(x) for x in parts[1:]]
            (quads if mode == "q" else tris).append(ids)
        except ValueError: pass
labels = sorted(nodes); lut = {l: i for i, l in enumerate(labels)}
xy = np.array([nodes[l] for l in labels], dtype=float)
def conn_of(elems, n):
    c = np.full((len(elems), 4), -1, dtype=np.int64)
    for i, e in enumerate(elems):
        for j, lab in enumerate(e[:n]): c[i, j] = lut[lab]
    return c
# receiver Mesh-like object for HostLocator receiver side: reuse fo.Mesh machinery by constructing minimal shim
class RecvShim:
    pass
recv = RecvShim()
recv.xy = xy
recv.n_el = len(quads) + len(tris)
is_q = np.array([True]*len(quads) + [False]*len(tris))
recv.is_quad = is_q
cq = np.full((len(quads), 4), -1, dtype=np.int64)
for i, e in enumerate(quads):
    for j, lab in enumerate(e[:4]): cq[i, j] = lut[lab]
ct = np.full((len(tris), 4), -1, dtype=np.int64)
for i, e in enumerate(tris):
    for j, lab in enumerate(e[:3]): ct[i, j] = lut[lab]
recv.conn = np.vstack([cq, ct]) if len(tris) else cq
in_el = np.zeros(len(xy), dtype=bool); in_el[np.unique(recv.conn[recv.conn >= 0])] = True
recv.phys_node_mask = in_el
# GP coords (same GP_LOCAL convention as factorial_offline.Mesh)
gp_xy = []; gp_el = []
for e in range(recv.n_el):
    cols = recv.conn[e, :4] if recv.is_quad[e] else recv.conn[e, :3]
    pts = xy[cols]
    if recv.is_quad[e]:
        for (xi, eta) in fo.GP_LOCAL:
            N = 0.25*np.array([(1-xi)*(1-eta),(1+xi)*(1-eta),(1+xi)*(1+eta),(1-xi)*(1+eta)])
            gp_xy.append(N @ pts); gp_el.append(e)
    else:
        gp_xy.append(pts.mean(axis=0)); gp_el.append(e)
recv.gp_xy = np.array(gp_xy); recv.gp_el = np.array(gp_el)
recv.n_gp = len(recv.gp_xy)
# aspect (max edge / min edge per quad) + signed area signs
def quad_aspects():
    res = []
    for e in range(len(quads)):
        pts = xy[cq[e]]
        edges = [np.hypot(*(pts[(j+1) % 4]-pts[j])) for j in range(4)]
        res.append(max(edges)/min(edges))
    return np.array(res)
asp = quad_aspects()
def signed_areas():
    neg = 0; mn = 1e300
    for e in range(recv.n_el):
        cols = recv.conn[e, :4] if recv.is_quad[e] else recv.conn[e, :3]
        p = xy[cols]; x, y = p[:,0], p[:,1]
        a = 0.5*np.sum(x*np.roll(y,-1)-np.roll(x,-1)*y)
        if a <= 0: neg += 1
        mn = min(mn, a)
    return neg, mn
neg, minarea = signed_areas()
out["ii_mesh_quality_recomputed"] = {"n_nodes": len(xy), "n_quads": len(quads), "n_tris": len(tris), "n_gp": int(recv.n_gp),
    "max_aspect_quad_recomputed": float(asp.max()), "aspect_p99": float(np.quantile(asp, 0.99)), "aspect_median": float(np.median(asp)),
    "diag_max_aspect": diag["mesh_quality_receiver"]["max_aspect_quad"], "neg_signed_area_quads_tris": int(neg),
    "min_signed_area": float(minarea), "diag_min_signed_detJ": diag["mesh_quality_receiver"]["min_signed_detJ_quads_GP_and_center"]}

# (iii) containment vs donor C21
donor = fo.Mesh(str(C21NPZ), "C21")
loc = fo.HostLocator(donor)
contained = np.zeros(recv.n_gp, dtype=bool)
for g in range(recv.n_gp):
    contained[g] = loc.locate(recv.gp_xy[g])[5]
# wake bbox per task: x>=26.5 hole-to-right region; ligament: band near crack path
# crack path approx from donor damage centroid line: use tip from diag (37.68,61.63) + band |y-y_path|<3mm, x in [10, tip_x]
tip = np.array(diag["donor_tip_xy"], dtype=float)
def path_y(x):
    return np.where(x <= 10.0, 70.0, 70.0 + 1.5*np.sin((x-10.0)/12.0))
gx, gy = recv.gp_xy[:,0], recv.gp_xy[:,1]
wake = (gx >= 26.5) & (gx <= tip[0]+2.0) & (np.abs(gy - path_y(np.clip(gx,0,tip[0]))) <= 3.0)
lig = (gx >= 10.0) & (gx <= tip[0]+2.0) & (np.abs(gy - path_y(np.clip(gx,0,tip[0]))) <= 3.0)
def cov(mask):
    n = int(mask.sum()); c = int(contained[mask].sum())
    return {"n_gp_region": n, "contained": c, "pct": (100.0*c/n if n else None)}
out["iii_coverage_recomputed"] = {"donor_npz": str(C21NPZ), "donor_sha256": sha(C21NPZ),
    "donor_counts": {"nodes": len(donor.xy), "els": int(donor.n_el), "gp": int(donor.n_gp)},
    "all_receiver_gp": cov(np.ones(recv.n_gp, dtype=bool)),
    "wake_bbox_x_ge_26.5_band3mm": cov(wake), "right_ligament_x10_to_tip_band3mm": cov(lig),
    "diag_coverage_record": diag["coverage"], "tip_xy_diag": tip.tolist()}

# (iv) local parent-max amplification from NPZ B1/B0
z = np.load(NPZ, allow_pickle=True)
b1 = np.asarray(z["h_B1_vals"], dtype=float); b0 = np.asarray(z["h_B0_vals"], dtype=float)
rat = np.where(b0 > 1e-12, b1/np.maximum(b0, 1e-300), np.nan)
eps = 1e-9
sig = b0 > 0.01  # significant-history subset
out["iv_local_amplification_from_NPZ"] = {
    "n_gp": int(len(b1)), "global_max_B1": float(b1.max()), "global_max_B0": float(b0.max()),
    "global_max_ratio": float(b1.max()/b0.max()) if b0.max() else None,
    "diag_amplification_max_ratio_B1": diag["history"]["amplification_max_ratio_B1"],
    "B1_minus_B0": {"max": float((b1-b0).max()), "min": float((b1-b0).min()), "rms": float(np.sqrt(np.mean((b1-b0)**2))), "mean": float(np.mean(b1-b0)), "frac_B1_gt_B0": float(np.mean(b1 > b0+1e-12))},
    "local_ratio_B1_over_B0_all_finite": {"max": float(np.nanmax(rat)), "p99": float(np.nanquantile(rat, 0.99)), "p999": float(np.nanquantile(rat, 0.999)), "median": float(np.nanmedian(rat)), "rms_ratio_minus1": float(np.sqrt(np.nanmean((rat-1.0)**2)))},
    "local_ratio_significant_B0_gt_0.01": {"n": int(sig.sum()), "max": float(np.max(b1[sig]/b0[sig])), "p99": float(np.quantile(b1[sig]/b0[sig], 0.99)), "median": float(np.median(b1[sig]/b0[sig])), "rms_B1minusB0": float(np.sqrt(np.mean((b1[sig]-b0[sig])**2)))},
    "quantiles_B1": [float(x) for x in np.quantile(b1, [0,0.25,0.5,0.75,0.9,0.99,1])],
    "quantiles_B0": [float(x) for x in np.quantile(b0, [0,0.25,0.5,0.75,0.9,0.99,1])],
    "diag_history": diag["history"],
    "keys_note": "h_B1_keys (elabel,gp1-4) aligned with h_B1_vals/h_B0_vals (86866 GPs); recip_d/u nodal fields separate (22081 nodes)."}

(HERE / "R2_P1_PRECHECKS_RAW.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
print(json.dumps({"i_all_match": out["i_hashes_vs_manifest"]["all_match"],
                    "ii_max_aspect": out["ii_mesh_quality_recomputed"]["max_aspect_quad_recomputed"],
                    "iii_all": out["iii_coverage_recomputed"]["all_receiver_gp"],
                    "iii_wake": out["iii_coverage_recomputed"]["wake_bbox_x_ge_26.5_band3mm"],
                    "iii_lig": out["iii_coverage_recomputed"]["right_ligament_x10_to_tip_band3mm"],
                    "iv_global_ratio": out["iv_local_amplification_from_NPZ"]["global_max_ratio"],
                    "iv_local_max_ratio_sig": out["iv_local_amplification_from_NPZ"]["local_ratio_significant_B0_gt_0.01"]["max"]}, indent=2))
