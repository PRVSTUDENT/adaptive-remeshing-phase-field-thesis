"""Automatic ODB-to-live-metrics producer for Predictive V4 early abort.

Runs under Abaqus Python on the compute node while the solver is active. It
periodically opens the ODB read-only, extracts the latest available frame SDV1
damage, estimates element characteristic h from the ODB mesh, and flags
d>=threshold damage incident to elements with h>l0/2. Writes atomic JSON feed
consumed by AbaqusBackend._early_abort_feed_check(). No hard-coded geometry.
"""
from __future__ import annotations
import argparse, json, math, os, time
from pathlib import Path

def _atomic_write(path: Path, payload: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    last_exc = None
    for _ in range(60):
        try:
            os.replace(tmp, path)
            return
        except PermissionError as exc:
            last_exc = exc
            time.sleep(0.01)
    try:
        path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    except Exception:
        try: tmp.unlink()
        except Exception: pass
        raise last_exc if last_exc else RuntimeError("atomic feed write failed")

def compute_live_observation(nodes_xy, elements, element_damage, l0: float, damage_threshold: float = 0.30, increment: int = 0):
    """Pure metric reducer from mesh+element SDV1 damage (no odbAccess import)."""
    coarse_incident = set(); outside_nodes = set(); max_d = 0.0; n_damaged = 0
    for eid, conn in elements.items():
        d = float(element_damage.get(eid, 0.0))
        if d < damage_threshold - 1e-12:
            continue
        pts = [nodes_xy[int(n)] for n in conn if int(n) in nodes_xy]
        if len(pts) < 3:
            continue
        area = 0.0
        for i, (x1, y1) in enumerate(pts):
            x2, y2 = pts[(i + 1) % len(pts)]
            area += x1 * y2 - x2 * y1
        h = math.sqrt(max(0.0, abs(area) * 0.5))
        n_damaged += 1; max_d = max(max_d, d)
        if h > 0.5 * l0 + 1e-12:
            coarse_incident.add(int(eid))
            for n in conn:
                outside_nodes.add(int(n))
    return {
        "increment": int(increment),
        "damage_threshold": float(damage_threshold),
        "damaged_elems": int(n_damaged),
        "damage_outside_refined_new_nodes": int(len(outside_nodes)),
        "damage_outside_refined_new_max_d": float(max_d if outside_nodes else 0.0),
        "coarse_h_incident_elems": int(len(coarse_incident)),
        "tip_ahead_4l0_coarse_elems": 0,
        "n_coarse_elems": 0,
        "producer": "automatic_odb_live_metrics_v4",
    }

def _extract_odb_frame(odb_path: str, l0: float, threshold: float):
    import odbAccess  # available only under Abaqus Python
    odb = odbAccess.openOdb(path=odb_path, readOnly=True)
    try:
        asm = odb.rootAssembly
        inst = asm.instances[list(asm.instances.keys())[0]]
        nodes_xy = {int(n.label): (float(n.coordinates[0]), float(n.coordinates[1])) for n in inst.nodes}
        elements = {}
        for e in inst.elements:
            conn = [int(x) for x in e.connectivity]
            if len(conn) >= 3:
                elements[int(e.label)] = conn
        last_fr = None; last_step = None
        for sname, step in odb.steps.items():
            if step.frames:
                last_fr = step.frames[-1]; last_step = sname
        if last_fr is None:
            return None
        sdv = last_fr.fieldOutputs.get("SDV1")
        if sdv is None:
            return None
        ed = {}
        for v in sdv.values:
            eid = int(v.elementLabel); val = float(v.data)
            if val > ed.get(eid, -1e9):
                ed[eid] = val
        inc = int(last_fr.incrementNumber)
        obs = compute_live_observation(nodes_xy, elements, ed, l0, threshold, inc)
        obs["step"] = last_step
        return obs
    finally:
        try: odb.close()
        except Exception: pass

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--odb", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--l0", type=float, required=True); ap.add_argument("--damage-threshold", type=float, default=0.30)
    ap.add_argument("--interval", type=float, default=15.0); ap.add_argument("--max-seconds", type=float, default=14400.0)
    ap.add_argument("--stop-file", default="")
    a = ap.parse_args(); out = Path(a.out); stop = Path(a.stop_file) if a.stop_file else None
    t0 = time.time(); observations = []; last_inc = None
    while time.time() - t0 < a.max_seconds:
        if stop and stop.exists():
            break
        try:
            if os.path.exists(a.odb) and os.path.getsize(a.odb) > 0:
                o = _extract_odb_frame(a.odb, a.l0, a.damage_threshold)
                if o and o.get("increment") != last_inc:
                    last_inc = o.get("increment"); observations.append(o)
                    _atomic_write(out, {"schema": "V4_LIVE_METRICS_FEED_V1", "observations": observations})
        except Exception as exc:
            _atomic_write(out, {"schema": "V4_LIVE_METRICS_FEED_V1", "observations": observations,
                                "last_probe_error": f"{type(exc).__name__}:{exc}"})
        time.sleep(max(1.0, float(a.interval)))

if __name__ == "__main__":
    main()
