"""Build Case 1 and Case 2 Level-1 C00->C01 native adaptive remesh/transfer/hold/RIKS packages.

Reuses the shared Case 3 C01-C06 workflow adapters (FIX-01..FIX-07 via
level1_c06_workflow_adapter.py), frozen UEL CE8D5EDC..., and authentic full-field
C00 donors harvested from jobs 1429164.mmaster02 (Case 1) and 1429165.mmaster02 (Case 2).
Classified explicitly as LEVEL1_DIAGNOSTIC_ONLY__NOT_STRICT_QUALIFICATION.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent

for _p in (str(REPO_ROOT), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_native_diagnostic_packages as bnd  # noqa: E402
import level1_c06_workflow_adapter as l1  # noqa: E402
import shared_benchmark_adapters as sba  # noqa: E402

BENCHMARK_L0_MM = 0.0075
BENCHMARK_GC_KN_MM = 0.0027
E_GPA = 210.0
NU = 0.30
K_RES = 1.0e-7


def _load_authentic_c00_donor(donor_json_path: Path) -> Dict[str, Any]:
    raw = json.loads(donor_json_path.read_text(encoding="utf-8"))
    nodes = {int(k): (float(v[0]), float(v[1])) for k, v in raw["nodes"].items()}
    quads = {int(k): [int(x) for x in v] for k, v in raw["quads"].items()}
    tris = {int(k): [int(x) for x in v] for k, v in raw["tris"].items()}
    u_nodal = {int(k): (float(v[0]), float(v[1])) for k, v in raw["u_nodal"].items()}
    gp_d: Dict[Tuple[int, int], float] = {}
    gp_h: Dict[Tuple[int, int], float] = {}
    for k, val in raw["gp_d"].items():
        eid_s, gp_s = k.split("_")
        gp_d[(int(eid_s), int(gp_s))] = float(val)
    for k, val in raw["gp_h"].items():
        eid_s, gp_s = k.split("_")
        gp_h[(int(eid_s), int(gp_s))] = float(val)
    donor_mesh = {"nodes": nodes, "quads": quads, "tris": tris}
    donor_d_nodal = sba.gp_damage_to_nodal(donor_mesh, gp_d)
    return {
        "meta": {k: v for k, v in raw.items() if k not in ("nodes", "quads", "tris", "u_nodal", "gp_d", "gp_h", "gp_miseseri", "curve")},
        "mesh": donor_mesh,
        "u_nodal": u_nodal,
        "d_nodal": donor_d_nodal,
        "gp_d": gp_d,
        "gp_h": gp_h,
    }


def _write_wrapped_nset(lines: List[str], name: str, nids: List[int]) -> None:
    lines.append(f"*NSET, NSET={name}")
    s_nids = sorted(nids)
    for i in range(0, len(s_nids), 12):
        lines.append(", ".join(str(n) for n in s_nids[i : i + 12]))


def write_3layer_transferred_deck(
    spec: sba.BenchmarkGeometrySpec,
    out_deck_path: Path,
    receiver_mesh: Dict[str, Any],
    recip_d: Dict[int, float],
    recip_h_gp: Dict[Tuple[int, int], float],
    donor_u2: float,
    target_u2: float,
    job_label: str,
) -> Dict[str, Any]:
    """Assemble shared 3-layer Method C C01 deck matching 291/292 orchestrator semantics."""
    r_nodes: Dict[int, Tuple[float, float]] = receiver_mesh["nodes"]
    r_quads: Dict[int, List[int]] = receiver_mesh["quads"]
    r_tris: Dict[int, List[int]] = receiver_mesh["tris"]
    num_phys = len(r_quads) + len(r_tris)
    max_eid = max(list(r_quads.keys()) + list(r_tris.keys()))
    if max_eid > num_phys:
        raise RuntimeError(f"Non-contiguous physical element IDs in receiver mesh: max={max_eid} > count={num_phys}")
    num_phys_f = float(num_phys)
    offset_disp = num_phys
    offset_vis = 2 * num_phys

    bottom_nodes: List[int] = []
    top_nodes: List[int] = []
    pin_node = None
    min_bottom_x = 1.0e9
    for nid, (x, y) in r_nodes.items():
        if abs(y - 0.0) < 1.0e-4:
            bottom_nodes.append(nid)
            if x < min_bottom_x:
                min_bottom_x = x
                pin_node = nid
        if abs(y - spec.domain_height_mm) < 1.0e-4:
            top_nodes.append(nid)
    if pin_node is None or not bottom_nodes or not top_nodes:
        raise RuntimeError(f"Incomplete boundary sets for {spec.case_id}: bot={len(bottom_nodes)}, top={len(top_nodes)}")

    rp_nid = 999999
    if rp_nid in r_nodes:
        raise RuntimeError("Receiver mesh already uses reserved RP node 999999")

    lines: List[str] = [
        "** ==========================================================",
        f"** Abaqus Input Deck - 3-Layer Method C C00->C01 Diagnostic ({spec.case_id})",
        f"** Model: {job_label} (LEVEL1_DIAGNOSTIC_ONLY__NOT_STRICT_QUALIFICATION)",
        f"** Discretization: {len(r_nodes)} nodes, {num_phys} physical elements ({len(r_quads)} quads, {len(r_tris)} tris)",
        f"** Material: E = {E_GPA:.1f} GPa, nu = {NU:.2f}, Gc = {BENCHMARK_GC_KN_MM:.6f} kN/mm, l0 = {BENCHMARK_L0_MM:.4f} mm",
        f"** Hold at donor u2 = {donor_u2:.6f} mm -> RIKS advance target u2 = {target_u2:.6f} mm",
        f"** Frozen Subroutine: {bnd.FROZEN_UEL_REL} (CE8D5EDC...)",
        "** ==========================================================",
        "*HEADING",
        f"Method C {spec.case_id} Level 1 C00->C01 Diagnostic ({job_label})",
        "*PREPRINT, ECHO=NO, MODEL=NO, HISTORY=NO",
        "*NODE, NSET=ALLNODES",
    ]
    for nid in sorted(r_nodes.keys()):
        x, y = r_nodes[nid]
        lines.append(f"{nid}, {x:.8e}, {y:.8e}")
    lines.append(f"{rp_nid}, {spec.rp_coords[0]:.8e}, {spec.rp_coords[1]:.8e}")

    if r_quads:
        lines.append("*USER ELEMENT, NODES=4, TYPE=U1, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM")
        lines.append("3")
        lines.append("*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD")
        for eid in sorted(r_quads.keys()):
            lines.append(f"{eid}, " + ", ".join(str(n) for n in r_quads[eid]))
    if r_tris:
        lines.append("*USER ELEMENT, NODES=3, TYPE=U3, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM")
        lines.append("3")
        lines.append("*ELEMENT, TYPE=U3, ELSET=PHASE_TRI")
        for eid in sorted(r_tris.keys()):
            lines.append(f"{eid}, " + ", ".join(str(n) for n in r_tris[eid]))

    if r_quads:
        lines.append("*USER ELEMENT, NODES=4, TYPE=U2, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM")
        lines.append("1, 2")
        lines.append("*ELEMENT, TYPE=U2, ELSET=DISP_QUAD")
        for eid in sorted(r_quads.keys()):
            lines.append(f"{eid + offset_disp}, " + ", ".join(str(n) for n in r_quads[eid]))
    if r_tris:
        lines.append("*USER ELEMENT, NODES=3, TYPE=U4, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM")
        lines.append("1, 2")
        lines.append("*ELEMENT, TYPE=U4, ELSET=DISP_TRI")
        for eid in sorted(r_tris.keys()):
            lines.append(f"{eid + offset_disp}, " + ", ".join(str(n) for n in r_tris[eid]))

    if r_quads:
        lines.append("*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad")
        for eid in sorted(r_quads.keys()):
            lines.append(f"{eid + offset_vis}, " + ", ".join(str(n) for n in r_quads[eid]))
    if r_tris:
        lines.append("*ELEMENT, TYPE=CPE3, ELSET=umatelem_tri")
        for eid in sorted(r_tris.keys()):
            lines.append(f"{eid + offset_vis}, " + ", ".join(str(n) for n in r_tris[eid]))

    lines.append("*ELSET, ELSET=All_elem")
    if r_quads and r_tris:
        lines.append("umatelem_quad, umatelem_tri")
    elif r_quads:
        lines.append("umatelem_quad")
    else:
        lines.append("umatelem_tri")
    lines.append("*ELSET, ELSET=umatelem")
    lines.append("All_elem")

    _write_wrapped_nset(lines, "N_BOTTOM", bottom_nodes)
    _write_wrapped_nset(lines, "N_TOP", top_nodes)
    lines.append(f"*NSET, NSET=N_PIN\n{pin_node}")
    lines.append(f"*NSET, NSET=N_RP\n{rp_nid}")

    prop_line = f"{BENCHMARK_L0_MM:.4f}, {BENCHMARK_GC_KN_MM:.6f}, {E_GPA:.1f}, {NU:.2f}, {K_RES:.1e}, {num_phys_f:.1f}"
    if r_quads:
        lines.append(f"*UEL PROPERTY, ELSET=PHASE_QUAD\n{prop_line}")
        lines.append(f"*UEL PROPERTY, ELSET=DISP_QUAD\n{prop_line}")
    if r_tris:
        lines.append(f"*UEL PROPERTY, ELSET=PHASE_TRI\n{prop_line}")
        lines.append(f"*UEL PROPERTY, ELSET=DISP_TRI\n{prop_line}")

    lines.append("*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0")
    lines.append("*MATERIAL, NAME=DUMMY_MAT")
    lines.append(f"*USER MATERIAL, CONSTANTS=3\n{E_GPA:.1f}, {NU:.2f}, {num_phys_f:.1f}")
    lines.append("*DEPVAR\n20")

    lines.append("*INITIAL CONDITIONS, TYPE=SOLUTION")
    for eid in sorted(r_quads.keys()):
        conn = r_quads[eid]
        d_elem_avg = sum(recip_d.get(n, 0.0) for n in conn) / 4.0
        deg = (1.0 - d_elem_avg) ** 2 + K_RES
        h1, h2, h3, h4 = (recip_h_gp.get((eid, gp), 0.0) for gp in range(1, 5))
        sv = [d_elem_avg] * 4 + [h1, h2, h3, h4, h1, h2, h3, h4, d_elem_avg, d_elem_avg, deg, h1, 0.0, 0.0]
        lines.append(f"{eid:8d}, " + ", ".join(f"{v:14.7e}" for v in sv[:7]))
        lines.append("  " + ", ".join(f"{v:14.7e}" for v in sv[7:15]))
        lines.append("  " + ", ".join(f"{v:14.7e}" for v in sv[15:18]))

    for eid in sorted(r_tris.keys()):
        conn = r_tris[eid]
        d_elem_avg = sum(recip_d.get(n, 0.0) for n in conn) / 3.0
        deg = (1.0 - d_elem_avg) ** 2 + K_RES
        h1 = recip_h_gp.get((eid, 1), 0.0)
        sv = [d_elem_avg, d_elem_avg, d_elem_avg, 0.0, h1, h1, h1, h1, h1, 0.0, 0.0, 0.0, d_elem_avg, d_elem_avg, deg, h1, 0.0, 0.0]
        lines.append(f"{eid:8d}, " + ", ".join(f"{v:14.7e}" for v in sv[:7]))
        lines.append("  " + ", ".join(f"{v:14.7e}" for v in sv[7:15]))
        lines.append("  " + ", ".join(f"{v:14.7e}" for v in sv[15:18]))

    for nid in sorted(top_nodes):
        lines.append("*EQUATION\n2")
        lines.append(f"{nid}, 2, 1.0, {rp_nid}, 2, -1.0")

    lines.append("*AMPLITUDE, NAME=CONST_HOLD\n0.0, 1.0, 1.0, 1.0")
    lines.extend([
        "*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=100",
        "*STATIC",
        "1.0, 1.0, 1.0E-08, 1.0",
        "*BOUNDARY",
        "N_BOTTOM, 2, 2, 0.0",
        "N_PIN, 1, 1, 0.0",
        "N_TOP, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        "*BOUNDARY, AMPLITUDE=CONST_HOLD",
        f"N_RP, 2, 2, {donor_u2:.6f}",
        "*OUTPUT, FIELD, FREQUENCY=1",
        "*NODE OUTPUT, NSET=N_RP\nU, RF",
        "*NODE OUTPUT, NSET=N_BOTTOM\nRF",
        "*NODE OUTPUT\nU",
        "*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, MISESAVG, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2",
        "*END STEP",
        "*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=5000",
        "*STATIC, RIKS",
        "0.002, 1.0, 1.0E-14, 0.05, 1.0",
        "*BOUNDARY, OP=MOD",
        f"N_RP, 2, 2, {target_u2:.6f}",
        "*OUTPUT, FIELD, FREQUENCY=5",
        "*NODE OUTPUT, NSET=N_RP\nU, RF",
        "*NODE OUTPUT, NSET=N_BOTTOM\nRF",
        "*NODE OUTPUT\nU",
        "*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, MISESAVG, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2",
        "*END STEP",
    ])

    out_deck_path.parent.mkdir(parents=True, exist_ok=True)
    out_deck_path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return {
        "n_nodes": len(r_nodes),
        "n_quads": len(r_quads),
        "n_tris": len(r_tris),
        "n_phys": num_phys,
        "n_bottom": len(bottom_nodes),
        "n_top": len(top_nodes),
        "pin_node": pin_node,
    }


def build_case_package(
    spec: sba.BenchmarkGeometrySpec,
    donor_json_rel: str,
    donor_job_id: str,
    receiver_phys_rel: str,
    pkg_dir_rel: str,
    remote_run_dir: str,
    job_name: str,
    target_u2: float,
    walltime_hours: int,
) -> Dict[str, Any]:
    frozen_uel = REPO_ROOT / bnd.FROZEN_UEL_REL
    donor_json = REPO_ROOT / donor_json_rel
    donor = _load_authentic_c00_donor(donor_json)
    receiver_mesh = sba.load_physical_mesh(REPO_ROOT / receiver_phys_rel)

    tr = l1.run_level1_transfer_cycle(
        spec=spec,
        donor_mesh=donor["mesh"],
        donor_u=donor["u_nodal"],
        donor_d=donor["d_nodal"],
        donor_gp_h=donor["gp_h"],
        receiver_mesh=receiver_mesh,
        raw_gp_d=donor["gp_d"],
        native_gate={"accepted": False, "step": "Step-2"},
        use_case3_defaults_for_diag=False,
    )
    assert tr["selected_driver"] == "CONSTRUCTED_DAMAGE_ENVELOPE", tr["selected_driver"]
    assert tr["gp_coverage_complete"], f"{spec.case_id} incomplete GP coverage"
    assert tr["h_nonnegative"], f"{spec.case_id} negative transferred H"

    pkg_dir = REPO_ROOT / pkg_dir_rel
    inp_path = pkg_dir / f"{job_name}.inp"
    donor_u2 = float(donor["meta"]["terminal_u2_mm"])
    donor_rf2 = float(donor["meta"]["terminal_rf2_kN"])

    deck_stats = write_3layer_transferred_deck(
        spec=spec,
        out_deck_path=inp_path,
        receiver_mesh=receiver_mesh,
        recip_d=tr["recv_d"],
        recip_h_gp=tr["recv_gp_h"],
        donor_u2=donor_u2,
        target_u2=target_u2,
        job_label=job_name,
    )

    pbs_path = pkg_dir / f"submit_{job_name}.pbs"
    bnd.write_watchdog_pbs(
        pbs_path=pbs_path,
        job_name=job_name,
        run_dir=remote_run_dir,
        inp_name=inp_path.name,
        uel_name=frozen_uel.name,
        walltime_hours=walltime_hours,
        reservation_id=f"RES-{job_name}",
        datacheck=False,
    )

    man_name = f"M1_{job_name.removeprefix('PK_')}_MANIFEST.json"
    man_path = bnd.build_mode1_manifest(
        pkg_dir=pkg_dir,
        manifest_name=man_name,
        adapter="mode1-qualified-batch-v2",
        scientific_scope="MODE1",
        technical_stage="C1-2",
        batch_name=f"M1_{job_name.removeprefix('PK_')}",
        remote_run_dir=remote_run_dir,
        inp_path=inp_path,
        uel_path=frozen_uel,
        solve_job_id=job_name,
        solve_pbs_path=pbs_path,
        datacheck_dat_name=f"{job_name}_DC.dat",
        solve_walltime_hours=walltime_hours,
        purpose_solve=(
            f"{spec.case_id} Level-1 C00->C01 adaptive remesh, FIX-01..FIX-07 state transfer, "
            f"Step-1-Hold at u2={donor_u2:.6f} mm (donor RF2={donor_rf2:.6f} kN) and Step-2-Advance RIKS to {target_u2:.6f} mm"
        ),
        acceptance=(
            "Exit 0 or completed RIKS advance, clean datacheck, Step-1-Hold force continuity within +/-5% of authentic "
            f"donor {donor_job_id} RF2={donor_rf2:.6f} kN, forward crack growth in Step-2-Advance; labeled LEVEL1_DIAGNOSTIC_ONLY"
        ),
        extra_meta={
            "diagnostic_classification": "LEVEL1_DIAGNOSTIC_ONLY__NOT_STRICT_QUALIFICATION",
            "donor_job_id": donor_job_id,
            "donor_json": donor_json_rel,
            "donor_odb": donor["meta"]["odb_path"],
            "donor_frame": f"{donor['meta']['chosen_step']} frame {donor['meta']['chosen_frame_idx']}",
            "donor_u2_mm": donor_u2,
            "donor_rf2_kN": donor_rf2,
            "donor_raw_gp_d_max": tr["raw_signal_d_max"],
            "selected_driver": tr["selected_driver"],
            "receiver_phys_inp": receiver_phys_rel,
            "transfer_summary": {
                "receiver_node_count": tr["receiver_node_count"],
                "receiver_gp_count": tr["receiver_gp_count"],
                "receiver_d_min": tr["receiver_d_min"],
                "receiver_d_max": tr["receiver_d_max"],
                "h_min": tr["h_min"],
                "h_nonnegative": tr["h_nonnegative"],
                "gp_coverage_complete": tr["gp_coverage_complete"],
            },
            "deck_stats": deck_stats,
        },
    )

    return {
        "case_id": spec.case_id,
        "job_name": job_name,
        "pkg_dir": pkg_dir_rel,
        "manifest": str(man_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "manifest_sha256": bnd.sha256_file_lower(man_path),
        "inp": str(inp_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "inp_sha256": bnd.sha256_file_lower(inp_path),
        "uel_sha256": bnd.sha256_file_lower(frozen_uel),
        "remote_run_dir": remote_run_dir,
        "donor_job_id": donor_job_id,
        "donor_u2_mm": donor_u2,
        "donor_rf2_kN": donor_rf2,
        "selected_driver": tr["selected_driver"],
        "raw_signal_d_max": tr["raw_signal_d_max"],
        "receiver_d_min": tr["receiver_d_min"],
        "receiver_d_max": tr["receiver_d_max"],
        "h_min": tr["h_min"],
        "deck_stats": deck_stats,
    }


def main() -> None:
    c1 = build_case_package(
        spec=sba.CASE1_SPEC,
        donor_json_rel="results/validation/cross_benchmark_regression_v1/c1_1429164_c00_donor.json",
        donor_job_id="1429164.mmaster02",
        receiver_phys_rel="models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_ADAPTIVE_PHYS.inp",
        pkg_dir_rel="models/pandey_kumar_mode1/337_case1_l1_c01_remesh_exec",
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_case1_l1_c01_remesh",
        job_name="PK_C1_L1_C01_REMESH_T1",
        target_u2=0.011000,
        walltime_hours=2,
    )
    c2 = build_case_package(
        spec=sba.CASE2_SPEC,
        donor_json_rel="results/validation/cross_benchmark_regression_v1/c2_1429165_c00_donor.json",
        donor_job_id="1429165.mmaster02",
        receiver_phys_rel="models/pandey_kumar_mode1/292_method_c_case2/PK_METHOD_C_CASE2_ADAPTIVE_PHYS.inp",
        pkg_dir_rel="models/pandey_kumar_mode1/338_case2_l1_c01_remesh_exec",
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_case2_l1_c01_remesh",
        job_name="PK_C2_L1_C01_REMESH_T1",
        target_u2=0.010000,
        walltime_hours=4,
    )
    summary = {"case1_c01": c1, "case2_c01": c2}
    out_summary = HERE / "C1_C2_L1_C01_REMESH_PACKAGE_AUDIT_20261216.json"
    out_summary.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
