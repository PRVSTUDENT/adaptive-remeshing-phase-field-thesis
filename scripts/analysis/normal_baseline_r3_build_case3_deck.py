#!/usr/bin/env python3
"""Offline candidate fixed-mesh decks; no PBS submission or qualification."""
import hashlib
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as mesh_reader
import shared_deck_and_pkg_builder_v2 as shared

OUT = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_candidates_refined'
CASES = {
    'case2': {'repo': 'case2', 'nphys': 50024, 'l0': 0.0075, 'gc': 0.0027, 'u1': 0.0050, 'u2': 0.009395},
    'case4': {'repo': 'case5', 'nphys': 155054, 'l0': 0.008, 'gc': 0.0027, 'u1': 0.00545, 'u2': 0.010105},
    'case3': {'repo': 'case3', 'nphys': 220566, 'l0': 0.285, 'gc': 0.00228, 'u1': 0.045, 'u2': 0.345606},
}
ANCHOR = 'E76B563DAF3817B7392A6194A6CF56056EB9032C0F78C352BF2E13AD715953B5'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    a6 = shared._load_a6_module()
    refresh = '--refresh' in sys.argv[1:]
    requested = [arg for arg in sys.argv[1:] if arg != '--refresh'] or list(CASES)
    for name in requested:
        cfg = CASES[name]
        source = ROOT / f"models/pandey_kumar_mode1/normal_baseline_20261217/mesh_rebuild/{name}_source/PK_COST_{cfg['repo'].upper()}_NORMAL.inp"
        dst = OUT / name
        if dst.exists() and not refresh:
            raise RuntimeError(f'Candidate already exists: {dst}')
        if dst.exists() and ((dst / 'evidence').exists() or not (dst / 'CANDIDATE_AUDIT.json').is_file()):
            raise RuntimeError(f'Refusing refresh without clean candidate audit: {dst}')
        dst.mkdir(parents=True, exist_ok=True)
        mesh = mesh_reader.parse_case1_inp_mesh(source)
        nodes, quads, tris = mesh['nodes'], mesh['quads'], mesh['tris']
        nn, ne = len(nodes), len(quads) + len(tris)
        assert ne == cfg['nphys'] and ne <= 400000 and nn <= 200000
        assert set(nodes) == set(range(1, nn + 1))
        assert set(quads) | set(tris) == set(range(1, ne + 1))
        elems = [(i, 1, 4, quads[i]) if i in quads else (i, 3, 3, tris[i]) for i in range(1, ne + 1)]
        assert all(all(n in nodes for n in c) for _, _, _, c in elems)
        bounds = [(i, 0.0, 1.0) for i in range(1, nn + 1)]
        dlb, conn = a6.obst_digests(nn, bounds, elems)
        conn_txt = '\n'.join(f'{eid} {jt} {nloc} ' + ' '.join(map(str, c)) for eid, jt, nloc, c in elems)
        mesh_sha = hashlib.sha256(conn_txt.encode('ascii')).hexdigest().upper()
        obst = dst / 'cb_obstacle_v1.txt'
        with obst.open('w', encoding='ascii', newline='\n') as f:
            f.write(f'A6OBSTACLE v1\nuel_anchor={ANCHOR}\nnphys={ne}\nnnode={nn}\nmesh_sha256={mesh_sha}\nd_lb_digest={a6.hex16(dlb)}\nconn_digest={a6.hex16(conn)}\nBEGIND_LB\n')
            for i in range(1, nn + 1):
                f.write(f'{i} 0 1\n')
            f.write('ENDOFD_LB\nBEGINCONN\n' + conn_txt + '\nENDOFCONN\nENDOFOBSTACLE\n')
        (dst / 'cb_obstacle_v1.sha256').write_text(sha(obst) + '\n', encoding='ascii')
        text = source.read_text(encoding='utf-8')
        text = text.replace('** Subroutine: f42_mixed_uel.for (CE8D5EDC... bitwise frozen)',
                            '** Subroutine: EXP_V5_R3 (0F864933...); capacity and source-anchor update from R2')
        text = re.sub(r'(?m)^\*\* STEP 1: Pre-critical Baseline Loading to uy = [^\n]+',
                      f'** STEP 1: Proposed cosine ramp to uy = {cfg["u1"]:.9g} mm', text)
        if False:  # Source already uses current Method C properties.
            old = '0.1500, 0.002700, 210.0, 0.30, 1.0e-07, 146747.0'
            assert text.count(old) == 4
            text = text.replace(old, '0.2850, 0.002280, 210.0, 0.30, 1.0e-07, 146747.0')
            text = text.replace('Gc = 0.002700 kN/mm, l0 = 0.1500 mm', 'Gc = 0.002280 kN/mm, l0 = 0.2850 mm')
        match = re.search(r'(?m)^\*STEP, NAME=Step-1[^\n]*', text)
        assert match
        prefix, steps = text[:match.start()], text[match.start():]
        amp = '*AMPLITUDE, NAME=COSINE_RAMP, TIME=STEP TIME\n' + ''.join(f'{i/100:.2f}, {(1-math.cos(math.pi*i/100))/2:.12g}\n' for i in range(101))
        steps, count = re.subn(r'(?m)^N_RP, 2, 2, [^\n]+', f'*BOUNDARY, AMPLITUDE=COSINE_RAMP\nN_RP, 2, 2, {cfg["u1"]:.9g}', steps, count=1)
        assert count == 1
        # Explicit OP=MOD in Riks retains all other physical supports.
        match2 = re.search(r'(?m)^\*STEP, NAME=Step-2[^\n]*\n\*STATIC(?:, RIKS)?\n[^\n]*\n\*BOUNDARY(?:, OP=MOD)?\nN_RP, 2, 2, [^\n]+', steps)
        assert match2
        riks = (f'*STEP, NAME=Step-2, NLGEOM=NO, INC=20000\n*STATIC, RIKS\n'
                f'0.0002, 1.0, 1.0E-14, 0.001, 1.0\n*BOUNDARY, OP=MOD\nN_RP, 2, 2, {cfg["u2"]:.9g}')
        steps = steps[:match2.start()] + riks + steps[match2.end():]
        steps = steps.replace('*OUTPUT, FIELD, FREQUENCY=99999', '*OUTPUT, FIELD, FREQUENCY=20')
        steps = steps.replace('*ELEMENT OUTPUT, ELSET=umatelem', '*NODE OUTPUT, NSET=N_PHYS\nU, UR\n*ELEMENT OUTPUT, ELSET=umatelem')
        deck = dst / f'PK_NORMAL_R3_{name.upper()}.inp'
        deck.write_bytes((prefix + f'*NSET, NSET=N_PHYS, GENERATE\n1, {nn}, 1\n' + amp + steps).encode('utf-8'))
        meta = {'status': 'OFFLINE_CANDIDATE_NOT_QUALIFIED', 'case': name, 'repo_case': cfg['repo'],
                'source_deck_sha256': sha(source), 'deck_sha256': sha(deck), 'obstacle_sha256': sha(obst),
                'mesh_connectivity_sha256': mesh_sha, 'nphys': ne, 'nnode': nn, 'l0': cfg['l0'], 'gc': cfg['gc'],
                'prepeak_target_u2_mm': cfg['u1'], 'riks_reference_u2_mm': cfg['u2'],
                'uel_sha256': '0f8649330769c1be515f52684cdd27e36ea668cb244dab68810298c7abb24e4a',
                'limitations': ['static/riks prepeak target and arc controls require review', 'mesh region h and quality require independent audit', 'severance and endpoint unproven', 'Abaqus datacheck missing']}
        (dst / 'CANDIDATE_AUDIT.json').write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
        print(name, ne, nn, meta['deck_sha256'], flush=True)


if __name__ == '__main__':
    main()
