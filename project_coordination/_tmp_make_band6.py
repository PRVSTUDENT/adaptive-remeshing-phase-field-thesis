import hashlib
import json
import re
import shutil
from pathlib import Path

root = Path(r"D:\Master thesis\normal-baselines-20261217")
base = root / "models/pandey_kumar_mode1/normal_baseline_20261217"
src = base / "benchmark_longq/case3_band5"
dst = base / "benchmark_longq/case3_band6"
if dst.exists():
    raise SystemExit("exists")
shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.odb", "*.dat", "*.msg", "*.sta", "*.sim", "*.res", "*.stt", "*.mdl", "*.cax"))

def sha_up(p):
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()

old_deck = sha_up(src / "solve/PK_NORMAL_R3_CASE3.inp")
for kind in ("dc", "solve"):
    d = dst / kind
    for p in d.iterdir():
        if p.name.endswith(".sha256") or p.suffix in {".txt", ".json", ".pbs", ".sh", ".py", ".inp"}:
            b = p.read_bytes().replace(b"CASE3_BAND5", b"CASE3_BAND6").replace(b"case3_band5", b"case3_band6").replace(b"BAND5_EQ", b"BAND6_EQ").replace(b"band5_eq", b"band6_eq")
            p.write_bytes(b)
    for p in list(d.iterdir()):
        n = p.name.replace("CASE3_BAND5", "CASE3_BAND6").replace("case3_band5", "case3_band6")
        if n != p.name:
            p.rename(d / n)
    inp = d / "PK_NORMAL_R3_CASE3.inp"
    t = inp.read_text(encoding="utf-8")
    assert ".001, 1.0, 1.0e-11, .001\n" in t and "20, 20, 25, 35, 30, 4, 50, 10\n" in t
    t = t.replace(".001, 1.0, 1.0e-11, .001\n", ".001, 1.0, 1.0e-6, .005\n")
    t = t.replace("20, 20, 25, 35, 30, 4, 50, 10\n", "20, 20, 25, 35, 30, 15, 50, 10\n")
    inp.write_bytes(t.encode("utf-8"))
    dksha = sha_up(inp)
    pbs = next(d.glob("submit_*.pbs"))
    t = pbs.read_text(encoding="utf-8").replace(old_deck, dksha)
    pbs.write_bytes(t.encode("utf-8"))
    for nm in ("cb_attempt_auth_v1.txt", "cb_exec_mode_v3.txt"):
        p = d / nm
        t = re.sub(r"(?m)^deck_sha256=.*$", "deck_sha256=" + dksha, p.read_text(encoding="utf-8"))
        p.write_bytes(t.encode("utf-8"))
    (d / "cb_attempt_auth_v1.sha256").write_bytes((sha_up(d / "cb_attempt_auth_v1.txt") + "\n").encode("ascii"))
    (d / "cb_obstacle_v1.sha256").write_bytes((sha_up(d / "cb_obstacle_v1.txt") + "\n").encode("ascii"))
    ex = d / "cb_exec_mode_v3.txt"
    t = re.sub(r"(?m)^auth_sha256=.*$", "auth_sha256=" + sha_up(d / "cb_attempt_auth_v1.txt"), ex.read_text(encoding="utf-8"))
    ex.write_bytes(t.encode("utf-8"))
    (d / "cb_exec_mode_v3.sha256").write_bytes((sha_up(ex) + "\n").encode("ascii"))

prior = None
for kind in ("dc", "solve"):
    d = dst / kind
    mp = next(d.glob("*_MANIFEST.json"))
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["attempt_id"] = "pk_norm_r3_case3_band6_eq_dc-0001" if kind == "dc" else "pk_norm_r3_case3_band6_eq-0001"
    m["auth_id"] = "PK_NORM_R3_CASE3_BAND6_EQ_DC-AUTH-0001" if kind == "dc" else "PK_NORM_R3_CASE3_BAND6_EQ-AUTH-0001"
    m["reservation_id"] = "RES-PK_NORM_R3_CASE3_BAND6_EQ_DC-0001" if kind == "dc" else "RES-PK_NORM_R3_CASE3_BAND6_EQ-0001"
    m["jobs"][0]["attempt_id"] = m["attempt_id"]
    for nm in ("cb_attempt_auth_v1.txt", "cb_exec_mode_v3.txt"):
        p = d / nm
        t = p.read_text(encoding="utf-8")
        t = re.sub(r"(?m)^attempt=.*$", "attempt=" + m["attempt_id"], t)
        t = re.sub(r"(?m)^auth_id=.*$", "auth_id=" + m["auth_id"], t)
        t = re.sub(r"(?m)^job=.*$", "job=" + m["jobs"][0]["id"], t)
        p.write_bytes(t.encode("utf-8"))
    (d / "cb_attempt_auth_v1.sha256").write_bytes((sha_up(d / "cb_attempt_auth_v1.txt") + "\n").encode("ascii"))
    ex = d / "cb_exec_mode_v3.txt"
    t = re.sub(r"(?m)^auth_sha256=.*$", "auth_sha256=" + sha_up(d / "cb_attempt_auth_v1.txt"), ex.read_text(encoding="utf-8"))
    ex.write_bytes(t.encode("utf-8"))
    (d / "cb_exec_mode_v3.sha256").write_bytes((sha_up(ex) + "\n").encode("ascii"))
    m["launched_deck_sha256"] = sha_up(d / "PK_NORMAL_R3_CASE3.inp")
    m["jobs"][0]["command_sha256"] = hashlib.sha256(m["jobs"][0]["command"].encode()).hexdigest()
    m["files"] = {k: hashlib.sha256((d / k).read_bytes()).hexdigest() for k in m["files"]}
    m["contract_summary"]["contract_files"] = {k: m["files"][k] for k in m["files"] if k.startswith("cb_")}
    if kind == "solve":
        m["predecessor_dc_manifest_sha256"] = prior
    mp.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    if kind == "dc":
        prior = sha_up(mp)
    print(kind, sha_up(mp)[:16], "deck", m["launched_deck_sha256"][:12])
