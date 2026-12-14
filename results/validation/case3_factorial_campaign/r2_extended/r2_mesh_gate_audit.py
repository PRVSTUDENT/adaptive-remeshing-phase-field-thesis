# -*- coding: utf-8 -*-
"""Apply EXISTING repo mesh-quality gates to the P1 receiver PHYS mesh.
Gate A (degeneracy): scripts/cost_analysis/stage_case3_sensitivity_w15_resume.py
  parse_phys_inp_and_audit (lines 45-115): fail iff |area|<=1e-9 mm^2 OR quad
  sub-triangle <=0 OR min interior angle <1.5 deg. Same thresholds in the
  patched pre-solver guard _audit_part_mesh_quality (line 187).
Gate B (positivity): scripts/method_a_framework/input_validator.py
  audit_mesh_quality (lines 151-209): fail iff any tri area<=0 or any quad
  corner det<=0. Aspect ratio is REPORTED there (min/mean/max), never gated.
Verdict vs aspect: no numeric aspect threshold exists in repo gates A/B
(verified by grep); aspect 5.42437 is therefore PASS-by-absence-of-gate,
with degeneracy/positivity gates evaluated explicitly. No threshold invented.
"""
import json, math
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
PHYS = REPO / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11/PK_METHOD_C_CASE3_P1_F11_PHYS.inp"

nodes, elems, mode = {}, [], None
with PHYS.open(encoding="utf-8", errors="ignore") as fh:
    for raw in fh:
        line = raw.strip()
        if not line or line.startswith("**"):
            continue
        if line.startswith("*"):
            u = line.upper()
            mode = "NODE" if u.startswith("*NODE") else ("ELEM" if u.startswith("*ELEMENT") else None)
            continue
        parts = [p.strip() for p in line.split(",") if p.strip()]
        if mode == "NODE" and len(parts) >= 3:
            nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
        elif mode == "ELEM" and len(parts) >= 4:
            elems.append((int(parts[0]), [int(x) for x in parts[1:]]))

bad_gateA, worst_area, worst_angle = [], float("inf"), 180.0
neg_tri, neg_quad_corner = 0, 0
for eid, conn in elems:
    pts = [nodes[n] for n in conn]
    n = len(pts)
    s_area = 0.5 * sum(pts[i][0]*pts[(i+1) % n][1] - pts[(i+1) % n][0]*pts[i][1] for i in range(n))
    abs_area = abs(s_area)
    worst_area = min(worst_area, abs_area)
    elem_min_ang = 180.0
    for i in range(n):
        v1 = (pts[(i-1) % n][0]-pts[i][0], pts[(i-1) % n][1]-pts[i][1])
        v2 = (pts[(i+1) % n][0]-pts[i][0], pts[(i+1) % n][1]-pts[i][1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        ang = 0.0 if (l1 <= 1e-12 or l2 <= 1e-12) else math.degrees(
            math.acos(max(-1.0, min(1.0, (v1[0]*v2[0]+v1[1]*v2[1])/(l1*l2)))))
        elem_min_ang = min(elem_min_ang, ang)
    worst_angle = min(worst_angle, elem_min_ang)
    min_sub = abs_area
    if n == 4:
        for a, b, c in ((0,1,2),(0,2,3),(0,1,3),(1,2,3)):
            sa = 0.5*((pts[b][0]-pts[a][0])*(pts[c][1]-pts[a][1]) - (pts[c][0]-pts[a][0])*(pts[b][1]-pts[a][1]))
            if s_area < 0: sa = -sa
            min_sub = min(min_sub, sa)
        (x1,y1),(x2,y2),(x3,y3),(x4,y4) = pts
        dets = [(x2-x1)*(y4-y1)-(x4-x1)*(y2-y1), (x3-x2)*(y1-y2)-(x1-x2)*(y3-y2),
                (x4-x3)*(y2-y3)-(x2-x3)*(y4-y3), (x1-x4)*(y3-y4)-(x3-x4)*(y1-y4)]
        if min(dets) <= 0.0: neg_quad_corner += 1
    if n == 3 and s_area <= 0.0: neg_tri += 1
    if abs_area <= 1.0e-9 or min_sub <= 0.0 or elem_min_ang < 1.5:
        bad_gateA.append([eid, abs_area, min_sub, elem_min_ang])

result = {"gateA_existing": "scripts/cost_analysis/stage_case3_sensitivity_w15_resume.py:45-115 (min_area=1e-9, min_angle=1.5deg, quad sub-tri>0)",
          "gateB_existing": "scripts/method_a_framework/input_validator.py:151-209 (tri area>0, quad corner dets>0; aspect reported only)",
          "n_nodes": len(nodes), "n_elems": len(elems),
          "worst_abs_area_mm2": worst_area, "worst_min_angle_deg": worst_angle,
          "gateA_bad_count": len(bad_gateA), "gateA_bad_first3": bad_gateA[:3],
          "gateB_negative_tri": neg_tri, "gateB_negative_quad_corner": neg_quad_corner,
          "gateA_verdict": "PASS" if not bad_gateA else "FAIL",
          "gateB_verdict": "PASS" if (neg_tri == 0 and neg_quad_corner == 0) else "FAIL",
          "aspect_verdict": "NO_EXISTING_NUMERIC_ASPECT_GATE — aspect is report-only in Gate B (input_validator.py:199-208) and absent from Gate A; 5.42437 therefore has no repo threshold to fail against. PASS by absence of gate (not by invented threshold)."}
(HERE / "R2_MESH_GATE_AUDIT.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result, indent=2))
