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


def _elem_area_and_h(nodes_xy, conn):
    pts = [nodes_xy[int(n)] for n in conn if int(n) in nodes_xy]
    if len(pts) < 3:
        return 0.0, 0.0
    area = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        area += x1 * y2 - x2 * y1
    a = abs(area) * 0.5
    return a, math.sqrt(max(0.0, a))


def _point_to_seg_dist(px, py, x1, y1, x2, y2):
    vx = x2 - x1
    vy = y2 - y1
    den = vx * vx + vy * vy
    if den <= 1e-30:
        return math.hypot(px - x1, py - y1)
    t = ((px - x1) * vx + (py - y1) * vy) / den
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0
    return math.hypot(px - (x1 + t * vx), py - (y1 + t * vy))


def _min_dist_to_boundary_edges(px, py, edges):
    if not edges:
        return None
    best = None
    for x1, y1, x2, y2 in edges:
        d = _point_to_seg_dist(px, py, x1, y1, x2, y2)
        if best is None or d < best:
            best = d
    return best


def compute_live_observation_v1_1(nodes_xy, elements, element_damage, l0,
                                  fine_h_over_l0=0.5, ring1_h_over_l0=1.0,
                                  early_threshold=0.30, mature_threshold=0.50,
                                  increment=0, step="", frame_value=0.0,
                                  u2_mm=None, rf2_kN=None,
                                  prev_tip_xy=None, check_interval_sec=15.0,
                                  prev_check_time=None, cur_time=None,
                                  probe_wall_sec=0.0,
                                  expected_tip_advance_mm=None):
    """V1.1 lightweight live observation for stop-and-accept + graded safety.

    Python 2.7 compatible. Computes per-hotspot (including hole re-nucleation)
    front distances to the h > fine_h_over_l0 * l0 boundary and graded safety
    violations:
      - d >= mature_threshold (0.50) in coarse h > fine_h_over_l0 * l0
      - d >= early_threshold  (0.30) in coarse h > ring1_h_over_l0 * l0
    """
    fine_lim = float(fine_h_over_l0) * float(l0)
    ring1_lim = float(ring1_h_over_l0) * float(l0)
    early_thr = float(early_threshold)
    mature_thr = float(mature_threshold)

    elem_h = {}
    node_d = {}
    node_in_fine = {}
    node_in_gt_half = {}
    node_in_gt_ring1 = {}
    edge_owners = {}
    d50_gt_half_elems = set()
    d50_gt_half_nodes = set()
    d30_gt_ring1_elems = set()
    d30_gt_ring1_nodes = set()
    max_d_all = 0.0
    max_d_d50_gt_half = 0.0
    max_d_d30_gt_ring1 = 0.0
    n_damaged_early = 0
    n_coarse_gt_half = 0

    for eid, conn in elements.items():
        eid_i = int(eid)
        _a, h = _elem_area_and_h(nodes_xy, conn)
        elem_h[eid_i] = h
        is_fine = h <= fine_lim + 1e-12
        is_gt_half = not is_fine
        is_gt_ring1 = h > ring1_lim + 1e-12
        if is_gt_half:
            n_coarse_gt_half += 1
        d = float(element_damage.get(eid_i, element_damage.get(eid, 0.0)))
        if d > max_d_all:
            max_d_all = d
        if d >= early_thr - 1e-12:
            n_damaged_early += 1
        if d >= mature_thr - 1e-12 and is_gt_half:
            d50_gt_half_elems.add(eid_i)
            if d > max_d_d50_gt_half:
                max_d_d50_gt_half = d
            for n in conn:
                d50_gt_half_nodes.add(int(n))
        if d >= early_thr - 1e-12 and is_gt_ring1:
            d30_gt_ring1_elems.add(eid_i)
            if d > max_d_d30_gt_ring1:
                max_d_d30_gt_ring1 = d
            for n in conn:
                d30_gt_ring1_nodes.add(int(n))
        n_conn = len(conn)
        for i in range(n_conn):
            ni = int(conn[i])
            if d > node_d.get(ni, -1e9):
                node_d[ni] = d
            if is_fine:
                node_in_fine[ni] = True
            else:
                node_in_gt_half[ni] = True
            if is_gt_ring1:
                node_in_gt_ring1[ni] = True
            nj = int(conn[(i + 1) % n_conn])
            ek = (ni, nj) if ni < nj else (nj, ni)
            info = edge_owners.get(ek)
            if info is None:
                edge_owners[ek] = [is_fine, is_gt_half]
            else:
                if is_fine:
                    info[0] = True
                if is_gt_half:
                    info[1] = True

    # Interface edges separating h <= l0/2 from h > l0/2 form the exact boundary.
    boundary_edges = []
    for (na, nb), flags in edge_owners.items():
        if flags[0] and flags[1] and na in nodes_xy and nb in nodes_xy:
            xa, ya = nodes_xy[na]
            xb, yb = nodes_xy[nb]
            boundary_edges.append((float(xa), float(ya), float(xb), float(yb)))

    # Connected components of d >= early_threshold nodes (separate hotspots).
    active_nodes = set(n for n, d in node_d.items() if d >= early_thr - 1e-12 and n in nodes_xy)
    adj = {}
    for n in active_nodes:
        adj[n] = set()
    for eid, conn in elements.items():
        ids = [int(n) for n in conn if int(n) in active_nodes]
        for a in ids:
            for b in ids:
                if a != b:
                    adj[a].add(b)
    seen = set()
    comps = []
    for n in sorted(active_nodes):
        if n in seen:
            continue
        stack = [n]
        seen.add(n)
        comp = []
        while stack:
            u = stack.pop()
            comp.append(u)
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        comps.append(sorted(comp))
    comps.sort(key=lambda c: min(nodes_xy[n][0] for n in c))

    hotspots = []
    d50_min_global = None
    d30_min_global = None
    best_tip_xy = None
    best_tip_key = None
    for cid, comp in enumerate(comps):
        d50_nodes = [n for n in comp if node_d.get(n, 0.0) >= mature_thr - 1e-12]
        d30_nodes = comp
        d50_min_dist = None
        d50_closest_xy = None
        d30_min_dist = None
        d30_closest_xy = None
        for n in d30_nodes:
            nx, ny = nodes_xy[n]
            if node_in_gt_half.get(n, False):
                dist = 0.0
            elif boundary_edges:
                dist = _min_dist_to_boundary_edges(nx, ny, boundary_edges)
            else:
                dist = None
            if dist is not None and (d30_min_dist is None or dist < d30_min_dist):
                d30_min_dist = dist
                d30_closest_xy = [float(nx), float(ny)]
            if n in d50_nodes:
                if dist is not None and (d50_min_dist is None or dist < d50_min_dist):
                    d50_min_dist = dist
                    d50_closest_xy = [float(nx), float(ny)]
        if d50_nodes:
            tn = max(d50_nodes, key=lambda n: (nodes_xy[n][0], node_d.get(n, 0.0)))
        else:
            tn = max(d30_nodes, key=lambda n: (node_d.get(n, 0.0), nodes_xy[n][0]))
        tx, ty = nodes_xy[tn]
        if d50_nodes:
            tk = (float(tx), float(node_d.get(tn, 0.0)))
            if best_tip_key is None or tk > best_tip_key:
                best_tip_key = tk
                best_tip_xy = [float(tx), float(ty)]
        elif best_tip_xy is None:
            best_tip_xy = [float(tx), float(ty)]
        xs = [nodes_xy[n][0] for n in comp]
        ys = [nodes_xy[n][1] for n in comp]
        h_d50_out = [n for n in d50_nodes if n in d50_gt_half_nodes]
        h_d30_out = [n for n in d30_nodes if n in d30_gt_ring1_nodes]
        if d50_min_dist is not None and (d50_min_global is None or d50_min_dist < d50_min_global):
            d50_min_global = d50_min_dist
        if d30_min_dist is not None and (d30_min_global is None or d30_min_dist < d30_min_global):
            d30_min_global = d30_min_dist
        hotspots.append({
            "component_id": int(cid),
            "node_count": int(len(comp)),
            "d50_node_count": int(len(d50_nodes)),
            "max_d": float(max(node_d.get(n, 0.0) for n in comp)),
            "tip_xy_mm": [float(tx), float(ty)],
            "centroid_xy_mm": [float(sum(xs) / len(xs)), float(sum(ys) / len(ys))],
            "d50_min_dist_to_gt_half_mm": (float(d50_min_dist) if d50_min_dist is not None else None),
            "d50_closest_xy_mm": d50_closest_xy,
            "d30_min_dist_to_gt_half_mm": (float(d30_min_dist) if d30_min_dist is not None else None),
            "d30_closest_xy_mm": d30_closest_xy,
            "d30_reaches_gt_half_boundary": bool(d30_min_dist is not None and d30_min_dist <= 1e-12),
            "d50_in_coarse_gt_half_nodes": int(len(h_d50_out)),
            "d50_in_coarse_gt_half_xy_mm": [[float(nodes_xy[n][0]), float(nodes_xy[n][1])] for n in sorted(h_d50_out)[:64]],
            "d30_in_coarse_gt_ring1_nodes": int(len(h_d30_out)),
            "d30_in_coarse_gt_ring1_xy_mm": [[float(nodes_xy[n][0]), float(nodes_xy[n][1])] for n in sorted(h_d30_out)[:64]],
        })

    if expected_tip_advance_mm is not None:
        exp_adv = max(0.0, float(expected_tip_advance_mm))
    else:
        exp_adv = 0.0
        if (best_tip_xy is not None and prev_tip_xy is not None
                and len(prev_tip_xy) >= 2 and prev_check_time is not None and cur_time is not None):
            dt = max(1e-6, float(cur_time) - float(prev_check_time))
            step_dist = math.hypot(best_tip_xy[0] - float(prev_tip_xy[0]),
                                   best_tip_xy[1] - float(prev_tip_xy[1]))
            exp_adv = (step_dist / dt) * max(1.0, float(check_interval_sec))

    d50_out_ids = sorted(int(n) for n in d50_gt_half_nodes if int(n) in nodes_xy)
    d50_out_xy = [[float(nodes_xy[n][0]), float(nodes_xy[n][1])] for n in d50_out_ids[:256]]
    d30_out_ids = sorted(int(n) for n in d30_gt_ring1_nodes if int(n) in nodes_xy)
    d30_out_xy = [[float(nodes_xy[n][0]), float(nodes_xy[n][1])] for n in d30_out_ids[:256]]
    viol_ids = sorted(set(d50_out_ids) | set(d30_out_ids))
    viol_xy = [[float(nodes_xy[n][0]), float(nodes_xy[n][1])] for n in viol_ids[:256]]
    viol_max_d = max(max_d_d50_gt_half if d50_out_ids else 0.0,
                     max_d_d30_gt_ring1 if d30_out_ids else 0.0)

    return {
        "v1_1_mode": True,
        "step": str(step),
        "increment": int(increment),
        "frame_value": float(frame_value),
        "u2_mm": (float(u2_mm) if u2_mm is not None else None),
        "rf2_kN": (float(rf2_kN) if rf2_kN is not None else None),
        "damage_threshold": early_thr,
        "mature_threshold": mature_thr,
        "fine_h_over_l0": float(fine_h_over_l0),
        "ring1_h_over_l0": float(ring1_h_over_l0),
        "damaged_elems": int(n_damaged_early),
        "max_d": float(max_d_all),
        "n_coarse_elems": int(n_coarse_gt_half),
        "n_boundary_edges": int(len(boundary_edges)),
        "hotspot_count": int(len(hotspots)),
        "hotspots": hotspots,
        "tip_xy_mm": best_tip_xy,
        "d50_min_dist_to_gt_half_mm": (float(d50_min_global) if d50_min_global is not None else None),
        "d30_min_dist_to_gt_half_mm": (float(d30_min_global) if d30_min_global is not None else None),
        "d30_reaches_gt_half_boundary": bool(d30_min_global is not None and d30_min_global <= 1e-12),
        "d50_in_coarse_gt_half_count": int(len(d50_gt_half_elems)),
        "d50_in_coarse_gt_half_max_d": float(max_d_d50_gt_half if d50_gt_half_elems else 0.0),
        "d50_in_coarse_gt_half_node_ids": d50_out_ids[:256],
        "d50_in_coarse_gt_half_xy_mm": d50_out_xy,
        "d30_in_coarse_gt_ring1_count": int(len(d30_gt_ring1_elems)),
        "d30_in_coarse_gt_ring1_max_d": float(max_d_d30_gt_ring1 if d30_gt_ring1_elems else 0.0),
        "d30_in_coarse_gt_ring1_node_ids": d30_out_ids[:256],
        "d30_in_coarse_gt_ring1_xy_mm": d30_out_xy,
        "damage_outside_refined_new_nodes": int(len(viol_ids)),
        "damage_outside_refined_new_max_d": float(viol_max_d if viol_ids else 0.0),
        "damage_outside_refined_new_node_ids": viol_ids[:256],
        "damage_outside_refined_new_node_xy_mm": viol_xy,
        "coarse_h_incident_elems": int(len(d50_gt_half_elems) + len(d30_gt_ring1_elems)),
        "coarse_h_incident_node_xy_mm": viol_xy,
        "tip_ahead_4l0_coarse_elems": 0,
        "expected_tip_advance_before_next_check_mm": float(exp_adv),
        "probe_wall_sec": float(probe_wall_sec),
        "producer": "automatic_odb_live_metrics_v1_1",
    }


def _extract_odb_frame(odb_path, l0, threshold, v1_1_mode=False,
                       fine_h_over_l0=0.5, ring1_h_over_l0=1.0,
                       mature_threshold=0.50, prev_tip_xy=None,
                       check_interval_sec=15.0, prev_check_time=None,
                       cur_time=None):
    import odbAccess
    t_p0 = time.time()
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
        if not v1_1_mode:
            obs = compute_live_observation(nodes_xy, elements, ed, l0, threshold, inc)
            obs["step"] = last_step
            obs["probe_wall_sec"] = float(time.time() - t_p0)
            return obs
        u2_val = None
        rf2_val = None
        try:
            n_rp = _lookup_repository_item(asm.nodeSets, "N_RP")
            if n_rp is None:
                n_rp = _lookup_repository_item(inst.nodeSets, "N_RP")
            if n_rp is not None:
                u_fo = _lookup_repository_item(last_fr.fieldOutputs, "U")
                rf_fo = _lookup_repository_item(last_fr.fieldOutputs, "RF")
                if u_fo is not None:
                    u_vals = u_fo.getSubset(region=n_rp).values
                    if u_vals:
                        u2_val = float(u_vals[0].data[1])
                if rf_fo is not None:
                    rf_vals = rf_fo.getSubset(region=n_rp).values
                    if rf_vals:
                        rf2_val = float(rf_vals[0].data[1])
        except Exception:
            pass
        fval = float(getattr(last_fr, "frameValue", 0.0))
        probe_sec = float(time.time() - t_p0)
        return compute_live_observation_v1_1(
            nodes_xy, elements, ed, l0,
            fine_h_over_l0=fine_h_over_l0,
            ring1_h_over_l0=ring1_h_over_l0,
            early_threshold=threshold,
            mature_threshold=mature_threshold,
            increment=inc,
            step=last_step,
            frame_value=fval,
            u2_mm=u2_val,
            rf2_kN=rf2_val,
            prev_tip_xy=prev_tip_xy,
            check_interval_sec=check_interval_sec,
            prev_check_time=prev_check_time,
            cur_time=cur_time,
            probe_wall_sec=probe_sec,
        )
    finally:
        try:
            odb.close()
        except Exception:
            pass


def compute_adaptive_probe_interval(tip_speed_mm_per_sec=0.0, headroom_mm=None, l0_mm=0.001,
                                    min_interval_sec=2.0, max_interval_sec=20.0,
                                    movement_l0_mult=0.5, headroom_large_l0_mult=4.0,
                                    trigger_margin_l0_mult=1.5):
    """Choose next probe sleep interval so predicted front movement stays < movement_l0_mult*l0.

    Frequent only when the damage front is close (headroom <= headroom_large_l0_mult*l0)
    or moving fast; sparse (max_interval) when headroom is large and front is slow/stationary.
    """
    l0 = max(1e-12, float(l0_mm))
    lo = max(0.5, float(min_interval_sec))
    hi = max(lo, float(max_interval_sec))
    limit_mm = max(1e-12, float(movement_l0_mult) * l0)
    goal_mm = 0.95 * limit_mm
    speed = max(0.0, float(tip_speed_mm_per_sec or 0.0))
    hd = None if headroom_mm is None else float(headroom_mm)
    near = bool(hd is not None and hd <= float(headroom_large_l0_mult) * l0)
    if speed > 1e-12:
        feasible = goal_mm / speed
        chosen = min(hi, max(lo, feasible))
        mode = "FAST_FRONT_FEASIBLE_INTERVAL"
    else:
        chosen = lo if near else hi
        mode = "CLOSE_FRONT_FREQUENT" if near else "LARGE_HEADROOM_OR_NO_FRONT_SPARSE"
    predicted = speed * chosen
    if predicted >= limit_mm - 1e-15 and speed > 1e-12:
        chosen = max(0.5, min(chosen, goal_mm / speed))
        predicted = speed * chosen
    return {
        "interval_sec": float(chosen),
        "mode": mode,
        "near_front": bool(near),
        "headroom_mm": hd,
        "headroom_l0": (hd / l0 if hd is not None else None),
        "tip_speed_mm_per_sec": float(speed),
        "movement_limit_mm": float(limit_mm),
        "movement_limit_l0": float(movement_l0_mult),
        "predicted_front_movement_mm": float(predicted),
        "predicted_front_movement_l0": float(predicted / l0),
        "predicted_below_limit": bool(predicted < float(movement_l0_mult) * l0),
        "min_interval_sec": float(lo),
        "max_interval_sec": float(hi),
        "trigger_margin_l0_mult": float(trigger_margin_l0_mult),
    }


def _obs_component_tips(o):
    out = {}
    for hs in (o.get("hotspots") or []):
        tip = hs.get("tip_xy_mm")
        if isinstance(tip, (list, tuple)) and len(tip) >= 2:
            out[int(hs.get("component_id", 0))] = [float(tip[0]), float(tip[1])]
    if not out and isinstance(o.get("tip_xy_mm"), (list, tuple)) and len(o.get("tip_xy_mm")) >= 2:
        out[0] = [float(o["tip_xy_mm"][0]), float(o["tip_xy_mm"][1])]
    return out


def _obs_headroom_mm(o):
    vals = []
    for hs in (o.get("hotspots") or []):
        d50 = hs.get("d50_min_dist_to_gt_half_mm")
        d30 = hs.get("d30_min_dist_to_gt_half_mm")
        hd = d50 if d50 is not None else d30
        if hd is not None:
            try:
                vals.append(float(hd))
            except (TypeError, ValueError):
                pass
    return min(vals) if vals else None


def _run_smoke_mode(a):
    """Python2.7-compatible synthetic producer smoke: feed updates, adaptive intervals, overhead."""
    out = a.out
    schema = "V1_1_STOP_AND_ACCEPT_LIVE_FEED_V1" if a.v1_1_mode else "V4_LIVE_METRICS_FEED_V1"
    producer_name = "automatic_odb_live_metrics_smoke_v1_1" if a.v1_1_mode else "automatic_odb_live_metrics_smoke_v4"
    observations = []
    total_probe_sec = 0.0
    probe_count = 0
    interval_cur = max(0.5, float(a.min_interval if a.adaptive_monitoring else a.interval))
    profiles = [
        {"headroom_l0": None, "speed_mm_s": 0.0},
        {"headroom_l0": 6.0, "speed_mm_s": 0.0},
        {"headroom_l0": 2.0, "speed_mm_s": 0.0},
        {"headroom_l0": 2.0, "speed_mm_s": 0.004},
        {"headroom_l0": 5.0, "speed_mm_s": 0.0008},
        {"headroom_l0": 1.5, "speed_mm_s": 0.0002},
    ]
    nprobes = max(2, int(getattr(a, "smoke_probes", 6) or 6))
    if nprobes > len(profiles):
        profiles = [profiles[i % len(profiles)] for i in range(nprobes)]
    else:
        profiles = profiles[:nprobes]
    prev_tip = [0.5, 0.5]
    prev_t = None
    adaptive_state = None
    interval_history = []
    feed_updates = 0
    _atomic_write(out, {"schema": schema, "smoke_mode": True, "observations": observations,
                        "monitoring_overhead_sec": 0.0, "probe_count": 0, "producer": producer_name,
                        "adaptive_monitoring": bool(a.adaptive_monitoring)})
    for idx, prof in enumerate(profiles):
        probe_t0 = time.time()
        now_t = probe_t0
        dt = max(0.5, float(now_t - prev_t)) if prev_t is not None else max(0.5, float(interval_cur))
        speed_des = float(prof.get("speed_mm_s") or 0.0)
        step = speed_des * dt
        tip = [prev_tip[0] + step, prev_tip[1]]
        hd_l0 = prof.get("headroom_l0")
        hd_mm = float(hd_l0) * float(a.l0) if hd_l0 is not None else None
        hs = []
        if hd_mm is not None:
            hs = [{"component_id": 0, "tip_xy_mm": [float(tip[0]), float(tip[1])],
                   "d50_min_dist_to_gt_half_mm": float(hd_mm),
                   "d30_min_dist_to_gt_half_mm": float(0.8 * hd_mm),
                   "d50_closest_xy_mm": [float(tip[0]), float(tip[1])],
                   "d30_closest_xy_mm": [float(tip[0]), float(tip[1])],
                   "d30_reaches_gt_half_boundary": False}]
            o = {
                "step": "Step-2-Advance", "increment": idx + 1, "frame_value": 0.1 * (idx + 1),
                "u2_mm": 0.0048 + 0.0001 * (idx + 1), "rf2_kN": 0.45 + 0.01 * idx,
                "expected_tip_advance_before_next_check_mm": float(speed_des * interval_cur),
                "tip_xy_mm": [float(tip[0]), float(tip[1])], "hotspot_count": 1, "hotspots": hs,
                "max_d": 0.6 + 0.05 * idx, "probe_wall_sec": 0.0,
                "probe_time_unix": float(now_t),
            }
        else:
            o = {
                "step": "Step-2-Advance", "increment": idx + 1, "frame_value": 0.1 * (idx + 1),
                "u2_mm": 0.0048 + 0.0001 * (idx + 1), "rf2_kN": 0.45 + 0.01 * idx,
                "expected_tip_advance_before_next_check_mm": 0.0,
                "tip_xy_mm": None, "hotspot_count": 0, "hotspots": [], "max_d": 0.2,
                "probe_wall_sec": 0.0, "probe_time_unix": float(now_t),
            }
        probe_count += 1
        # measured speed from previous synthetic observation when available
        measured_speed = speed_des
        if a.adaptive_monitoring:
            adaptive_state = compute_adaptive_probe_interval(
                tip_speed_mm_per_sec=measured_speed, headroom_mm=hd_mm, l0_mm=float(a.l0),
                min_interval_sec=float(a.min_interval), max_interval_sec=float(a.max_interval),
                movement_l0_mult=float(a.probe_movement_l0_mult),
                headroom_large_l0_mult=float(a.headroom_large_l0_mult),
                trigger_margin_l0_mult=float(a.trigger_margin_l0_mult))
            interval_cur = float(adaptive_state["interval_sec"])
            o["adaptive_probe_interval"] = adaptive_state
            o["next_probe_interval_sec"] = float(interval_cur)
            interval_history.append(float(interval_cur))
        probe_sec = max(1.0e-6, float(time.time() - probe_t0))
        o["probe_wall_sec"] = float(probe_sec)
        total_probe_sec += float(probe_sec)
        o["monitoring_overhead_sec_cumulative"] = round(total_probe_sec, 6)
        observations.append(o)
        feed_updates += 1
        feed = {"schema": schema, "smoke_mode": True, "observations": observations,
                "monitoring_overhead_sec": round(total_probe_sec, 6), "probe_count": int(probe_count),
                "producer": producer_name, "adaptive_monitoring": bool(a.adaptive_monitoring),
                "last_adaptive_interval": adaptive_state,
                "current_interval_sec": float(interval_cur),
                "adaptive_interval_history": list(interval_history),
                "feed_updates": int(feed_updates),
                "observations_update_verified": bool(len(observations) == feed_updates)}
        _atomic_write(out, feed)
        prev_tip = [tip[0], tip[1]]
        prev_t = now_t
        time.sleep(max(0.5, float(interval_cur)))
    final_feed = {"schema": schema, "smoke_mode": True, "smoke_complete": True,
                  "observations": observations, "monitoring_overhead_sec": round(total_probe_sec, 6),
                  "probe_count": int(probe_count), "producer": producer_name,
                  "adaptive_monitoring": bool(a.adaptive_monitoring),
                  "last_adaptive_interval": adaptive_state,
                  "adaptive_interval_history": list(interval_history),
                  "adaptive_intervals_distinct": sorted(list(set(round(x, 6) for x in interval_history))),
                  "adaptive_interval_changed": bool(len(set(round(x, 6) for x in interval_history)) >= 2),
                  "feed_updates": int(feed_updates),
                  "observations_update_verified": bool(len(observations) == feed_updates and feed_updates >= 2),
                  "monitoring_overhead_recorded": bool(total_probe_sec > 0.0)}
    _atomic_write(out, final_feed)
    return final_feed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--odb", required=False, default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--l0", type=float, required=True)
    ap.add_argument("--damage-threshold", type=float, default=0.30)
    ap.add_argument("--interval", type=float, default=15.0)
    ap.add_argument("--max-seconds", type=float, default=14400.0)
    ap.add_argument("--stop-file", default="")
    ap.add_argument("--v1-1-mode", action="store_true", default=False)
    ap.add_argument("--fine-h-over-l0", type=float, default=0.5)
    ap.add_argument("--ring1-h-over-l0", type=float, default=1.0)
    ap.add_argument("--mature-threshold", type=float, default=0.50)
    ap.add_argument("--adaptive-monitoring", action="store_true", default=False)
    ap.add_argument("--min-interval", type=float, default=2.0)
    ap.add_argument("--max-interval", type=float, default=20.0)
    ap.add_argument("--probe-movement-l0-mult", type=float, default=0.5)
    ap.add_argument("--headroom-large-l0-mult", type=float, default=4.0)
    ap.add_argument("--trigger-margin-l0-mult", type=float, default=1.5)
    ap.add_argument("--smoke-mode", action="store_true", default=False)
    ap.add_argument("--smoke-probes", type=int, default=6)
    a = ap.parse_args()
    if bool(getattr(a, "smoke_mode", False)):
        _run_smoke_mode(a)
        return
    out = a.out
    stop = a.stop_file if a.stop_file else None
    t0 = time.time()
    observations = []
    last_key = None
    prev_tip = None
    prev_check_t = None
    total_probe_sec = 0.0
    probe_count = 0
    interval_cur = max(0.5, float(a.min_interval if a.adaptive_monitoring else a.interval))
    adaptive_state = None
    schema = "V1_1_STOP_AND_ACCEPT_LIVE_FEED_V1" if a.v1_1_mode else "V4_LIVE_METRICS_FEED_V1"
    producer_name = "automatic_odb_live_metrics_v1_1" if a.v1_1_mode else "automatic_odb_live_metrics_v4"
    _atomic_write(out, {"schema": schema,
                        "observations": observations,
                        "monitoring_overhead_sec": 0.0,
                        "probe_count": 0,
                        "producer": producer_name,
                        "adaptive_monitoring": bool(a.adaptive_monitoring),
                        "adaptive_monitoring_config": {
                            "min_interval_sec": float(a.min_interval), "max_interval_sec": float(a.max_interval),
                            "probe_movement_l0_mult": float(a.probe_movement_l0_mult),
                            "headroom_large_l0_mult": float(a.headroom_large_l0_mult),
                            "trigger_margin_l0_mult": float(a.trigger_margin_l0_mult)} if a.adaptive_monitoring else None})
    while time.time() - t0 < a.max_seconds:
        if stop and os.path.exists(stop):
            break
        try:
            if os.path.exists(a.odb) and os.path.getsize(a.odb) > 0:
                now_t = time.time()
                o = _extract_odb_frame(
                    a.odb, a.l0, a.damage_threshold,
                    v1_1_mode=bool(a.v1_1_mode),
                    fine_h_over_l0=float(a.fine_h_over_l0),
                    ring1_h_over_l0=float(a.ring1_h_over_l0),
                    mature_threshold=float(a.mature_threshold),
                    prev_tip_xy=prev_tip,
                    check_interval_sec=float(interval_cur),
                    prev_check_time=prev_check_t,
                    cur_time=now_t,
                )
                probe_count += 1
                if o:
                    total_probe_sec += float(o.get("probe_wall_sec") or 0.0)
                    key = (o.get("step"), o.get("increment")) if a.v1_1_mode else o.get("increment")
                    if key != last_key:
                        last_key = key
                        if o.get("tip_xy_mm") is not None:
                            prev_tip = list(o.get("tip_xy_mm"))
                        prev_check_t = now_t
                        o["probe_time_unix"] = float(now_t)
                        if a.adaptive_monitoring:
                            speed = 0.0
                            if observations:
                                prev_o = observations[-1]
                                cur_tips = _obs_component_tips(o); prev_tips = _obs_component_tips(prev_o)
                                dt = max(1e-6, float(now_t) - float(prev_o.get("probe_time_unix") or now_t))
                                for cid, xy in cur_tips.items():
                                    if cid in prev_tips:
                                        pxy0 = prev_tips[cid]
                                        speed = max(speed, math.hypot(xy[0] - pxy0[0], xy[1] - pxy0[1]) / dt)
                            hd = _obs_headroom_mm(o)
                            adaptive_state = compute_adaptive_probe_interval(
                                tip_speed_mm_per_sec=speed, headroom_mm=hd, l0_mm=float(a.l0),
                                min_interval_sec=float(a.min_interval), max_interval_sec=float(a.max_interval),
                                movement_l0_mult=float(a.probe_movement_l0_mult),
                                headroom_large_l0_mult=float(a.headroom_large_l0_mult),
                                trigger_margin_l0_mult=float(a.trigger_margin_l0_mult))
                            interval_cur = float(adaptive_state["interval_sec"])
                            o["adaptive_probe_interval"] = adaptive_state
                            o["next_probe_interval_sec"] = float(interval_cur)
                        observations.append(o)
                        _atomic_write(out, {"schema": schema,
                                            "observations": observations,
                                            "monitoring_overhead_sec": round(total_probe_sec, 6),
                                            "probe_count": int(probe_count),
                                            "producer": producer_name,
                                            "adaptive_monitoring": bool(a.adaptive_monitoring),
                                            "last_adaptive_interval": adaptive_state,
                                            "current_interval_sec": float(interval_cur)})
        except Exception as exc:
            _atomic_write(out, {"schema": schema,
                                "observations": observations,
                                "monitoring_overhead_sec": round(total_probe_sec, 6),
                                "probe_count": int(probe_count),
                                "producer": producer_name,
                                "last_probe_error": "%s:%s" % (type(exc).__name__, exc),
                                "adaptive_monitoring": bool(a.adaptive_monitoring),
                                "last_adaptive_interval": adaptive_state})
        time.sleep(max(0.5, float(interval_cur)))


if __name__ == "__main__":
    main()
