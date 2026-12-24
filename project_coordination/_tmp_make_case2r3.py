import hashlib
import json
import re
import shutil
from pathlib import Path

root = Path(r"D:\Master thesis\normal-baselines-20261217")
base = root / "models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_longq"
src = base / "case2"
dst = base / "case2r3"
if dst.exists():
    raise SystemExit("exists")
shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.odb", "*.dat", "*.msg", "*.sta", "*.sim", "*.res", "*.stt", "*.mdl", "*.cax", "*.023", "*.com"))

def sha_up(p):
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()

REPL = [(b"CASE2R2_LONGQ", b"CASE2R3_LONGQ"), (b"case2r2_longq", b"case2r3_longq"),
        (b"CASE2R2", b"CASE2R3"), (b"case2r2", b"case2r3")]
old_decks = {}
for kind in ("dc", "solve"):
    d = dst / kind
    old_decks[kind] = sha_up(d / "PK_NORMAL_R3_CASE2.inp")
    for p in d.iterdir():
        if p.name.endswith(".sha256") or p.suffix in {".txt", ".json", ".pbs", ".sh", ".py", ".inp"}:
            b = p.read_bytes()
            for a, c in REPL:
                b = b.replace(a, c)
            p.write_bytes(b)
    for p in list(d.iterdir()):
        n = p.name
        for a, c in [(a.decode(), c.decode()) for a, c in REPL]:
            n = n.replace(a, c)
        if n != p.name:
            p.rename(d / n)
    inp = d / "PK_NORMAL_R3_CASE2.inp"
    t = inp.read_text(encoding="utf-8")
    assert "*RESTART" not in t.upper()
    assert t.count("*OUTPUT, FIELD, FREQUENCY=20") == 2
    t = t.replace("*OUTPUT, FIELD, FREQUENCY=20", "*OUTPUT, FIELD, FREQUENCY=100")
    inp.write_bytes(t.encode("utf-8"))
    dksha = sha_up(inp)
    pbs = next(d.glob("submit_*.pbs"))
    t = pbs.read_text(encoding="utf-8").replace(old_decks[kind], dksha)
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
    m["attempt_id"] = ("pk_norm_r3_case2r3_longq_eq_dc-0001" if kind == "dc" else "pk_norm_r3_case2r3_longq_eq-0001")
    m["auth_id"] = ("PK_NORM_R3_CASE2R3_LONGQ_EQ_DC-AUTH-0001" if kind == "dc" else "PK_NORM_R3_CASE2R3_LONGQ_EQ-AUTH-0001")
    m["reservation_id"] = ("RES-PK_NORM_R3_CASE2R3_LONGQ_EQ_DC-0001" if kind == "dc" else "RES-PK_NORM_R3_CASE2R3_LONGQ_EQ-0001")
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
    m["launched_deck_sha256"] = sha_up(d / "PK_NORMAL_R3_CASE2.inp")
    m["jobs"][0]["command_sha256"] = hashlib.sha256(m["jobs"][0]["command"].encode()).hexdigest()
    m["files"] = {k: hashlib.sha256((d / k).read_bytes()).hexdigest() for k in m["files"]}
    m["contract_summary"]["contract_files"] = {k: m["files"][k] for k in m["files"] if k.startswith("cb_")}
    if kind == "solve":
        m["predecessor_dc_manifest_sha256"] = prior
    mp.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    if kind == "dc":
        prior = sha_up(mp)
    print(kind, sha_up(mp)[:16], "deck", m["launched_deck_sha256"][:12], m["remote_run_dir"])
