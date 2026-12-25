import csv, gzip, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from transfer_gap_tg06_posm_candidate import compute_receiver_gp_mechanics_and_energies  # noqa: E402

FRAMES = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "fixed_c1_frames.json.gz"
FIXED_CSV = Path(
    r"D:\Master thesis\normal-baselines-20261217\results\validation\normal_baseline_20261218"
    r"\rf_u_export_20261224\normal_case1_1430160_rf_u.csv"
)
OUT = HERE / "C1_FIXED_NORMAL_1430160_ENERGY_RESIDUAL_20261225.json"

data = json.load(gzip.open(str(FRAMES), "rt", encoding="utf-8"))
nodes = {int(k): (float(v[0]), float(v[1])) for k, v in data["nodes"].items()}
quads = {int(k): [int(x) for x in v] for k, v in data["quads"].items()}
tris = {int(k): [int(x) for x in v] for k, v in data["tris"].items()}
mesh = {"nodes": nodes, "quads": quads, "tris": tris}

rows = list(csv.DictReader(FIXED_CSV.open(encoding="utf-8")))
W = 0.0
prev = (0.0, 0.0)
cum = {}
for r in rows:
    u = float(r["u2_mm"]); f = float(r["rf2_kn"])
    W += 0.5 * (prev[1] + f) * (u - prev[0])
    prev = (u, f)
    cum[(int(r["step"]), int(r["increment"]))] = (u, f, W)

out = {}
for fr in data["frames"]:
    u_nodal = {int(k): (float(v[0]), float(v[1])) for k, v in fr["u"].items()}
    d_elem = {int(eid): sum(float(x) for x in gps.values()) / len(gps)
              for eid, gps in fr["sdv1"].items()}
    acc, cnt = {}, {}
    for eid, conn in list(quads.items()) + list(tris.items()):
        de = d_elem.get(eid)
        if de is None:
            continue
        for n in conn:
            acc[n] = acc.get(n, 0.0) + de
            cnt[n] = cnt.get(n, 0) + 1
    d_nodal = {n: acc[n] / cnt[n] for n in acc}
    mech = compute_receiver_gp_mechanics_and_energies(
        receiver_mesh=mesh, u_nodal=u_nodal, d_nodal=d_nodal,
        E_GPa=210.0, nu=0.30, Gc=0.0027, l0=0.0075, k_res=1e-7)
    rp_u2 = float(next(iter(fr["rp_u"].values()))[1])
    rp_rf2 = float(next(iter(fr["rp_rf"].values()))[1])
    u_csv, f_csv, Wc = cum[(int(fr["step"].rsplit("-", 1)[-1]), fr["inc"])]
    E_el = mech["elastic_energy_degraded"]
    E_fr = mech["fracture_energy_at2"]
    key = f"{fr['step']}_inc{fr['inc']}"
    out[key] = {
        "step": fr["step"], "inc": fr["inc"], "rp_u2": rp_u2, "rp_rf2": rp_rf2,
        "csv_u2": u_csv, "csv_rf2": f_csv, "W_ext_kNmm": Wc,
        "E_el_formula_kNmm": E_el, "E_fr_formula_kNmm": E_fr,
        "E_el_plus_E_fr_kNmm": E_el + E_fr, "E_el_half_RF_u_kNmm": 0.5 * rp_u2 * rp_rf2,
        "energy_residual_kNmm": Wc - (E_el + E_fr),
        "energy_residual_pct_W": 100.0 * (Wc - (E_el + E_fr)) / Wc if Wc else None,
        "domain_area": mech["domain_area"],
    }
OUT.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
print("WROTE", OUT)
