"""Audit the historical F1852 solve inputs against the selected Method C donors."""
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as reader
sys.path.insert(0, str(ROOT / 'scripts/remeshing'))
from reusable_2d_adaptive_framework import MeshQualityAuditEngine

BASE = ROOT / 'models/pandey_kumar_mode1'
SOURCES = {
    1: '335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r2_donor_v7_entryq/solve/PK_C1_C00_EXP5R2_DONOR_V7.inp',
    2: '335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp',
    3: '312_method_c_case3_n2_n3_hpc/n0_resolved_donor/PK_C3_N0_RES_DONOR.inp',
    5: '335_crossbench_exp_v5_packages/P2_case4_exp5_r2_seven_hole_v6_cosine_entryq/solve/PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE.inp',
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def cards(path):
    text = path.read_text(encoding='utf-8')
    patterns = {
        'properties': r'\*UEL PROPERTY[^\n]*\n[^\n]*',
        'thickness': r'\*SOLID SECTION[^\n]*\n[^\n]*',
        'amplitudes': r'\*AMPLITUDE[^\n]*(?:\n[^*\n][^\n]*)*',
        'boundaries': r'\*BOUNDARY[^\n]*(?:\n[^*\n][^\n]*)*',
        'steps': r'\*STEP[^\n]*|\*STATIC[^\n]*\n[^\n]*',
    }
    return {key: re.findall(pat, text, re.I) for key, pat in patterns.items()}


def main():
    result = {'model_used': 'Codex GPT-6 (exact variant not exposed)',
              'master_goal_status': 'OPEN',
              'uel': 'EXP_V5_R3 capacity-only from R2 plus authorized source hash anchors; parity passed',
              'limitations': ['Historical Method C Case 3 donor is not the newer R2 lane.',
                              'Card comparison alone does not establish boundary geometry equivalence or severance.',
                              'Adaptive holds and transfers are not replicated by a single fixed mesh.'], 'cases': {}}
    expected = {1: 20193, 2: 17280, 3: 45009, 5: 15411}
    for case in (1, 2, 3, 5):
        physname = 'PK_GEN_ADAPT_CASE_5_PHYS.inp' if case == 5 else f'PK_ADAPT_CASE_{case}_PHYS.inp'
        phys = BASE / f'282_f1852_driver_selection/case{case}/{physname}'
        solve = BASE / f'286_f1859_four_benchmark_reference_comparison/job2_adaptive_case{case}/PK_F1859_J2_C{case}.inp'
        donor = BASE / SOURCES[case]
        pn, pq, pt = MeshQualityAuditEngine.parse_physical_inp(str(phys))
        mesh = reader.parse_case1_inp_mesh(solve)
        assert len(pq) + len(pt) == expected[case]
        assert len(mesh['quads']) + len(mesh['tris']) == expected[case]
        norm = lambda d: {int(k): tuple(v) for k, v in d.items()}
        assert norm(pq) == norm(mesh['quads']) and norm(pt) == norm(mesh['tris']), f'connectivity mismatch {case}'
        assert set(pn) == set(mesh['nodes'])
        max_delta = max(max(abs(float(a)-float(b)) for a,b in zip(pn[i][:2],mesh['nodes'][i][:2])) for i in pn)
        assert max_delta < 1e-6
        audit = json.loads((BASE / f'282_f1852_driver_selection/case{case}/audit.json').read_text(encoding='utf-8'))
        extra = {}
        if case == 3:
            edges = Counter()
            for conn in list(mesh['quads'].values()) + list(mesh['tris'].values()):
                for a,b in zip(conn,conn[1:]+conn[:1]):
                    edges[tuple(sorted((a,b)))] += 1
            exterior = {n for edge, count in edges.items() if count == 1 for n in edge}
            text = solve.read_text(encoding='utf-8')
            for name in ('N_LOWER_HOLE', 'N_UPPER_HOLE'):
                match = re.search(r'^\*NSET, NSET='+name+r'\s*\n([^*]+)', text, re.M | re.I)
                assert match
                ids = {int(x) for x in re.findall(r'\d+',match.group(1))}
                extra[name] = {'selected':len(ids),'not_on_mesh_boundary':len(ids-exterior),
                               'nonboundary_node_ids':sorted(ids-exterior)}
        result['cases'][str(case)] = {'requested_case': 4 if case == 5 else case,
           'physical_mesh': str(phys.relative_to(ROOT)).replace('\\','/'), 'physical_sha256': sha(phys),
           'solve_deck': str(solve.relative_to(ROOT)).replace('\\','/'), 'solve_sha256': sha(solve),
           'method_c_reference': str(donor.relative_to(ROOT)).replace('\\','/'), 'method_c_reference_sha256': sha(donor),
           'nodes':len(pn), 'elements':expected[case], 'max_coordinate_rounding_delta_mm':max_delta,
           'connectivity_equal':True, 'f1852_driver':audit['driver'],
           'historical_cards':cards(solve), 'method_c_cards':cards(donor), 'pin_boundary_audit':extra}
    out = ROOT / 'project_coordination/NORMAL_BASELINES_METHOD_A_SOURCE_AUDIT_V2_20261218.json'
    if out.exists(): raise RuntimeError('Refusing to overwrite audit')
    out.write_text(json.dumps(result, indent=2)+'\n',encoding='utf-8')
    print(out)

if __name__ == '__main__': main()
