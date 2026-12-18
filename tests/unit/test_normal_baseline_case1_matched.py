"""Audit the fixed Case 1 candidate against its recorded donor and mesh."""
import hashlib
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'models/pandey_kumar_mode1/normal_baseline_20261217/case1_matched'
DONOR=ROOT/'models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r2_donor_v7_entryq/solve/PK_C1_C00_EXP5R2_DONOR_V7.inp'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def test_source_and_candidate_bindings():
    audit=json.loads((BASE/'candidate/CANDIDATE_AUDIT.json').read_text())
    assert sha(BASE/'source/PK_COST_CASE1_NORMAL.inp')==audit['source_deck_sha256']
    assert sha(DONOR)==audit['donor_deck_sha256']
    assert sha(BASE/'candidate/PK_NORMAL_R3_CASE1.inp')==audit['deck_sha256']
    assert audit['nphys']==30056 and audit['nnode']==26958
    assert audit['crack_band_elements']>0 and audit['max_band_element_edge_mm']<=audit['l0']/2

def test_material_boundary_and_donor_ramp():
    candidate=(BASE/'candidate/PK_NORMAL_R3_CASE1.inp').read_text()
    donor=DONOR.read_text()
    assert candidate.count('0.0075, 0.002700, 210.0, 0.30, 1.0e-07, 30056.0')==4
    assert donor.count('0.0075, 0.002700, 210.0, 0.30, 1.0e-07, 2906.0')==4
    support='N_BOTTOM, 2, 2, 0.0\nN_PIN, 1, 1, 0.0\nN_TOP, 1, 1, 0.0\n'
    assert support in candidate and support in donor
    amp=r'\*AMPLITUDE, NAME=RAMP_HOLD_C1_V6\n([^\n]+)'
    assert re.search(amp,candidate).group(1)==re.search(amp,donor).group(1)
    assert '*BOUNDARY, AMPLITUDE=RAMP_HOLD_C1_V6\nN_RP, 2, 2, 0.008600' in candidate
    assert '*BOUNDARY, OP=MOD\nN_RP, 2, 2, 0.009734' in candidate
    assert candidate.count('*NODE PRINT, FREQ=1, NSET=N_RP')==2
