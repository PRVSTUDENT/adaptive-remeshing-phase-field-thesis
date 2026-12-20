#!/usr/bin/env python3
"""Lightweight, guarded harvester for single-job autonomous driver PBS runs.

Fetches ONLY governed lightweight artifacts (JSON, CSV, logs, manifests,
prepare_meta.json, qstat -xf) via .agents/scripts/Invoke-GuardedSsh.ps1 and
strictly excludes Abaqus binaries (.odb, .dat, .res, .sim, .stt, .msg, .prt,
.sta, .json.gz). Produces a local harvest_audit.json with SHA-256 hashes and
gate-verification summary.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
SSH_SCRIPT = REPO_ROOT / ".agents" / "scripts" / "Invoke-GuardedSsh.ps1"

FORBIDDEN_SUFFIXES = (
    ".odb",
    ".dat",
    ".res",
    ".sim",
    ".pac",
    ".abq",
    ".sel",
    ".stt",
    ".msg",
    ".prt",
    ".sta",
    ".lck",
    ".com",
    ".023",
    ".mdl",
    ".cid",
    ".gz",
    ".tar",
)

TOP_LEVEL_ALLOWLIST = [
    "checkpoint.json",
    "config_snapshot.json",
    "cost_accounting.json",
    "cycle_cost_breakdown.csv",
    "cycle_cost_breakdown.json",
    "driver.log.jsonl",
    "full_history.csv",
    "full_history.json",
    "manifest.json",
    "run_summary.json",
    "donor/coarse_donor/cb_attempt_auth_v1.txt",
    "donor/coarse_donor/cb_exec_mode_v3.txt",
    "donor/coarse_donor/cb_hold_receipt_v3.manifest",
    "donor/coarse_donor/uel_energy_balance.csv",
]

ATTEMPT_LIGHTWEIGHT_GLOBS = [
    "attempts/*/prepare_meta.json",
    "attempts/*/mesh_damage_snapshot.json",
]


def _validate_remote_token(value: str, label: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9._/\-]+", value):
        raise ValueError(f"Unsafe {label}: {value!r}")
    return value


def _is_forbidden_path(rel_path: str) -> bool:
    low = rel_path.lower()
    if low.startswith("/") or ".." in Path(rel_path).parts:
        return True
    return any(low.endswith(suf) for suf in FORBIDDEN_SUFFIXES)


def run_guarded_ssh(remote_cmd: str, repo_root: Path = REPO_ROOT) -> str:
    ssh_script = repo_root / ".agents" / "scripts" / "Invoke-GuardedSsh.ps1"
    if not ssh_script.is_file():
        raise FileNotFoundError(f"Missing guarded SSH wrapper: {ssh_script}")
    proc = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(ssh_script),
            "-RemoteCommand",
            remote_cmd,
        ],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Guarded SSH failed (rc={proc.returncode}) for: {remote_cmd}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc.stdout


def parse_qstat_xf(text: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    patterns = {
        "job_name": r"^\s*Job_Name\s*=\s*(\S+)",
        "job_state": r"^\s*job_state\s*=\s*(\S+)",
        "queue": r"^\s*queue\s*=\s*(\S+)",
        "exit_status": r"^\s*Exit_status\s*=\s*(-?\d+)",
        "walltime": r"^\s*resources_used\.walltime\s*=\s*(\S+)",
        "cput": r"^\s*resources_used\.cput\s*=\s*(\S+)",
        "mem": r"^\s*resources_used\.mem\s*=\s*(\S+)",
        "vmem": r"^\s*resources_used\.vmem\s*=\s*(\S+)",
        "eligible_time": r"^\s*eligible_time\s*=\s*(\S+)",
        "exec_host": r"^\s*exec_host\s*=\s*(\S+)",
    }
    for key, pat in patterns.items():
        m = re.search(pat, text, flags=re.MULTILINE)
        if m:
            val: Any = m.group(1)
            if key == "exit_status":
                val = int(val)
            out[key] = val
    return out


def discover_remote_lightweight_files(
    remote_dir: str,
    job_name: str | None = None,
    repo_root: Path = REPO_ROOT,
) -> list[str]:
    _validate_remote_token(remote_dir, "remote_dir")
    candidates = list(TOP_LEVEL_ALLOWLIST)
    if job_name:
        _validate_remote_token(job_name, "job_name")
        candidates.append(f"submit_{job_name}.log")

    # Query top-level files and attempt prepare_meta.json with bounded explicit globs
    ls_cmd = (
        f"ls -1 {remote_dir}/checkpoint.json {remote_dir}/config_snapshot.json "
        f"{remote_dir}/cost_accounting.json {remote_dir}/cycle_cost_breakdown.csv "
        f"{remote_dir}/cycle_cost_breakdown.json {remote_dir}/driver.log.jsonl "
        f"{remote_dir}/full_history.csv {remote_dir}/full_history.json "
        f"{remote_dir}/manifest.json {remote_dir}/run_summary.json "
        f"{remote_dir}/submit_*.log "
        f"{remote_dir}/donor/coarse_donor/cb_attempt_auth_v1.txt "
        f"{remote_dir}/donor/coarse_donor/cb_exec_mode_v3.txt "
        f"{remote_dir}/donor/coarse_donor/cb_hold_receipt_v3.manifest "
        f"{remote_dir}/donor/coarse_donor/uel_energy_balance.csv "
        f"{remote_dir}/attempts/*/prepare_meta.json "
        f"{remote_dir}/attempts/*/mesh_damage_snapshot.json 2>/dev/null || true"
    )
    raw = run_guarded_ssh(ls_cmd, repo_root=repo_root)
    prefix = remote_dir.rstrip("/") + "/"
    found: list[str] = []
    for line in raw.splitlines():
        s = line.strip()
        if not s or not s.startswith(prefix):
            continue
        rel = s[len(prefix) :]
        if _is_forbidden_path(rel):
            continue
        if rel not in found:
            found.append(rel)
    return sorted(found)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def summarize_harvest(dest_dir: Path, qstat_info: dict[str, Any]) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "schema": "AUTONOMOUS_DRIVER_HARVEST_AUDIT_V1",
        "dest_dir": str(dest_dir),
        "qstat": qstat_info,
        "run_summary": None,
        "history_metrics": None,
        "file_hashes_sha256": {},
        "per_cycle_images": [],
    }

    rs_path = dest_dir / "run_summary.json"
    if rs_path.is_file():
        summary["run_summary"] = json.loads(rs_path.read_text(encoding="utf-8"))

    fh_path = dest_dir / "full_history.csv"
    if fh_path.is_file():
        with fh_path.open("r", encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        accepted_cycles = [
            r for r in rows if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") == "true"
        ]
        rejected_cycles = [
            r for r in rows if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") != "true"
        ]

        def _floats(col: str, subset: list[dict[str, str]]) -> list[float]:
            vals: list[float] = []
            for r in subset:
                v = (r.get(col) or "").strip()
                if v != "":
                    vals.append(float(v))
            return vals

        def _ints(col: str, subset: list[dict[str, str]]) -> list[int]:
            vals: list[int] = []
            for r in subset:
                v = (r.get(col) or "").strip()
                if v != "":
                    vals.append(int(float(v)))
            return vals

        hold_jumps = _floats("rf2_hold_end_jump_pct", accepted_cycles)
        e_el_jumps = _floats("e_el_hold_end_jump_pct", accepted_cycles)
        d_heals = _ints("d_healing_count", accepted_cycles)
        h_heals = _ints("h_healing_count", accepted_cycles)
        ties = _ints("hanging_ties", accepted_cycles)
        elems = _ints("elems", accepted_cycles)
        holes_flags = [
            r.get("holes_untouched", "").strip().lower()
            for r in accepted_cycles
            if r.get("holes_untouched", "").strip() != ""
        ]
        summary["history_metrics"] = {
            "total_rows": len(rows),
            "accepted_cycles": len(accepted_cycles),
            "rejected_attempts": len(rejected_cycles),
            "max_abs_rf2_hold_jump_pct_accepted": (
                max(abs(x) for x in hold_jumps) if hold_jumps else None
            ),
            "max_abs_e_el_hold_jump_pct_accepted": (
                max(abs(x) for x in e_el_jumps) if e_el_jumps else None
            ),
            "total_d_healing_accepted": sum(d_heals),
            "total_h_healing_accepted": sum(h_heals),
            "max_hanging_ties_accepted": max(ties) if ties else None,
            "min_elems_accepted": min(elems) if elems else None,
            "max_elems_accepted": max(elems) if elems else None,
            "all_holes_untouched_accepted": (
                all(f == "true" for f in holes_flags) if holes_flags else None
            ),
        }

    for p in sorted(dest_dir.rglob("*")):
        if p.is_file() and p.name != "harvest_audit.json":
            rel = p.relative_to(dest_dir).as_posix()
            summary["file_hashes_sha256"][rel] = sha256_file(p)

    per_cycle_dir = dest_dir / "figures" / "cycle_mesh_damage"
    if per_cycle_dir.is_dir():
        summary["per_cycle_images"] = sorted(
            p.relative_to(dest_dir).as_posix()
            for p in per_cycle_dir.rglob("*")
            if p.is_file()
        )

    return summary


def _load_snapshot(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    return data


def _snapshot_cycle(data: dict[str, Any], path: Path) -> int:
    c = data.get("cycle")
    try:
        return int(c)
    except (TypeError, ValueError):
        # fall back to parsing attempt_id or 0
        return 0


def render_per_cycle_mesh_damage_images(dest_dir: Path, out_dir: Path | None = None) -> list[str]:
    dest_dir = Path(dest_dir)
    if out_dir is None:
        out_dir = dest_dir / "figures" / "cycle_mesh_damage"
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Collect snapshot files.
    snapshot_files = sorted(dest_dir.rglob("mesh_damage_snapshot.json"))
    entries: list[dict[str, Any]] = []
    for p in snapshot_files:
        data = _load_snapshot(p)
        if data is None:
            continue
        entries.append(
            {
                "path": p,
                "data": data,
                "cycle": _snapshot_cycle(data, p),
                "attempt_id": str(data.get("attempt_id") or p.parent.name),
                "phase": str(data.get("phase") or ""),
            }
        )

    # Dedup per attempt: prefer post_solve, then last sorted.
    groups: dict[str, list[dict[str, Any]]] = {}
    for e in entries:
        groups.setdefault(e["attempt_id"], []).append(e)

    selected: list[dict[str, Any]] = []
    for _attempt, cands in groups.items():
        post = [c for c in cands if c["phase"] == "post_solve"]
        pool = post if post else cands
        chosen = sorted(pool, key=lambda c: str(c["path"]))[-1]
        selected.append(chosen)

    selected.sort(key=lambda e: (e["cycle"], e["attempt_id"]))

    created: list[str] = []
    for e in selected:
        data = e["data"]
        nodes = data.get("nodes")
        quads = data.get("quads") or []
        tris = data.get("tris") or []
        if not nodes or (not quads and not tris):
            continue

        try:
            import matplotlib

            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            from matplotlib.collections import PatchCollection
            from matplotlib.colors import Normalize
            from matplotlib.patches import Polygon
            import numpy as np
        except Exception:
            # matplotlib unavailable; cannot render
            break

        try:
            node_map: dict[int, tuple[float, float]] = {}
            for n in nodes:
                node_map[int(n[0])] = (float(n[1]), float(n[2]))
            d_map: dict[int, float] = {}
            for nd in data.get("d_node") or []:
                d_map[int(nd[0])] = float(nd[1])

            patches = []
            vals: list[float] = []
            for q in quads:
                ids = [int(x) for x in q[1:]]
                if any(i not in node_map for i in ids):
                    continue
                coords = [node_map[i] for i in ids]
                patches.append(Polygon(coords, closed=True))
                ds = [d_map.get(i, 0.0) for i in ids]
                vals.append(float(sum(ds) / len(ds)) if ds else 0.0)
            for t in tris:
                ids = [int(x) for x in t[1:]]
                if any(i not in node_map for i in ids):
                    continue
                coords = [node_map[i] for i in ids]
                patches.append(Polygon(coords, closed=True))
                ds = [d_map.get(i, 0.0) for i in ids]
                vals.append(float(sum(ds) / len(ds)) if ds else 0.0)

            if not patches:
                continue

            fig, ax = plt.subplots(figsize=(6, 6))
            pc = PatchCollection(
                patches,
                array=np.asarray(vals, dtype=float),
                cmap="viridis",
                norm=Normalize(vmin=0.0, vmax=1.0),
                edgecolor="lightgray",
                linewidth=0.5,
            )
            ax.add_collection(pc)
            fig.colorbar(pc, ax=ax, label="damage")

            tip = data.get("tip_xy_mm")
            if isinstance(tip, (list, tuple)) and len(tip) >= 2:
                try:
                    ax.plot(float(tip[0]), float(tip[1]), marker="*", color="red", markersize=12)
                except (TypeError, ValueError):
                    pass

            cycle = e["cycle"]
            attempt_id = e["attempt_id"]
            case_id = data.get("case_id")
            status = data.get("status")
            u2 = data.get("u2_mm")
            max_d = data.get("max_d")
            title = f"{case_id} cycle {cycle} attempt {attempt_id} {status} u2={u2} max_d={max_d}"
            ax.set_title(title)
            ax.set_aspect("equal")
            ax.autoscale_view()

            out_path = out_dir / f"cycle_{cycle:02d}_{attempt_id}_mesh_damage.png"
            fig.tight_layout()
            fig.savefig(out_path, dpi=150)
            plt.close(fig)

            try:
                rel = out_path.relative_to(dest_dir).as_posix()
            except ValueError:
                rel = str(out_path)
            created.append(rel)
        except Exception:
            try:
                plt.close("all")
            except Exception:
                pass
            continue

    return created


def harvest_run(
    job_id: str,
    remote_dir: str,
    dest_dir: Path,
    job_name: str | None = None,
    max_archive_bytes: int = 25 * 1024 * 1024,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    _validate_remote_token(job_id, "job_id")
    _validate_remote_token(remote_dir, "remote_dir")
    dest_dir.mkdir(parents=True, exist_ok=True)

    qstat_text = run_guarded_ssh(f"qstat -xf {job_id}", repo_root=repo_root)
    qstat_path = dest_dir / f"qstat_xf_{job_id}.txt"
    qstat_path.write_text(qstat_text, encoding="utf-8")
    qstat_info = parse_qstat_xf(qstat_text)

    rel_files = discover_remote_lightweight_files(
        remote_dir=remote_dir, job_name=job_name, repo_root=repo_root
    )
    if not rel_files:
        raise RuntimeError(f"No lightweight artifacts found in {remote_dir}")

    safe_slug = re.sub(r"[^A-Za-z0-9_-]+", "_", job_id)
    tmp_tgz = f"/tmp/harvest_{safe_slug}.tgz"
    args = " ".join(rel_files)
    try:
        run_guarded_ssh(f"tar -czf {tmp_tgz} -C {remote_dir} {args}", repo_root=repo_root)
        b64 = run_guarded_ssh(f"base64 -w 0 {tmp_tgz}", repo_root=repo_root).strip()
    finally:
        try:
            run_guarded_ssh(f"rm -f {tmp_tgz}", repo_root=repo_root)
        except Exception:
            pass

    raw = base64.b64decode(b64)
    if len(raw) > max_archive_bytes:
        raise RuntimeError(
            f"Refusing harvest: archive size {len(raw)} bytes exceeds cap {max_archive_bytes}"
        )

    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tf:
        members = tf.getmembers()
        for m in members:
            if not m.isfile() and not m.isdir():
                raise RuntimeError(f"Refusing non-regular tar member: {m.name}")
            if _is_forbidden_path(m.name):
                raise RuntimeError(f"Refusing forbidden artifact in tar: {m.name}")
        tf.extractall(dest_dir)

    rendered_images = render_per_cycle_mesh_damage_images(dest_dir)
    audit = summarize_harvest(dest_dir, qstat_info)
    audit["harvested_remote_files"] = rel_files
    audit["archive_bytes"] = len(raw)
    audit["per_cycle_images_rendered"] = rendered_images
    (dest_dir / "harvest_audit.json").write_text(
        json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return audit


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-id", required=True, help="PBS job ID (e.g. 1430271.mmaster02)")
    parser.add_argument("--remote-dir", required=True, help="Remote scratchtemp run directory")
    parser.add_argument("--dest-dir", required=True, help="Local destination evidence directory")
    parser.add_argument("--job-name", default=None, help="Optional PBS job name")
    parser.add_argument(
        "--max-archive-mb",
        type=float,
        default=25.0,
        help="Safety cap for compressed harvest tarball in MB (default: 25)",
    )
    args = parser.parse_args(argv)

    audit = harvest_run(
        job_id=args.job_id,
        remote_dir=args.remote_dir,
        dest_dir=Path(args.dest_dir),
        job_name=args.job_name,
        max_archive_bytes=int(args.max_archive_mb * 1024 * 1024),
    )
    print(json.dumps(
        {
            "job_id": args.job_id,
            "qstat": audit["qstat"],
            "status": (audit["run_summary"] or {}).get("status"),
            "final_rf2_pct_of_peak": (audit["run_summary"] or {}).get("final_rf2_pct_of_peak"),
            "history_metrics": audit["history_metrics"],
            "file_count": len(audit["file_hashes_sha256"]),
            "archive_bytes": audit["archive_bytes"],
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
