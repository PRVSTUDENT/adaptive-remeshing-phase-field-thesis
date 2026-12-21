#!/usr/bin/env python3
"""Generate the CASE3_BAND guarded package from the Case 3 longq template."""
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "results/validation/cross_benchmark_resolution_v2"))
import shared_deck_and_pkg_builder_v2 as shared

BASE = ROOT / "models/pandey_kumar_mode1/normal_baseline_20261217"
SRC = BASE / "benchmark_longq/case3"
DST = BASE / "benchmark_longq/case3_band"
DECK_SRC = BASE / "case3_band_riks/PK_NORMAL_R3_CASE3_BAND_FRAMEWORK_RIKS.inp"
UEL_NAME = "f42_mixed_uel_committed_obstacle_exp_v5_r3.for"
ANCHOR = "E76B563DAF3817B7392A6194A6CF56056EB9032C0F78C352BF2E13AD715953B5"
OLD = "CASE3_LONGQ"
NEW = "CASE3_BAND"
OLD_LOWER = "case3_longq"
NEW_LOWER = "case3_band"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest().upper()


def parse_phase_quads(deck):
    quads = {}
    mode = False
    for raw in deck.open("r", encoding="utf-8", errors="replace"):
        s = raw.strip()
        if not s:
            continue
        u = s.upper()
        if u.startswith("*ELEMENT") and "PHASE_QUAD" in u:
            mode = True
            continue
        if u.startswith("*"):
            mode = False
            continue
        if mode:
            p = [t.strip() for t in s.split(",")]
            quads[int(p[0])] = tuple(int(x) for x in p[1:5])
    return quads


def sub(text):
    return text.replace(OLD, NEW).replace(OLD_LOWER, NEW_LOWER)


def main():
    if DST.exists():
        raise SystemExit("destination exists: " + str(DST))
    a6 = shared._load_a6_module()
    quads = parse_phase_quads(DECK_SRC)
    ne = len(quads)
    ids = set(quads)
    assert ids == set(range(1, ne + 1)), "non-contiguous element ids"
    nodes = sorted({n for c in quads.values() for n in c})
    nn = max(nodes)
    assert nodes == list(range(1, nn + 1)), "non-contiguous node ids"

    elems = [(i, 1, 4, quads[i]) for i in range(1, ne + 1)]
    bounds = [(i, 0.0, 1.0) for i in range(1, nn + 1)]
    dlb, conn = a6.obst_digests(nn, bounds, elems)
    conn_txt = "\n".join("%d %d %d %s" % (e, j, k, " ".join(map(str, c))) for e, j, k, c in elems)
    mesh_sha = hashlib.sha256(conn_txt.encode("ascii")).hexdigest().upper()

    dst_dc, dst_solve = DST / "dc", DST / "solve"
    prior_dc_sha = None
    for kind in ("dc", "solve"):
        sdir = SRC / kind
        ddir = dst_dc if kind == "dc" else dst_solve
        ddir.mkdir(parents=True, exist_ok=False)
        for fn in [UEL_NAME, "job_notifications.sh", "n2_execution_guard.py",
                   "cb_obstacle_v1.sha256"]:
            shutil.copyfile(sdir / fn, ddir / fn)
        shutil.copyfile(DECK_SRC, ddir / "PK_NORMAL_R3_CASE3.inp")
        deck_sha = sha(ddir / "PK_NORMAL_R3_CASE3.inp")

        obst = ddir / "cb_obstacle_v1.txt"
        with obst.open("w", encoding="ascii", newline="\n") as f:
            f.write("A6OBSTACLE v1\nuel_anchor=%s\nnphys=%d\nnnode=%d\nmesh_sha256=%s\n"
                    "d_lb_digest=%s\nconn_digest=%s\nBEGIND_LB\n"
                    % (ANCHOR, ne, nn, mesh_sha, a6.hex16(dlb), a6.hex16(conn)))
            for i in range(1, nn + 1):
                f.write("%d 0 1\n" % i)
            f.write("ENDOFD_LB\nBEGINCONN\n" + conn_txt + "\nENDOFCONN\nENDOFOBSTACLE\n")
        (ddir / "cb_obstacle_v1.sha256").write_text(sha(obst) + "\n", encoding="ascii")

        old_auth_sha = sha(sdir / "cb_attempt_auth_v1.txt")
        auth = sub((sdir / "cb_attempt_auth_v1.txt").read_text(encoding="utf-8"))
        auth = re.sub(r"(?m)^deck_sha256=.*$", "deck_sha256=" + deck_sha, auth)
        auth = re.sub(r"(?m)^mesh_sha256=.*$", "mesh_sha256=" + mesh_sha, auth)
        auth_path = ddir / "cb_attempt_auth_v1.txt"
        auth_path.write_text(auth, encoding="utf-8")
        new_auth_sha = sha(auth_path)
        (ddir / "cb_attempt_auth_v1.sha256").write_text(new_auth_sha + "\n", encoding="utf-8")

        mode = sub((sdir / "cb_exec_mode_v3.txt").read_text(encoding="utf-8"))
        mode = re.sub(r"(?m)^nphys=.*$", "nphys=%d" % ne, mode)
        mode = re.sub(r"(?m)^deck_sha256=.*$", "deck_sha256=" + deck_sha, mode)
        mode = re.sub(r"(?m)^mesh_sha256=.*$", "mesh_sha256=" + mesh_sha, mode)
        assert mode.count(old_auth_sha.upper()) == 1
        mode = mode.replace(old_auth_sha.upper(), new_auth_sha)
        mode_path = ddir / "cb_exec_mode_v3.txt"
        mode_path.write_text(mode, encoding="utf-8")
        (ddir / "cb_exec_mode_v3.sha256").write_text(sha(mode_path) + "\n", encoding="utf-8")

        pbs_old = next(sdir.glob("submit_*.pbs"))
        pbs_name = sub(pbs_old.name)
        pbs = sub(pbs_old.read_text(encoding="utf-8"))
        if kind == "solve":
            assert pbs.count("#PBS -l walltime=168:00:00") == 1
        (ddir / pbs_name).write_text(pbs, encoding="utf-8")

        man_old = next(sdir.glob("*_MANIFEST.json"))
        man = json.loads(sub(man_old.read_text(encoding="utf-8")))
        job = man["jobs"][0]
        job["walltime_hours"] = 1 if kind == "dc" else 168
        job["command"] = sub(job["command"])
        job["command_sha256"] = hashlib.sha256(job["command"].encode()).hexdigest()
        job["pbs"] = pbs_name
        man["controller_entrypoint"] = (
            "powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 "
            "-ManifestPath " + str((ddir / sub(man_old.name)).relative_to(ROOT)).replace("/", "\\"))
        man["remote_run_dir"] = man["remote_run_dir"].replace(OLD_LOWER, NEW_LOWER)
        man["launched_deck_sha256"] = deck_sha
        man["canonical_mesh_sha256"] = mesh_sha
        man["nphys"] = ne
        man["nnode"] = nn
        man["deck_stats"] = dict(man.get("deck_stats", {}))
        man["deck_stats"]["n_phys"] = ne
        man["deck_stats"]["n_nodes"] = nn
        man["deck_stats"]["inp_sha256"] = deck_sha
        man["purpose"] = ("Stage-1 DATACHECK for the 168h CASE3_BAND RIKS normal benchmark "
                          "(152,876-quad band mesh, h<=0.1425 band); completion unproven." if kind == "dc"
                          else "168h CASE3_BAND RIKS normal benchmark (152,876-quad band mesh); "
                               "severance RF2<=5% of peak; completion unproven.")
        job["purpose"] = man["purpose"]
        man["contract_summary"] = dict(man.get("contract_summary", {}))
        man["contract_summary"]["d_lb_digest"] = a6.hex16(dlb)
        man["contract_summary"]["conn_digest"] = a6.hex16(conn)
        names = ["PK_NORMAL_R3_CASE3.inp", UEL_NAME, "job_notifications.sh",
                 "n2_execution_guard.py", pbs_name, "cb_exec_mode_v3.txt",
                 "cb_exec_mode_v3.sha256", "cb_attempt_auth_v1.txt",
                 "cb_attempt_auth_v1.sha256", "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256"]
        man["files"] = {fn: sha(ddir / fn) for fn in names}
        man["contract_summary"]["contract_files"] = {
            fn: man["files"][fn] for fn in names if fn.startswith("cb_")}
        if kind == "solve":
            man["predecessor_dc_manifest_sha256"] = prior_dc_sha
        man_path = ddir / sub(man_old.name)
        man_path.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
        if kind == "dc":
            prior_dc_sha = sha(man_path)
        print(kind, ne, nn, deck_sha[:12], sha(man_path)[:12])
    print("done")


if __name__ == "__main__":
    main()
