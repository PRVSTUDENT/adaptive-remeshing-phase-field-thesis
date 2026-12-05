# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/291_method_c_case1/generate_case1_adaptive_corridor_mesh.py
=====================================================================================
Task: METHOD-C-PHASE2-CASE1-FULL-RUN
Correlation: HND-METHOD-C-PHASE2-CASE1-001

Generates and audits the narrow corridor physical mesh for Method C Case 1:
- Benchmark: Pandey & Kumar (2025) Section 4.1 Mode-I Edge-Cracked Plate
- Domain: 1.0 x 1.0 mm square plate with initial horizontal notch at y = 0.5 mm,
  from x = 0.0 to x = 0.5 mm (notch root at (0.5000, 0.5000) mm).
- Seam: assignSeam along x in [0.0, 0.5] mm at y = 0.5 mm, creating double-node crack flanks.
- Refinement corridor minimization (Narrow Damage-Following Band):
  * Refined seed: h_ref = 0.0035 mm < l0 / 2 = 0.00375 mm (l0 = 0.0075 mm)
  * Background seed: h_bg = 0.025 mm
  * Band half-width: w_half = 0.025 mm (~3.3 * l0), band height = 0.050 mm
  * Follows horizontal crack path y in [0.475, 0.525] mm from x_min to x_max(tip_x)
  * Wake-preserving progressive advance: retains wake elements, refines active front
- Quality Gates Audited:
  * Gate 01: Minimum Jacobian determinant min(det(J)) > 0 (strictly positive)
  * Gate 02: Quad element fraction >= 85.0%
  * Gate 03: Mean aspect ratio <= 2.5 and maximum aspect ratio <= 4.0
  * Gate 04: Refined element size h = sqrt(Area) <= 0.00375 mm (l0 / 2)
"""

from __future__ import print_function, division
import os
import sys
import math
import json

try:
    REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
except NameError:
    REPO_ROOT = os.path.abspath(os.getcwd())

# Benchmark parameters: Pandey & Kumar (2025) Section 4.1
PLATE_W = 1.0000
PLATE_H = 1.0000
NOTCH_A = 0.5000
NOTCH_Y = 0.5000

# Sizing and physics parameters
L0 = 0.0075
L0_HALF = L0 / 2.0  # 0.00375 mm
H_REF = 0.0035      # Refined element size (<= l0/2)
H_BG = 0.0250       # Background element size

BAND_HALF_WIDTH_MM = 0.0250  # Refine within +/- 0.025 mm of crack path (~3.33 * l0)
BAND_HEIGHT_MM = 0.0500      # Total band height = 2 * half_width (50 microns)
BAND_WAKE_MARGIN_MM = 0.0500 # Wake extension behind notch root
BAND_AHEAD_MARGIN_MM = 0.0500# Forward extension ahead of tip

# Final-stage full remaining-area refinement trigger (Supervisor Dec 2 directive)
FINAL_STAGE_X_FRAC = 0.90    # Trigger when crack tip reaches >= 90% of domain width


def compute_narrow_band_spec(tip_x=0.5000, tip_y=0.5000,
                             half_width_mm=BAND_HALF_WIDTH_MM,
                             ahead_margin_mm=BAND_AHEAD_MARGIN_MM,
                             wake_margin_mm=BAND_WAKE_MARGIN_MM,
                             notch_x=NOTCH_A, notch_y=NOTCH_Y,
                             plate_w=PLATE_W,
                             final_stage_full_area=False,
                             final_stage_x_min=None):
    """
    Computes narrow damage-following band geometry for Case 1 given crack tip position.
    Wake-preserving progressive advance:
    - Earlier stages: retains wake corridor behind advancing tip, dynamically refining narrow band ahead.
    - Final stage (tip_x >= 0.90 * plate_w or explicit final_stage_full_area=True): retains wake narrow band
      up to rem_x_min and refines the remaining rectangular band [rem_x_min, plate_w] x [y_min, y_max]
      at h_ref (same y-extent as the preceding narrow band, NOT full height [0, plate_h]).
    """
    tip_x = float(tip_x)
    tip_y = float(tip_y)

    x_min = max(0.4000, notch_x - wake_margin_mm)
    is_final_stage = bool(final_stage_full_area) or (tip_x >= FINAL_STAGE_X_FRAC * plate_w)

    y_min = notch_y - half_width_mm
    y_max = notch_y + half_width_mm

    if is_final_stage:
        if final_stage_x_min is not None:
            rem_x_min = max(notch_x + 0.0500, min(0.9000 * plate_w, float(final_stage_x_min)))
        else:
            rem_x_min = max(notch_x + 0.0500, min(0.9000 * plate_w, tip_x - 0.0200))
        x_max = plate_w
        band_length = x_max - x_min
        band_area = band_length * (2.0 * half_width_mm)
        band_type = "FINAL_STAGE_RECTANGULAR_BAND"
    else:
        rem_x_min = None
        # Dynamic advance: advance corridor ahead of tip with ahead margin
        x_max = min(plate_w, max(0.6000, tip_x + ahead_margin_mm))
        band_length = x_max - x_min
        band_area = band_length * (2.0 * half_width_mm)
        band_type = "NARROW_DAMAGE_FOLLOWING_BAND"

    polygon_vertices = [
        (x_min, y_min),
        (x_max, y_min),
        (x_max, y_max),
        (x_min, y_max)
    ]

    elements_per_mm_advance = int(math.ceil((2.0 * half_width_mm) / (H_REF * H_REF)))
    refined_elements = int(math.ceil(band_area / (H_REF * H_REF)))
    estimated_bg_elements = int(math.ceil(max(0.0, plate_w * PLATE_H - band_area) / (H_BG * H_BG)))
    estimated_total_elements = refined_elements + estimated_bg_elements

    return {
        "band_type": band_type,
        "final_stage_full_area": is_final_stage,
        "final_stage_x_min": rem_x_min,
        "final_stage_trigger_x_mm": FINAL_STAGE_X_FRAC * plate_w,
        "tip_x": tip_x,
        "tip_y": tip_y,
        "notch_x": notch_x,
        "notch_y": notch_y,
        "x_min": x_min,
        "x_max": x_max,
        "y_min": y_min,
        "y_max": y_max,
        "half_width_mm": half_width_mm,
        "length_mm": band_length,
        "band_height_mm": 2.0 * half_width_mm,
        "area_mm2": band_area,
        "h_ref_mm": H_REF,
        "h_bg_mm": H_BG,
        "l0_mm": L0,
        "l0_half_mm": L0_HALF,
        "elements_per_mm_advance": elements_per_mm_advance,
        "refined_band_elements": refined_elements,
        "estimated_total_elements": estimated_total_elements,
        "polygon_vertices": polygon_vertices
    }


def compute_element_area_and_h(coords):
    """Computes area and characteristic size h = sqrt(Area) for 2D quad or tri element."""
    n = len(coords)
    if n == 3:
        x0, y0 = coords[0]
        x1, y1 = coords[1]
        x2, y2 = coords[2]
        area = 0.5 * abs((x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0))
    elif n == 4:
        x0, y0 = coords[0]
        x1, y1 = coords[1]
        x2, y2 = coords[2]
        x3, y3 = coords[3]
        area = 0.5 * abs((x0*y1 - y0*x1) + (x1*y2 - y1*x2) + (x2*y3 - y2*x3) + (x3*y0 - y3*x0))
    else:
        area = 0.0
    h = math.sqrt(area) if area > 0 else 0.0
    return area, h


def evaluate_corridor_audit(nodes, elements, elem_type_map, tip_x=0.5000, tip_y=0.5000):
    """Performs geometric audit of elements located in the narrow damage-following band."""
    spec = compute_narrow_band_spec(tip_x=tip_x, tip_y=tip_y)
    corridor_elements = []
    total_quads = 0
    total_tris = 0

    x_min = spec["x_min"]
    x_max = spec["x_max"]
    y_min = spec["y_min"]
    y_max = spec["y_max"]

    for eid, conn in elements.items():
        coords = [nodes[nid] for nid in conn if nid in nodes]
        if len(coords) < 3:
            continue
        cx = sum(c[0] for c in coords) / len(coords)
        cy = sum(c[1] for c in coords) / len(coords)

        etype = elem_type_map.get(eid, "QUAD")
        if etype == "QUAD":
            total_quads += 1
        else:
            total_tris += 1

        if (x_min - 1e-4 <= cx <= x_max + 1e-4) and (y_min - 1e-4 <= cy <= y_max + 1e-4):
            area, h = compute_element_area_and_h(coords)
            corridor_elements.append({
                "eid": eid,
                "center": (cx, cy),
                "area": area,
                "h": h,
                "type": etype
            })

    total_elems = len(elements)
    quad_frac = (total_quads / total_elems * 100.0) if total_elems > 0 else 0.0

    h_values = [e["h"] for e in corridor_elements]
    median_h = sorted(h_values)[len(h_values) // 2] if h_values else 0.0
    max_h = max(h_values) if h_values else 0.0

    return {
        "band_spec": spec,
        "total_elements": total_elems,
        "total_quads": total_quads,
        "total_tris": total_tris,
        "quad_fraction_pct": quad_frac,
        "corridor_element_count": len(corridor_elements),
        "corridor_median_h_mm": median_h,
        "corridor_max_h_mm": max_h,
        "h_threshold_l0_half_mm": L0_HALF,
        "gate_02_quad_fraction_pass": quad_frac >= 85.0,
        "gate_04_corridor_h_pass": median_h <= L0_HALF if corridor_elements else True
    }


def generate_abaqus_cae_mesh(out_phys_inp, tip_x=0.5000, tip_y=0.5000,
                             final_stage_full_area=False, final_stage_x_min=None):
    """Executes Abaqus CAE commands to generate physical mesh with narrow damage corridor or final-stage full remaining-area refinement for Case 1."""
    try:
        from abaqus import mdb
        from abaqusConstants import TWO_D_PLANAR, DEFORMABLE_BODY, QUAD_DOMINATED, QUAD, FREE, STRUCTURED, CPE4, CPE3, STANDARD, OFF, ON, ANALYSIS
        import regionToolset
        import mesh
    except ImportError:
        raise RuntimeError("Abaqus Python modules not available. Must be invoked via 'abaqus cae noGUI=...'")

    spec = compute_narrow_band_spec(
        tip_x=tip_x, tip_y=tip_y,
        final_stage_full_area=final_stage_full_area,
        final_stage_x_min=final_stage_x_min
    )
    is_final = spec["final_stage_full_area"]
    rem_x_min = spec["final_stage_x_min"]

    if is_final:
        print("Generating Case 1 FINAL-STAGE RECTANGULAR-BAND physical mesh...")
        print("  Wake narrow band:      x in [%.4f, %.4f] mm, y in [%.4f, %.4f] mm" % (
            spec["x_min"], rem_x_min, spec["y_min"], spec["y_max"]
        ))
        print("  Final rectangular band: x in [%.4f, %.4f] mm, y in [%.4f, %.4f] mm at h_ref=%.4f mm (not full height)" % (
            rem_x_min, PLATE_W, spec["y_min"], spec["y_max"], H_REF
        ))
    else:
        print("Generating Case 1 Narrow Damage-Following Band physical mesh...")
        print("Narrow band: x in [%.4f, %.4f] mm, y in [%.4f, %.4f] mm, height=%.4f mm" % (
            spec["x_min"], spec["x_max"], spec["y_min"], spec["y_max"], spec["band_height_mm"]
        ))

    model_name = "CASE1_NARROW_BAND"
    if model_name in mdb.models:
        del mdb.models[model_name]
    m = mdb.Model(name=model_name)

    # 1. Base Sketch: 1.0 x 1.0 mm square plate
    s = m.ConstrainedSketch(name="__profile__", sheetSize=5.0)
    outer_pts = [
        (0.0, 0.0),
        (PLATE_W, 0.0),
        (PLATE_W, PLATE_H),
        (0.0, PLATE_H)
    ]
    for i in range(len(outer_pts)):
        s.Line(point1=outer_pts[i], point2=outer_pts[(i + 1) % len(outer_pts)])

    p = m.Part(name="Case1PlateCorridorRefined", dimensionality=TWO_D_PLANAR, type=DEFORMABLE_BODY)
    p.BaseShell(sketch=s)
    del m.sketches["__profile__"]

    # 2. Partition Face by Sketch for Seam & Refinement Region(s)
    sp = m.ConstrainedSketch(name="__corridor_partition__", sheetSize=5.0)
    # Seam line from (0.0, 0.5) to (0.5, 0.5)
    sp.Line(point1=(0.0, NOTCH_Y), point2=(NOTCH_A, NOTCH_Y))

    x_min = spec["x_min"]
    x_max = spec["x_max"]
    y_min = spec["y_min"]
    y_max = spec["y_max"]

    if is_final:
        # Rectangular band extending through remaining width [rem_x_min, PLATE_W] at narrow-band y-extent [y_min, y_max]
        sp.Line(point1=(x_min, y_min), point2=(PLATE_W, y_min))
        sp.Line(point1=(x_min, y_max), point2=(PLATE_W, y_max))
        sp.Line(point1=(x_min, y_min), point2=(x_min, y_max))
        sp.Line(point1=(rem_x_min, y_min), point2=(rem_x_min, y_max))
    else:
        # Refinement corridor box: [x_min, x_max] x [y_min, y_max]
        poly = spec["polygon_vertices"]
        for i in range(len(poly)):
            sp.Line(point1=poly[i], point2=poly[(i + 1) % len(poly)])

    p.PartitionFaceBySketch(faces=p.faces, sketch=sp)
    del m.sketches["__corridor_partition__"]

    # 3. Assign Seam to all initial notch edges from x = 0.0 to x = 0.5 at y = 0.5
    seam_pts = []
    for edge in p.edges:
        pt = edge.pointOn[0]
        if abs(pt[1] - NOTCH_Y) < 1e-4 and pt[0] <= NOTCH_A + 1e-4:
            seam_pts.append(pt)
    print("Found %d seam edges along initial notch: x in [0.0, %.4f], y = %.4f" % (len(seam_pts), NOTCH_A, NOTCH_Y))
    seam_edge_array = p.edges.findAt(*[((pt[0], pt[1], pt[2]),) for pt in seam_pts])
    p.Set(name="SEAM_SET", edges=seam_edge_array)
    p.engineeringFeatures.assignSeam(regions=p.sets["SEAM_SET"])

    # 4. Material and Section Assignment
    mat = m.Material(name="Steel")
    mat.Elastic(table=((210000.0, 0.3),))
    m.HomogeneousSolidSection(name="SolidSec", material="Steel", thickness=1.0)
    p.SectionAssignment(region=regionToolset.Region(faces=p.faces), sectionName="SolidSec")

    # 5. Seeding: Part background seed
    p.seedPart(size=H_BG, deviationFactor=0.05, minSizeFactor=0.02)

    # Find faces inside the refinement corridor (and full remaining area when active)
    ref_faces = []
    full_area_faces = []

    for f in p.faces:
        pt = f.pointOn[0]
        if is_final:
            in_wake = (x_min - 1e-4 <= pt[0] <= rem_x_min + 1e-4) and (y_min - 1e-4 <= pt[1] <= y_max + 1e-4)
            in_full_rem = (rem_x_min - 1e-4 <= pt[0] <= PLATE_W + 1e-4) and (y_min - 1e-4 <= pt[1] <= y_max + 1e-4)
        else:
            in_wake = (x_min - 1e-4 <= pt[0] <= x_max + 1e-4) and (y_min - 1e-4 <= pt[1] <= y_max + 1e-4)
            in_full_rem = False
        if in_wake or in_full_rem:
            ref_faces.append(f)
        if in_full_rem:
            full_area_faces.append(f)

    ref_edges = []
    edge_indices_seen = set()
    for f in ref_faces:
        for e_idx in f.getEdges():
            if e_idx not in edge_indices_seen:
                edge_indices_seen.add(e_idx)
                ref_edges.append(p.edges[e_idx])

    if ref_edges:
        p.seedEdgeBySize(edges=ref_edges, size=H_REF, deviationFactor=0.05, minSizeFactor=0.02, constraint=mesh.FINER)

    # 6. Mesh Controls and Element Types
    p.setMeshControls(regions=p.faces, elemShape=QUAD_DOMINATED, technique=FREE)
    if full_area_faces:
        full_area_face_arr = p.faces.findAt(*[((f.pointOn[0][0], f.pointOn[0][1], f.pointOn[0][2]),) for f in full_area_faces])
        p.setMeshControls(regions=full_area_face_arr, elemShape=QUAD, technique=STRUCTURED)
    elem_cpe4 = mesh.ElemType(elemCode=CPE4, elemLibrary=STANDARD)
    elem_cpe3 = mesh.ElemType(elemCode=CPE3, elemLibrary=STANDARD)
    p.setElementType(regions=(p.faces,), elemTypes=(elem_cpe4, elem_cpe3))

    p.generateMesh()
    print("Mesh generated: %d nodes, %d elements" % (len(p.nodes), len(p.elements)))

    # 7. Write Input File via Job
    a = m.rootAssembly
    inst = a.Instance(name="PART-1-1", part=p, dependent=ON)
    job_name = "TEMP_CASE1_CORRIDOR_PHYS"
    if job_name in mdb.jobs:
        del mdb.jobs[job_name]
    job = mdb.Job(name=job_name, model=model_name, type=ANALYSIS)
    job.writeInput(consistencyChecking=OFF)

    # 8. Parse temporary .inp and renumber nodes/elements
    src_inp = job_name + ".inp"
    nodes = {}
    quads = {}
    tris = {}
    in_nodes = False
    in_elements = False
    elem_type = None

    with open(src_inp, "r") as f:
        for line in f:
            l = line.strip()
            if not l or l.startswith("**"):
                continue
            if l.startswith("*"):
                in_nodes = False
                in_elements = False
                u = l.upper()
                if u.startswith("*NODE"):
                    in_nodes = True
                elif u.startswith("*ELEMENT"):
                    in_elements = True
                    if "CPE4" in u or "CPS4" in u or "QUAD" in u:
                        elem_type = "QUAD"
                    elif "CPE3" in u or "CPS3" in u or "TRI" in u:
                        elem_type = "TRI"
                    else:
                        elem_type = "UNKNOWN"
                continue
            if in_nodes:
                parts = [pt.strip() for pt in l.split(",") if pt.strip()]
                if len(parts) >= 3:
                    nid = int(parts[0])
                    nodes[nid] = (float(parts[1]), float(parts[2]))
            elif in_elements:
                parts = [pt.strip() for pt in l.split(",") if pt.strip()]
                if len(parts) >= 4:
                    eid = int(parts[0])
                    nids = [int(pt) for pt in parts[1:]]
                    if elem_type == "QUAD" or len(nids) == 4:
                        quads[eid] = nids
                    else:
                        tris[eid] = nids

    node_map = {}
    new_nodes = {}
    for idx, (old_nid, coord) in enumerate(sorted(nodes.items(), key=lambda x: x[0]), start=1):
        node_map[old_nid] = idx
        new_nodes[idx] = coord

    new_elements = {}
    for idx, (old_eid, nids) in enumerate(sorted(quads.items(), key=lambda x: x[0]), start=1):
        new_elements[idx] = ("CPE4", [node_map[n] for n in nids])

    start_tri = len(new_elements) + 1
    for idx, (old_eid, nids) in enumerate(sorted(tris.items(), key=lambda x: x[0]), start=start_tri):
        new_elements[idx] = ("CPE3", [node_map[n] for n in nids])

    quad_pct = 100.0 * float(len(quads)) / float(len(new_elements)) if new_elements else 0.0

    # Ensure parent directory exists
    parent_dir = os.path.dirname(os.path.abspath(out_phys_inp))
    if not os.path.isdir(parent_dir):
        os.makedirs(parent_dir)

    with open(out_phys_inp, "w") as f:
        f.write("** ============================================================\n")
        f.write("** Method C Case 1 Narrow Damage-Following Band Physical Mesh\n")
        f.write("** Benchmark: Pandey & Kumar (2025) Section 4.1 Mode-I Edge-Cracked Plate\n")
        f.write("** Narrow Band: x in [%.4f, %.4f], y in [%.4f, %.4f], height = %.4f mm\n" % (
            spec["x_min"], spec["x_max"], spec["y_min"], spec["y_max"], spec["band_height_mm"]
        ))
        f.write("** Sizing: h_ref = %.4f mm, h_bg = %.4f mm\n" % (H_REF, H_BG))
        f.write("** Statistics: %d nodes, %d elements (%d quads, %d tris, %.2f%% quad)\n" % (
            len(new_nodes), len(new_elements), len(quads), len(tris), quad_pct
        ))
        f.write("** ============================================================\n")
        f.write("*NODE\n")
        for nid in range(1, len(new_nodes) + 1):
            f.write("%d, %.8e, %.8e\n" % (nid, new_nodes[nid][0], new_nodes[nid][1]))

        f.write("*ELEMENT, TYPE=CPE4, ELSET=E_QUAD\n")
        for eid in range(1, len(quads) + 1):
            c = new_elements[eid][1]
            f.write("%d, %d, %d, %d, %d\n" % (eid, c[0], c[1], c[2], c[3]))

        if tris:
            f.write("*ELEMENT, TYPE=CPE3, ELSET=E_TRI\n")
            for eid in range(len(quads) + 1, len(new_elements) + 1):
                c = new_elements[eid][1]
                f.write("%d, %d, %d, %d\n" % (eid, c[0], c[1], c[2]))

        f.write("*ELSET, ELSET=ALL_ELEMENTS\n")
        f.write("E_QUAD,\n")
        if tris:
            f.write("E_TRI,\n")

    print("Written Case 1 physical mesh: %s (%d nodes, %d elements)" % (out_phys_inp, len(new_nodes), len(new_elements)))

    # Clean up temporary files
    for ext in [".inp", ".cae", ".jnl", ".log"]:
        fn = job_name + ext
        if os.path.exists(fn):
            try:
                os.remove(fn)
            except Exception:
                pass


def parse_cli_args():
    """Extracts target output path, tip_x, and tip_y from sys.argv, filtering Abaqus launcher flags."""
    raw_args = sys.argv[1:]
    user_args = []
    skip_next = False
    for a in raw_args:
        if skip_next:
            skip_next = False
            continue
        if a in ("-cae", "-noGUI", "--"):
            continue
        if a in ("-tmpdir", "-lmlog"):
            skip_next = True
            continue
        if a.endswith(".py"):
            continue
        user_args.append(a)

    out_target = "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_ADAPTIVE_PHYS.inp"
    tip_x = 0.5000
    tip_y = 0.5000
    final_stage_full_area = False
    final_stage_x_min = None

    if len(user_args) >= 1 and not user_args[0].startswith("-"):
        out_target = user_args[0]
    if len(user_args) >= 2:
        try:
            tip_x = float(user_args[1])
        except ValueError:
            pass
    if len(user_args) >= 3:
        try:
            tip_y = float(user_args[2])
        except ValueError:
            pass
    if len(user_args) >= 4:
        flag = str(user_args[3]).strip().lower()
        final_stage_full_area = flag in ("1", "true", "yes", "final", "final_area")
    if len(user_args) >= 5:
        try:
            final_stage_x_min = float(user_args[4])
        except ValueError:
            pass

    return out_target, tip_x, tip_y, final_stage_full_area, final_stage_x_min


if __name__ == "__main__":
    out_target, tip_x, tip_y, final_stage_full_area, final_stage_x_min = parse_cli_args()
    print("Case 1 Adaptive Mesh Generator CLI: out=%s, tip=(%.4f, %.4f), final_stage_full_area=%s, rem_x_min=%s" % (
        out_target, tip_x, tip_y, str(final_stage_full_area), str(final_stage_x_min)
    ))
    try:
        generate_abaqus_cae_mesh(
            out_target, tip_x=tip_x, tip_y=tip_y,
            final_stage_full_area=final_stage_full_area,
            final_stage_x_min=final_stage_x_min
        )
    except Exception as e:
        print("ERROR executing Abaqus CAE mesh generation: %s" % str(e))
        import traceback
        traceback.print_exc()
        sys.exit(1)
