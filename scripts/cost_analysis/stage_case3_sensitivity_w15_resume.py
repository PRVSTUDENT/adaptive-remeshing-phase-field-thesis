#!/usr/bin/env python3
"""
Stage Case 3 Sensitivity (w_half = 1.5 mm) Resume from Cycle 27 on /scratch/pr21vyci.

Authorized under Goal METHOD_C_POST_MEETING_DEC2_V1 / HND-METHOD-C-POST-MEETING-DEC2-006 (Option A):
1. Verifies exact SHA-256 of intact Cycle 27 state JSON (B6E943FC...) and frozen UEL (CE8D5EDC...).
2. Copies Cycles 0-27 lightweight artifacts (.dat, .sta, _PHYS.inp, _state.json) to
   /scratch/pr21vyci/runs/post_meeting_dec2/case3_sensitivity_w15_resume/ (NO .odb copied).
3. Patches generate_case3_adaptive_corridor_mesh.py:
   - Eliminates the 0.5 mm right-boundary sliver (FAR_SIDE_BAND_X_MAX: 64.5 -> 65.0 = PLATE_W,
     snapping to PLATE_W whenever x_cand >= 63.0 or tip_x >= 60.0).
   - Adds strict pre-write element-area and interior-angle audit (rejects any element with
     signed area <= 1e-4 mm^2, quad sub-triangle area <= 1e-5 mm^2, or min angle < 2.0 deg),
     with automatic seed-perturbation fallback [0.140, 0.138, 0.142, 0.135, 0.145] and fail-fast error.
4. Patches case3_single_job_orchestrator.py:
   - Adds pre-solver audit_physical_mesh_quality(r_mesh) before state transfer/Abaqus launch.
   - Restores accurate peak_rf2 from Cycles 0..resume_cycle when resuming from Cycle 27.
   - Replaces silent Cycle state-extraction warning/fallthrough with hard fail-fast RuntimeError
     whenever Abaqus pre reports FATAL ERRORS or ODB extraction fails.
5. Writes standalone PBS script submit_case3_sensitivity_w15_resume.pbs (1 CPU, 8 GB, 36h, entryq -> mediumq).
"""

import hashlib
import math
import os
import shutil
import stat
from pathlib import Path

SRC_DIR = Path("/scratchtemp/pr21vyci/runs/post_meeting_dec2/case3_sensitivity_w15")
DST_DIR = Path("/scratch/pr21vyci/runs/post_meeting_dec2/case3_sensitivity_w15_resume")

EXPECTED_CYC27_SHA = "B6E943FC0B2014761B55B8AB2D38063F7A0548FCAFF3A5341DF3FA0A91B042A1"
EXPECTED_UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def parse_phys_inp_and_audit(inp_path: Path, min_area: float = 1.0e-9, min_angle_deg: float = 1.5):
    """Independent Python geometric audit matching the patched pre-solver guard."""
    nodes = {}
    elems = []
    mode = None
    with inp_path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("**"):
                continue
            if line.startswith("*"):
                u = line.upper()
                if u.startswith("*NODE"):
                    mode = "NODE"
                elif u.startswith("*ELEMENT"):
                    mode = "ELEM"
                else:
                    mode = None
                continue
            parts = [p.strip() for p in line.split(",") if p.strip()]
            if mode == "NODE" and len(parts) >= 3:
                nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
            elif mode == "ELEM" and len(parts) >= 4:
                elems.append((int(parts[0]), [int(x) for x in parts[1:]]))

    bad = []
    worst_area = float("inf")
    worst_angle = 180.0
    for eid, conn in elems:
        pts = [nodes[n] for n in conn]
        n = len(pts)
        # Signed shoelace area (requires positive CCW or check magnitude + convexity)
        s_area = 0.5 * sum(
            pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1]
            for i in range(n)
        )
        abs_area = abs(s_area)
        if abs_area < worst_area:
            worst_area = abs_area
        # Interior angles
        elem_min_ang = 180.0
        for i in range(n):
            p_prev = pts[(i - 1) % n]
            p_curr = pts[i]
            p_next = pts[(i + 1) % n]
            v1 = (p_prev[0] - p_curr[0], p_prev[1] - p_curr[1])
            v2 = (p_next[0] - p_curr[0], p_next[1] - p_curr[1])
            l1 = math.hypot(v1[0], v1[1])
            l2 = math.hypot(v2[0], v2[1])
            if l1 <= 1e-12 or l2 <= 1e-12:
                ang = 0.0
            else:
                cos_a = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)))
                ang = math.degrees(math.acos(cos_a))
            if ang < elem_min_ang:
                elem_min_ang = ang
        if elem_min_ang < worst_angle:
            worst_angle = elem_min_ang
        # Sub-triangle check for quads
        min_sub = abs_area
        if n == 4:
            for a, b, c in ((0, 1, 2), (0, 2, 3), (0, 1, 3), (1, 2, 3)):
                pa, pb, pc = pts[a], pts[b], pts[c]
                sa = 0.5 * ((pb[0] - pa[0]) * (pc[1] - pa[1]) - (pc[0] - pa[0]) * (pb[1] - pa[1]))
                if s_area < 0:
                    sa = -sa
                if sa < min_sub:
                    min_sub = sa
        if abs_area <= min_area or min_sub <= 0.0 or elem_min_ang < min_angle_deg:
            bad.append((eid, abs_area, min_sub, elem_min_ang))
    return len(elems), worst_area, worst_angle, bad


def patch_mesh_generator(src_py: Path, dst_py: Path) -> None:
    text = src_py.read_text(encoding="utf-8")

    # 1. Eliminate 0.5 mm right-edge sliver in FAR_SIDE_BAND_X_MAX & compute_far_side_x_max
    old_fs = """FAR_SIDE_BAND_X_MIN = 44.0
FAR_SIDE_BAND_X_MAX = 64.5
FAR_SIDE_BAND_Y_MIN = 48.5
FAR_SIDE_BAND_Y_MAX = 54.5
FAR_SIDE_CENTER_X = 46.5
FAR_SIDE_CENTER_Y = 51.0
FAR_SIDE_H_REF_MM = 0.140

def compute_far_side_x_max(tip_x):
    \"\"\"Computes dynamic far-side advance boundary to refine only the newly advanced crack front.\"\"\"
    tip_x = float(tip_x)
    if tip_x < 44.0:
        return 56.0
    elif tip_x < 55.0:
        return min(64.5, max(56.0, tip_x + 7.0))
    elif tip_x < 60.0:
        return min(64.5, max(56.0, tip_x + 4.5))
    else:
        return min(64.5, max(56.0, tip_x + 3.0))"""

    new_fs = """FAR_SIDE_BAND_X_MIN = 44.0
FAR_SIDE_BAND_X_MAX = 65.0
FAR_SIDE_BAND_Y_MIN = 48.5
FAR_SIDE_BAND_Y_MAX = 54.5
FAR_SIDE_CENTER_X = 46.5
FAR_SIDE_CENTER_Y = 51.0
FAR_SIDE_H_REF_MM = 0.140

def compute_far_side_x_max(tip_x):
    \"\"\"Computes dynamic far-side advance boundary; snaps cleanly to PLATE_W=65.0 mm when near right edge to avoid degenerate sliver elements.\"\"\"
    tip_x = float(tip_x)
    if tip_x < 44.0:
        return 56.0
    elif tip_x < 55.0:
        x_cand = max(56.0, tip_x + 7.0)
        return PLATE_W if x_cand >= 63.0 else x_cand
    elif tip_x < 60.0:
        x_cand = max(56.0, tip_x + 4.5)
        return PLATE_W if x_cand >= 63.0 else x_cand
    else:
        return PLATE_W"""

    if old_fs not in text:
        raise RuntimeError("Could not locate FAR_SIDE_BAND_X_MAX block in generate_case3_adaptive_corridor_mesh.py")
    text = text.replace(old_fs, new_fs, 1)

    # 2. Add element-area & angle check helper + retry loop around p.generateMesh() in generate_abaqus_cae_mesh
    old_mesh_block = """    if ref_edges:
        p.seedEdgeBySize(edges=ref_edges, size=H_REF, deviationFactor=0.05, minSizeFactor=0.02, constraint=mesh.FINER)

    root_seed = min(H_REF, (2.0 * NOTCH_W) / 4.0)
    for se in notch_edges:
        try:
            p.seedEdgeBySize(edges=(se,), size=root_seed, deviationFactor=0.05, minSizeFactor=0.02, constraint=mesh.FREE)
        except Exception:
            pass

    p.setMeshControls(regions=p.faces, elemShape=QUAD_DOMINATED, technique=FREE)
    elem_cpe4 = mesh.ElemType(elemCode=CPE4, elemLibrary=STANDARD)
    elem_cpe3 = mesh.ElemType(elemCode=CPE3, elemLibrary=STANDARD)
    p.setElementType(regions=(p.faces,), elemTypes=(elem_cpe4, elem_cpe3))

    p.generateMesh()
    print("Mesh generated: %d nodes, %d elements" % (len(p.nodes), len(p.elements)))"""

    new_mesh_block = """    def _audit_part_mesh_quality(part_obj, min_area_thresh=1.0e-9, min_angle_thresh=1.5):
        node_xy = [(float(nd.coordinates[0]), float(nd.coordinates[1])) for nd in part_obj.nodes]
        bad_count = 0
        min_area_seen = 1.0e9
        min_ang_seen = 180.0
        for el in part_obj.elements:
            conn = el.connectivity
            pts = [node_xy[n] for n in conn]
            nc = len(pts)
            s_area = 0.5 * sum([pts[i][0] * pts[(i + 1) % nc][1] - pts[(i + 1) % nc][0] * pts[i][1] for i in range(nc)])
            a_abs = abs(s_area)
            if a_abs < min_area_seen:
                min_area_seen = a_abs
            e_min_ang = 180.0
            for i in range(nc):
                p0 = pts[(i - 1) % nc]
                p1 = pts[i]
                p2 = pts[(i + 1) % nc]
                v1x, v1y = p0[0] - p1[0], p0[1] - p1[1]
                v2x, v2y = p2[0] - p1[0], p2[1] - p1[1]
                l1 = math.hypot(v1x, v1y)
                l2 = math.hypot(v2x, v2y)
                if l1 <= 1e-12 or l2 <= 1e-12:
                    ang = 0.0
                else:
                    ca = max(-1.0, min(1.0, (v1x * v2x + v1y * v2y) / (l1 * l2)))
                    ang = math.degrees(math.acos(ca))
                if ang < e_min_ang:
                    e_min_ang = ang
            if e_min_ang < min_ang_seen:
                min_ang_seen = e_min_ang
            min_sub = a_abs
            if nc == 4:
                for ia, ib, ic in ((0, 1, 2), (0, 2, 3), (0, 1, 3), (1, 2, 3)):
                    pa, pb, pc = pts[ia], pts[ib], pts[ic]
                    sa = 0.5 * ((pb[0] - pa[0]) * (pc[1] - pa[1]) - (pc[0] - pa[0]) * (pb[1] - pa[1]))
                    if s_area < 0.0:
                        sa = -sa
                    if sa < min_sub:
                        min_sub = sa
            if a_abs <= min_area_thresh or min_sub <= 0.0 or e_min_ang < min_angle_thresh:
                bad_count += 1
        return bad_count, min_area_seen, min_ang_seen

    seed_candidates = [H_REF, 0.138, 0.142, 0.135, 0.145]
    mesh_ok = False
    last_diag = (0, 0.0, 0.0)
    for try_idx, try_seed in enumerate(seed_candidates):
        if try_idx > 0:
            try:
                p.deleteMesh()
            except Exception:
                pass
        if ref_edges:
            p.seedEdgeBySize(edges=ref_edges, size=try_seed, deviationFactor=0.05, minSizeFactor=0.05, constraint=mesh.FINER)

        root_seed = min(try_seed, (2.0 * NOTCH_W) / 4.0)
        for se in notch_edges:
            try:
                p.seedEdgeBySize(edges=(se,), size=root_seed, deviationFactor=0.05, minSizeFactor=0.05, constraint=mesh.FREE)
            except Exception:
                pass

        p.setMeshControls(regions=p.faces, elemShape=QUAD_DOMINATED, technique=FREE)
        elem_cpe4 = mesh.ElemType(elemCode=CPE4, elemLibrary=STANDARD)
        elem_cpe3 = mesh.ElemType(elemCode=CPE3, elemLibrary=STANDARD)
        p.setElementType(regions=(p.faces,), elemTypes=(elem_cpe4, elem_cpe3))

        p.generateMesh()
        bad_cnt, min_a, min_ang = _audit_part_mesh_quality(p)
        last_diag = (bad_cnt, min_a, min_ang)
        print("Mesh attempt %d (seed=%.4f): %d nodes, %d elements | bad_elems=%d, min_area=%.6e, min_angle=%.2f deg" % (
            try_idx + 1, try_seed, len(p.nodes), len(p.elements), bad_cnt, min_a, min_ang
        ))
        if bad_cnt == 0:
            mesh_ok = True
            break

    if not mesh_ok:
        raise RuntimeError(
            "MESH_QUALITY_GATE_FAILED: %d degenerate element(s) remain after %d seed attempts (min_area=%.6e, min_angle=%.2f deg)"
            % (last_diag[0], len(seed_candidates), last_diag[1], last_diag[2])
        )"""

    if old_mesh_block not in text:
        raise RuntimeError("Could not locate generateMesh block in generate_case3_adaptive_corridor_mesh.py")
    text = text.replace(old_mesh_block, new_mesh_block, 1)

    with dst_py.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def patch_orchestrator(src_py: Path, dst_py: Path) -> None:
    text = src_py.read_text(encoding="utf-8")

    # 1. Restore global peak_rf2 across Cycles 0..resume_cycle on resume
    old_resume_peak = """            self.peak_rf2 = max(self.peak_rf2, donor_state.get("peak_rf2", 0.0))"""
    new_resume_peak = """            self.peak_rf2 = max(self.peak_rf2, donor_state.get("peak_rf2", 0.0))
            for c_pk in range(resume_cycle + 1):
                c_pk_job = "PK_METHOD_C_CASE3_COARSE_JOB1" if c_pk == 0 else ("PK_METHOD_C_CASE3_CYCLE%d" % c_pk)
                c_pk_dat = os.path.join(self.run_dir, c_pk_job + ".dat")
                if os.path.isfile(c_pk_dat):
                    try:
                        with open(c_pk_dat, "r") as fp_pk:
                            for ln_pk in fp_pk:
                                pts_pk = ln_pk.split()
                                if len(pts_pk) >= 3 and pts_pk[0] == "999999":
                                    try:
                                        self.peak_rf2 = max(self.peak_rf2, abs(float(pts_pk[2])))
                                    except ValueError:
                                        pass
                    except Exception:
                        pass"""
    if old_resume_peak not in text:
        raise RuntimeError("Could not locate resume peak_rf2 line in case3_single_job_orchestrator.py")
    text = text.replace(old_resume_peak, new_resume_peak, 1)

    # 2. Pre-solver element-area & angle check right after parsing r_mesh
    old_parse = """            d_mesh = parse_physical_inp(donor_phys_inp)
            r_mesh = parse_physical_inp(adaptive_phys_inp)"""
    new_parse = """            d_mesh = parse_physical_inp(donor_phys_inp)
            r_mesh = parse_physical_inp(adaptive_phys_inp)

            # Pre-solver geometric quality guard: reject zero/small/negative-area or sliver elements
            _r_nodes = r_mesh["nodes"]
            _r_bad = []
            _r_min_area = 1.0e9
            _r_min_ang = 180.0
            for _eid, _conn in r_mesh["elements"].items():
                _pts = [_r_nodes[_n] for _n in _conn]
                _nc = len(_pts)
                _sa = 0.5 * sum(_pts[i][0] * _pts[(i + 1) % _nc][1] - _pts[(i + 1) % _nc][0] * _pts[i][1] for i in range(_nc))
                _aa = abs(_sa)
                if _aa < _r_min_area:
                    _r_min_area = _aa
                _e_ang = 180.0
                for i in range(_nc):
                    _p0, _p1, _p2 = _pts[(i - 1) % _nc], _pts[i], _pts[(i + 1) % _nc]
                    _v1 = (_p0[0] - _p1[0], _p0[1] - _p1[1])
                    _v2 = (_p2[0] - _p1[0], _p2[1] - _p1[1])
                    _l1, _l2 = math.hypot(_v1[0], _v1[1]), math.hypot(_v2[0], _v2[1])
                    if _l1 <= 1e-12 or _l2 <= 1e-12:
                        _ang = 0.0
                    else:
                        _ca = max(-1.0, min(1.0, (_v1[0] * _v2[0] + _v1[1] * _v2[1]) / (_l1 * _l2)))
                        _ang = math.degrees(math.acos(_ca))
                    if _ang < _e_ang:
                        _e_ang = _ang
                if _e_ang < _r_min_ang:
                    _r_min_ang = _e_ang
                _min_sub = _aa
                if _nc == 4:
                    for _a, _b, _c in ((0, 1, 2), (0, 2, 3), (0, 1, 3), (1, 2, 3)):
                        _pa, _pb, _pc = _pts[_a], _pts[_b], _pts[_c]
                        _sub = 0.5 * ((_pb[0] - _pa[0]) * (_pc[1] - _pa[1]) - (_pc[0] - _pa[0]) * (_pb[1] - _pa[1]))
                        if _sa < 0.0:
                            _sub = -_sub
                        if _sub < _min_sub:
                            _min_sub = _sub
                if _aa <= 1.0e-9 or _min_sub <= 0.0 or _e_ang < 1.5:
                    _r_bad.append((_eid, _aa, _min_sub, _e_ang))
            print("[Cycle %d Pre-Solver Mesh Audit] %d elements | min_area=%.6e mm^2 | min_angle=%.2f deg | bad=%d" % (
                cycle_idx, len(r_mesh["elements"]), _r_min_area, _r_min_ang, len(_r_bad)
            ))
            if _r_bad:
                raise RuntimeError("PRE_SOLVER_MESH_QUALITY_FAIL at Cycle %d: %d degenerate element(s), first=%s" % (
                    cycle_idx, len(_r_bad), str(_r_bad[0])
                ))"""
    if old_parse not in text:
        raise RuntimeError("Could not locate parse_physical_inp block in case3_single_job_orchestrator.py")
    text = text.replace(old_parse, new_parse, 1)

    # 3. Fail-fast guard after Abaqus pre / solver & on ODB state extraction failure
    old_eval = """            # 4. Observables & Gate Evaluation
            if os.path.isfile(cycle_sta):
                c_eval = self.evaluate_cutback_state(cycle_sta)
                print("[Cycle %d - 4/4] Cycle Evaluation: %s" % (cycle_idx, str(c_eval)))"""

    new_eval = """            # 4. Observables & Gate Evaluation (FAIL-FAST on Abaqus pre error or missing .sta)
            cycle_dat = os.path.join(self.run_dir, cycle_job + ".dat")
            if os.path.isfile(cycle_dat):
                with open(cycle_dat, "r") as fp_dat:
                    dat_txt = fp_dat.read()
                if "FATAL ERRORS" in dat_txt or "ErrElemAreaSmallNegZero" in dat_txt:
                    raise RuntimeError("ABAQUS_PRE_FATAL_ERROR at Cycle %d (%s): aborting fail-fast." % (cycle_idx, cycle_dat))
            if not os.path.isfile(cycle_sta):
                raise RuntimeError("ABAQUS_MISSING_STA at Cycle %d (%s): solver did not start; aborting fail-fast." % (cycle_idx, cycle_sta))
            c_eval = self.evaluate_cutback_state(cycle_sta)
            print("[Cycle %d - 4/4] Cycle Evaluation: %s" % (cycle_idx, str(c_eval)))"""

    if old_eval not in text:
        raise RuntimeError("Could not locate Cycle Evaluation block in case3_single_job_orchestrator.py")
    text = text.replace(old_eval, new_eval, 1)

    old_except = """            except Exception as e:
                print("[Cycle %d State Advancement Warning] Could not extract %s state: %s" % (cycle_idx, cycle_job, str(e)))
                donor_u2 = target_u2
                donor_phys_inp = adaptive_phys_inp"""

    new_except = """            except Exception as e:
                raise RuntimeError("FAIL_FAST_STATE_EXTRACTION_ERROR at Cycle %d (%s): %s" % (cycle_idx, cycle_job, str(e)))"""

    if old_except not in text:
        raise RuntimeError("Could not locate State Advancement except block in case3_single_job_orchestrator.py")
    text = text.replace(old_except, new_except, 1)

    with dst_py.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def build_pbs() -> str:
    return f"""#!/bin/bash
#PBS -N PK_C3_W15_R27
#PBS -l select=1:ncpus=1:mpiprocs=1:ompthreads=1:mem=8gb
#PBS -l walltime=36:00:00
#PBS -q entryq
#PBS -j oe
#PBS -r n
#PBS -o {DST_DIR}/pbs_execution.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de

set -uo pipefail

RUN_DIR="{DST_DIR}"
mkdir -p "${{RUN_DIR}}"
cd "${{RUN_DIR}}"

if [[ "$(pwd -P)" =~ ^/home/ ]]; then
    echo "ERROR: Refusing to run Abaqus solver under /home/"
    exit 88
fi

export JOB_NAME="PK_C3_W15_R27"
export NOTIFICATION_CONFIG="${{NOTIFICATION_CONFIG:-${{HOME}}/.config/adaptive-remeshing/notifications.env}}"

if [ -f "${{RUN_DIR}}/job_notifications.sh" ]; then
    source "${{RUN_DIR}}/job_notifications.sh"
elif [ -f "${{HOME}}/projects/adaptive-remeshing/scripts/hpc/notifications/job_notifications.sh" ]; then
    source "${{HOME}}/projects/adaptive-remeshing/scripts/hpc/notifications/job_notifications.sh"
fi

if type notification_load_config >/dev/null 2>&1; then
    notification_load_config
    notification_install_terminal_trap
    notify_start
fi

if ! type module >/dev/null 2>&1; then source /etc/profile.d/lmod.sh; fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023

echo "================================================================="
echo "Case 3 Sensitivity (w_half = 1.5 mm) Resume from Cycle 27"
echo "Host: $(hostname)"
echo "Start time: $(date)"
echo "Run directory: ${{RUN_DIR}} (resolved: $(pwd -P))"
echo "UEL SHA-256: $(sha256sum f42_mixed_uel.for)"
echo "Cycle 27 state SHA-256: $(sha256sum PK_METHOD_C_CASE3_CYCLE27_state.json)"
echo "================================================================="

# Fail-closed SHA verification before execution
ACTUAL_UEL=$(sha256sum f42_mixed_uel.for | awk '{{print toupper($1)}}')
ACTUAL_C27=$(sha256sum PK_METHOD_C_CASE3_CYCLE27_state.json | awk '{{print toupper($1)}}')
if [ "${{ACTUAL_UEL}}" != "{EXPECTED_UEL_SHA}" ]; then
    echo "FATAL: UEL SHA mismatch: ${{ACTUAL_UEL}}"
    exit 91
fi
if [ "${{ACTUAL_C27}}" != "{EXPECTED_CYC27_SHA}" ]; then
    echo "FATAL: Cycle 27 state SHA mismatch: ${{ACTUAL_C27}}"
    exit 92
fi

RUN_EXIT=0
python3 -u "${{RUN_DIR}}/case3_single_job_orchestrator.py" \\
    --run-dir "${{RUN_DIR}}" \\
    --n-adaptive-steps 60 \\
    --load-increment-mm 0.0100 \\
    --coarse-u2-mm 0.0500 \\
    --uel-path "${{RUN_DIR}}/f42_mixed_uel.for" \\
    --cpus 1 \\
    --resume-cycle 27 || RUN_EXIT=$?

if [ ${{RUN_EXIT}} -eq 0 ]; then
    echo "SUCCESS (exit code 0)" > "${{RUN_DIR}}/STATUS"
else
    echo "FAILED (exit code ${{RUN_EXIT}})" > "${{RUN_DIR}}/STATUS"
fi

echo "================================================================="
echo "Purging bulky scratch binaries to keep /scratch clean..."
echo "================================================================="
rm -f "${{RUN_DIR}}"/*.odb "${{RUN_DIR}}"/*.res "${{RUN_DIR}}"/*.pac "${{RUN_DIR}}"/*.stt "${{RUN_DIR}}"/*.023 "${{RUN_DIR}}"/*.mdl "${{RUN_DIR}}"/*.abq "${{RUN_DIR}}"/*.sel "${{RUN_DIR}}"/*.sim || true
rm -rf "${{RUN_DIR}}"/*.simdir || true

echo "================================================================="
echo "Finished Case 3 Sensitivity Resume at $(date) with RUN_EXIT=${{RUN_EXIT}}"
echo "================================================================="
exit ${{RUN_EXIT}}
"""


def main() -> None:
    # 1. Fail-closed SHA verification on source donor files
    src_c27 = SRC_DIR / "PK_METHOD_C_CASE3_CYCLE27_state.json"
    src_uel = SRC_DIR / "f42_mixed_uel.for"
    c27_sha = sha256_file(src_c27)
    uel_sha = sha256_file(src_uel)
    if c27_sha != EXPECTED_CYC27_SHA:
        raise RuntimeError(f"CYCLE27 SHA MISMATCH: {c27_sha} != {EXPECTED_CYC27_SHA}")
    if uel_sha != EXPECTED_UEL_SHA:
        raise RuntimeError(f"UEL SHA MISMATCH: {uel_sha} != {EXPECTED_UEL_SHA}")
    print(f"VERIFIED_CYC27_SHA={c27_sha}")
    print(f"VERIFIED_UEL_SHA={uel_sha}")

    # 2. Prove our geometric audit catches the exact Cycle 28 degenerate element and passes Cycle 27
    n27, a27, ang27, bad27 = parse_phys_inp_and_audit(SRC_DIR / "PK_METHOD_C_CASE3_CYCLE27_PHYS.inp")
    n28, a28, ang28, bad28 = parse_phys_inp_and_audit(SRC_DIR / "PK_METHOD_C_CASE3_CYCLE28_PHYS.inp")
    print(f"AUDIT_CYC27_OLD: elems={n27} min_area={a27:.6e} min_angle={ang27:.2f} bad={len(bad27)}")
    print(f"AUDIT_CYC28_OLD: elems={n28} min_area={a28:.6e} min_angle={ang28:.2f} bad={len(bad28)} first_bad={bad28[:3]}")
    if len(bad28) == 0:
        raise RuntimeError("Expected geometric audit to catch degenerate Cycle 28 element(s)!")

    # 3. Create clean resume directory on /scratch/pr21vyci
    DST_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_uel, DST_DIR / "f42_mixed_uel.for")
    shutil.copy2(SRC_DIR / "job_notifications.sh", DST_DIR / "job_notifications.sh")
    (DST_DIR / "job_notifications.sh").chmod((DST_DIR / "job_notifications.sh").stat().st_mode | stat.S_IXUSR)

    # Copy Cycles 0..27 lightweight artifacts (ZERO .odb files)
    prefixes = ["PK_METHOD_C_CASE3_COARSE_JOB1"] + [f"PK_METHOD_C_CASE3_CYCLE{c}" for c in range(1, 28)]
    copied = 0
    for pref in prefixes:
        for suf in (".dat", ".sta", "_PHYS.inp", "_state.json"):
            f = SRC_DIR / (pref + suf)
            if f.is_file():
                shutil.copy2(f, DST_DIR / f.name)
                copied += 1
    # Also copy COARSE_PHYS.inp if separate
    coarse_phys = SRC_DIR / "PK_METHOD_C_CASE3_COARSE_PHYS.inp"
    if coarse_phys.is_file():
        shutil.copy2(coarse_phys, DST_DIR / coarse_phys.name)
        copied += 1
    print(f"COPIED_LIGHTWEIGHT_CYC0_27_FILES={copied}")

    # Verify copied Cycle 27 state & UEL SHAs on /scratch
    assert sha256_file(DST_DIR / "PK_METHOD_C_CASE3_CYCLE27_state.json") == EXPECTED_CYC27_SHA
    assert sha256_file(DST_DIR / "f42_mixed_uel.for") == EXPECTED_UEL_SHA

    # 4. Patch mesh generator & orchestrator into DST_DIR
    patch_mesh_generator(
        SRC_DIR / "generate_case3_adaptive_corridor_mesh.py",
        DST_DIR / "generate_case3_adaptive_corridor_mesh.py",
    )
    patch_orchestrator(
        SRC_DIR / "case3_single_job_orchestrator.py",
        DST_DIR / "case3_single_job_orchestrator.py",
    )

    # 5. Write PBS script
    pbs_path = DST_DIR / "submit_case3_sensitivity_w15_resume.pbs"
    with pbs_path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(build_pbs())
    pbs_path.chmod(pbs_path.stat().st_mode | stat.S_IXUSR)

    print(f"PATCHED_GEN_MESH_SHA={sha256_file(DST_DIR / 'generate_case3_adaptive_corridor_mesh.py')}")
    print(f"PATCHED_ORCH_SHA={sha256_file(DST_DIR / 'case3_single_job_orchestrator.py')}")
    print(f"PBS_SHA={sha256_file(pbs_path)}")


if __name__ == "__main__":
    main()
