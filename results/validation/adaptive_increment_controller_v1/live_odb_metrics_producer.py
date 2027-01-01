# -*- coding: utf-8 -*-
"""Automatic ODB-to-live-metrics producer for Predictive V4/V4.1 early abort.

Python 2.7 / Abaqus Python compatible: no pathlib, type annotations, f-strings,
encoding= arguments, os.replace, or Python-3-only syntax. Runs under Abaqus
Python on the compute node while the solver is active. Periodically opens the
ODB read-only, extracts the latest available frame SDV1 damage, estimates
element characteristic h from the ODB mesh, and flags d>=threshold damage
incident to elements with h>l0/2. Writes an atomically renamed JSON feed
consumed by AbaqusBackend._early_abort_feed_check(). No hard-coded geometry.
"""
import argparse
import json
import math
import os
import time


def _atomic_write(path, payload):
    if not isinstance(path, (str, bytes)):
        path = str(path)
    data = json.dumps(payload, separators=(",", ":"))
    if not isinstance(data, bytes):
        data = data.encode("utf-8")
    tmp = path + ".tmp"
    f = None
    try:
        f = open(tmp, "wb")
        f.write(data)
        f.close()
        f = None
        last_exc = None
        for _ in range(60):
            try:
                os.rename(tmp, path)
                return
            except OSError as exc:
                last_exc = exc
                try:
                    if os.path.exists(path):
                        os.remove(path)
                    os.rename(tmp, path)
                    return
                except Exception:
                    time.sleep(0.01)
        try:
            f2 = open(path, "wb")
            f2.write(data)
            f2.close()
            if os.path.exists(tmp):
                os.remove(tmp)
            return
        except Exception:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except Exception:
                pass
            if last_exc is not None:
                raise last_exc
            raise RuntimeError("atomic feed write failed")
    finally:
        if f is not None:
            try:
                f.close()
            except Exception:
                pass


def compute_live_observation(nodes_xy, elements, element_damage, l0,
                             damage_threshold=0.30, increment=0):
    coarse_incident = set()
    outside_nodes = set()
    max_d = 0.0
    n_damaged = 0
    for eid, conn in elements.items():
        d = float(element_damage.get(eid, 0.0))
        if d < damage_threshold - 1e-12:
            continue
        pts = [nodes_xy[int(n)] for n in conn if int(n) in nodes_xy]
        if len(pts) < 3:
            continue
        area = 0.0
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            area += x1 * y2 - x2 * y1
        h = math.sqrt(max(0.0, abs(area) * 0.5))
        n_damaged += 1
        max_d = max(max_d, d)
        if h > 0.5 * l0 + 1e-12:
            coarse_incident.add(int(eid))
            for n in conn:
                outside_nodes.add(int(n))
    outside_ids = sorted(int(n) for n in outside_nodes)
    outside_xy = [[float(nodes_xy[n][0]), float(nodes_xy[n][1])]
                  for n in outside_ids if n in nodes_xy]
    return {
        "increment": int(increment),
        "damage_threshold": float(damage_threshold),
        "damaged_elems": int(n_damaged),
        "damage_outside_refined_new_nodes": int(len(outside_nodes)),
        "damage_outside_refined_new_max_d": float(max_d if outside_nodes else 0.0),
        "damage_outside_refined_new_node_ids": outside_ids,
        "damage_outside_refined_new_node_xy_mm": outside_xy,
        "coarse_h_incident_elems": int(len(coarse_incident)),
        "coarse_h_incident_node_xy_mm": outside_xy,
        "tip_ahead_4l0_coarse_elems": 0,
        "n_coarse_elems": 0,
        "producer": "automatic_odb_live_metrics_v4",
    }


def _lookup_repository_item(repo, name):
    try:
        if name in list(repo.keys()):
            return repo[name]
    except Exception:
        pass
    try:
        return repo[name]
    except Exception:
        return None


def _extract_odb_frame(odb_path, l0, threshold):
    import odbAccess
    odb = odbAccess.openOdb(path=odb_path, readOnly=True)
    try:
        asm = odb.rootAssembly
        inst_keys = list(asm.instances.keys())
        if not inst_keys:
            return None
        inst = asm.instances[inst_keys[0]]
        nodes_xy = {}
        for n in inst.nodes:
            nodes_xy[int(n.label)] = (float(n.coordinates[0]), float(n.coordinates[1]))
        elements = {}
        for e in inst.elements:
            conn = [int(x) for x in e.connectivity]
            if len(conn) >= 3:
                elements[int(e.label)] = conn
        last_fr = None
        last_step = None
        try:
            step_iter = odb.steps.items()
        except Exception:
            step_iter = [(sname, odb.steps[sname]) for sname in odb.steps.keys()]
        for sname, step in step_iter:
            if step.frames:
                last_fr = step.frames[-1]
                last_step = sname
        if last_fr is None:
            return None
        sdv = _lookup_repository_item(last_fr.fieldOutputs, "SDV1")
        if sdv is None:
            return None
        ed = {}
        for v in sdv.values:
            eid = int(v.elementLabel)
            raw = v.data
            val = float(raw[0] if isinstance(raw, (list, tuple)) else raw)
            if val > ed.get(eid, -1e9):
                ed[eid] = val
        inc = int(last_fr.incrementNumber)
        obs = compute_live_observation(nodes_xy, elements, ed, l0, threshold, inc)
        obs["step"] = last_step
        return obs
    finally:
        try:
            odb.close()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--odb", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--l0", type=float, required=True)
    ap.add_argument("--damage-threshold", type=float, default=0.30)
    ap.add_argument("--interval", type=float, default=15.0)
    ap.add_argument("--max-seconds", type=float, default=14400.0)
    ap.add_argument("--stop-file", default="")
    a = ap.parse_args()
    out = a.out
    stop = a.stop_file if a.stop_file else None
    t0 = time.time()
    observations = []
    last_inc = None
    _atomic_write(out, {"schema": "V4_LIVE_METRICS_FEED_V1",
                        "observations": observations,
                        "producer": "automatic_odb_live_metrics_v4"})
    while time.time() - t0 < a.max_seconds:
        if stop and os.path.exists(stop):
            break
        try:
            if os.path.exists(a.odb) and os.path.getsize(a.odb) > 0:
                o = _extract_odb_frame(a.odb, a.l0, a.damage_threshold)
                if o and o.get("increment") != last_inc:
                    last_inc = o.get("increment")
                    observations.append(o)
                    _atomic_write(out, {"schema": "V4_LIVE_METRICS_FEED_V1",
                                        "observations": observations,
                                        "producer": "automatic_odb_live_metrics_v4"})
        except Exception as exc:
            _atomic_write(out, {"schema": "V4_LIVE_METRICS_FEED_V1",
                                "observations": observations,
                                "producer": "automatic_odb_live_metrics_v4",
                                "last_probe_error": "%s:%s" % (type(exc).__name__, exc)})
        time.sleep(max(1.0, float(a.interval)))


if __name__ == "__main__":
    main()
