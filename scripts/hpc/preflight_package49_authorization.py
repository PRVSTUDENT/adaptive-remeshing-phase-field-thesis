"""Read-only Package 49 qualification; never issues permits or invokes qsub."""
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone

RUN = Path('/scratch9/pr21vyci/runs/mode1_stage_c1_1_nonmatching_transfer')


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


# ---------------------------------------------------------------------------
# Case 3 STANDALONE SOLVE external predecessor (Agent 3, iter42 ORCH42-03).
# Pins are duplicated from scripts/hpc/mode1_execution_gate.py because this
# script is uploaded standalone to the login node; the qualification test
# asserts the two pin dictionaries are byte-identical.
# ---------------------------------------------------------------------------
CASE3_STANDALONE_SOLVE_CONTRACT = 'CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1'
# PBS-side verifier source hash pinned identically in gate, preflight and
# Submit-Mode1Batch.ps1. The verifier module itself does NOT embed its own
# hash (fixed-point impossible); it verifies the attempt-local verifier bytes
# against manifest.files['case3_standalone_solve_binding.py'] instead, and the
# gate/preflight cross-check that manifest entry against this constant.
CASE3_STANDALONE_SOLVE_VERIFIER_FILE = 'case3_standalone_solve_binding.py'
CASE3_STANDALONE_SOLVE_VERIFIER_SHA256 = 'D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0'

# ---------------------------------------------------------------------------
# RC03 V4 STAGE-1 EXACT EXPERIMENTAL QUALIFICATION ADAPTER (isolated revision).
# Pins are duplicated from the sibling rc03v4_stage1_trust_root.py because this
# script is uploaded standalone to the login node; tests assert exact parity.
# ---------------------------------------------------------------------------
RC03V4_STAGE1_ADAPTER = 'mode1-rc03v4-stage1-qualification-v1'
RC03V4_STAGE1_TECHNICAL_STAGE = 'RC03_V4_STAGE1_HOLD_DATACHECK'
RC03V4_STAGE1_CONTRACT_ID = 'RC03_V4_STAGE1_EXACT_BINDING_V1'
RC03V4_UEL_SHA = '92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F'
RC03V4_UEL_ANCHOR = '05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA'
RC03V4_HOLD_DECK_SHA = '64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E'
RC03V4_SOURCE_DECK_SHA = '684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366'
RC03V4_MESH_SHA = 'A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97'
RC03V4_CAMPAIGN = 'C3_C07_HOLD_GATE_QUALIFICATION_V1'
RC03V4_OPERATION = 'A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4'
RC03V4_R3_STAGE1_CONTRACT_ID = 'RC03_V4_R3_STAGE1_EXACT_BINDING_V1'
RC03V4_R3_UEL_SHA = '83AB2F60CE8F2713CE54F1CB2FE919B356BA72BCCC89FFBE0771DDF804665AB5'
RC03V4_R3_UEL_ANCHOR = '13EF641127EF45E401139D7514DBA0EFE26F82B6ED63FF657532FD194BF6FC36'
RC03V4_R3_OPERATION = 'A6_RC03_V4_R3_TRISTATE_STAGE1_DC'
RC03V4_R3_STAGE_JOB = 'c3_c07q_a1_s1_hold_dc_r3'
RC03V4_CONTRACT_FILES = ['cb_exec_mode_v3.txt', 'cb_exec_mode_v3.sha256',
                         'cb_attempt_auth_v1.txt', 'cb_attempt_auth_v1.sha256']
G0_EXP5_ADAPTER = 'mode1-exp-v5-g0-patch-v1'
G0_EXP5_UEL_SHA = '457CBAA00A8D8FC8465A9A8ADA605F69DF410280DA2F9369FC7AB52B565A3E6D'
G0_EXP5_DC_MANIFEST_SHA = 'D4A766C47148297480F04C0D837EF163426C9313A1B1AD8BEBE47976005DCFA0'
G0_EXP5_SOLVE_MANIFEST_SHA = 'F63F3EA5FDDEB1F075A74E771E204951D4AE5B54E61B5EAEE1620241FCB89DDD'
G0_EXP5_DC_PBS_SHA = '9E9C22B31F111CE2A8CB44A0E995040F7A7B2E235C97A3535F25F5F7E45E4FE8'
G0_EXP5_SOLVE_PBS_SHA = '8AFFA70004D705F335EF53DF56B1051BCF522D3DE61934CACAA71EE15D3520EE'
G0_EXP5_NOTIF_SHA = '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11'
G0_EXP5_WATCHDOG_SHA = 'E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21'
G0_EXP5_PREFLIGHT_PROFILES = {
    'EXP_V5_G0_PATCH_DC_EXACT_BINDING_V1': {
        'stage': 1, 'job_kind': 'DATACHECK', 'job': 'PK_EXP5_PATCH_EQ_Q1_DC',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc',
        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5.for', 'uel_sha': G0_EXP5_UEL_SHA,
        'manifest_sha': G0_EXP5_DC_MANIFEST_SHA, 'pbs_sha': G0_EXP5_DC_PBS_SHA,
    },
    'EXP_V5_G0_PATCH_SOLVE_EXACT_BINDING_V1': {
        'stage': 2, 'job_kind': 'SOLVE', 'job': 'PK_EXP5_PATCH_EQ_Q1',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_solve',
        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5.for', 'uel_sha': G0_EXP5_UEL_SHA,
        'manifest_sha': G0_EXP5_SOLVE_MANIFEST_SHA, 'pbs_sha': G0_EXP5_SOLVE_PBS_SHA,
        'dc_contract_id': 'EXP_V5_G0_PATCH_DC_EXACT_BINDING_V1',
        'dc_reservation_id': 'RES-M1G0-EXP5-PATCH-DC-0001',
        'dc_job': 'PK_EXP5_PATCH_EQ_Q1_DC',
        'dc_run_dir': '/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc',
        'dc_manifest_sha': G0_EXP5_DC_MANIFEST_SHA,
        'dc_attempt_prefix': 'pk_exp5_patch_eq_q1_dc_',
        'deck_heading': 'EXP_V5 Method C PK_EXP5_PATCH_EQ_Q1',
    },
    'EXP_V5_R1_G0_PATCH_DC_EXACT_BINDING_V1': {
        'stage': 1, 'job_kind': 'DATACHECK', 'job': 'PK_EXP5R1_PATCH_EQ_Q1_DC',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_dc',
        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',
        'uel_sha': '40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120',
        'manifest_sha': 'D968CD3C3E9630F820A3417F3AFA3F9781C0A24C690A744E73E0E7569CD503CF',
        'pbs_sha': '10932A0A84EDE7789C5500B48556D1AAC908341DEE6DCBF6C2F28794D25EAB34',
    },
    'EXP_V5_R1_G0_PATCH_SOLVE_EXACT_BINDING_V1': {
        'stage': 2, 'job_kind': 'SOLVE', 'job': 'PK_EXP5R1_PATCH_EQ_Q1',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_solve',
        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',
        'uel_sha': '40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120',
        'manifest_sha': 'B32504E21E981D44D415C65B8711C65B200C31DE022EDC20637D6E59B4C62B1E',
        'pbs_sha': '799FEEDA7742506931266A03F886D7B86FEF5E5D5DD9BAC459F1733D3A449110',
        'dc_contract_id': 'EXP_V5_R1_G0_PATCH_DC_EXACT_BINDING_V1',
        'dc_reservation_id': 'RES-M1G0-EXP5R1-PATCH-DC-0001',
        'dc_job': 'PK_EXP5R1_PATCH_EQ_Q1_DC',
        'dc_run_dir': '/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_dc',
        'dc_manifest_sha': 'D968CD3C3E9630F820A3417F3AFA3F9781C0A24C690A744E73E0E7569CD503CF',
        'dc_attempt_prefix': 'pk_exp5r1_patch_eq_q1_dc_',
        'deck_heading': 'EXP_V5_R1 Method C PK_EXP5R1_PATCH_EQ_Q1',
    },
    'EXP_V5_R1_P0_C1_C00_V2_DC_EXACT_BINDING_V1': {
        'stage': 1, 'job_kind': 'DATACHECK', 'job': 'PK_C1_C00_EXP5R1_DONOR_V2_DC',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_dc',
        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',
        'uel_sha': '40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120',
        'manifest_sha': '84CFF4E506A180F3943D0CD69A5712FD54A512E36C4EE46744393826576DBF02',
        'pbs_sha': '93F1CCA2E1BA859EC57996BF4CB6DEEB1220C822E89D406E384DC1A9A1C850D9',
    },
    'EXP_V5_R1_P0_C1_C00_V2_SOLVE_EXACT_BINDING_V1': {
        'stage': 2, 'job_kind': 'SOLVE', 'job': 'PK_C1_C00_EXP5R1_DONOR_V2',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_solve',
        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',
        'uel_sha': '40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120',
        'manifest_sha': 'AE19859E3067A3D6941D55A06B57EC1DB108D37F850C25B22923386152E2D2F9',
        'pbs_sha': 'E889D6768761C9E11205942219321AFBC165B1B07E4732EAE35ABDA8AABB3E86',
        'dc_contract_id': 'EXP_V5_R1_P0_C1_C00_V2_DC_EXACT_BINDING_V1',
        'dc_reservation_id': 'RES-M1P0-C1-C00-EXP5R1-V2-DC-0001',
        'dc_job': 'PK_C1_C00_EXP5R1_DONOR_V2_DC',
        'dc_run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_dc',
        'dc_manifest_sha': '84CFF4E506A180F3943D0CD69A5712FD54A512E36C4EE46744393826576DBF02',
        'dc_attempt_prefix': 'pk_c1_c00_exp5r1_donor_v2_dc_',
        'deck_heading': 'EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V2',
    },
    'EXP_V5_R1_P0_C1_C00_V3_DC_EXACT_BINDING_V1': {
        'stage': 1, 'job_kind': 'DATACHECK', 'job': 'PK_C1_C00_EXP5R1_DONOR_V3_DC',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc',
        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',
        'uel_sha': '40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120',
        'manifest_sha': '2DFF8484DA9BBB05F16E22DA2EBDB6AF08AE39B4EC0B9FAC1E55A98727E51585',
        'pbs_sha': '555FEAA540999F9ACB37D3D6CF918AA1ED9F132A3F739784B6828F946F15F702',
    },
    'EXP_V5_R1_P0_C1_C00_V3_SOLVE_EXACT_BINDING_V1': {
        'stage': 2, 'job_kind': 'SOLVE', 'job': 'PK_C1_C00_EXP5R1_DONOR_V3',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_solve',
        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',
        'uel_sha': '40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120',
        'manifest_sha': '5E5842D18EAD25A0C5ED0F23D9B2071AD503E0994F9AB098EA80D11315C5F432',
        'pbs_sha': 'F8416F26F743A4FD19E0F5DC96EC1456B374734B784030C40B4B271D890B606D',
        'dc_contract_id': 'EXP_V5_R1_P0_C1_C00_V3_DC_EXACT_BINDING_V1',
        'dc_reservation_id': 'RES-M1P0-C1-C00-EXP5R1-V3-DC-0001',
        'dc_job': 'PK_C1_C00_EXP5R1_DONOR_V3_DC',
        'dc_run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc',
        'dc_manifest_sha': '2DFF8484DA9BBB05F16E22DA2EBDB6AF08AE39B4EC0B9FAC1E55A98727E51585',
        'dc_attempt_prefix': 'pk_c1_c00_exp5r1_donor_v3_dc_',
        'deck_heading': 'EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3',
    },
    'EXP_V5_R1_P0_C1_C00_V4_SOLVE_EXACT_BINDING_V1': {
        'stage': 2, 'job_kind': 'SOLVE', 'job': 'PK_C1_C00_EXP5R1_DONOR_V4',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve',
        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',
        'uel_sha': '40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120',
        'manifest_sha': '3B5981F153C942B00C55BCB7CD5FFB065C4FBD9D456B009CFE58137A482766A8',
        'pbs_sha': '5DF9EB1120F76B30A6FD257AA697BAD9ECDE45D31163E9006F302316FE914267',
        'dc_contract_id': 'EXP_V5_R1_P0_C1_C00_V3_DC_EXACT_BINDING_V1',
        'dc_reservation_id': 'RES-M1P0-C1-C00-EXP5R1-V3-DC-0001',
        'dc_job': 'PK_C1_C00_EXP5R1_DONOR_V3_DC',
        'dc_run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc',
        'dc_manifest_sha': '2DFF8484DA9BBB05F16E22DA2EBDB6AF08AE39B4EC0B9FAC1E55A98727E51585',
        'dc_attempt_prefix': 'pk_c1_c00_exp5r1_donor_v3_dc_',
        'deck_heading': 'EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3',
    },
    'PK_EXP5R1_PATCH_RESTART_V1_DC_EXACT_BINDING_V1': {
        'stage': 1, 'job_kind': 'DATACHECK', 'job': 'PK_EXP5R1_PATCH_RESTART_V1_DC',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v1_dc',
        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',
        'uel_sha': '40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120',
        'manifest_sha': '7BAEDDA055E59A52E989EBA78647D6CCF6B20389B42485EDF4CAB6542E91283B',
        'pbs_sha': '53D411A453169779C3A7E407904074F750F1F0EBD1173B6BE037352C04A6B22F',
    },
    'PK_C2_C00_EXP5R1_DONOR_DC_EXACT_BINDING_V1': {
        'stage': 1, 'job_kind': 'DATACHECK', 'job': 'PK_C2_C00_EXP5R1_DONOR_DC',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_dc',
        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',
        'uel_sha': '40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120',
        'manifest_sha': '565EC19275392F0A654EE3A520D506CB23B8A9F4431BE378558CDF83475EBFE5',
        'pbs_sha': '1F29EBB5B68C9A0F503149AEBE95F375DD136A9EC4DB86E8628EB10AF8B30E2B',
    },
    'PK_C4_EXP5R1_SEVENHOLE_DONOR_DC_EXACT_BINDING_V1': {
        'stage': 1, 'job_kind': 'DATACHECK', 'job': 'PK_C4_EXP5R1_SEVENHOLE_DONOR_DC',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_dc',
        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',
        'uel_sha': '40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120',
        'manifest_sha': '72BF83D97D887B595D828D2B3347B7266439209A8CC17C9BB34C9A5708600BE3',
        'pbs_sha': '52B372617F52E6CD33450CAADB7024094F705A528FF6C65E4C2D8436845A8415',
    },
    'EXP_V5_R1_P0_C1_C00_V4_ENTRYQ_SOLVE_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_C00_EXP5R1_DONOR_V4_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "2D182B13AD062F2289BEF212EB0FF469FB5162BA8EFFEEF1F5CE041BC4B79B82", "pbs_sha": "9DFD97559873F8187B2D611B369D6470CFAB4C1AD1400437311F86E1F8EF45FC", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "EXP_V5_R1_P0_C1_C00_V3_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-M1P0-C1-C00-EXP5R1-V3-DC-0001", "dc_job": "PK_C1_C00_EXP5R1_DONOR_V3_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc", "dc_manifest_sha": "2DFF8484DA9BBB05F16E22DA2EBDB6AF08AE39B4EC0B9FAC1E55A98727E51585", "dc_attempt_prefix": "pk_c1_c00_exp5r1_donor_v3_dc_", "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3"},
    'PK_EXP5R1_PATCH_RESTART_V1_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_EXP5R1_PATCH_RESTART_V1_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v1_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "15E0918AABC3F4AE5E3EDD8E650540ECF3F97CB709AF89F1959E0C973A83EAED", "pbs_sha": "A443DC2C7DC2CC06920101B122C841435D835C8CB660153DB74CEF6F934F370C", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C00_EXP5R1_DONOR_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C00_EXP5R1_DONOR_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "1F204CCC09CFE74522354EFD407A764E630950B99BFB130C07151854E0F8BF2B", "pbs_sha": "DACF99FD5F44C7C3C80FA6D26A1A8E9ADE071AE69B11F63C41B4252D705EE3C4", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "5A973A37318992D4F69EF79D14AF45EB7587A038A784D3DA76DE4188B2827335", "pbs_sha": "DA75674BED38366BE82E14D862A830035DA9363C1D1DA57D7C1064854787866B", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C00_EXP5R1_DONOR_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C00_EXP5R1_DONOR_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "5D4ADDBA81BC0B435211B9FBDD8970D3993BE3AC31A9EE659432782CBDACEB2A", "pbs_sha": "D85CCEE0121EAEE01C91476EF1AA376A3E32574E2DC624936A0FEF2AF676F609", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C2_C00_EXP5R1_DONOR_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_EQ_DC-0001", "dc_job": "PK_C2_C00_EXP5R1_DONOR_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_entryq_dc", "dc_manifest_sha": "1F204CCC09CFE74522354EFD407A764E630950B99BFB130C07151854E0F8BF2B", "dc_attempt_prefix": "pk_c2_c00_exp5r1_donor_eq_dc_", "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR"},
    'PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "AC6A6DF441501F0F411C73E31E1935426E85247B76BCD1D9FBE25B1148601D47", "pbs_sha": "19A5766886FA4C758B03B358833255D536A6E8D21A8F38C83925A16A7C8907F2", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC-0001", "dc_job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_dc", "dc_manifest_sha": "5A973A37318992D4F69EF79D14AF45EB7587A038A784D3DA76DE4188B2827335", "dc_attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_eq_dc_", "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR"},
    'PK_C2_C00_EXP5R1_DONOR_V2_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v2_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "F90DC1E8C9B3ABBC6858B62D5FED234E22BB21D7179657D27403A75F9BF8EFDD", "pbs_sha": "875CE8358D94FAF2D06F44AB7988231D56C8036156AED06C0FB7BE6707AEC470", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v2_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "4BA2093069453C171786F923EC2666ACBC69DD8811624AF5482854799EFAE3DD", "pbs_sha": "0E46859EB6CD9B2C72D74EBFC85BCC1B1025A35580D140E43017F3793E516889", "queue": "entryq", "walltime_hours": 1},
    'PK_EXP5R1_PATCH_RESTART_V2_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_EXP5R1_PATCH_RESTART_V2_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v2_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "539A98B81154FEBFFC578464DD4074E7384112F923E6BE50BD76E9DF5F193D58", "pbs_sha": "A4A2214F9BD0C270EF12AD4D91FF0CE9DD8B211CEF7E6C384772FB06C3A09DF4", "queue": "entryq", "walltime_hours": 1},
    'EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_C00_EXP5R1_DONOR_V5_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v5_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "4ED2F024882AF24C43331C03A15AD1335F62399F6B24B946F60983C5446593A3", "pbs_sha": "651CF0BBC96299B7E54FC5BE47D20F55BD23ACA4BD187D609F14C820B3F67C98", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C00_EXP5R1_DONOR_V2_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C00_EXP5R1_DONOR_V2_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v2_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "7C3433DE19845CEDF0C5E56902855C0742F630B6C1EFA8F5DB2499ACCD976CCF", "pbs_sha": "741B663465E4B1C657593E6A8CAB0C7B0252BBAC0E75ADA05C1F8DE06E0AC366", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C2_C00_EXP5R1_DONOR_V2_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC-0001", "dc_job": "PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v2_entryq_dc", "dc_manifest_sha": "F90DC1E8C9B3ABBC6858B62D5FED234E22BB21D7179657D27403A75F9BF8EFDD", "dc_attempt_prefix": "pk_c2_c00_exp5r1_donor_v2_eq_dc_", "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR_V2"},
    'PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v2_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "9C4C9DD8EBAC50418D9B6226848E8CA426117292987D07189BB92185576A7B0A", "pbs_sha": "7F96EE4F42AEA0FDEAE07ACC93A1F25A3F5146665A66A760B4D02A813009BAE4", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC-0001", "dc_job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v2_entryq_dc", "dc_manifest_sha": "4BA2093069453C171786F923EC2666ACBC69DD8811624AF5482854799EFAE3DD", "dc_attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_v2_eq_dc_", "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR_V2"},
    'PK_EXP5R1_PATCH_RESTART_V2_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_EXP5R1_PATCH_RESTART_V2_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v2_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "284A82B01B85B323FDE7B6B52A40B2F50ABCDF62A9310857F64EB3C4C10669E7", "pbs_sha": "D161DDF496F0F993C6953A2642F205A7929EC7234D2E29375A330832C5CEC9A2", "queue": "entryq", "walltime_hours": 1, "dc_contract_id": "PK_EXP5R1_PATCH_RESTART_V2_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_EXP5R1_PATCH_RESTART_V2_EQ_DC-0001", "dc_job": "PK_EXP5R1_PATCH_RESTART_V2_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v2_entryq_dc", "dc_manifest_sha": "539A98B81154FEBFFC578464DD4074E7384112F923E6BE50BD76E9DF5F193D58", "dc_attempt_prefix": "pk_exp5r1_patch_restart_v2_eq_dc_", "deck_heading": "EXP_V5_R1 Restart Continuation PK_EXP5R1_PATCH_RESTART_V2 from STEP=1, INC=1"},
    'EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_SOLVE_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_C00_EXP5R1_DONOR_V5_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v5_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "E997F46F387284DA78A4616878268AFB97776764D1FA38E3D3A2E56D5F38CDBA", "pbs_sha": "E56A55B735A42E6ACCD45D341A23EF4302BF6AA247723149CDE154094774483D", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-M1P0-C1-C00-EXP5R1-V5-EQ-DC-0001", "dc_job": "PK_C1_C00_EXP5R1_DONOR_V5_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v5_entryq_dc", "dc_manifest_sha": "4ED2F024882AF24C43331C03A15AD1335F62399F6B24B946F60983C5446593A3", "dc_attempt_prefix": "pk_c1_c00_exp5r1_donor_v5_eq_dc_", "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V5"},
    'EXP_V5_R1_P0_C1_C00_V6_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_C00_EXP5R1_DONOR_V6_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "2879A91C0C2C94B6273264B2124EA8562A46873C4E6A7A4A8C1BF1B55C2F703A", "pbs_sha": "0C7D4BA3B0EFC6A7823BF271934398C4DED15A7D2160719F9D362EC37B08B99D", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C00_EXP5R1_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "7B80C27A022673BA9DF9D6B19E6739FA3A9FA67884B1C27C3C7A3E21CC60FD04", "pbs_sha": "C27DC671517DB023F8CFC654E87933CC52262828A34E06D4467998AFEBE492B2", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "40BF4BBE256359762B1BDBCEE3CD6F0042EF83ADA207176B07D66DFECB73214F", "pbs_sha": "FF6B3C3FCE00BFEAAE2EFD3660C7B39BDCA722E9F4B76BD205F45BD6AEB4CF07", "queue": "entryq", "walltime_hours": 1},
    'EXP_V5_R1_P0_C1_C00_V6_ENTRYQ_SOLVE_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_C00_EXP5R1_DONOR_V6_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "3B81D62929A47968BAF14CCD6C3DA9D0BBBF8A8E90782BFAEB1F969405CAD174", "pbs_sha": "7765392141D5222C8F6463F3F53DB67BC89DB86522DB600CA756CC2259755E16", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "EXP_V5_R1_P0_C1_C00_V6_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-M1P0-C1-C00-EXP5R1-V6-EQ-DC-0001", "dc_job": "PK_C1_C00_EXP5R1_DONOR_V6_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_entryq_dc", "dc_manifest_sha": "2879A91C0C2C94B6273264B2124EA8562A46873C4E6A7A4A8C1BF1B55C2F703A", "dc_attempt_prefix": "pk_c1_c00_exp5r1_donor_v6_eq_dc_", "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V6"},
    'PK_C2_C00_EXP5R1_DONOR_V3_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C00_EXP5R1_DONOR_V3_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "98434CDCA6D5D100AD22752D2946BFDF6D3ABD995C2FBD8B9A5D79003B4E0E4C", "pbs_sha": "66CF07A52F6D5AEDEB9FD80528DBD36DD55C40957EC855D09284CEB8DBE05BEB", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C00_EXP5R1_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC-0001", "dc_job": "PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_entryq_dc", "dc_manifest_sha": "7B80C27A022673BA9DF9D6B19E6739FA3A9FA67884B1C27C3C7A3E21CC60FD04", "dc_attempt_prefix": "pk_c2_c00_exp5r1_donor_v3_eq_dc_", "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR_V3"},
    'PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "AD030C6E4D1B9E934BD9E3380E7A91F3C8097842C7CB8CDDA804F14789C4E12B", "pbs_sha": "4E5C09AB22919300FD834EF9B820C906FB149C418E6CD4D7CA431D33C28299DE", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC-0001", "dc_job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_dc", "dc_manifest_sha": "40BF4BBE256359762B1BDBCEE3CD6F0042EF83ADA207176B07D66DFECB73214F", "dc_attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_v3_eq_dc_", "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR_V3"},
    'PK_C2_C00_EXP5R1_DONOR_V3_NOLS_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_nols_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "0B4DBBADF4C9E36BB97C7681CB3760C93F8D16D71DBAC7AED7E94F8580A5AE04", "pbs_sha": "71AEA9D6164B0E0F082FA0BF16502D386367691BC800806E22518276369E6F4F", "queue": "entryq", "walltime_hours": 1},
    'EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_nols_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "42FCA802E2826AB65BD5D3E5BB3156BB0FAC09363D096848E192BCD08A3C85D2", "pbs_sha": "F4091E2F9CB11170EDF91BEA4DEE76BB5F7F948556B62B347E0FB663802D5D3D", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C00_EXP5R1_DONOR_V3_NOLS_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_nols_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "AB2B497FF31D94C6FCB0DDBE73CD4B8617A1D93EDB9476E6760B30A0148AB44D", "pbs_sha": "AE5F23980FA62248C2B4B48355D4D28BE4B33E345ACA081D80ACE434E32090A2", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC-0001", "dc_job": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_nols_entryq_dc", "dc_manifest_sha": "0B4DBBADF4C9E36BB97C7681CB3760C93F8D16D71DBAC7AED7E94F8580A5AE04", "dc_attempt_prefix": "pk_c2_c00_exp5r1_donor_v3_nols_eq_dc_", "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR_V3_NOLS"},
    'EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_SOLVE_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_nols_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "24EA10A43B8290F129643E57D524476EBD2AD31195B19259E7FDED51989DE11E", "pbs_sha": "0ED23AF034F29115FB8E6A084EA00018C89698B6D1FC00854D27A27CE12D0983", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-M1P0-C1-C00-EXP5R1-V6-NOLS-EQ-DC-0001", "dc_job": "PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_nols_entryq_dc", "dc_manifest_sha": "42FCA802E2826AB65BD5D3E5BB3156BB0FAC09363D096848E192BCD08A3C85D2", "dc_attempt_prefix": "pk_c1_c00_exp5r1_donor_v6_nols_eq_dc_", "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V6_NOLS"},
    'PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r2_donor_v4_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "D6437F7D7E6182122D32C76AD52CDFF1206842A34B5231C2D0903E53A99A6870", "pbs_sha": "1CAFFE5847792D2A599BBF2251B662C19B6A7FA37C5C6FF7B4893E72B3B216C1", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C00_EXP5R2_DONOR_V4_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r2_donor_v4_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "8C072E3D60C1819806CAD3DCB6E1BE5E3DAFC290FEE00683470CEB7FFB02690C", "pbs_sha": "CF3D3A30186209DEF994D00AC18B539DB40AFFA4B4ACA4988F36F6B28889760A", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC-0001", "dc_job": "PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r2_donor_v4_entryq_dc", "dc_manifest_sha": "D6437F7D7E6182122D32C76AD52CDFF1206842A34B5231C2D0903E53A99A6870", "dc_attempt_prefix": "pk_c2_c00_exp5r2_donor_v4_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C00_EXP5R2_DONOR_V4"},
    'EXP_V5_R2_P0_C1_C00_V7_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_C00_EXP5R2_DONOR_V7_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r2_donor_v7_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "F6DFA21EFCE3A7205C31ABEF5F7DF510E8713DB79455072FDE25AA71DCA47CA9", "pbs_sha": "F296E11243E4D38972177B6297A1B05AE7149EAA57F1152FE1188382CE95D2AE", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "249E4EDC5E6CC21FE03CD51911A7AC7E0E1460836F8669F1EC43F370138B3CF1", "pbs_sha": "76E057134C9E6B0CB1970D997AAF13DEDE10404FB527929496DCF0C725AEF9BD", "queue": "entryq", "walltime_hours": 1},
    'EXP_V5_R2_P0_C1_C00_V7_ENTRYQ_SOLVE_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_C00_EXP5R2_DONOR_V7_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r2_donor_v7_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "2359B52876F1038A292A525222AA861ED467A5FF56987204E796EC0E2C48C997", "pbs_sha": "C77306789CDB8C44482CD0473BC42CE2BD53FC2651B354D225A2647C7A456218", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "EXP_V5_R2_P0_C1_C00_V7_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-M1P0-C1-C00-EXP5R2-V7-EQ-DC-0001", "dc_job": "PK_C1_C00_EXP5R2_DONOR_V7_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r2_donor_v7_entryq_dc", "dc_manifest_sha": "F6DFA21EFCE3A7205C31ABEF5F7DF510E8713DB79455072FDE25AA71DCA47CA9", "dc_attempt_prefix": "pk_c1_c00_exp5r2_donor_v7_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_C00_EXP5R2_DONOR_V7"},
    'PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "9C7788082085676CADEDB21221EE0F8F5D7C8AC79704FFD18563E50D51C4A683", "pbs_sha": "58E541C8DF2703AF822CEBBDC8DBA9DFADFF3A17A5C8EBBC4C6643BDE3C72BE8", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC-0001", "dc_job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_dc", "dc_manifest_sha": "249E4EDC5E6CC21FE03CD51911A7AC7E0E1460836F8669F1EC43F370138B3CF1", "dc_attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v4_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V4"},
    'PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v5_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "9340C9FE2AED54567461C06139DFC2FCF4F8997900584845B4D82CDD5E624E83", "pbs_sha": "7D9C090D55F18418DBCC48FE78202FAC64A8F7FAEB0EF7E47424FFD8F5D05262", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_early_u0055_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "8DD394E6D7E342ACC7B31BD05B8F2BA9211C7FF1B6A336A951878C05D49E36ED", "pbs_sha": "0AE189A263F706FFE5A2A7ABEAC6968C298F24691B25D015FEA9F4D02EAA1BB9", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v5_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "23609693B5630102AB7C84186D7DD0F95A5D341F0E63D9BEB4358C275434270E", "pbs_sha": "5CB614062CF8A1711C9B3D703DDBB9A546BEE7EE499B0AFAAA99A1C985471B0E", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC-0001", "dc_job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v5_entryq_dc", "dc_manifest_sha": "9340C9FE2AED54567461C06139DFC2FCF4F8997900584845B4D82CDD5E624E83", "dc_attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v5_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V5"},
    'PK_C2_C01_EXP5R2_EARLY_U0055_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_early_u0055_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "AB061E7C7EC176B6F60299E550C4A8BE6B0E15E8A185227D5166BA908FE0ED3F", "pbs_sha": "3790A1DFCD78B205DB5EB10AF8DD05F4282E39808B1E02AA43199629AC4D1091", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC-0001", "dc_job": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_early_u0055_entryq_dc", "dc_manifest_sha": "8DD394E6D7E342ACC7B31BD05B8F2BA9211C7FF1B6A336A951878C05D49E36ED", "dc_attempt_prefix": "pk_c2_c01_exp5r2_early_u0055_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_EXP5R2_EARLY_U0055"},
    'PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "8D6201BDFDFEC8F5AB91201EF79BA586A25F74BE50017E311681053E77EE0E5F", "pbs_sha": "5CF679F0691F20994C4BA40F504840C4A1E3C1C1252D0A395C71E03CC7FE302D", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C01_EXP5R2_CONF_U0055_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C01_EXP5R2_CONF_U0055_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "D838A40353224BE2D41A6DE9C59C947975F39C9D2FD3F6F36D00CF3BF23091B4", "pbs_sha": "B98F2AC9A1E1088AECEB7CCC4A8D94B5FD9A28F2E81239A64E9A84D1FA066469", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC-0001", "dc_job": "PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_entryq_dc", "dc_manifest_sha": "8D6201BDFDFEC8F5AB91201EF79BA586A25F74BE50017E311681053E77EE0E5F", "dc_attempt_prefix": "pk_c2_c01_exp5r2_conf_u0055_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_EXP5R2_CONF_U0055"},
    'PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_r2_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "12D9D652E0ED171D347D1AB0F92713725EC9730F1FD82184A8B6BE45E4BEDBE1", "pbs_sha": "516084E0EE926721B70FE2BE9C9E5FD29B50565483187F3247EDCE5936D796F0", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_r2_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "965975EFA0221AB3D368BA9C3CA4004F855585C204DFA628550D67F5BB12061C", "pbs_sha": "7602E3AFF497F16A0B4F1969C64DFF3B3C4565CA63117D855F05D3465822EE66", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC-0001", "dc_job": "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_r2_entryq_dc", "dc_manifest_sha": "12D9D652E0ED171D347D1AB0F92713725EC9730F1FD82184A8B6BE45E4BEDBE1", "dc_attempt_prefix": "pk_c2_c01_exp5r2_conf_u0055_r2_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_EXP5R2_CONF_U0055_R2"},
    'PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c02_exp5r2_conf_u0058_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "0CD9D02CE3F4CC42C6260351F1890B4C98679507F76FD1C0F9C36320DC0932C8", "pbs_sha": "26F8CDA7FB24F47616FC58A1F3666E82C8F94276FB0563DB67AD740A89A45403", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C02_EXP5R2_CONF_U0058_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C02_EXP5R2_CONF_U0058_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c02_exp5r2_conf_u0058_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "BCE35A878F2B9390794A8A32C25AE967EA9E520E8511BC50C576D5E5B6C1DEF2", "pbs_sha": "AFC254724213829AB2A5E0CDAE480D90AE7E55EA46EAC74CF6A725C74AD95B37", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC-0001", "dc_job": "PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c02_exp5r2_conf_u0058_entryq_dc", "dc_manifest_sha": "0CD9D02CE3F4CC42C6260351F1890B4C98679507F76FD1C0F9C36320DC0932C8", "dc_attempt_prefix": "pk_c2_c02_exp5r2_conf_u0058_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C02_EXP5R2_CONF_U0058"},
    'PK_C2_C03_EXP5R2_CONF_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C03_EXP5R2_CONF_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c03_exp5r2_conf_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "C055C84382B430A683441DFF66990F7309B2D4947A4C222DF430CD6F22DCD60A", "pbs_sha": "F9569C4C5052AD3D5F8F704A6E933B983C278E850944CF5CC2D3CE7F4365C7A2", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C03_EXP5R2_CONF_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C03_EXP5R2_CONF_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c03_exp5r2_conf_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "503712D4B79E7FC43258DCDADAE106739DC1795902C2453FCACA342597C18493", "pbs_sha": "AD5A08CB5D073EED6BB010854E7ED0B1B99072CDD20F1FD3FCFE3826731A9BDB", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C03_EXP5R2_CONF_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C03_EXP5R2_CONF_EQ_DC-0001", "dc_job": "PK_C2_C03_EXP5R2_CONF_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c03_exp5r2_conf_entryq_dc", "dc_manifest_sha": "C055C84382B430A683441DFF66990F7309B2D4947A4C222DF430CD6F22DCD60A", "dc_attempt_prefix": "pk_c2_c03_exp5r2_conf_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C03_EXP5R2_CONF"},
    'PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v6_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "5A969ECD636D167E3B476CD3388393C54CED33F72C9E5E0A1DF80854B6B9D9D6", "pbs_sha": "099A8BA28F94B8DBC6A43FA9AB965D99AF2A08713BA58E0A3C82731EAE440A35", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C01_R125_U0055_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C01_R125_U0055_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_u0055_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "56AFF36DA0ADA30E06A94139C095E0937A2B847A2886143A451358C46A7B4320", "pbs_sha": "D5F39B065B8CC8351D126682093209CC058B13F07350DC6F784E0DF5A07871DD", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v6_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "8CEB7E50F9107E808C22940555813FE2F42870D01A92B6F0F106C59205A0C8FF", "pbs_sha": "C5029CCC8E57AD8B00C90AD3576779BE6CFD999904F7B7BBDA641F070DBACE25", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC-0001", "dc_job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v6_entryq_dc", "dc_manifest_sha": "5A969ECD636D167E3B476CD3388393C54CED33F72C9E5E0A1DF80854B6B9D9D6", "dc_attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v6_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE"},
    'PK_C2_C01_R125_U0055_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C01_R125_U0055_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_u0055_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "3270278D3DBBAEFA2D584ED900FBD15EC5CA4247D3A45C6B45C823042D945343", "pbs_sha": "010A16532C984601A63B5A66958CE548DF31A4F30028A53793AA68D4CFE2521C", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C01_R125_U0055_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C01_R125_U0055_EQ_DC-0001", "dc_job": "PK_C2_C01_R125_U0055_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_u0055_entryq_dc", "dc_manifest_sha": "56AFF36DA0ADA30E06A94139C095E0937A2B847A2886143A451358C46A7B4320", "dc_attempt_prefix": "pk_c2_c01_r125_u0055_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_R125_U0055"},
    'PK_C2_C01_R125_NOLS_U0055_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C01_R125_NOLS_U0055_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_nols_u0055_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "B6ABE6F227A773C62F1BE577B3C26374530955529841034BEC163A78101334B6", "pbs_sha": "02E9AF85DA8E40E289892CFF7C3A9C7420697158FB80E198736940C65D690B6A", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C01_R125_NOLS_U0055_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C01_R125_NOLS_U0055_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_nols_u0055_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "2B61A5F72763BF71DB669F2641883B962281949FB7A142F2B7C1CD6CEAD979A2", "pbs_sha": "6D8E46F30C9550DBC3AE852AD2902B7BD69F91EBD2925CA7C2692B07D0072C93", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C01_R125_NOLS_U0055_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C01_R125_NOLS_U0055_EQ_DC-0001", "dc_job": "PK_C2_C01_R125_NOLS_U0055_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_nols_u0055_entryq_dc", "dc_manifest_sha": "B6ABE6F227A773C62F1BE577B3C26374530955529841034BEC163A78101334B6", "dc_attempt_prefix": "pk_c2_c01_r125_nols_u0055_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_R125_NOLS_U0055"},
    'PK_C2_C02_R125_NOLS_U00565_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C02_R125_NOLS_U00565_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c02_r125_nols_u00565_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "2D3D465C302519B108722ADF7D6D02B2297E54B23311449E2AB941F52CCF8422", "pbs_sha": "107F6BDCDE3C5D6947A086442F57DCDB4A5B8B961E27AF20F8205380606401F4", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C02_R125_NOLS_U00565_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C02_R125_NOLS_U00565_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c02_r125_nols_u00565_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "C69FC5BF81F977D33AAEB9C82F5AE185031635A6EC090ED1A64C26D116F7214E", "pbs_sha": "2DE09A081DEA25140D766C5CE88A61BFF73517DD919ADB01FA379FA3A7358DD1", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C02_R125_NOLS_U00565_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C02_R125_NOLS_U00565_EQ_DC-0001", "dc_job": "PK_C2_C02_R125_NOLS_U00565_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c02_r125_nols_u00565_entryq_dc", "dc_manifest_sha": "2D3D465C302519B108722ADF7D6D02B2297E54B23311449E2AB941F52CCF8422", "dc_attempt_prefix": "pk_c2_c02_r125_nols_u00565_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C02_R125_NOLS_U00565"},
    'PK_C2_C03_R125_NOLS_U0058_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C03_R125_NOLS_U0058_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c03_r125_nols_u0058_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "F23E2A978F30D071FD940EC7D127D2588A31CD1BEB2D569F5E25E38DD03895A2", "pbs_sha": "AC1343A5E5D8B68A100F8FF7D2DD070DA1EC4D9E23273E726608B3FB9029361A", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C03_R125_NOLS_U0058_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C03_R125_NOLS_U0058_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c03_r125_nols_u0058_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "FF2455F141C89228A87A5B4A39FAEBC89D6A1A1EFCBD77ED07417272A812E6D1", "pbs_sha": "82C6438296A01755708B8968059057CB30493F0AD7E93E6B72B519BCB1825174", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C03_R125_NOLS_U0058_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C03_R125_NOLS_U0058_EQ_DC-0001", "dc_job": "PK_C2_C03_R125_NOLS_U0058_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c03_r125_nols_u0058_entryq_dc", "dc_manifest_sha": "F23E2A978F30D071FD940EC7D127D2588A31CD1BEB2D569F5E25E38DD03895A2", "dc_attempt_prefix": "pk_c2_c03_r125_nols_u0058_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C03_R125_NOLS_U0058"},
    'PK_C2_C04_R125_NOLS_U0061_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C04_R125_NOLS_U0061_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c04_r125_nols_u0061_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "695DC835A769CC7B530B7FDC9A8113D6DE35E1C6D12B21076647A22528C5B4F7", "pbs_sha": "CFDD3DCF04CB6306BEB1899FEE97C78613B7F5BDC40E795CC290ABD26FA9A0AF", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C04_R125_NOLS_U0061_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C04_R125_NOLS_U0061_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c04_r125_nols_u0061_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "C0BA636DD1BA89C0B9CCE414E8A3F2A1F00763AABC013B6BB9F2645785604B1D", "pbs_sha": "DCC440CED5FAF2690563F1C97EC7F903FCFB79C16AD45EC24C053DDC62FC4269", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C04_R125_NOLS_U0061_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C04_R125_NOLS_U0061_EQ_DC-0001", "dc_job": "PK_C2_C04_R125_NOLS_U0061_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c04_r125_nols_u0061_entryq_dc", "dc_manifest_sha": "695DC835A769CC7B530B7FDC9A8113D6DE35E1C6D12B21076647A22528C5B4F7", "dc_attempt_prefix": "pk_c2_c04_r125_nols_u0061_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C04_R125_NOLS_U0061"},
    'PK_C2_C05_R125_NOLS_U0064_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C05_R125_NOLS_U0064_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c05_r125_nols_u0064_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "4C6128E01982E373880EE86243369FF6285B58B364AA3D3A0F050FFB34776F5B", "pbs_sha": "341A37DBFCE585CFE5AB226432F9B8D689E9320DD904A9F99537C5B8E2847222", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C05_R125_NOLS_U0064_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C05_R125_NOLS_U0064_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c05_r125_nols_u0064_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "324FCFC8D0347B5DC1BBE685E6297FE43AD3327FB520DC4D3E4BB7022E4F0380", "pbs_sha": "55F91F883A0EB60972459F4EC99AEA3818B4E1A4B80D6BB10BF08D701C059107", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C05_R125_NOLS_U0064_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C05_R125_NOLS_U0064_EQ_DC-0001", "dc_job": "PK_C2_C05_R125_NOLS_U0064_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c05_r125_nols_u0064_entryq_dc", "dc_manifest_sha": "4C6128E01982E373880EE86243369FF6285B58B364AA3D3A0F050FFB34776F5B", "dc_attempt_prefix": "pk_c2_c05_r125_nols_u0064_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C05_R125_NOLS_U0064"},
    'PK_C2_C05B_R125_NOLS_U00617_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C05B_R125_NOLS_U00617_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c05b_r125_nols_u00617_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "16D58391CFEE9A3A1D854B0EC7519A21A1901FE2E92815AC3E91FC2BB2128F05", "pbs_sha": "7577390C6CA301F3A05117C7FBC650A6FD7DF8A6A143F2665D49FD31B52C6C73", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C05B_R125_NOLS_U00617_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C05B_R125_NOLS_U00617_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c05b_r125_nols_u00617_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "3BEEE909FB073D185584F6D155C222E35E2FFDF1A3837052988CD01327E929F7", "pbs_sha": "DA5324C8FD809E681854F7B29FB0002C1C694AF83C2C510AE54DAC4C90ED225C", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C05B_R125_NOLS_U00617_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C05B_R125_NOLS_U00617_EQ_DC-0001", "dc_job": "PK_C2_C05B_R125_NOLS_U00617_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c05b_r125_nols_u00617_entryq_dc", "dc_manifest_sha": "16D58391CFEE9A3A1D854B0EC7519A21A1901FE2E92815AC3E91FC2BB2128F05", "dc_attempt_prefix": "pk_c2_c05b_r125_nols_u00617_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C05B_R125_NOLS_U00617"},
    'PK_C2_C05C_R125_NOLS_U0064_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C05C_R125_NOLS_U0064_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c05c_r125_nols_u0064_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "EAA8D6DDDA60ECEC3D1F1E4BC5D0806E8FBBAAC78280458E9F7EBF60116FB7CB", "pbs_sha": "28BAB143F9FB976B2EECCF6EDA9CF18C70E57CC17410A86AD6A880E604470C46", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C05C_R125_NOLS_U0064_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C05C_R125_NOLS_U0064_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c05c_r125_nols_u0064_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "536B10FA8CDD2D7E9D31684FDD124921AF2E09FA2A45DDF4FC0BC10F3CD4B7AA", "pbs_sha": "12ACBD11746882FE3BAC2AE7E4D814E88EBCEBA98F3523DA86F2262D9486BDE5", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C05C_R125_NOLS_U0064_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C05C_R125_NOLS_U0064_EQ_DC-0001", "dc_job": "PK_C2_C05C_R125_NOLS_U0064_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c05c_r125_nols_u0064_entryq_dc", "dc_manifest_sha": "EAA8D6DDDA60ECEC3D1F1E4BC5D0806E8FBBAAC78280458E9F7EBF60116FB7CB", "dc_attempt_prefix": "pk_c2_c05c_r125_nols_u0064_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C05C_R125_NOLS_U0064"},
    'PK_C2_C06_R125_NOLS_U0067_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C06_R125_NOLS_U0067_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c06_r125_nols_u0067_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "4FF451658A738E4E29652A3534DA74BE609449A694A2C1C7F433A23B2E7EC4D7", "pbs_sha": "C5CA61FB79B8C92F26E6A79AEEF1D622D27894D1B554EDA17DCA15D33A92D3D7", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C06_R125_NOLS_U0067_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C06_R125_NOLS_U0067_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c06_r125_nols_u0067_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "A76FF624FA62A3B83C71E1370F96355B32E20F2C6FD3D10ADA13C805368B9FE1", "pbs_sha": "5BAA12325C4CD83E866B360CBA9C4F22F9B449E361C185931122D2094DAE4DB7", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C06_R125_NOLS_U0067_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C06_R125_NOLS_U0067_EQ_DC-0001", "dc_job": "PK_C2_C06_R125_NOLS_U0067_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c06_r125_nols_u0067_entryq_dc", "dc_manifest_sha": "4FF451658A738E4E29652A3534DA74BE609449A694A2C1C7F433A23B2E7EC4D7", "dc_attempt_prefix": "pk_c2_c06_r125_nols_u0067_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C06_R125_NOLS_U0067"},
    'PK_C2_C07_R125_NOLS_U0070_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C07_R125_NOLS_U0070_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c07_r125_nols_u0070_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "889C940BA32E0BFADD2A73F2AF439900BB07F8541601180533D0343A67CC7211", "pbs_sha": "487D9643C68804A9279B99DCEFA49D534FF3AB5F090A341B058C37E07BDBE263", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C07_R125_NOLS_U0070_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C07_R125_NOLS_U0070_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c07_r125_nols_u0070_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "14699B16A2F963642416CA81044DDBCE75827C070C3A9E125DD7033034E5EA65", "pbs_sha": "9C7FE7F3FA30BF7023FE3461401A88528104FF88368E21B73631E125A24DF5FE", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C07_R125_NOLS_U0070_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C07_R125_NOLS_U0070_EQ_DC-0001", "dc_job": "PK_C2_C07_R125_NOLS_U0070_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c07_r125_nols_u0070_entryq_dc", "dc_manifest_sha": "889C940BA32E0BFADD2A73F2AF439900BB07F8541601180533D0343A67CC7211", "dc_attempt_prefix": "pk_c2_c07_r125_nols_u0070_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C07_R125_NOLS_U0070"},
    'PK_C2_C08_R125_NOLS_U0073_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_C08_R125_NOLS_U0073_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c08_r125_nols_u0073_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "68A9597F0C735560CE97BC2B0A94723D20175B3A7283E685C8962BC27A3F5036", "pbs_sha": "C0FA60DE7D67FDEE7AD0365E7BCB9A25C02B9A4249AD5CFCD6FC19909793F007", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_C08_R125_NOLS_U0073_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C08_R125_NOLS_U0073_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c08_r125_nols_u0073_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "C5C9DFFDDB1DF1F36A59FE6752A9D80E24449F2DB886FDC22B058FED7A047D3D", "pbs_sha": "522ABDAA8D6030DADB0352812D7DA71A33324E8D6B272E47E8D4CA744AD2151B", "queue": "entryq", "walltime_hours": 8, "dc_contract_id": "PK_C2_C08_R125_NOLS_U0073_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C08_R125_NOLS_U0073_EQ_DC-0001", "dc_job": "PK_C2_C08_R125_NOLS_U0073_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c08_r125_nols_u0073_entryq_dc", "dc_manifest_sha": "68A9597F0C735560CE97BC2B0A94723D20175B3A7283E685C8962BC27A3F5036", "dc_attempt_prefix": "pk_c2_c08_r125_nols_u0073_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C08_R125_NOLS_U0073"},
    'PK_C4_EXP5R2_SEVENHOLE_DONOR_V7_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V7_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v7_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "CE208CC338EA84C1D82E0D932D58778957EE278B0230AD17C3B8DCDA2F6F644B", "pbs_sha": "24B7A046641059B0DA7693D1B9FFB526FE7AC4C6DEA64A32D452C7695C32ACC6", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_EXP5R2_SEVENHOLE_DONOR_V7B_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V7B_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v7_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "C974EE4F2D612AE5404112A8FB55FC341009F0CE8843F62C2B7E43E231603E24", "pbs_sha": "1DC1459B411029A0598AC4FE47876FC9C3E2F0A444B5E94D4B9FCF7D08A50B95", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v7c_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "0491D54711824D4A6704DE0064A2669B351C0B51BEB145CB4AF2F1869537A91A", "pbs_sha": "D99D96D30979FD48C22D9680773A517152910DF353F5FB8FB35405B6CF1FBD87", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v7c_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "9926CE4610901F32144C2958A7FFA0DEFF60F0F0626C2D14334C7518F6B7BB4E", "pbs_sha": "C0FC76DE753513E01470AEF0598E4636DDEDDFC6599FE2BB1B982800E8A88913", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_EQ_DC-0001", "dc_job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v7c_entryq_dc", "dc_manifest_sha": "0491D54711824D4A6704DE0064A2669B351C0B51BEB145CB4AF2F1869537A91A", "dc_attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v7c_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C"},
    'PK_C1_C01_R125_NOLS_U00693_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_C01_R125_NOLS_U00693_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c01_r125_nols_u00693_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "6291ABBE3AF7D34F9399DB642078203D111D1209031EFA4AF8C96A650799BDA2", "pbs_sha": "8299DFF84852E1FAA3FDFB06F02727C77C1E982537C449BD95E59F374814006B", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_C01_R125_NOLS_U00693_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_C01_R125_NOLS_U00693_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c01_r125_nols_u00693_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "9EC3059981D14A629CBF937DB72E7AA2E13F45F6E38A1488AE49910539F7D0CD", "pbs_sha": "0C8A0ACF1BD45559691C03796F4EC42CD2BA982AD035465F2300E48DAAC5175F", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C1_C01_R125_NOLS_U00693_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_C01_R125_NOLS_U00693_EQ_DC-0001", "dc_job": "PK_C1_C01_R125_NOLS_U00693_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c01_r125_nols_u00693_entryq_dc", "dc_manifest_sha": "6291ABBE3AF7D34F9399DB642078203D111D1209031EFA4AF8C96A650799BDA2", "dc_attempt_prefix": "pk_c1_c01_r125_nols_u00693_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_C01_R125_NOLS_U00693"},
    'PK_C1_C02_R125_NOLS_U00723_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_C02_R125_NOLS_U00723_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c02_r125_nols_u00723_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "EA9A1A391BF62FC8E8ADA8421531BB361D095F74BF6398802765E6210E773454", "pbs_sha": "F9AACD882A2EC606E4DBD0A1EAB35D742819D57838329643E966587706620816", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_C02_R125_NOLS_U00723_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_C02_R125_NOLS_U00723_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c02_r125_nols_u00723_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "E96C1911001D5128726FB752511EA919B6A76D5AFEE6B73C2714041411C0ED9A", "pbs_sha": "76221B9ED49D5F2149BF49121BE700AED74A3369A3F8D4DBB10D10C84B9743CA", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C1_C02_R125_NOLS_U00723_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_C02_R125_NOLS_U00723_EQ_DC-0001", "dc_job": "PK_C1_C02_R125_NOLS_U00723_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c02_r125_nols_u00723_entryq_dc", "dc_manifest_sha": "EA9A1A391BF62FC8E8ADA8421531BB361D095F74BF6398802765E6210E773454", "dc_attempt_prefix": "pk_c1_c02_r125_nols_u00723_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_C02_R125_NOLS_U00723"},
    'PK_C1_C03_R125_NOLS_U00753_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_C03_R125_NOLS_U00753_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c03_r125_nols_u00753_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "84C15A1E5CFC5F4A1605876DC01165D1467FAFB69F7D2F09B752564A4C39484D", "pbs_sha": "F8B93E9817EF621054001EA3FE7900EA873C9FF54561DFAC5F746057E7C12A93", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_C03_R125_NOLS_U00753_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_C03_R125_NOLS_U00753_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c03_r125_nols_u00753_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "5C8ED2E1D8673101169D24E1D0FF3D4C555577ECBCBF14926E270E45E9BDD1BB", "pbs_sha": "553933A8E2B8055E3B1C5FBCAA763E656165F9E10B280AB113CD6AAF1F58E571", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C1_C03_R125_NOLS_U00753_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_C03_R125_NOLS_U00753_EQ_DC-0001", "dc_job": "PK_C1_C03_R125_NOLS_U00753_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c03_r125_nols_u00753_entryq_dc", "dc_manifest_sha": "84C15A1E5CFC5F4A1605876DC01165D1467FAFB69F7D2F09B752564A4C39484D", "dc_attempt_prefix": "pk_c1_c03_r125_nols_u00753_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_C03_R125_NOLS_U00753"},
    'PK_C1_C04_R125_NOLS_U00783_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_C04_R125_NOLS_U00783_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c04_r125_nols_u00783_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "3C276E451E9B0BA4E4BBA91F953853D01AE4E83996C1F2F4E63C7125D4B9D61F", "pbs_sha": "C19B688EBFFCAD49401E475D51F96C4D73356D07DB4E6D421147AC200B7A9979", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_C04_R125_NOLS_U00783_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_C04_R125_NOLS_U00783_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c04_r125_nols_u00783_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "BD21BAA7B4DBED4E9CC023093BB80D6F0F2054576CB57FCD8A59AD9DC70675E3", "pbs_sha": "D143FAA273433F5D7B919B8AAD7354C62A46673FC64B871C2F5C9EA6FFB6B046", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C1_C04_R125_NOLS_U00783_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_C04_R125_NOLS_U00783_EQ_DC-0001", "dc_job": "PK_C1_C04_R125_NOLS_U00783_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c04_r125_nols_u00783_entryq_dc", "dc_manifest_sha": "3C276E451E9B0BA4E4BBA91F953853D01AE4E83996C1F2F4E63C7125D4B9D61F", "dc_attempt_prefix": "pk_c1_c04_r125_nols_u00783_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_C04_R125_NOLS_U00783"},
    'PK_C1_C05_R125_NOLS_U00843_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_C05_R125_NOLS_U00843_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c05_r125_nols_u00843_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "2D48E15FE572F9750D307EEAF5F38EC32AF3B12BBD19416FD9F0D8BA09501463", "pbs_sha": "787D1598B43595D56F509269B52A34BED106BFE59A7CC3613937F0963513705D", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_C05_R125_NOLS_U00843_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_C05_R125_NOLS_U00843_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c05_r125_nols_u00843_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "E08528F0C58561EEB0C32E0EB20A561CD5E4A7B7B959322E63B0879F0F9CE004", "pbs_sha": "E60D2B8AC21AA0AF3BD7E26DACF59064EC8825C327D7E4AB2D0F75059357B997", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C1_C05_R125_NOLS_U00843_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_C05_R125_NOLS_U00843_EQ_DC-0001", "dc_job": "PK_C1_C05_R125_NOLS_U00843_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c05_r125_nols_u00843_entryq_dc", "dc_manifest_sha": "2D48E15FE572F9750D307EEAF5F38EC32AF3B12BBD19416FD9F0D8BA09501463", "dc_attempt_prefix": "pk_c1_c05_r125_nols_u00843_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_C05_R125_NOLS_U00843"},
    'PK_C1_C06_R125_NOLS_U00873_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_C06_R125_NOLS_U00873_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c06_r125_nols_u00873_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "08A40D862D1D30709857D65DE51502E75C52EDE79D91BA93583755BB5FD00D4B", "pbs_sha": "5CE460EC4B5BEB9155623ABAE7206B886DF138B4ADC84DBC01C739B2CBC1B46E", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_C06_R125_NOLS_U00873_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_C06_R125_NOLS_U00873_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c06_r125_nols_u00873_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "69312A7D5B6F3C7802EC5BE160D2F24D072C6EEB9CF8735C54AA57B579A69A77", "pbs_sha": "9AC70600CC4ADE9A756DFF89B0E6C2E7201AFEF6A8F13160C9E4FC5075ECFCEF", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C1_C06_R125_NOLS_U00873_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_C06_R125_NOLS_U00873_EQ_DC-0001", "dc_job": "PK_C1_C06_R125_NOLS_U00873_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c06_r125_nols_u00873_entryq_dc", "dc_manifest_sha": "08A40D862D1D30709857D65DE51502E75C52EDE79D91BA93583755BB5FD00D4B", "dc_attempt_prefix": "pk_c1_c06_r125_nols_u00873_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_C06_R125_NOLS_U00873"},
    'PK_C1_C07_R125_NOLS_U00913_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_C07_R125_NOLS_U00913_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c07_r125_nols_u00913_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "9051B3AC8F90F4F4C3270925ABC7B116C0973792C352A8F8C67BDA34F4A22ADF", "pbs_sha": "DDBAD9C0197E0BCB7D65B0857F099361678C1F0F3853C07B51E3F12F9AB6AF43", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_C07_R125_NOLS_U00913_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_C07_R125_NOLS_U00913_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c07_r125_nols_u00913_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "C65A6461A26ED434912C3134EC77BD078530F59AA34B04791BD5668924EF47B3", "pbs_sha": "93072BA8250908AF2B1D69985411D97002E7594EC165DECC1B7F2A5921390BB9", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C1_C07_R125_NOLS_U00913_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_C07_R125_NOLS_U00913_EQ_DC-0001", "dc_job": "PK_C1_C07_R125_NOLS_U00913_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c07_r125_nols_u00913_entryq_dc", "dc_manifest_sha": "9051B3AC8F90F4F4C3270925ABC7B116C0973792C352A8F8C67BDA34F4A22ADF", "dc_attempt_prefix": "pk_c1_c07_r125_nols_u00913_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_C07_R125_NOLS_U00913"},
    'PK_C1_C08_R125_NOLS_U00973_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_C08_R125_NOLS_U00973_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c08_r125_nols_u00973_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "DEAD3BA3BB8039ED4FA15C26DA978F1E010FEA604ABB9C5C37549CDC2E5DF014", "pbs_sha": "0BD34A57000F5628E99255CA918B8939150EE81F215E70109EA418F34D6BD9DE", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_C08_R125_NOLS_U00973_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_C08_R125_NOLS_U00973_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c08_r125_nols_u00973_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "196A776829E30B4E8E6EA99A25A93EEDEB6AAFBC9D9E5BAF9788CB383D05E022", "pbs_sha": "09510ABB44563F1E856673EB6EBE6EB65461E8C65594039C3C68D88AD8F9767D", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C1_C08_R125_NOLS_U00973_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_C08_R125_NOLS_U00973_EQ_DC-0001", "dc_job": "PK_C1_C08_R125_NOLS_U00973_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c08_r125_nols_u00973_entryq_dc", "dc_manifest_sha": "DEAD3BA3BB8039ED4FA15C26DA978F1E010FEA604ABB9C5C37549CDC2E5DF014", "dc_attempt_prefix": "pk_c1_c08_r125_nols_u00973_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_C08_R125_NOLS_U00973"},
    'PK_C4_C01_EXP5R2_CONF_U00565_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_C01_EXP5R2_CONF_U00565_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c01_exp5r2_conf_u00565_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "1CCFE887ED23024B88D582836E5CD5F136C05FBAF19B3CCD5C03A28045E95598", "pbs_sha": "B1514927EDA6C6193D97E11CD79AEDFCDC80B0F5466CEFA3A40B64624BD5CB2F", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_C01_EXP5R2_CONF_U00565_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_C01_EXP5R2_CONF_U00565_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c01_exp5r2_conf_u00565_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "F9583987F7F4F6611C6E35C6F2AB7B25D90F51FA5AC7A672A281C390D0260AA4", "pbs_sha": "A09AA23053854523EE0C5ACA8BC62F822EA0752C5F70D548B8E3E137A2E387B1", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C4_C01_EXP5R2_CONF_U00565_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_C01_EXP5R2_CONF_U00565_EQ_DC-0001", "dc_job": "PK_C4_C01_EXP5R2_CONF_U00565_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c01_exp5r2_conf_u00565_entryq_dc", "dc_manifest_sha": "1CCFE887ED23024B88D582836E5CD5F136C05FBAF19B3CCD5C03A28045E95598", "dc_attempt_prefix": "pk_c4_c01_exp5r2_conf_u00565_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_C01_EXP5R2_CONF_U00565"},
    'PK_C4_C02_EXP5R2_CONF_U00585_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_C02_EXP5R2_CONF_U00585_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c02_exp5r2_conf_u00585_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "A37166D94C71B8DC2F971E282E8CE68C37260D36211F4B36071B87A222D76AA8", "pbs_sha": "A3D998F836A5CFABCE319133DE05DE26F0772B24F51637F484DB3FB131C7AFB9", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_C02_EXP5R2_CONF_U00585_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_C02_EXP5R2_CONF_U00585_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c02_exp5r2_conf_u00585_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "24FE6601AC8EE3DF654C2ABAA39F72C6121FF33B4910AE428D206F0A9AB1A224", "pbs_sha": "3050517FB657382A5BA62177CC1681D0A99A83076981039CC840F67009FC6172", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C4_C02_EXP5R2_CONF_U00585_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_C02_EXP5R2_CONF_U00585_EQ_DC-0001", "dc_job": "PK_C4_C02_EXP5R2_CONF_U00585_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c02_exp5r2_conf_u00585_entryq_dc", "dc_manifest_sha": "A37166D94C71B8DC2F971E282E8CE68C37260D36211F4B36071B87A222D76AA8", "dc_attempt_prefix": "pk_c4_c02_exp5r2_conf_u00585_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_C02_EXP5R2_CONF_U00585"},
    'PK_C4_C03_EXP5R2_CONF_U00610_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_C03_EXP5R2_CONF_U00610_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c03_exp5r2_conf_u00610_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "045D92315271C1558811E4F55BA3D45F739A3C858A9D55E7DC64DB5E1321D016", "pbs_sha": "AFA7E2357541C5222764B78888581FA5E0161804D848D104E956A8EFC3CD6B08", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_C03_EXP5R2_CONF_U00610_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_C03_EXP5R2_CONF_U00610_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c03_exp5r2_conf_u00610_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "F6EC3B2454CAFFBBF42AC4CAD5D7899C8BAF0ACC449E398F5C22CE83AC459DDE", "pbs_sha": "B7FC72E3BA41D8A876FD7C26AB74BF5850C05521E7C207184B8AA7CBA3B434AB", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_C03_EXP5R2_CONF_U00610_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_C03_EXP5R2_CONF_U00610_EQ_DC-0001", "dc_job": "PK_C4_C03_EXP5R2_CONF_U00610_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c03_exp5r2_conf_u00610_entryq_dc", "dc_manifest_sha": "045D92315271C1558811E4F55BA3D45F739A3C858A9D55E7DC64DB5E1321D016", "dc_attempt_prefix": "pk_c4_c03_exp5r2_conf_u00610_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_C03_EXP5R2_CONF_U00610"},
    'PK_C4_C04_EXP5R2_CONF_U00690_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_C04_EXP5R2_CONF_U00690_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c04_exp5r2_conf_u00690_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "D1FA1249DBAAC8D03EA49A41C30E08A4218159783851F338FC3395669BD83C07", "pbs_sha": "AAA20957F2EBCFDC23FBD425E18AF5CCFEAC9D82FA767F36F9D19AAE8223C0F5", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_C04_EXP5R2_CONF_U00690_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_C04_EXP5R2_CONF_U00690_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c04_exp5r2_conf_u00690_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "2AC62704A75D71BB54B641D89B6DC16EE23EBD51411028A83B20C6A38A8347F0", "pbs_sha": "9B60C46E18705B833A357B85AFB8FDA1E2EDBFA665B8A2DEB5BB2803CA27424B", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_C04_EXP5R2_CONF_U00690_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_C04_EXP5R2_CONF_U00690_EQ_DC-0001", "dc_job": "PK_C4_C04_EXP5R2_CONF_U00690_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c04_exp5r2_conf_u00690_entryq_dc", "dc_manifest_sha": "D1FA1249DBAAC8D03EA49A41C30E08A4218159783851F338FC3395669BD83C07", "dc_attempt_prefix": "pk_c4_c04_exp5r2_conf_u00690_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_C04_EXP5R2_CONF_U00690"},
    'PK_C4_C04B_EXP5R2_CONF_U00680_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_C04B_EXP5R2_CONF_U00680_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c04b_exp5r2_conf_u00680_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "14EE0A3C3B1CBB4110E4C6AE762797627072D94764F2D24B62ACD1FA907C3E4D", "pbs_sha": "58381F04C883DB88022B7AF021B14AE26E6A4FB522D30CE07150AF3CA07F2BB7", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_C04B_EXP5R2_CONF_U00680_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_C04B_EXP5R2_CONF_U00680_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c04b_exp5r2_conf_u00680_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "0162341BEB7ACEE09772207D8DCC8E1E011613DA5BE5F7974095FCF9178AEBCD", "pbs_sha": "DFFFBB7203F6029E3C3BC2CE36A89CE23771781B52C2F1678B58DF77C02E1E7D", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_C04B_EXP5R2_CONF_U00680_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_C04B_EXP5R2_CONF_U00680_EQ_DC-0001", "dc_job": "PK_C4_C04B_EXP5R2_CONF_U00680_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c04b_exp5r2_conf_u00680_entryq_dc", "dc_manifest_sha": "14EE0A3C3B1CBB4110E4C6AE762797627072D94764F2D24B62ACD1FA907C3E4D", "dc_attempt_prefix": "pk_c4_c04b_exp5r2_conf_u00680_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_C04B_EXP5R2_CONF_U00680"},
    'PK_C4_C05_EXP5R2_CONF_U00770_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_C05_EXP5R2_CONF_U00770_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c05_exp5r2_conf_u00770_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "FFAB4EE09BF1125FDEE176C7EEFD16321EE1FC4BA4D088EBDC33AC48385F4E21", "pbs_sha": "77B8D2186D79A1EE3E66A03E7F6CFC7767E8C81709D8A5ABADA40A447D2796BF", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_C05_EXP5R2_CONF_U00770_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_C05_EXP5R2_CONF_U00770_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c05_exp5r2_conf_u00770_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "944238BF449154DAB68790B6D33534682FC4EB9AFD594619CBB03029B284638D", "pbs_sha": "CDFCB0F8E463284605748C571F9643CCEFF4C772559DA4C3293FBC9E9D904E77", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_C05_EXP5R2_CONF_U00770_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_C05_EXP5R2_CONF_U00770_EQ_DC-0001", "dc_job": "PK_C4_C05_EXP5R2_CONF_U00770_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c05_exp5r2_conf_u00770_entryq_dc", "dc_manifest_sha": "FFAB4EE09BF1125FDEE176C7EEFD16321EE1FC4BA4D088EBDC33AC48385F4E21", "dc_attempt_prefix": "pk_c4_c05_exp5r2_conf_u00770_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_C05_EXP5R2_CONF_U00770"},
    'PK_C4_C06_EXP5R2_CONF_U00920_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_C06_EXP5R2_CONF_U00920_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c06_exp5r2_conf_u00920_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "46E336466401923E7B5AE4D767E502D49A221965C9D48D56114F8D6CEF068DA9", "pbs_sha": "FAAD3B0E895790B66E3D2E40F8A19546A19499893546C747222D9B92B5B18652", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_C06_EXP5R2_CONF_U00920_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_C06_EXP5R2_CONF_U00920_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c06_exp5r2_conf_u00920_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "929D25D1A5F7D7DFB7FF0A6600C682C075AA33134543204747C470CF8C678E07", "pbs_sha": "8588DE6AF0A4A72BB80372A4DB6D87A3A4C06FF7987DC37AA70620E4DE6F8A2F", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_C06_EXP5R2_CONF_U00920_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_C06_EXP5R2_CONF_U00920_EQ_DC-0001", "dc_job": "PK_C4_C06_EXP5R2_CONF_U00920_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_c06_exp5r2_conf_u00920_entryq_dc", "dc_manifest_sha": "46E336466401923E7B5AE4D767E502D49A221965C9D48D56114F8D6CEF068DA9", "dc_attempt_prefix": "pk_c4_c06_exp5r2_conf_u00920_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_C06_EXP5R2_CONF_U00920"},
    'PK_C3_C00_EXP5R2_DONOR_V1_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C00_EXP5R2_DONOR_V1_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c00_exp5r2_donor_v1_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "7FC998844A09132A67C34C3B2BA798EE6C5F86994EC5FCDF8B80107B542A8796", "pbs_sha": "6BB41B739EC6856E62D9DC57D81E680885045AA7A7E756CD3E719F1FABB37A70", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C00_EXP5R2_DONOR_V1_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C00_EXP5R2_DONOR_V1_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c00_exp5r2_donor_v1_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "8C596717BBF6A2F9B75AE69FE204A4B378E455035991E5EEEEB0D36F44A69906", "pbs_sha": "20C979F66F27791974E93100195CBE466E27AFEEF43ECD9DB969D7B04AC23D2E", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C00_EXP5R2_DONOR_V1_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C00_EXP5R2_DONOR_V1_EQ_DC-0001", "dc_job": "PK_C3_C00_EXP5R2_DONOR_V1_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c00_exp5r2_donor_v1_entryq_dc", "dc_manifest_sha": "7FC998844A09132A67C34C3B2BA798EE6C5F86994EC5FCDF8B80107B542A8796", "dc_attempt_prefix": "pk_c3_c00_exp5r2_donor_v1_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C00_EXP5R2_DONOR_V1"},
    'PK_C3_C01_EXP5R2_CONF_U045735_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C01_EXP5R2_CONF_U045735_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c01_exp5r2_conf_u045735_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "9C15D000400A68F03B7B35F4535405706B614F1DF8DD90DC2A33F690DB74C211", "pbs_sha": "15C27823C98F82A2DB28CB02AA875FEF9B813D5320E23CAD682BC868B6667F37", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C01_EXP5R2_CONF_U045735_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C01_EXP5R2_CONF_U045735_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c01_exp5r2_conf_u045735_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "A6CF77B6B0F8A5B415DF480C86727EE230E4041F4BDD108A95C2C5A6FC69D0B5", "pbs_sha": "C0F9DD5EB131DD5002B8A88B150836801263DE62813DDB3402705F95B0621D56", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C01_EXP5R2_CONF_U045735_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C01_EXP5R2_CONF_U045735_EQ_DC-0001", "dc_job": "PK_C3_C01_EXP5R2_CONF_U045735_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c01_exp5r2_conf_u045735_entryq_dc", "dc_manifest_sha": "9C15D000400A68F03B7B35F4535405706B614F1DF8DD90DC2A33F690DB74C211", "dc_attempt_prefix": "pk_c3_c01_exp5r2_conf_u045735_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C01_EXP5R2_CONF_U045735"},
    'PK_C3_C02_EXP5R2_CONF_U047235_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C02_EXP5R2_CONF_U047235_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c02_exp5r2_conf_u047235_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "C9597ED0E77637E0A9E017ACC6EEFDEF26CD56F66E8497122BAD7C5EA33C03D7", "pbs_sha": "CC126CD8379894A9C7CEFE3F411BDD56E56B8002F0FEF5558FE7DB75FA068326", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C02_EXP5R2_CONF_U047235_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C02_EXP5R2_CONF_U047235_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c02_exp5r2_conf_u047235_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "25B008F357F5DB6D294A7B1AAFF6AAB65D4A7E7CE193EE514A3ED795FE5DFE95", "pbs_sha": "BAF06131DB8DEFE98F83A9E7B707B91113FC662AA145BE7EEA48AA18E57AC332", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C02_EXP5R2_CONF_U047235_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C02_EXP5R2_CONF_U047235_EQ_DC-0001", "dc_job": "PK_C3_C02_EXP5R2_CONF_U047235_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c02_exp5r2_conf_u047235_entryq_dc", "dc_manifest_sha": "C9597ED0E77637E0A9E017ACC6EEFDEF26CD56F66E8497122BAD7C5EA33C03D7", "dc_attempt_prefix": "pk_c3_c02_exp5r2_conf_u047235_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C02_EXP5R2_CONF_U047235"},
    'PK_C3_C03_EXP5R2_CONF_U049235_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C03_EXP5R2_CONF_U049235_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c03_exp5r2_conf_u049235_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "BF588AF7EA1863AE2EF7EB3AF2F0FB4050519246FE241B9382B73CF9D2DD63D9", "pbs_sha": "7B66A0DFE93B5DB6B1FC3C9EAB94039465E345CCA3D3028F86953677FACD7B48", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C03_EXP5R2_CONF_U049235_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C03_EXP5R2_CONF_U049235_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c03_exp5r2_conf_u049235_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "BF0FFF374E830FC59FC3B1136E751B66D099721BAD88818D8AD93590DD28E0DE", "pbs_sha": "4018145E6429B191B9A3755F7DE12B2AB680BA8F29C75EF4FF1E3F8F9557D036", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C03_EXP5R2_CONF_U049235_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C03_EXP5R2_CONF_U049235_EQ_DC-0001", "dc_job": "PK_C3_C03_EXP5R2_CONF_U049235_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c03_exp5r2_conf_u049235_entryq_dc", "dc_manifest_sha": "BF588AF7EA1863AE2EF7EB3AF2F0FB4050519246FE241B9382B73CF9D2DD63D9", "dc_attempt_prefix": "pk_c3_c03_exp5r2_conf_u049235_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C03_EXP5R2_CONF_U049235"},
    'PK_C3_C04_EXP5R2_CONF_U052235_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C04_EXP5R2_CONF_U052235_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c04_exp5r2_conf_u052235_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "A10DF1FF4CB2BDB0AE1CEDA026C753216D9BA2C1C1EDA9D9F8A9D374E91C3D5F", "pbs_sha": "6A2BCEDC77EDF7B7EA79AB5B53AD635A986A1A11F0BBD5E64D59C36EC989297B", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C04_EXP5R2_CONF_U052235_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C04_EXP5R2_CONF_U052235_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c04_exp5r2_conf_u052235_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "5A6C1B246C921E5AE72A886A90D86008522EE232001622438491E7F81188E440", "pbs_sha": "B5146351A629979E602B4005D46AAE43BC0881AD721352AF2D0B38F3B13A7B15", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C04_EXP5R2_CONF_U052235_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C04_EXP5R2_CONF_U052235_EQ_DC-0001", "dc_job": "PK_C3_C04_EXP5R2_CONF_U052235_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c04_exp5r2_conf_u052235_entryq_dc", "dc_manifest_sha": "A10DF1FF4CB2BDB0AE1CEDA026C753216D9BA2C1C1EDA9D9F8A9D374E91C3D5F", "dc_attempt_prefix": "pk_c3_c04_exp5r2_conf_u052235_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C04_EXP5R2_CONF_U052235"},
    'PK_C3_C05_EXP5R2_CONF_U054735_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C05_EXP5R2_CONF_U054735_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c05_exp5r2_conf_u054735_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "83005F77DBDA04E951286B3693D74CFB7252C48398BADE057CD9AE0F319FC0BA", "pbs_sha": "4739E88BE95652B1B843923AE7E5A3008246D5B77B53B0AB417304D6D2EFF906", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C05_EXP5R2_CONF_U054735_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C05_EXP5R2_CONF_U054735_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c05_exp5r2_conf_u054735_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "217875E828BFC27AC7FCE75D6FC440EB1DDC229B28E55786B9814AF72E30C418", "pbs_sha": "C8614B3B3F6A45AE4207505E577CA59B47EEBDDD16B705556A90C65B223F156A", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C05_EXP5R2_CONF_U054735_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C05_EXP5R2_CONF_U054735_EQ_DC-0001", "dc_job": "PK_C3_C05_EXP5R2_CONF_U054735_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c05_exp5r2_conf_u054735_entryq_dc", "dc_manifest_sha": "83005F77DBDA04E951286B3693D74CFB7252C48398BADE057CD9AE0F319FC0BA", "dc_attempt_prefix": "pk_c3_c05_exp5r2_conf_u054735_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C05_EXP5R2_CONF_U054735"},
    'PK_C3_C06_EXP5R2_CONF_U060735_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C06_EXP5R2_CONF_U060735_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06_exp5r2_conf_u060735_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "ED8C371ECA178B04589D4A11E4887A3A9F56893D5C4AFACE9775B1EA8DC291CE", "pbs_sha": "1E9AA94FA5C89CC2DC1E5EE6834AB76568E859FE24D9F8251E73276D3FB13C99", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C06_EXP5R2_CONF_U060735_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C06_EXP5R2_CONF_U060735_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06_exp5r2_conf_u060735_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "82E11FC32FE42BB4CFB559745A3176B38696240110CCA8C035FE32D18B800400", "pbs_sha": "67FB73E67751A6EAB440C1A6402D13AEE9FD0F14B68B76F0F585B95B24DAFC25", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C06_EXP5R2_CONF_U060735_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C06_EXP5R2_CONF_U060735_EQ_DC-0001", "dc_job": "PK_C3_C06_EXP5R2_CONF_U060735_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06_exp5r2_conf_u060735_entryq_dc", "dc_manifest_sha": "ED8C371ECA178B04589D4A11E4887A3A9F56893D5C4AFACE9775B1EA8DC291CE", "dc_attempt_prefix": "pk_c3_c06_exp5r2_conf_u060735_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C06_EXP5R2_CONF_U060735"},
    'PK_C3_C06B_EXP5R2_CONF_U057735_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C06B_EXP5R2_CONF_U057735_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06b_exp5r2_conf_u057735_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "578D7880417D5EE65A6B4DD1CFCB189277AB5CA9856918206B337F67747DCD2F", "pbs_sha": "38CAF30587ACD4525146B7775BB18521E558044ECFEAB68E4F87191B1DF61DC4", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C06B_EXP5R2_CONF_U057735_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C06B_EXP5R2_CONF_U057735_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06b_exp5r2_conf_u057735_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "738E8501EE3731D603BE4C1F69BECB27B8F4662BAF5D3351855F1D58950EDC54", "pbs_sha": "B408C306053204084611FFED733E20353A247E89BFA0A40D11A1304D3BE885C8", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C06B_EXP5R2_CONF_U057735_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C06B_EXP5R2_CONF_U057735_EQ_DC-0001", "dc_job": "PK_C3_C06B_EXP5R2_CONF_U057735_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06b_exp5r2_conf_u057735_entryq_dc", "dc_manifest_sha": "578D7880417D5EE65A6B4DD1CFCB189277AB5CA9856918206B337F67747DCD2F", "dc_attempt_prefix": "pk_c3_c06b_exp5r2_conf_u057735_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C06B_EXP5R2_CONF_U057735"},
    'PK_C3_C06C_EXP5R2_CONF_U057735_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C06C_EXP5R2_CONF_U057735_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06c_exp5r2_conf_u057735_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "0213B7424A842ACB11CF1E612AAACCA9A7E9119D30738B000EE150BF2637F421", "pbs_sha": "61503B184B528BB2A0FB6C5BE2526DED0123BB9F0594E2DDE049252F72E15BF9", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C06C_EXP5R2_CONF_U057735_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C06C_EXP5R2_CONF_U057735_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06c_exp5r2_conf_u057735_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "0DC936E69C6324124B656D63AD40D99B2AC9C157749B465E281F2D62AEF29F1D", "pbs_sha": "0F543B2A043E4FD6DAFD8DC01CD37EF44CC5B8AB55B2F41968BEC0040C8DA1A5", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C06C_EXP5R2_CONF_U057735_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C06C_EXP5R2_CONF_U057735_EQ_DC-0001", "dc_job": "PK_C3_C06C_EXP5R2_CONF_U057735_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06c_exp5r2_conf_u057735_entryq_dc", "dc_manifest_sha": "0213B7424A842ACB11CF1E612AAACCA9A7E9119D30738B000EE150BF2637F421", "dc_attempt_prefix": "pk_c3_c06c_exp5r2_conf_u057735_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C06C_EXP5R2_CONF_U057735"},
    'PK_C3_C06D_EXP5R2_U057735_SM_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C06D_EXP5R2_U057735_SM_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06d_exp5r2_u057735_sm_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "0E4F2E7572E6421F50EF2C8A6A47FA89B531076892681D440A2C71ACFFF7FA0F", "pbs_sha": "687545507696E71D852C0E290DF7B90EF4ADAAF5D35854457D1B1D6EF5EC65A3", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C06D_EXP5R2_U057735_SM_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C06D_EXP5R2_U057735_SM_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06d_exp5r2_u057735_sm_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "9FD13379627D945E88BC64E5A5E131E78463B53859CEC293BD18AC7E7E2971D5", "pbs_sha": "914D2259144BAFC7F338AF4EAFCCCCDF4A5757334112F4925C745D19A4AFAE47", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C06D_EXP5R2_U057735_SM_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C06D_EXP5R2_U057735_SM_EQ_DC-0001", "dc_job": "PK_C3_C06D_EXP5R2_U057735_SM_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06d_exp5r2_u057735_sm_entryq_dc", "dc_manifest_sha": "0E4F2E7572E6421F50EF2C8A6A47FA89B531076892681D440A2C71ACFFF7FA0F", "dc_attempt_prefix": "pk_c3_c06d_exp5r2_u057735_sm_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C06D_EXP5R2_U057735_SM"},
    'PK_C3_C06E_EXP5R2_CONF_U057735_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C06E_EXP5R2_CONF_U057735_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06e_exp5r2_conf_u057735_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "D80B51B4577D04736F6F5B0FD25D9A0908DEE57AAF145534B840F4A85B72E4F1", "pbs_sha": "98B7E86B4640E227652F0903D5243E68041AC670EF0DF223146565E1E5DEA13D", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C06E_EXP5R2_CONF_U057735_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C06E_EXP5R2_CONF_U057735_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06e_exp5r2_conf_u057735_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "F7230BCC64BF4315DAB8CCD57BADE8EB1E5B433D3243561DF9852AA67875B275", "pbs_sha": "6A3D0544138A25CD8112CCB5863E64E3ADC8896DA67A1A6A197A2EF17058F460", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C06E_EXP5R2_CONF_U057735_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C06E_EXP5R2_CONF_U057735_EQ_DC-0001", "dc_job": "PK_C3_C06E_EXP5R2_CONF_U057735_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06e_exp5r2_conf_u057735_entryq_dc", "dc_manifest_sha": "D80B51B4577D04736F6F5B0FD25D9A0908DEE57AAF145534B840F4A85B72E4F1", "dc_attempt_prefix": "pk_c3_c06e_exp5r2_conf_u057735_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C06E_EXP5R2_CONF_U057735"},
    'PK_C3_C06L_EXP5R2_LONG_U300000_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C06L_EXP5R2_LONG_U300000_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06l_exp5r2_long_u300000_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "0484A5791A6A86984BBB855A896AF3BA63FDC7CE5EBCD6D2C359C22A5BAD8F9B", "pbs_sha": "1DA8B5C0A756F8AD9AE0D8128B0FEE617D327D67D5B5D616ABF8F54B2B652340", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C06L_EXP5R2_LONG_U300000_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C06L_EXP5R2_LONG_U300000_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06l_exp5r2_long_u300000_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "ED001D40A7B98FA4EB7C734AC4495FEF9EC9C67945ED4512934D84858CDB03B2", "pbs_sha": "4A6B763898A48B92391C34B1AEBDFFF4D41AB4BD72426295316704006F3A1D42", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C06L_EXP5R2_LONG_U300000_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C06L_EXP5R2_LONG_U300000_EQ_DC-0001", "dc_job": "PK_C3_C06L_EXP5R2_LONG_U300000_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c06l_exp5r2_long_u300000_entryq_dc", "dc_manifest_sha": "0484A5791A6A86984BBB855A896AF3BA63FDC7CE5EBCD6D2C359C22A5BAD8F9B", "dc_attempt_prefix": "pk_c3_c06l_exp5r2_long_u300000_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C06L_EXP5R2_LONG_U300000"},
    'PK_C3_C07_EXP5R2_CONF_U031500_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C07_EXP5R2_CONF_U031500_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c07_exp5r2_conf_u031500_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "BDB668EEF6D61F9A779AABD261B1C7228D54DD72CFA74C732127DAD70E8E63AF", "pbs_sha": "4F9A96DF5C54EF79627B6497765A71E8DF29B8563EDB0D0FF564FCDB0596D394", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C07_EXP5R2_CONF_U031500_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C07_EXP5R2_CONF_U031500_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c07_exp5r2_conf_u031500_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "4CD9A286BFB8CB9AEED2E6105F4AE3AF73BAA25BCF04B8580C5166FF25DFC2A4", "pbs_sha": "BD783B6419D234364C0058DDC0F51F639951B7324B920B0D00C69A6131B7FEDE", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C07_EXP5R2_CONF_U031500_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C07_EXP5R2_CONF_U031500_EQ_DC-0001", "dc_job": "PK_C3_C07_EXP5R2_CONF_U031500_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c07_exp5r2_conf_u031500_entryq_dc", "dc_manifest_sha": "BDB668EEF6D61F9A779AABD261B1C7228D54DD72CFA74C732127DAD70E8E63AF", "dc_attempt_prefix": "pk_c3_c07_exp5r2_conf_u031500_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C07_EXP5R2_CONF_U031500"},
    'PK_C3_C07B_EXP5R2_CONF_U045000_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C07B_EXP5R2_CONF_U045000_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c07b_exp5r2_conf_u045000_entryq_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "1A1C228B8C3C102F30643017B5571E43D0C65B24ACD0EF465888138755920B57", "pbs_sha": "084507BEBE63B1C4D5737DD6F741F70E0AB282CAE2F5CE0E3BA22B520EA3EE0D", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C07C_EXP5R2_CONF_U045000_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C07C_EXP5R2_CONF_U045000_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c07c_exp5r2_conf_u045000_entryq_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "D378DD1C8F1628B8B2D3335E58E25874875F1B195F4B2F236C52FC29D886654A", "pbs_sha": "DCB4133AC10AB2F958973BDDAFD2E0D53795500716994473A55EB12ACD8E0F8F", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C07C_EXP5R2_CONF_U045000_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C07C_EXP5R2_CONF_U045000_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c07c_exp5r2_conf_u045000_entryq_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "6C7DBC93485E4E337F7224273E646335438C2B05BAFD97D7796F5F9E56F7E9B3", "pbs_sha": "3EF360FC6E7FE54BBAA072E01B1CECF497DF55C89FE16D92D0DB66682E6C3C73", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C07C_EXP5R2_CONF_U045000_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C07C_EXP5R2_CONF_U045000_EQ_DC-0001", "dc_job": "PK_C3_C07C_EXP5R2_CONF_U045000_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c07c_exp5r2_conf_u045000_entryq_entryq_dc", "dc_manifest_sha": "D378DD1C8F1628B8B2D3335E58E25874875F1B195F4B2F236C52FC29D886654A", "dc_attempt_prefix": "pk_c3_c07c_exp5r2_conf_u045000_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C07C_EXP5R2_CONF_U045000"},
    'PK_C3_C07D_EXP5R2_U0450_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C3_C07D_EXP5R2_U0450_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c07d_exp5r2_u0450_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "E847740EBCA7B460140FD57F6963E72EFA356C63106E299279F0ADF7C96DDCEB", "pbs_sha": "EC3483805AE6A510047FF09E565443C01BF91D7AFDFFCC7C577D29D45EB69F68", "queue": "entryq", "walltime_hours": 1},
    'PK_C3_C07D_EXP5R2_U0450_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C3_C07D_EXP5R2_U0450_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c07d_exp5r2_u0450_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "F90D568032705F44F1523113F0F04BBE183CD2743FC9F22D368E4792F19D469E", "pbs_sha": "172494CFC76C0882180E106B5439AF2E1F76244FA38E0304FE0431F0855C30B0", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C3_C07D_EXP5R2_U0450_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C3_C07D_EXP5R2_U0450_EQ_DC-0001", "dc_job": "PK_C3_C07D_EXP5R2_U0450_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_c07d_exp5r2_u0450_entryq_dc", "dc_manifest_sha": "E847740EBCA7B460140FD57F6963E72EFA356C63106E299279F0ADF7C96DDCEB", "dc_attempt_prefix": "pk_c3_c07d_exp5r2_u0450_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C3_C07D_EXP5R2_U0450"},
    'PK_C2_PA_D0_H05_COS_ENTRYQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_D0_H05_COS_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_d0_h05_cos_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "B57D2AE1733C679EDFCE0B00E3BC2F1E9415D9727EC30513EBB86031F27F079C", "pbs_sha": "2C1EC02986726392B8E006608C0E0E61EB011ADBE4B6C1E52ADB84B51CB2FF9A", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_D0_H05_COS_ENTRYQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_D0_H05_COS_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_d0_h05_cos_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "20575AD2013F7F2E488FE7DD373D9E254FE286C0B6119FF488661AD9893A74AC", "pbs_sha": "2B026AF59EA93FCDDCC0F70A8CA817700A53A37A42B3FD1014E02D583F343AAE", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C2_PA_D0_H05_COS_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_D0_H05_COS_EQ_DC-0001", "dc_job": "PK_C2_PA_D0_H05_COS_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_d0_h05_cos_entryq_dc", "dc_manifest_sha": "B57D2AE1733C679EDFCE0B00E3BC2F1E9415D9727EC30513EBB86031F27F079C", "dc_attempt_prefix": "pk_c2_pa_d0_h05_cos_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_D0_H05_COS"},
    'PK_C2_PA_C01_U004515_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C01_U004515_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c01_u004515_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "9E9852E364FF1A753930942B68B5028CB648ACC60C387162DA46519351237F03", "pbs_sha": "1236895038EFF8C48285234AD737F12A8C61290AB0B53B04FB85AA30F4D0CB44", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C01_U004515_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C01_U004515_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c01_u004515_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "565D6D8D1074E2E9E3B7D94958A88745D78D3889632E89476E99DD2C9EDC3A4A", "pbs_sha": "810ABAFFFDAEED96BA8E637A636156E810E30A580F1E02E70D19D62F163BA070", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C01_U004515_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C01_U004515_EQ_DC-0001", "dc_job": "PK_C2_PA_C01_U004515_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c01_u004515_entryq_dc", "dc_manifest_sha": "9E9852E364FF1A753930942B68B5028CB648ACC60C387162DA46519351237F03", "dc_attempt_prefix": "pk_c2_pa_c01_u004515_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C01_U004515"},
    'PK_C2_PA_C02_U004715_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C02_U004715_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c02_u004715_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "C8D3BBA2F65FB6CCC0CD1B5A5EBCEEA5773042B809D0FC94B137ECCA3456F95E", "pbs_sha": "1B4C9CCA707B1C349ACCA52892F2BC3FBD6C1493434181CE6B2271287EC023B9", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C02_U004715_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C02_U004715_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c02_u004715_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "5CDC85D0CF4E9318298DE41028A78939946890D5941632065B1E2AC172A45B8F", "pbs_sha": "57BC37192E6D0938A7D01D699347344335FA61B500DAFBD587A6DC9B35EE8E28", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C02_U004715_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C02_U004715_EQ_DC-0001", "dc_job": "PK_C2_PA_C02_U004715_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c02_u004715_entryq_dc", "dc_manifest_sha": "C8D3BBA2F65FB6CCC0CD1B5A5EBCEEA5773042B809D0FC94B137ECCA3456F95E", "dc_attempt_prefix": "pk_c2_pa_c02_u004715_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C02_U004715"},
    'PK_C2_PA_C03_U005015_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C03_U005015_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c03_u005015_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "FD84AF7B1A428E9AB85CD889585B311F0654FDCB1EA434D652409845045244D2", "pbs_sha": "D5E9B6450DFFB1DB5C47B83596B3D68DF0AB55EC4AA45C3689F1FFFA4FD1411F", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C03_U005015_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C03_U005015_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c03_u005015_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "D9265C7228C6C4197C8AECEA0900291432C6C67AAC88CAA37A8964D384CFBE97", "pbs_sha": "F2A130C690087CA1A02971D947785F37BD55C906B42E08E2A05702FB7F7AF2E9", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C03_U005015_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C03_U005015_EQ_DC-0001", "dc_job": "PK_C2_PA_C03_U005015_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c03_u005015_entryq_dc", "dc_manifest_sha": "FD84AF7B1A428E9AB85CD889585B311F0654FDCB1EA434D652409845045244D2", "dc_attempt_prefix": "pk_c2_pa_c03_u005015_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C03_U005015"},
    'PK_C2_PA_C04_U005415_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C04_U005415_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c04_u005415_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "6C12F95B1DD582DCB14F38C509265E075717FC9195E091DBE5EDA008DB9B514D", "pbs_sha": "1B3456FF04655840CD1CB33B59ED67B223FB2D7F644E79D88F3F8C89ADEF716C", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C04_U005415_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C04_U005415_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c04_u005415_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "26FC1EC3E148E7F03861258EF5D727062BC633913A41CC0151CD90B7C813F04E", "pbs_sha": "D37DD5F641BACEE245FE4A7E1C67BC68598D254CEECE3F5EE622DECA0375C90A", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C04_U005415_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C04_U005415_EQ_DC-0001", "dc_job": "PK_C2_PA_C04_U005415_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c04_u005415_entryq_dc", "dc_manifest_sha": "6C12F95B1DD582DCB14F38C509265E075717FC9195E091DBE5EDA008DB9B514D", "dc_attempt_prefix": "pk_c2_pa_c04_u005415_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C04_U005415"},
    'PK_C2_PA_C05_U005915_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C05_U005915_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c05_u005915_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "3C1D3A3BDC03D2AE85077A8653CE346BB0F2A40C153C8B8991787A8D21EE2DBB", "pbs_sha": "1A97E7C12FA984899ED738983E86CDE0F38084755AE18CC9CD50CB3713195EB0", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C05_U005915_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C05_U005915_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c05_u005915_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "27DE079092190493A0216AD6E68569D3A7FD75468CB151D3A4D7C26B97FC86AF", "pbs_sha": "CC134F33410E038DD602EFAA3D3239B389745F5C44DA02A6D55B87198CF2BE43", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C05_U005915_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C05_U005915_EQ_DC-0001", "dc_job": "PK_C2_PA_C05_U005915_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c05_u005915_entryq_dc", "dc_manifest_sha": "3C1D3A3BDC03D2AE85077A8653CE346BB0F2A40C153C8B8991787A8D21EE2DBB", "dc_attempt_prefix": "pk_c2_pa_c05_u005915_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C05_U005915"},
    'PK_C2_PA_C06_U006052_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C06_U006052_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c06_u006052_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "3785096A93AAA1E1F3B5331B025E7530FA6863CE37D29C8DADA09AD107059F5C", "pbs_sha": "7822CFAAE6C86E5DC352FE993B49592E5C8204B2CFAAD28F6CD1D85104C20EC7", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C06_U006052_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C06_U006052_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c06_u006052_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "A0D6345456EAF8F557BD9C3454081E6703366CB05B4820078F98A48732235BB2", "pbs_sha": "DC3A07AE3C7577620AECCDD277F63EA7C98450F4B9D4F8B5F8F4576E93378A7C", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C06_U006052_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C06_U006052_EQ_DC-0001", "dc_job": "PK_C2_PA_C06_U006052_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c06_u006052_entryq_dc", "dc_manifest_sha": "3785096A93AAA1E1F3B5331B025E7530FA6863CE37D29C8DADA09AD107059F5C", "dc_attempt_prefix": "pk_c2_pa_c06_u006052_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C06_U006052"},
    'PK_C2_PA_C07_U006242_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C07_U006242_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c07_u006242_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "B339F144008FD40B6A04BD125C98BCD350C2EC4A791A2414361D979794537EC2", "pbs_sha": "91E4BFAA36F6139CCBABC5789795E78F93D2B67F30D0A28B614AD50D0C26AE09", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C08_U006462_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C08_U006462_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c08_u006462_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "AC8C47A3FEE569647EE4FCEA2B484CD925E8EA664FF74A26C3138E501EBA168F", "pbs_sha": "1BDB3EB2461EE71EA422B67D8EEBF56B0F6F566B92C0C149748ED82319C4FFE7", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C09_U006632_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C09_U006632_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c09_u006632_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "BA365A09B365B334B7010F7041036ECBE89A41F0B2D6A3BD66D3F61607921907", "pbs_sha": "1FCB42078926DB58EDFD154FEEB33C754C70DDF29A077CBED627BC826B80F792", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C10_U007132_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C10_U007132_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c10_u007132_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "CE8ED79A280E90531872AF044A255AC387D56E0661DE985D8343FF2741A5F228", "pbs_sha": "6AC4C81159626EE9D0E1F178FA5FB453726A6B59B3BCDE4396108068B9EAA025", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C11_U009132_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C11_U009132_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c11_u009132_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "63E43C3D1E538CC69273D2C786A3709077104EA698E82D7B046201705A84E2A4", "pbs_sha": "7D376FA4FA1D9F569C15C4BB02E7E8D3CDD0E4DBC1AE24B00BE79BCABF3209AF", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C12_U008832_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C12_U008832_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c12_u008832_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "C8DAA6C72FCE9491B6A74A708575E7ABCCEEEA5C815A16A249DC4739AA217EF7", "pbs_sha": "1EA873302850E6099DBF94BEB65782A6E9DA2472B52F6DCE873850D008783934", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C13_U008472_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C13_U008472_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c13_u008472_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "E6CC35B8CABFB63F9492658328B339F644C9AF277D17BAC11B728E544B6A04FF", "pbs_sha": "EA68DF91E5A5B135DA070DBF2309F5910E94D4B4F0DAA942E65F0BD58CD4CF5B", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C14_U008272_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C14_U008272_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c14_u008272_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "1923C26FA0B8E3B79693BA75E975E5AEAE263333C31599E3971C574D113A9734", "pbs_sha": "9B0D1F33CE3A06B482D20E454A199AB7BE8F84F1594636F475101D192342FFB1", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C15_U008472_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C15_U008472_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c15_u008472_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "5E05FE6AA3C4E119A31CE53E622F1D62D0E33271CEDC96783B1B6E82178E1E56", "pbs_sha": "87C037A5544CD663B8A7463531ADFE5612773CE5544A276C6B3552A3D1B7B57E", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C16_U008672_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C16_U008672_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c16_u008672_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "04A1CDA8B7704F1D4920E54D57D08771025404F95F72E414E0F212033C5F020A", "pbs_sha": "4AEA6106C97E8ECB4407DA6D192369DEB0B8D2EA9137052DB23B04F2507EFFC5", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PA_C07L7_U010500_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PA_C07L7_U010500_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c07l7_u010500_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "E2D895BF4191DAD5AEA3FC7A252332B474A493909A97A8BEF8238CEE9A39E87E", "pbs_sha": "12E6138C7FB6B2F40B84798F0BC70EB62719783AB6780EF4A56A6538AE3B9DF6", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_PAIMP_C06_U007165_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_PAIMP_C06_U007165_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c06_u007165_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "602AF61E3993993FD758240A382A53CFBE0E864F43395A114BB4EA4FA71AE94B", "pbs_sha": "F35F2B4D1E5F3916F0F7C773040B61C411D813744B8C9FC4D8D7D0D129EFDDEC", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PAIMP_C07L7_U010500_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PAIMP_C07L7_U010500_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c07l7_u010500_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "E40526E43079E58A699BDDE60C3CF7C46ECCFB884536BEC292C6AC614EA31A68", "pbs_sha": "FA41088E0B0C72BBEB538773BA4B2DF3F6E0EB4977EC1AB6A16CA755E2371741", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_PA_C05A8_U008040_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_PA_C05A8_U008040_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c05a8_u008040_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "CE826B63E2C060440EA1A73839B2FDD52FE52E8BF9E48E448EC07C641FEA4ED3", "pbs_sha": "1AAFDFE8204016E37A7D3A0B5A53DDE68BE711345D8C471C6160F080E6D0FBE4", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PAIMP_C13L5_U008604_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PAIMP_C13L5_U008604_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c13l5_u008604_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "04D1C517FF0A5E4ECAC18D21BE3716137619778F8504D198B8FF72FA14F6BE63", "pbs_sha": "BDB4BAF24D51F9359B07D7EB1E0F10A1BE7855C192376800AA65342CF057DE3E", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PAIMP_C06L5_U009500_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PAIMP_C06L5_U009500_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c06l5_u009500_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "994045E72B848A131DE0327F69EFAC2D918882BD4A3982A0CA92D5EF961F510B", "pbs_sha": "4CA0BA82890990B0EE33623221F3335D0184BF97C2CE78B3C2C8A312FF1188AB", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PA_C06L5_U008663_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PA_C06L5_U008663_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c06l5_u008663_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "A933BD2E200B988FE7DEB0248F95C7F5C3AE89D6FFDCD05E5450DB25F48BBBFC", "pbs_sha": "C31935379B55A703F30328A5E773724ACA6A9FF6BD0231DF8EED285F62CD0C35", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_PAIMP_C05_U007290_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_PAIMP_C05_U007290_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c05_u007290_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "20B67B22BB72495F3E4A05DD6370151222B9E81A538A9A83CD360A1E4C16763B", "pbs_sha": "EAD6904785802FCB2B6E3F4CABDF5D9DF836E468D6B0664BD17AC52A4AC0DE0E", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PAIMP_C12_U008104_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PAIMP_C12_U008104_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c12_u008104_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "765BF545B370E8FA25656281021436C616A21B49A8F3F8B71963DF13DF7E398E", "pbs_sha": "1ED33B9251F424E63F4D70BAC394C6284A72D323051F5E384CB0234FF9223241", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_PA_C04_U006790_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_PA_C04_U006790_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c04_u006790_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "54D05E535A0C98E66AAA6E4B0F30BA71C85FB16ACBDFF754D755B73503D83F70", "pbs_sha": "98E6B597DEBCDD97254692778D8B16E2E06F79EFBF85E31847A1EC0E7C83CA68", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PA_C05_U007663_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PA_C05_U007663_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c05_u007663_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "870CFD5B51A442D5410E236146005CDA4BED52927D231D904F48A2B8031CA303", "pbs_sha": "30B3BAAD66D58ECE7AFA4FB50165B36239ED8B44F6F054DE884B7ED40F14A4AD", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PAIMP_C05_U008091_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PAIMP_C05_U008091_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c05_u008091_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "94172EB8A7ACB5E0B15DE594B8F2F60472FCA37D510768C85D89F48BF40FE6EA", "pbs_sha": "6332B1FEB5DAF9A82CC9F3BC34C4CFA802CD9697A63DB3FE01522D277D171832", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_PAIMP_C04_U007040_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_PAIMP_C04_U007040_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c04_u007040_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "A1FD5A2CCE3D79B1534AB59D338C1125E766B436F28CBD3188A697D5FC6155FE", "pbs_sha": "D46DB99B5917DF040D252ED4BE216B9BC24910DC97C73F4210D711A33D1619FF", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PAIMP_C11_U007604_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PAIMP_C11_U007604_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c11_u007604_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "1EED1F570D9451E21A097B5750F46FA4C636DF4B5436929F5E6F934B4EC6D605", "pbs_sha": "35BF0072B28C3915CEDC5B32F2BD585AA7B4C06D05A6ABB05C9426DFA04CBDE9", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PAIMP_C04_U007566_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PAIMP_C04_U007566_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c04_u007566_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "3BCB6169773A526D244D217E672E34EEB802B907F46256BBF141AA84E9DFA70C", "pbs_sha": "CFFD194A0CB7690A65B5D5C345E2CB4055658A083527F2576C3C398EEAFF1BD6", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PA_C04_U007375_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PA_C04_U007375_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c04_u007375_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "D8ACBE1029402CF3894116E4AE2F1CEDAD84CD867467FBA0380D8051BCAD84B8", "pbs_sha": "E293DE8B71539CEA676D293C6090CC7372D8B652139A29DC481BC7E987F94E59", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_PAIMP_C03_U006790_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_PAIMP_C03_U006790_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c03_u006790_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "7EEF6D3EFB9AEAC17E0A226EEF234C5B91370140FAEDEF8E3AAFCFDAEB3049D1", "pbs_sha": "0DE0E4DAC8FFBC0B5911800A1924CCD46D4C5B798F577CF1FB3F876ABCBBEFA5", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PAIMP_C10_U007104_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PAIMP_C10_U007104_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c10_u007104_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "49ED1EDE978167D5D93B5A26A42A7B76E6CC48AD47FD235C033B706929778415", "pbs_sha": "14A490BC3C8112C11CA32DD2F3CBFCDA62410E5CDED17ADA2BA06B6B7539FDC4", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_PA_C03R1_U006540_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_PA_C03R1_U006540_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c03r1_u006540_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "44F9821BBFF55ED1756F60F1B8CDB05F20C95B442CBA2385395AA49ACED2287E", "pbs_sha": "E6FC898D3FD2E2BF2773356651D40BE0E899D8726146528FB43C21821CA31DDC", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_PA_C03_U006790_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_PA_C03_U006790_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c03_u006790_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "660A46CE8B84AC3E55CD3CBDB98E5B2CD99DB80E9967DB1C1DE857F3298FE1C5", "pbs_sha": "B6041FB2231B9FB15C1C8262BDC5339A6B9B113153C8BA5CCABFAD2A3C7F5628", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PAIMP_C09_U006604_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PAIMP_C09_U006604_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c09_u006604_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "861E40DB0246C257A1EE042F899712AE240F36219BAE80DFF640515271787080", "pbs_sha": "749442225B2AACF0612211F2522BA99BF73374321EE51DF638594D8C11380F8C", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PAIMP_C08_U006387_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PAIMP_C08_U006387_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c08_u006387_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "AE53D8194F1095650917108531F9AFA7875E27F94A4EBF415B189BE588936E2A", "pbs_sha": "656A90FA0F4FEC929F520C8D0789E432BDECFB6E400D390E3669847B8A185BD3", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_PAIMP_C02_U006290_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_PAIMP_C02_U006290_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c02_u006290_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "7FE14E0425C968EF568E8F8D9B60E9E600A0A6AE4D61E7134EFC1C27B942934B", "pbs_sha": "10A256D742866961110F2FFC5FB58D8E08B4C073E6630CE98789BE66BDBFA055", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_PA_C02_U006290_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_PA_C02_U006290_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c02_u006290_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "7A9C09609227C404752090D6870E628DF3EBA0CEA47BCA205140F7AEEBA62971", "pbs_sha": "7787840A1824DF2DFC1F96BB8DF6CB12FC2818E899DA27543A7617C83BE05650", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PAIMP_C07_U006187_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PAIMP_C07_U006187_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c07_u006187_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "9E3E7F7E399DF526BFEB3C2DB9CE52CD332C92A771FC950E5F76F2BD5AA0E7AE", "pbs_sha": "7B4AA50C24DF4CAB089F1C7068A98028A2859CB17E43461B42211741C00520FA", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PA_C03_U007175_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PA_C03_U007175_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c03_u007175_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "FADF139D67EA1277ABD348CB78D115C93FEE30117CA9B6467540DF9A78300C0D", "pbs_sha": "8CA0176F5A9B161DC79B542D7D89549475F293B8206F211F350AB68BFEB5F46E", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PAIMP_C06_U006059_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PAIMP_C06_U006059_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c06_u006059_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "01C3625E12F483097CBA1EC63241F135FDCD68EA4D850159631DADC3AA892654", "pbs_sha": "3C6ABA49EE9CF96CD2CC780A8E6EF5F6CF524A5FEDE41BBF086DE8F50D3BFE7D", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PAIMP_C03_U007266_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PAIMP_C03_U007266_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c03_u007266_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "111155B641F2F101A4338121B1D071F454B5F01B1FFAD7EBDD9835553048F9C0", "pbs_sha": "AFA1195B86181A4568BD0740AD747ED1A33030E2AAE8A6402A9F81FBD99250AF", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_PAIMP_C01_U005790_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_PAIMP_C01_U005790_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c01_u005790_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "3C950C48D70ED0C60E2D2A5524BC4709830CAED771FC0B613D578D4B859510B6", "pbs_sha": "D826DA1ADC2695B1E3D0509D76FB5A06998E7A6DB12BCC16F06466BC1747F6BD", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_PA_C01_U005790_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_PA_C01_U005790_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c01_u005790_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "92D02AD833E5E58F901ABC9E751E1D3419660CBB035D54C9B3BA7DC7418E424E", "pbs_sha": "47F3D57E18CCC7C6C61E010B754F2B6A620F8C52928D6BF8E56931B23472FC62", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PAIMP_C05_U005915_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PAIMP_C05_U005915_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c05_u005915_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "03DC96E1C196FFF2B058D6F493CD254AF6D20D57A4159A48CA940F311AF477CD", "pbs_sha": "B3E19DC58A2DB0689CB37A91DDF1A4EFDE44256F3394E0AF7D36854877F76119", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PA_C02_U006720_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PA_C02_U006720_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c02_u006720_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "25D790847B00860197A66849596902702E4E7B984F5388B9A604E7E6F3262D2C", "pbs_sha": "F26E8F11D269CC664154A6750F3A11FCF5C0D5E6CC22EE394D7EDF1D9863097F", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PAIMP_C04_U005615_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PAIMP_C04_U005615_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c04_u005615_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "C5B372580CBEC46828D6C947052480628BF6B64272DDF8DA24C6E66CD6E5ADA9", "pbs_sha": "BE6306ED6B9FE54C9A4B18C5AAC9E1103E77E44E9C25CF7160C980C32BCF5D2B", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PAIMP_C02_U007074_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PAIMP_C02_U007074_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c02_u007074_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "E077F4AD63BC9690E34A96FEEAE727F2D1D6BFE0937E803E2CCE189FD0A89D77", "pbs_sha": "EE4FB007EEC90222724BD040A016DCAE4E379A90F991594C6C22D97322ABE8AB", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PAIMP_C03_U005115_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PAIMP_C03_U005115_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c03_u005115_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "64AB64BF1FE73557F09843B3778F4B12DA933E8CBDE7D8FAD9FD43D7F18E2815", "pbs_sha": "5AB81FB74244E9C14EE8E9AE4408AEFBE27A1D4144FA7D238A990A6499EB554C", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PAIMP_C02_U004715_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PAIMP_C02_U004715_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c02_u004715_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "EBA5F2AB881593BC2FFDCE3EC8C8B26CF1FF9B1A90E00DBAE10BF2A856AAAC7F", "pbs_sha": "E07F7921368ECA28F4535CC20CC7532934D426B9538E1FEB5FFB41A07E836331", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PA_C01R2_U006391_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PA_C01R2_U006391_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c01r2_u006391_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "977AC44782F61AD493B050C2C6BE1F96CE1574028B911F5B8BBA74D4C7A0B0FA", "pbs_sha": "D33DCF74BE7106E329184043080A68863E16BF0D68DBA2740FC358FEECA80537", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PAIMP_C01_U004515_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PAIMP_C01_U004515_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c01_u004515_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "D4806F5049B93DCE0A955D82F6DFF84350FFB24CD0307847D1F2E1714F0DBE03", "pbs_sha": "BFDAEDBFA57062C97FD66955CA5DE78BC292912D6BD262BBB11FCCDB6A8F999F", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PAIMP_C01_U006891_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PAIMP_C01_U006891_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c01_u006891_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "04FD5B98DDCE6C29EDE0430816C52038E34A2C4BBC34E0A031E53226B35C9378", "pbs_sha": "3E25CAA8A1031E7850C2CD3D7C0E904A01B420F33F673B771BFF11999F39F994", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PA_C01_U006891_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PA_C01_U006891_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c01_u006891_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "CFCB82BADEE7DB04C118468F0A679F990110583A6E4F5FA9198B112C16AFC902", "pbs_sha": "AE8830919BD845E46E80F57718FE86DA94D079BD10426438D7469283A4A6ACF8", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PA_D0R2_V8H05_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PA_D0R2_V8H05_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_p0_case1_pa_d0r2_v8h05_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "13AEE61FC9095CFB748CF3CA890D2405E3F407DE7BBB044DFB08E1E4F841B784", "pbs_sha": "4216060473F898C35653405DEA96D86A92E653C1A2949315BAA15BB9BAD0F98A", "queue": "entryq", "walltime_hours": 1},
    'PK_C4_PA_D0_HOLES2L0_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_PA_D0_HOLES2L0_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_p2_case4_pa_d0_holes2l0_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "E953E23D4FD851A02520E993FD150EA2553F74205CB1EE648EEC7B6C62716CA3", "pbs_sha": "A0E9C2D37C0081F184C3653808B02AA456F9BF40A9204D61CF95D7A3DFD100B2", "queue": "entryq", "walltime_hours": 1},
    'PK_C1_PA_D0_V8H05_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C1_PA_D0_V8H05_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_p0_case1_pa_d0_v8h05_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "200FECB9379A56E2D394814ED12008999DD1F7B4EE61AE852ADF3A1D163DBF13", "pbs_sha": "AAAF69B73593F9726C9337A20380711FE91651E28D7CEB6FCBB7DFF7E82CF577", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C08R2_U006462_EQ_DC_EXACT_BINDING_V1': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C2_PA_C08R2_U006462_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c08r2_u006462_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "34746E394C830E897A15FF414F337CA45955A4FC7D210780C406D489A57A8E16", "pbs_sha": "20B45053BC5732974831B355254A895B9466BB071C03FA02B91BF36F3E3F121C", "queue": "entryq", "walltime_hours": 1},
    'PK_C2_PA_C07_U006242_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C07_U006242_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c07_u006242_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "DFE6DBA3322C4DB38B19C014E58E6968B80CA5C8BA42B477C370C7F735DA747D", "pbs_sha": "0544EEB89847B7136999A0CBF4E3F7C881999EB36745D03FD9F45189FB931F12", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C07_U006242_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C07_U006242_EQ_DC-0001", "dc_job": "PK_C2_PA_C07_U006242_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c07_u006242_entryq_dc", "dc_manifest_sha": "B339F144008FD40B6A04BD125C98BCD350C2EC4A791A2414361D979794537EC2", "dc_attempt_prefix": "pk_c2_pa_c07_u006242_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C07_U006242"},
    'PK_C2_PA_C08_U006462_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C08_U006462_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c08_u006462_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "CA42BD866D5C29A7E0F8C6C4FDE37B085CA43BF855268F07B8DEA21B991C5CF7", "pbs_sha": "542F413B240F715E4397A7934F53BFA4A58B7512DE91B7537057ABC46E6271E5", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C08_U006462_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C08_U006462_EQ_DC-0001", "dc_job": "PK_C2_PA_C08_U006462_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c08_u006462_entryq_dc", "dc_manifest_sha": "AC8C47A3FEE569647EE4FCEA2B484CD925E8EA664FF74A26C3138E501EBA168F", "dc_attempt_prefix": "pk_c2_pa_c08_u006462_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C08_U006462"},
    'PK_C2_PA_C09_U006632_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C09_U006632_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c09_u006632_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "BA194021C2BD4D6F7190868BC024EF56F69FECEEB3B09790D35BF4734B3CBE82", "pbs_sha": "D4A4B32016C5069D4003700F4C8EB348F8705912AB9586C01BC89A419F8266F4", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C09_U006632_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C09_U006632_EQ_DC-0001", "dc_job": "PK_C2_PA_C09_U006632_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c09_u006632_entryq_dc", "dc_manifest_sha": "BA365A09B365B334B7010F7041036ECBE89A41F0B2D6A3BD66D3F61607921907", "dc_attempt_prefix": "pk_c2_pa_c09_u006632_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C09_U006632"},
    'PK_C2_PA_C10_U007132_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C10_U007132_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c10_u007132_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "C69DCEAB5C83E35180C0571A796066815401DD17A2A7D5CE09BB8A855522A7CD", "pbs_sha": "3D5798636CA48751F98898FBC50EAFB70E245294B8E6109231A6795F553F5697", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C10_U007132_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C10_U007132_EQ_DC-0001", "dc_job": "PK_C2_PA_C10_U007132_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c10_u007132_entryq_dc", "dc_manifest_sha": "CE8ED79A280E90531872AF044A255AC387D56E0661DE985D8343FF2741A5F228", "dc_attempt_prefix": "pk_c2_pa_c10_u007132_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C10_U007132"},
    'PK_C2_PA_C11_U009132_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C11_U009132_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c11_u009132_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "03553570B60716025366F7093571A5077F95D2C5D2B8122AAB534DF62A2A5974", "pbs_sha": "38C2348766D19630A4B53BD60C2CA663770FCB078E31ADD3A99DD3CB76945350", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C11_U009132_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C11_U009132_EQ_DC-0001", "dc_job": "PK_C2_PA_C11_U009132_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c11_u009132_entryq_dc", "dc_manifest_sha": "63E43C3D1E538CC69273D2C786A3709077104EA698E82D7B046201705A84E2A4", "dc_attempt_prefix": "pk_c2_pa_c11_u009132_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C11_U009132"},
    'PK_C2_PA_C12_U008832_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C12_U008832_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c12_u008832_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "CA9113DF246C8D71D185E40C71DB4ACF77D676F2DD6B1D96D8AF2730C156AB58", "pbs_sha": "200C4B5ABC55C92E11B8035977D016D6B8B8524F76B10F244097F8E717563AA6", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C12_U008832_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C12_U008832_EQ_DC-0001", "dc_job": "PK_C2_PA_C12_U008832_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c12_u008832_entryq_dc", "dc_manifest_sha": "C8DAA6C72FCE9491B6A74A708575E7ABCCEEEA5C815A16A249DC4739AA217EF7", "dc_attempt_prefix": "pk_c2_pa_c12_u008832_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C12_U008832"},
    'PK_C2_PA_C13_U008472_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C13_U008472_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c13_u008472_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "FEBC3CDE4763DD745ACAAA785E7E461B8E7941BDADAFD4ACB3A78F8B6A30F7C4", "pbs_sha": "9580C90535261D014753B1FC6CD3E39A9B3CD0722B658C405C81B2D333986D78", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C13_U008472_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C13_U008472_EQ_DC-0001", "dc_job": "PK_C2_PA_C13_U008472_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c13_u008472_entryq_dc", "dc_manifest_sha": "E6CC35B8CABFB63F9492658328B339F644C9AF277D17BAC11B728E544B6A04FF", "dc_attempt_prefix": "pk_c2_pa_c13_u008472_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C13_U008472"},
    'PK_C2_PA_C14_U008272_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C14_U008272_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c14_u008272_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "EF1CCA3408F771F20F23F14E022EDACD28C7A5527B5CC57A3CABB0AF189487F4", "pbs_sha": "D17BEE755F98FBC63AD67E7C75DC6E9CE61ACCEA255B0D64A6AA64570D8443B2", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C14_U008272_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C14_U008272_EQ_DC-0001", "dc_job": "PK_C2_PA_C14_U008272_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c14_u008272_entryq_dc", "dc_manifest_sha": "1923C26FA0B8E3B79693BA75E975E5AEAE263333C31599E3971C574D113A9734", "dc_attempt_prefix": "pk_c2_pa_c14_u008272_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C14_U008272"},
    'PK_C2_PA_C15_U008472_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C15_U008472_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c15_u008472_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "FEFA56DCC7B0FAF7F816488E5977D50D4033ECB1321CAA1929E2C4EAF9CCB02F", "pbs_sha": "55B047652C660AF34150B23E214C26A5D249E6040CF4642D9B092327305D4DDB", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C15_U008472_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C15_U008472_EQ_DC-0001", "dc_job": "PK_C2_PA_C15_U008472_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c15_u008472_entryq_dc", "dc_manifest_sha": "5E05FE6AA3C4E119A31CE53E622F1D62D0E33271CEDC96783B1B6E82178E1E56", "dc_attempt_prefix": "pk_c2_pa_c15_u008472_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C15_U008472"},
    'PK_C2_PA_C16_U008672_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C16_U008672_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c16_u008672_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "D27C8973B569250BE7FB44F2404913ABCF0C339EF44BFBB2C29B64AF9B5A3E22", "pbs_sha": "17C029DEDD4D068F3826F41F0E9BACA9AA6FE362F012734288D38D90FD2A3FEA", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C16_U008672_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C16_U008672_EQ_DC-0001", "dc_job": "PK_C2_PA_C16_U008672_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c16_u008672_entryq_dc", "dc_manifest_sha": "04A1CDA8B7704F1D4920E54D57D08771025404F95F72E414E0F212033C5F020A", "dc_attempt_prefix": "pk_c2_pa_c16_u008672_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C16_U008672"},
    'PK_C1_PA_C07L7_U010500_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C07L7_U010500_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c07l7_u010500_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "2EDE29DCDDEC0750BDFAF9975E7CBD6796A8004CC6C93D3F4951BE822657AF2C", "pbs_sha": "2825DDCAD31FF654F3808CD3C560062A5733D9E59619A45632FBE8D16681BD67", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C07L7_U010500_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C07L7_U010500_EQ_DC-0001", "dc_job": "PK_C1_PA_C07L7_U010500_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c07l7_u010500_entryq_dc", "dc_manifest_sha": "E2D895BF4191DAD5AEA3FC7A252332B474A493909A97A8BEF8238CEE9A39E87E", "dc_attempt_prefix": "pk_c1_pa_c07l7_u010500_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C07L7_U010500"},
    'PK_C4_PAIMP_C06_U007165_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PAIMP_C06_U007165_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c06_u007165_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "587B66D577AE36E2143DF6845FE0330ACA8D3BB1CAFED2CD44D862ECB51E6752", "pbs_sha": "84C3D7DD7420F64145C233C3A0DDBE634D8ED87BD25604C42552B6B3D7BBAF1D", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PAIMP_C06_U007165_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PAIMP_C06_U007165_EQ_DC-0001", "dc_job": "PK_C4_PAIMP_C06_U007165_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c06_u007165_entryq_dc", "dc_manifest_sha": "602AF61E3993993FD758240A382A53CFBE0E864F43395A114BB4EA4FA71AE94B", "dc_attempt_prefix": "pk_c4_paimp_c06_u007165_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PAIMP_C06_U007165"},
    'PK_C1_PAIMP_C07L7_U010500_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PAIMP_C07L7_U010500_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c07l7_u010500_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "12BFA2922AB7249CEA194B08EED27AACDFF8EC70F55364258DCB36C47F759DB8", "pbs_sha": "4ED965DDF68FCF713EA41E0C16080CDE7C18D2929BD8A00CC22E91F20AEC4BEC", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PAIMP_C07L7_U010500_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PAIMP_C07L7_U010500_EQ_DC-0001", "dc_job": "PK_C1_PAIMP_C07L7_U010500_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c07l7_u010500_entryq_dc", "dc_manifest_sha": "E40526E43079E58A699BDDE60C3CF7C46ECCFB884536BEC292C6AC614EA31A68", "dc_attempt_prefix": "pk_c1_paimp_c07l7_u010500_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PAIMP_C07L7_U010500"},
    'PK_C4_PA_C05A8_U008040_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PA_C05A8_U008040_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c05a8_u008040_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "AA58F39D853A83CD3B1E3E6BABEE48CE78C6E013C56DC9325BAD98DAD3853812", "pbs_sha": "EB74C23C57D93BFE526F6E37A09B1C3E4ED7AB749AF8305FC7583B5652974A9E", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PA_C05A8_U008040_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PA_C05A8_U008040_EQ_DC-0001", "dc_job": "PK_C4_PA_C05A8_U008040_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c05a8_u008040_entryq_dc", "dc_manifest_sha": "CE826B63E2C060440EA1A73839B2FDD52FE52E8BF9E48E448EC07C641FEA4ED3", "dc_attempt_prefix": "pk_c4_pa_c05a8_u008040_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PA_C05A8_U008040"},
    'PK_C2_PAIMP_C13L5_U008604_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C13L5_U008604_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c13l5_u008604_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "EC714AA8014FF3912B6AC806BC7D6858FEEE6F53825D7EF46F3E3761C278D1C1", "pbs_sha": "DA39FD35560CB0BBD0485AE72ED321D26A5F6D3CBCA56EF8143153C91E58E597", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C13L5_U008604_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C13L5_U008604_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C13L5_U008604_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c13l5_u008604_entryq_dc", "dc_manifest_sha": "04D1C517FF0A5E4ECAC18D21BE3716137619778F8504D198B8FF72FA14F6BE63", "dc_attempt_prefix": "pk_c2_paimp_c13l5_u008604_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C13L5_U008604"},
    'PK_C1_PAIMP_C06L5_U009500_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PAIMP_C06L5_U009500_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c06l5_u009500_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "389508FB3351DB1FAA1C5AC7C259AF3057EA0C60B6C6E58EEDFD68822F9B4460", "pbs_sha": "89081B2A99E2C69808942626DD17F021DD760DAB00F0324697EBB23AD2C029EF", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PAIMP_C06L5_U009500_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PAIMP_C06L5_U009500_EQ_DC-0001", "dc_job": "PK_C1_PAIMP_C06L5_U009500_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c06l5_u009500_entryq_dc", "dc_manifest_sha": "994045E72B848A131DE0327F69EFAC2D918882BD4A3982A0CA92D5EF961F510B", "dc_attempt_prefix": "pk_c1_paimp_c06l5_u009500_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PAIMP_C06L5_U009500"},
    'PK_C1_PA_C06L5_U008663_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C06L5_U008663_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c06l5_u008663_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "028241F21FFB27F511516478C5C50EF339866F5127D01E510C1FEA29D1EEA92F", "pbs_sha": "379FD47BC78A918D51D34DED25F5257464769A6CD4F8C5F8E0B000BB38A0CA65", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C06L5_U008663_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C06L5_U008663_EQ_DC-0001", "dc_job": "PK_C1_PA_C06L5_U008663_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c06l5_u008663_entryq_dc", "dc_manifest_sha": "A933BD2E200B988FE7DEB0248F95C7F5C3AE89D6FFDCD05E5450DB25F48BBBFC", "dc_attempt_prefix": "pk_c1_pa_c06l5_u008663_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C06L5_U008663"},
    'PK_C4_PAIMP_C05_U007290_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PAIMP_C05_U007290_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c05_u007290_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "4A29CE8D2CC3C3E78E3890E595480E69608CD93D273425BF56774DEF748C2E19", "pbs_sha": "D933F41B390107DA3AB4E39682D0276470C41AE74377BFEA8F7A56E589B57399", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PAIMP_C05_U007290_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PAIMP_C05_U007290_EQ_DC-0001", "dc_job": "PK_C4_PAIMP_C05_U007290_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c05_u007290_entryq_dc", "dc_manifest_sha": "20B67B22BB72495F3E4A05DD6370151222B9E81A538A9A83CD360A1E4C16763B", "dc_attempt_prefix": "pk_c4_paimp_c05_u007290_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PAIMP_C05_U007290"},
    'PK_C2_PAIMP_C12_U008104_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C12_U008104_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c12_u008104_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "FDBF90E58A834A9C3E7F52666E9D88A53F352F734049110E66AC54296833C5A6", "pbs_sha": "2E288B20232291A529F5DB5BD252413905A5407711DED7A614B53CE38A28E49D", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C12_U008104_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C12_U008104_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C12_U008104_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c12_u008104_entryq_dc", "dc_manifest_sha": "765BF545B370E8FA25656281021436C616A21B49A8F3F8B71963DF13DF7E398E", "dc_attempt_prefix": "pk_c2_paimp_c12_u008104_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C12_U008104"},
    'PK_C4_PA_C04_U006790_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PA_C04_U006790_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c04_u006790_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "0B8AA060732B4A3E90DFDC35568152B12BF34D157D77545342F68930A3C74487", "pbs_sha": "8BC30D70008B97719B1C90AF3090F9560AAA4F36A0AA7318F0B61D948CE18A46", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PA_C04_U006790_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PA_C04_U006790_EQ_DC-0001", "dc_job": "PK_C4_PA_C04_U006790_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c04_u006790_entryq_dc", "dc_manifest_sha": "54D05E535A0C98E66AAA6E4B0F30BA71C85FB16ACBDFF754D755B73503D83F70", "dc_attempt_prefix": "pk_c4_pa_c04_u006790_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PA_C04_U006790"},
    'PK_C1_PA_C05_U007663_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C05_U007663_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c05_u007663_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "DA0F637C4AB86B82DB8CB6BB53165CBAFF5061E3DD7BF32CBB5970FE5B366EF5", "pbs_sha": "563C114BFBC99E00AE9FFC93E53AE6A4547C1760F793DF8C323CC533D2B3E4EE", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C05_U007663_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C05_U007663_EQ_DC-0001", "dc_job": "PK_C1_PA_C05_U007663_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c05_u007663_entryq_dc", "dc_manifest_sha": "870CFD5B51A442D5410E236146005CDA4BED52927D231D904F48A2B8031CA303", "dc_attempt_prefix": "pk_c1_pa_c05_u007663_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C05_U007663"},
    'PK_C1_PAIMP_C05_U008091_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PAIMP_C05_U008091_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c05_u008091_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "497A27F3DD5D3C2DC70620A923EF327C8F0F6CB53693B83E4555A802A0708390", "pbs_sha": "CF3D391B659F017B82A323CB0E8CA1D44F46541CAD051766F4A76D35B3944483", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PAIMP_C05_U008091_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PAIMP_C05_U008091_EQ_DC-0001", "dc_job": "PK_C1_PAIMP_C05_U008091_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c05_u008091_entryq_dc", "dc_manifest_sha": "94172EB8A7ACB5E0B15DE594B8F2F60472FCA37D510768C85D89F48BF40FE6EA", "dc_attempt_prefix": "pk_c1_paimp_c05_u008091_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PAIMP_C05_U008091"},
    'PK_C4_PAIMP_C04_U007040_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PAIMP_C04_U007040_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c04_u007040_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "A2FDF01131D08924433D5C76E4280D3A5AB5FC898ABD0848FACB06A7582AFD73", "pbs_sha": "21F0656BD37617157C0C89A5955A248429351BCB189D9391597ACB30911F4B9B", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PAIMP_C04_U007040_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PAIMP_C04_U007040_EQ_DC-0001", "dc_job": "PK_C4_PAIMP_C04_U007040_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c04_u007040_entryq_dc", "dc_manifest_sha": "A1FD5A2CCE3D79B1534AB59D338C1125E766B436F28CBD3188A697D5FC6155FE", "dc_attempt_prefix": "pk_c4_paimp_c04_u007040_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PAIMP_C04_U007040"},
    'PK_C2_PAIMP_C11_U007604_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C11_U007604_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c11_u007604_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "30D6067CDD4F508A3C2E7AD50FC2A3C25AB64D67BF2C0623E39482AAC2FBD6C5", "pbs_sha": "C7F56D0EACF896D4CA53254E4EF3A5DC7EEE4F60AE505FD670FBF22223A31EC2", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C11_U007604_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C11_U007604_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C11_U007604_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c11_u007604_entryq_dc", "dc_manifest_sha": "1EED1F570D9451E21A097B5750F46FA4C636DF4B5436929F5E6F934B4EC6D605", "dc_attempt_prefix": "pk_c2_paimp_c11_u007604_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C11_U007604"},
    'PK_C1_PAIMP_C04_U007566_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PAIMP_C04_U007566_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c04_u007566_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "E7A55C2037656A7554F497156D8F78BF07BC6AE8E6DD8E8D5A897D39231F7F02", "pbs_sha": "B1BEC5A97866F23CBFB1B5658EB5BBAB0AB231198274DB264B20529008183A99", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PAIMP_C04_U007566_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PAIMP_C04_U007566_EQ_DC-0001", "dc_job": "PK_C1_PAIMP_C04_U007566_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c04_u007566_entryq_dc", "dc_manifest_sha": "3BCB6169773A526D244D217E672E34EEB802B907F46256BBF141AA84E9DFA70C", "dc_attempt_prefix": "pk_c1_paimp_c04_u007566_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PAIMP_C04_U007566"},
    'PK_C1_PA_C04_U007375_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C04_U007375_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c04_u007375_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "8864BC2302F232F423E6810961A905F4F9DCB7B51A9CB0D72A5B5FCE5343C5A8", "pbs_sha": "571912A4BA383D52D725507D2BA2FACE5B4C0D9CB2AE2B13BB0E9FC08CA8E827", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C04_U007375_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C04_U007375_EQ_DC-0001", "dc_job": "PK_C1_PA_C04_U007375_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c04_u007375_entryq_dc", "dc_manifest_sha": "D8ACBE1029402CF3894116E4AE2F1CEDAD84CD867467FBA0380D8051BCAD84B8", "dc_attempt_prefix": "pk_c1_pa_c04_u007375_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C04_U007375"},
    'PK_C4_PAIMP_C03_U006790_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PAIMP_C03_U006790_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c03_u006790_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "DC929CD7BB2E15D72B0EAD8303FFFC709DCA70EB4ADA7EE32E118F2507D296CC", "pbs_sha": "2E25388E06D72C059697DBB985644FEFDF0862B7F8B28DA77040BF19601FF1F5", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PAIMP_C03_U006790_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PAIMP_C03_U006790_EQ_DC-0001", "dc_job": "PK_C4_PAIMP_C03_U006790_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c03_u006790_entryq_dc", "dc_manifest_sha": "7EEF6D3EFB9AEAC17E0A226EEF234C5B91370140FAEDEF8E3AAFCFDAEB3049D1", "dc_attempt_prefix": "pk_c4_paimp_c03_u006790_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PAIMP_C03_U006790"},
    'PK_C2_PAIMP_C10_U007104_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C10_U007104_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c10_u007104_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "7E2A4DB6A4A2FE97E64390870B2C5A98D3DBBD7810F6A39452964E8A2D685C9A", "pbs_sha": "15C29A1EDFF4F22E647239383B98E9FBF21C5424EC2468F13E8A20859457B157", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C10_U007104_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C10_U007104_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C10_U007104_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c10_u007104_entryq_dc", "dc_manifest_sha": "49ED1EDE978167D5D93B5A26A42A7B76E6CC48AD47FD235C033B706929778415", "dc_attempt_prefix": "pk_c2_paimp_c10_u007104_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C10_U007104"},
    'PK_C4_PA_C03R1_U006540_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PA_C03R1_U006540_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c03r1_u006540_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "58808EE8D466965C48E96030E33E9F531DFC431A54CF3FE4FF79979F95FD306F", "pbs_sha": "B40DC602DBE52F2473185321AC085103CC9A2154CB2415218DAD8801512DCCDC", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PA_C03R1_U006540_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PA_C03R1_U006540_EQ_DC-0001", "dc_job": "PK_C4_PA_C03R1_U006540_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c03r1_u006540_entryq_dc", "dc_manifest_sha": "44F9821BBFF55ED1756F60F1B8CDB05F20C95B442CBA2385395AA49ACED2287E", "dc_attempt_prefix": "pk_c4_pa_c03r1_u006540_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PA_C03R1_U006540"},
    'PK_C4_PA_C03_U006790_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PA_C03_U006790_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c03_u006790_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "22AE1CCA47172BC6EC2E573ADAD5E7A66663C10D65BEDF2F32E5724050755E22", "pbs_sha": "9380ECFD62EE7544B1D38F23B623F3B27CB43B61CF47A64BC0E7515F5BAFAE19", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PA_C03_U006790_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PA_C03_U006790_EQ_DC-0001", "dc_job": "PK_C4_PA_C03_U006790_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c03_u006790_entryq_dc", "dc_manifest_sha": "660A46CE8B84AC3E55CD3CBDB98E5B2CD99DB80E9967DB1C1DE857F3298FE1C5", "dc_attempt_prefix": "pk_c4_pa_c03_u006790_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PA_C03_U006790"},
    'PK_C2_PAIMP_C09_U006604_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C09_U006604_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c09_u006604_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "3395527A36DD8B71EE55CF91D67547459641A2CDABED2667501FCE6DFB97CD09", "pbs_sha": "58BBBC922A49EFEA338646A961D824517ECA28A84911EA4571F8AD620C2A1634", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C09_U006604_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C09_U006604_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C09_U006604_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c09_u006604_entryq_dc", "dc_manifest_sha": "861E40DB0246C257A1EE042F899712AE240F36219BAE80DFF640515271787080", "dc_attempt_prefix": "pk_c2_paimp_c09_u006604_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C09_U006604"},
    'PK_C2_PAIMP_C08_U006387_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C08_U006387_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c08_u006387_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "69FF2C7A73CB433F40C7794EC709872281D0C27A013A8197CEF9A65AB87D53DB", "pbs_sha": "CA1D0503B725FE5FFCBA1B7EC082A61B3CAE254ED67A57D739EF7EE0F0D87635", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C08_U006387_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C08_U006387_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C08_U006387_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c08_u006387_entryq_dc", "dc_manifest_sha": "AE53D8194F1095650917108531F9AFA7875E27F94A4EBF415B189BE588936E2A", "dc_attempt_prefix": "pk_c2_paimp_c08_u006387_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C08_U006387"},
    'PK_C4_PAIMP_C02_U006290_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PAIMP_C02_U006290_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c02_u006290_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "16DB3CCE104F2734BC628F89F76A1FC0BA5F69D4463671D63C9181BE38ADE6F5", "pbs_sha": "9E5680E54A559DE0C9E0E088722C4CCB768D29EA293B93C6D3F61C18AC8161C7", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PAIMP_C02_U006290_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PAIMP_C02_U006290_EQ_DC-0001", "dc_job": "PK_C4_PAIMP_C02_U006290_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c02_u006290_entryq_dc", "dc_manifest_sha": "7FE14E0425C968EF568E8F8D9B60E9E600A0A6AE4D61E7134EFC1C27B942934B", "dc_attempt_prefix": "pk_c4_paimp_c02_u006290_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PAIMP_C02_U006290"},
    'PK_C4_PA_C02_U006290_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PA_C02_U006290_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c02_u006290_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "D10D3032C6395EDF3C95C61BE32360A26A05B2A2BD84019470BA77AC2066CFD8", "pbs_sha": "EAA2128AC96A2421D571BA9831F5579F728B5540B9FC7B1DB84542D832C97029", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PA_C02_U006290_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PA_C02_U006290_EQ_DC-0001", "dc_job": "PK_C4_PA_C02_U006290_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c02_u006290_entryq_dc", "dc_manifest_sha": "7A9C09609227C404752090D6870E628DF3EBA0CEA47BCA205140F7AEEBA62971", "dc_attempt_prefix": "pk_c4_pa_c02_u006290_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PA_C02_U006290"},
    'PK_C2_PAIMP_C07_U006187_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C07_U006187_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c07_u006187_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "66177D7A348091ECF12395B35DF40D0D541A99885F5C0FD76504F9A1E5C6DABA", "pbs_sha": "99692E6592806404DDAF8C1C0D7A9ADF42A86A3DA27080D2299AD9D1BB18B1DF", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C07_U006187_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C07_U006187_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C07_U006187_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c07_u006187_entryq_dc", "dc_manifest_sha": "9E3E7F7E399DF526BFEB3C2DB9CE52CD332C92A771FC950E5F76F2BD5AA0E7AE", "dc_attempt_prefix": "pk_c2_paimp_c07_u006187_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C07_U006187"},
    'PK_C1_PA_C03_U007175_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C03_U007175_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c03_u007175_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "29A07358697E7E9807669802A92CE3ADD0515DA19F88026C51B8EC4F8B9FC78A", "pbs_sha": "22CA7F26D21595611284591FB5B516C391A1BFF0A462022E82D98AE71D5A395E", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C03_U007175_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C03_U007175_EQ_DC-0001", "dc_job": "PK_C1_PA_C03_U007175_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c03_u007175_entryq_dc", "dc_manifest_sha": "FADF139D67EA1277ABD348CB78D115C93FEE30117CA9B6467540DF9A78300C0D", "dc_attempt_prefix": "pk_c1_pa_c03_u007175_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C03_U007175"},
    'PK_C2_PAIMP_C06_U006059_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C06_U006059_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c06_u006059_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "97BFAA248E60AFEADEDD471F4455709E023AEF74808DC3B0A4A1FE996EE969C0", "pbs_sha": "0B1035ACF49866650D60BEBBFFCC7DA104AEDDCE4BA3031A335F5F95DD5347E5", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C06_U006059_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C06_U006059_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C06_U006059_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c06_u006059_entryq_dc", "dc_manifest_sha": "01C3625E12F483097CBA1EC63241F135FDCD68EA4D850159631DADC3AA892654", "dc_attempt_prefix": "pk_c2_paimp_c06_u006059_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C06_U006059"},
    'PK_C1_PAIMP_C03_U007266_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PAIMP_C03_U007266_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c03_u007266_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "D1C94E9A87E9D038694D8286FE7D866CFE3581F015FA312347E87C0E45EDA8E7", "pbs_sha": "6266F08FD719292F97FC730A70936B1924DE68DC498810CB4C6FACF6B5822F74", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PAIMP_C03_U007266_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PAIMP_C03_U007266_EQ_DC-0001", "dc_job": "PK_C1_PAIMP_C03_U007266_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c03_u007266_entryq_dc", "dc_manifest_sha": "111155B641F2F101A4338121B1D071F454B5F01B1FFAD7EBDD9835553048F9C0", "dc_attempt_prefix": "pk_c1_paimp_c03_u007266_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PAIMP_C03_U007266"},
    'PK_C4_PAIMP_C01_U005790_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PAIMP_C01_U005790_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c01_u005790_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "8565F84B17BB3CC5F78DB6886A12FE8D5788B0A395054F0C4A6EC24BFD4D3891", "pbs_sha": "204957D21707880A06B851012D88F9799B7B11CD1AB671F16A2CB792B97305C5", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PAIMP_C01_U005790_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PAIMP_C01_U005790_EQ_DC-0001", "dc_job": "PK_C4_PAIMP_C01_U005790_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c01_u005790_entryq_dc", "dc_manifest_sha": "3C950C48D70ED0C60E2D2A5524BC4709830CAED771FC0B613D578D4B859510B6", "dc_attempt_prefix": "pk_c4_paimp_c01_u005790_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PAIMP_C01_U005790"},
    'PK_C4_PA_C01_U005790_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PA_C01_U005790_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c01_u005790_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "CF642BB255A6AB25685EB0E61399F06DB17C199557AF12F25746E56A477FFC6C", "pbs_sha": "F1738D674BE9D24F492CED3BDAFDF61FD54D9AE205E0E483C981B279611C8DB9", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PA_C01_U005790_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PA_C01_U005790_EQ_DC-0001", "dc_job": "PK_C4_PA_C01_U005790_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c01_u005790_entryq_dc", "dc_manifest_sha": "92D02AD833E5E58F901ABC9E751E1D3419660CBB035D54C9B3BA7DC7418E424E", "dc_attempt_prefix": "pk_c4_pa_c01_u005790_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PA_C01_U005790"},
    'PK_C2_PAIMP_C05_U005915_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C05_U005915_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c05_u005915_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "81EB93BC4C058CEFA9934D3FBEF4D0C8F6F4EE84023C2A23F3BE327F237E70F3", "pbs_sha": "C5900D83A6C220442511519390E5CA2A4DD198A29DD7FB39122562278E8F8BF6", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C05_U005915_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C05_U005915_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C05_U005915_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c05_u005915_entryq_dc", "dc_manifest_sha": "03DC96E1C196FFF2B058D6F493CD254AF6D20D57A4159A48CA940F311AF477CD", "dc_attempt_prefix": "pk_c2_paimp_c05_u005915_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C05_U005915"},
    'PK_C1_PA_C02_U006720_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C02_U006720_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c02_u006720_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "21E9C696492F5509D26261C1C83A0658848B0448DFABA261020BAD0DBAFA0595", "pbs_sha": "8C2D2E6C82482679B44093C36B3382CD0B384F0E47120F0E0906C2FA08F492A9", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C02_U006720_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C02_U006720_EQ_DC-0001", "dc_job": "PK_C1_PA_C02_U006720_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c02_u006720_entryq_dc", "dc_manifest_sha": "25D790847B00860197A66849596902702E4E7B984F5388B9A604E7E6F3262D2C", "dc_attempt_prefix": "pk_c1_pa_c02_u006720_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C02_U006720"},
    'PK_C2_PAIMP_C04_U005615_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C04_U005615_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c04_u005615_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "CDFC6B15594B5F0E38561FFD9C1591B06DABFF623AAB5773274FE104974A3515", "pbs_sha": "41EF53C7667D794778952B1F5C92352DCAB071D442C587A21522A983583A14E7", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C04_U005615_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C04_U005615_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C04_U005615_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c04_u005615_entryq_dc", "dc_manifest_sha": "C5B372580CBEC46828D6C947052480628BF6B64272DDF8DA24C6E66CD6E5ADA9", "dc_attempt_prefix": "pk_c2_paimp_c04_u005615_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C04_U005615"},
    'PK_C1_PAIMP_C02_U007074_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PAIMP_C02_U007074_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c02_u007074_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "B9301AA2270523B58085A304293777F20F6E0F3AC117B732A00220253A017875", "pbs_sha": "B314D0B9CABBD700659315EE92905B40A7F0E8E6426E5B8F8012EFCE8389A0F9", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PAIMP_C02_U007074_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PAIMP_C02_U007074_EQ_DC-0001", "dc_job": "PK_C1_PAIMP_C02_U007074_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c02_u007074_entryq_dc", "dc_manifest_sha": "E077F4AD63BC9690E34A96FEEAE727F2D1D6BFE0937E803E2CCE189FD0A89D77", "dc_attempt_prefix": "pk_c1_paimp_c02_u007074_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PAIMP_C02_U007074"},
    'PK_C2_PAIMP_C03_U005115_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C03_U005115_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c03_u005115_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "5EC73F696B132762D6888B09B1E23CCEB31DF174AE2903A3DD72A84B2D7E83F9", "pbs_sha": "F03BCB90294C54F150557FFDF40EF7555538A3989C94D8C7E2CB4E5C4BE1F62F", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C03_U005115_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C03_U005115_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C03_U005115_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c03_u005115_entryq_dc", "dc_manifest_sha": "64AB64BF1FE73557F09843B3778F4B12DA933E8CBDE7D8FAD9FD43D7F18E2815", "dc_attempt_prefix": "pk_c2_paimp_c03_u005115_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C03_U005115"},
    'PK_C2_PAIMP_C02_U004715_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C02_U004715_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c02_u004715_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "965DC8916B89D81A27DB8458BA5C8A4C82A631D281299CFA9CFF84785F8F6823", "pbs_sha": "3F136E9E7B7437755CCC38B54C7BD9EF6C646F42C4B9B4BBD6F561E318902E04", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C02_U004715_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C02_U004715_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C02_U004715_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c02_u004715_entryq_dc", "dc_manifest_sha": "EBA5F2AB881593BC2FFDCE3EC8C8B26CF1FF9B1A90E00DBAE10BF2A856AAAC7F", "dc_attempt_prefix": "pk_c2_paimp_c02_u004715_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C02_U004715"},
    'PK_C1_PA_C01R2_U006391_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C01R2_U006391_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c01r2_u006391_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "31950C5ABC71A632FD232BC47E2F5B1EE82C3C4A6D90D59842E43D8E917BEA87", "pbs_sha": "15482F51FDAA9200ECA2529F408DB815304B0306559A05F4CCA8A9D6D9BD95A0", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C01R2_U006391_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C01R2_U006391_EQ_DC-0001", "dc_job": "PK_C1_PA_C01R2_U006391_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c01r2_u006391_entryq_dc", "dc_manifest_sha": "977AC44782F61AD493B050C2C6BE1F96CE1574028B911F5B8BBA74D4C7A0B0FA", "dc_attempt_prefix": "pk_c1_pa_c01r2_u006391_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C01R2_U006391"},
    'PK_C2_PAIMP_C01_U004515_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C01_U004515_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c01_u004515_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "9CF5525326AF034232B6C123D722EB7C9F194D8C479CCD186A33FDD2BD9986E1", "pbs_sha": "1BEC557A0D94E1BA6E74550C7BAB02D58CB2EAAEA393DBFDB0B827AB98BB0CE1", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C01_U004515_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C01_U004515_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C01_U004515_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c01_u004515_entryq_dc", "dc_manifest_sha": "D4806F5049B93DCE0A955D82F6DFF84350FFB24CD0307847D1F2E1714F0DBE03", "dc_attempt_prefix": "pk_c2_paimp_c01_u004515_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C01_U004515"},
    'PK_C1_PAIMP_C01_U006891_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PAIMP_C01_U006891_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c01_u006891_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "7FB029D5255C4C7C8A02F5E8BA632481266F8852EC48C88334D3900AF9EA3DAE", "pbs_sha": "9578AF0E6D9DE19ADD3A35AD60B371DC1E257746386624A5864A8E00CFA157D0", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PAIMP_C01_U006891_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PAIMP_C01_U006891_EQ_DC-0001", "dc_job": "PK_C1_PAIMP_C01_U006891_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c01_u006891_entryq_dc", "dc_manifest_sha": "04FD5B98DDCE6C29EDE0430816C52038E34A2C4BBC34E0A031E53226B35C9378", "dc_attempt_prefix": "pk_c1_paimp_c01_u006891_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PAIMP_C01_U006891"},
    'PK_C1_PA_C01_U006891_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C01_U006891_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c01_u006891_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "38C22369F3F829916963D5E150B93FD02E57339A41E561AEB6BFD7956D25DBC8", "pbs_sha": "629F2090ADC278ABB65D3718E976266C62F6AA43E966D3271FEE940984C84F11", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C01_U006891_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C01_U006891_EQ_DC-0001", "dc_job": "PK_C1_PA_C01_U006891_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c01_u006891_entryq_dc", "dc_manifest_sha": "CFCB82BADEE7DB04C118468F0A679F990110583A6E4F5FA9198B112C16AFC902", "dc_attempt_prefix": "pk_c1_pa_c01_u006891_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C01_U006891"},
    'PK_C1_PA_D0R2_V8H05_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_D0R2_V8H05_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_p0_case1_pa_d0r2_v8h05_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "BEF5B1D32FFB1C02C22C22E4F980F699FB5034F253CF3D48AD8FB9C82A811789", "pbs_sha": "6AC872260CAAC14B72FC4843F953304F285EC9C35AFDDB14C841CF7501CF0F80", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C1_PA_D0R2_V8H05_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_D0R2_V8H05_EQ_DC-0001", "dc_job": "PK_C1_PA_D0R2_V8H05_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_p0_case1_pa_d0r2_v8h05_entryq_dc", "dc_manifest_sha": "13AEE61FC9095CFB748CF3CA890D2405E3F407DE7BBB044DFB08E1E4F841B784", "dc_attempt_prefix": "pk_c1_pa_d0r2_v8h05_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_D0R2_V8H05"},
    'PK_C4_PA_D0_HOLES2L0_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PA_D0_HOLES2L0_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_p2_case4_pa_d0_holes2l0_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "404D25B280D1E291DB8AE7F45C9D599D1E8DDB68D7524FE925A77B4D114653AF", "pbs_sha": "89A5DDA5A70C8AF68F983F0548B1C5F4189FED74C1F8ED0E9BB7EFB8FCA52915", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PA_D0_HOLES2L0_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PA_D0_HOLES2L0_EQ_DC-0001", "dc_job": "PK_C4_PA_D0_HOLES2L0_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_p2_case4_pa_d0_holes2l0_entryq_dc", "dc_manifest_sha": "E953E23D4FD851A02520E993FD150EA2553F74205CB1EE648EEC7B6C62716CA3", "dc_attempt_prefix": "pk_c4_pa_d0_holes2l0_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PA_D0_HOLES2L0"},
    'PK_C1_PA_D0_V8H05_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_D0_V8H05_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_p0_case1_pa_d0_v8h05_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "26C2D9CCD9E7936C03FDEC34ABB3E1A9C3187B347B1AC04C2369B2D09A1540FC", "pbs_sha": "3731E7692F5308CFD75AC1EE12D38428FFA7D79A112DA3D7E17A90486779AE31", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C1_PA_D0_V8H05_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_D0_V8H05_EQ_DC-0001", "dc_job": "PK_C1_PA_D0_V8H05_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_p0_case1_pa_d0_v8h05_entryq_dc", "dc_manifest_sha": "200FECB9379A56E2D394814ED12008999DD1F7B4EE61AE852ADF3A1D163DBF13", "dc_attempt_prefix": "pk_c1_pa_d0_v8h05_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_D0_V8H05"},
    'PK_C2_PA_C08R2_U006462_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C08R2_U006462_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c08r2_u006462_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "4D9AF551224FD3D4B76522AA69746C60953CAE5099D1BE7A1D1503BBB3595CF0", "pbs_sha": "3A586A52D773E2A985BFC78628E44AFA5C34AD336BBCD19A7EA26CA19E2DA58A", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C08R2_U006462_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C08R2_U006462_EQ_DC-0001", "dc_job": "PK_C2_PA_C08R2_U006462_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c08r2_u006462_entryq_dc", "dc_manifest_sha": "34746E394C830E897A15FF414F337CA45955A4FC7D210780C406D489A57A8E16", "dc_attempt_prefix": "pk_c2_pa_c08r2_u006462_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C08R2_U006462"},
    'PK_C2_PA_C07_U006242_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C07_U006242_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c07_u006242_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "DFE6DBA3322C4DB38B19C014E58E6968B80CA5C8BA42B477C370C7F735DA747D", "pbs_sha": "0544EEB89847B7136999A0CBF4E3F7C881999EB36745D03FD9F45189FB931F12", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C07_U006242_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C07_U006242_EQ_DC-0001", "dc_job": "PK_C2_PA_C07_U006242_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c07_u006242_entryq_dc", "dc_manifest_sha": "B339F144008FD40B6A04BD125C98BCD350C2EC4A791A2414361D979794537EC2", "dc_attempt_prefix": "pk_c2_pa_c07_u006242_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C07_U006242"},
    'PK_C2_PA_C08_U006462_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C08_U006462_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c08_u006462_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "CA42BD866D5C29A7E0F8C6C4FDE37B085CA43BF855268F07B8DEA21B991C5CF7", "pbs_sha": "542F413B240F715E4397A7934F53BFA4A58B7512DE91B7537057ABC46E6271E5", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C08_U006462_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C08_U006462_EQ_DC-0001", "dc_job": "PK_C2_PA_C08_U006462_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c08_u006462_entryq_dc", "dc_manifest_sha": "AC8C47A3FEE569647EE4FCEA2B484CD925E8EA664FF74A26C3138E501EBA168F", "dc_attempt_prefix": "pk_c2_pa_c08_u006462_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C08_U006462"},
    'PK_C2_PA_C08R2_U006462_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C08R2_U006462_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c08r2_u006462_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "4D9AF551224FD3D4B76522AA69746C60953CAE5099D1BE7A1D1503BBB3595CF0", "pbs_sha": "3A586A52D773E2A985BFC78628E44AFA5C34AD336BBCD19A7EA26CA19E2DA58A", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C08R2_U006462_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C08R2_U006462_EQ_DC-0001", "dc_job": "PK_C2_PA_C08R2_U006462_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c08r2_u006462_entryq_dc", "dc_manifest_sha": "34746E394C830E897A15FF414F337CA45955A4FC7D210780C406D489A57A8E16", "dc_attempt_prefix": "pk_c2_pa_c08r2_u006462_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C08R2_U006462"},
    'PK_C2_PA_C09_U006632_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C09_U006632_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c09_u006632_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "BA194021C2BD4D6F7190868BC024EF56F69FECEEB3B09790D35BF4734B3CBE82", "pbs_sha": "D4A4B32016C5069D4003700F4C8EB348F8705912AB9586C01BC89A419F8266F4", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C09_U006632_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C09_U006632_EQ_DC-0001", "dc_job": "PK_C2_PA_C09_U006632_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c09_u006632_entryq_dc", "dc_manifest_sha": "BA365A09B365B334B7010F7041036ECBE89A41F0B2D6A3BD66D3F61607921907", "dc_attempt_prefix": "pk_c2_pa_c09_u006632_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C09_U006632"},
    'PK_C2_PA_C10_U007132_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C10_U007132_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c10_u007132_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "C69DCEAB5C83E35180C0571A796066815401DD17A2A7D5CE09BB8A855522A7CD", "pbs_sha": "3D5798636CA48751F98898FBC50EAFB70E245294B8E6109231A6795F553F5697", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C2_PA_C10_U007132_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C10_U007132_EQ_DC-0001", "dc_job": "PK_C2_PA_C10_U007132_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c10_u007132_entryq_dc", "dc_manifest_sha": "CE8ED79A280E90531872AF044A255AC387D56E0661DE985D8343FF2741A5F228", "dc_attempt_prefix": "pk_c2_pa_c10_u007132_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C10_U007132"},
    'PK_C2_PA_C11_U009132_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C11_U009132_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c11_u009132_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "03553570B60716025366F7093571A5077F95D2C5D2B8122AAB534DF62A2A5974", "pbs_sha": "38C2348766D19630A4B53BD60C2CA663770FCB078E31ADD3A99DD3CB76945350", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C2_PA_C11_U009132_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C11_U009132_EQ_DC-0001", "dc_job": "PK_C2_PA_C11_U009132_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c11_u009132_entryq_dc", "dc_manifest_sha": "63E43C3D1E538CC69273D2C786A3709077104EA698E82D7B046201705A84E2A4", "dc_attempt_prefix": "pk_c2_pa_c11_u009132_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C11_U009132"},
    'PK_C2_PA_C12_U008832_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C12_U008832_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c12_u008832_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "CA9113DF246C8D71D185E40C71DB4ACF77D676F2DD6B1D96D8AF2730C156AB58", "pbs_sha": "200C4B5ABC55C92E11B8035977D016D6B8B8524F76B10F244097F8E717563AA6", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C2_PA_C12_U008832_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C12_U008832_EQ_DC-0001", "dc_job": "PK_C2_PA_C12_U008832_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c12_u008832_entryq_dc", "dc_manifest_sha": "C8DAA6C72FCE9491B6A74A708575E7ABCCEEEA5C815A16A249DC4739AA217EF7", "dc_attempt_prefix": "pk_c2_pa_c12_u008832_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C12_U008832"},
    'PK_C2_PA_C13_U008472_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C13_U008472_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c13_u008472_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "FEBC3CDE4763DD745ACAAA785E7E461B8E7941BDADAFD4ACB3A78F8B6A30F7C4", "pbs_sha": "9580C90535261D014753B1FC6CD3E39A9B3CD0722B658C405C81B2D333986D78", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C13_U008472_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C13_U008472_EQ_DC-0001", "dc_job": "PK_C2_PA_C13_U008472_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c13_u008472_entryq_dc", "dc_manifest_sha": "E6CC35B8CABFB63F9492658328B339F644C9AF277D17BAC11B728E544B6A04FF", "dc_attempt_prefix": "pk_c2_pa_c13_u008472_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C13_U008472"},
    'PK_C2_PA_C14_U008272_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C14_U008272_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c14_u008272_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "EF1CCA3408F771F20F23F14E022EDACD28C7A5527B5CC57A3CABB0AF189487F4", "pbs_sha": "D17BEE755F98FBC63AD67E7C75DC6E9CE61ACCEA255B0D64A6AA64570D8443B2", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C14_U008272_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C14_U008272_EQ_DC-0001", "dc_job": "PK_C2_PA_C14_U008272_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c14_u008272_entryq_dc", "dc_manifest_sha": "1923C26FA0B8E3B79693BA75E975E5AEAE263333C31599E3971C574D113A9734", "dc_attempt_prefix": "pk_c2_pa_c14_u008272_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C14_U008272"},
    'PK_C2_PA_C15_U008472_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C15_U008472_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c15_u008472_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "FEFA56DCC7B0FAF7F816488E5977D50D4033ECB1321CAA1929E2C4EAF9CCB02F", "pbs_sha": "55B047652C660AF34150B23E214C26A5D249E6040CF4642D9B092327305D4DDB", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C15_U008472_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C15_U008472_EQ_DC-0001", "dc_job": "PK_C2_PA_C15_U008472_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c15_u008472_entryq_dc", "dc_manifest_sha": "5E05FE6AA3C4E119A31CE53E622F1D62D0E33271CEDC96783B1B6E82178E1E56", "dc_attempt_prefix": "pk_c2_pa_c15_u008472_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C15_U008472"},
    'PK_C2_PA_C16_U008672_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PA_C16_U008672_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c16_u008672_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "D27C8973B569250BE7FB44F2404913ABCF0C339EF44BFBB2C29B64AF9B5A3E22", "pbs_sha": "17C029DEDD4D068F3826F41F0E9BACA9AA6FE362F012734288D38D90FD2A3FEA", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PA_C16_U008672_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PA_C16_U008672_EQ_DC-0001", "dc_job": "PK_C2_PA_C16_U008672_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_pa_c16_u008672_entryq_dc", "dc_manifest_sha": "04A1CDA8B7704F1D4920E54D57D08771025404F95F72E414E0F212033C5F020A", "dc_attempt_prefix": "pk_c2_pa_c16_u008672_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PA_C16_U008672"},
    'PK_C4_PA_D0_HOLES2L0_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PA_D0_HOLES2L0_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_p2_case4_pa_d0_holes2l0_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "404D25B280D1E291DB8AE7F45C9D599D1E8DDB68D7524FE925A77B4D114653AF", "pbs_sha": "89A5DDA5A70C8AF68F983F0548B1C5F4189FED74C1F8ED0E9BB7EFB8FCA52915", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PA_D0_HOLES2L0_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PA_D0_HOLES2L0_EQ_DC-0001", "dc_job": "PK_C4_PA_D0_HOLES2L0_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_p2_case4_pa_d0_holes2l0_entryq_dc", "dc_manifest_sha": "E953E23D4FD851A02520E993FD150EA2553F74205CB1EE648EEC7B6C62716CA3", "dc_attempt_prefix": "pk_c4_pa_d0_holes2l0_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PA_D0_HOLES2L0"},
    'PK_C1_PA_D0R2_V8H05_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_D0R2_V8H05_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_p0_case1_pa_d0r2_v8h05_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "BEF5B1D32FFB1C02C22C22E4F980F699FB5034F253CF3D48AD8FB9C82A811789", "pbs_sha": "6AC872260CAAC14B72FC4843F953304F285EC9C35AFDDB14C841CF7501CF0F80", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C1_PA_D0R2_V8H05_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_D0R2_V8H05_EQ_DC-0001", "dc_job": "PK_C1_PA_D0R2_V8H05_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_p0_case1_pa_d0r2_v8h05_entryq_dc", "dc_manifest_sha": "13AEE61FC9095CFB748CF3CA890D2405E3F407DE7BBB044DFB08E1E4F841B784", "dc_attempt_prefix": "pk_c1_pa_d0r2_v8h05_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_D0R2_V8H05"},
    'PK_C1_PA_C01_U006891_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C01_U006891_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c01_u006891_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "38C22369F3F829916963D5E150B93FD02E57339A41E561AEB6BFD7956D25DBC8", "pbs_sha": "629F2090ADC278ABB65D3718E976266C62F6AA43E966D3271FEE940984C84F11", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C01_U006891_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C01_U006891_EQ_DC-0001", "dc_job": "PK_C1_PA_C01_U006891_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c01_u006891_entryq_dc", "dc_manifest_sha": "CFCB82BADEE7DB04C118468F0A679F990110583A6E4F5FA9198B112C16AFC902", "dc_attempt_prefix": "pk_c1_pa_c01_u006891_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C01_U006891"},
    'PK_C2_PAIMP_C01_U004515_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C01_U004515_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c01_u004515_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "9CF5525326AF034232B6C123D722EB7C9F194D8C479CCD186A33FDD2BD9986E1", "pbs_sha": "1BEC557A0D94E1BA6E74550C7BAB02D58CB2EAAEA393DBFDB0B827AB98BB0CE1", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C01_U004515_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C01_U004515_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C01_U004515_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c01_u004515_entryq_dc", "dc_manifest_sha": "D4806F5049B93DCE0A955D82F6DFF84350FFB24CD0307847D1F2E1714F0DBE03", "dc_attempt_prefix": "pk_c2_paimp_c01_u004515_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C01_U004515"},
    'PK_C1_PAIMP_C01_U006891_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PAIMP_C01_U006891_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c01_u006891_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "7FB029D5255C4C7C8A02F5E8BA632481266F8852EC48C88334D3900AF9EA3DAE", "pbs_sha": "9578AF0E6D9DE19ADD3A35AD60B371DC1E257746386624A5864A8E00CFA157D0", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PAIMP_C01_U006891_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PAIMP_C01_U006891_EQ_DC-0001", "dc_job": "PK_C1_PAIMP_C01_U006891_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c01_u006891_entryq_dc", "dc_manifest_sha": "04FD5B98DDCE6C29EDE0430816C52038E34A2C4BBC34E0A031E53226B35C9378", "dc_attempt_prefix": "pk_c1_paimp_c01_u006891_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PAIMP_C01_U006891"},
    'PK_C1_PA_C01R2_U006391_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C01R2_U006391_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c01r2_u006391_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "31950C5ABC71A632FD232BC47E2F5B1EE82C3C4A6D90D59842E43D8E917BEA87", "pbs_sha": "15482F51FDAA9200ECA2529F408DB815304B0306559A05F4CCA8A9D6D9BD95A0", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C01R2_U006391_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C01R2_U006391_EQ_DC-0001", "dc_job": "PK_C1_PA_C01R2_U006391_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c01r2_u006391_entryq_dc", "dc_manifest_sha": "977AC44782F61AD493B050C2C6BE1F96CE1574028B911F5B8BBA74D4C7A0B0FA", "dc_attempt_prefix": "pk_c1_pa_c01r2_u006391_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C01R2_U006391"},
    'PK_C2_PAIMP_C02_U004715_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C02_U004715_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c02_u004715_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "965DC8916B89D81A27DB8458BA5C8A4C82A631D281299CFA9CFF84785F8F6823", "pbs_sha": "3F136E9E7B7437755CCC38B54C7BD9EF6C646F42C4B9B4BBD6F561E318902E04", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C02_U004715_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C02_U004715_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C02_U004715_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c02_u004715_entryq_dc", "dc_manifest_sha": "EBA5F2AB881593BC2FFDCE3EC8C8B26CF1FF9B1A90E00DBAE10BF2A856AAAC7F", "dc_attempt_prefix": "pk_c2_paimp_c02_u004715_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C02_U004715"},
    'PK_C2_PAIMP_C03_U005115_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C03_U005115_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c03_u005115_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "5EC73F696B132762D6888B09B1E23CCEB31DF174AE2903A3DD72A84B2D7E83F9", "pbs_sha": "F03BCB90294C54F150557FFDF40EF7555538A3989C94D8C7E2CB4E5C4BE1F62F", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C03_U005115_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C03_U005115_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C03_U005115_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c03_u005115_entryq_dc", "dc_manifest_sha": "64AB64BF1FE73557F09843B3778F4B12DA933E8CBDE7D8FAD9FD43D7F18E2815", "dc_attempt_prefix": "pk_c2_paimp_c03_u005115_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C03_U005115"},
    'PK_C2_PAIMP_C04_U005615_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C04_U005615_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c04_u005615_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "CDFC6B15594B5F0E38561FFD9C1591B06DABFF623AAB5773274FE104974A3515", "pbs_sha": "41EF53C7667D794778952B1F5C92352DCAB071D442C587A21522A983583A14E7", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C04_U005615_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C04_U005615_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C04_U005615_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c04_u005615_entryq_dc", "dc_manifest_sha": "C5B372580CBEC46828D6C947052480628BF6B64272DDF8DA24C6E66CD6E5ADA9", "dc_attempt_prefix": "pk_c2_paimp_c04_u005615_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C04_U005615"},
    'PK_C1_PAIMP_C02_U007074_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PAIMP_C02_U007074_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c02_u007074_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "B9301AA2270523B58085A304293777F20F6E0F3AC117B732A00220253A017875", "pbs_sha": "B314D0B9CABBD700659315EE92905B40A7F0E8E6426E5B8F8012EFCE8389A0F9", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PAIMP_C02_U007074_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PAIMP_C02_U007074_EQ_DC-0001", "dc_job": "PK_C1_PAIMP_C02_U007074_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c02_u007074_entryq_dc", "dc_manifest_sha": "E077F4AD63BC9690E34A96FEEAE727F2D1D6BFE0937E803E2CCE189FD0A89D77", "dc_attempt_prefix": "pk_c1_paimp_c02_u007074_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PAIMP_C02_U007074"},
    'PK_C1_PA_C02_U006720_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C02_U006720_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c02_u006720_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "21E9C696492F5509D26261C1C83A0658848B0448DFABA261020BAD0DBAFA0595", "pbs_sha": "8C2D2E6C82482679B44093C36B3382CD0B384F0E47120F0E0906C2FA08F492A9", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C02_U006720_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C02_U006720_EQ_DC-0001", "dc_job": "PK_C1_PA_C02_U006720_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c02_u006720_entryq_dc", "dc_manifest_sha": "25D790847B00860197A66849596902702E4E7B984F5388B9A604E7E6F3262D2C", "dc_attempt_prefix": "pk_c1_pa_c02_u006720_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C02_U006720"},
    'PK_C2_PAIMP_C05_U005915_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C05_U005915_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c05_u005915_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "81EB93BC4C058CEFA9934D3FBEF4D0C8F6F4EE84023C2A23F3BE327F237E70F3", "pbs_sha": "C5900D83A6C220442511519390E5CA2A4DD198A29DD7FB39122562278E8F8BF6", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C05_U005915_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C05_U005915_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C05_U005915_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c05_u005915_entryq_dc", "dc_manifest_sha": "03DC96E1C196FFF2B058D6F493CD254AF6D20D57A4159A48CA940F311AF477CD", "dc_attempt_prefix": "pk_c2_paimp_c05_u005915_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C05_U005915"},
    'PK_C4_PAIMP_C01_U005790_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PAIMP_C01_U005790_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c01_u005790_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "8565F84B17BB3CC5F78DB6886A12FE8D5788B0A395054F0C4A6EC24BFD4D3891", "pbs_sha": "204957D21707880A06B851012D88F9799B7B11CD1AB671F16A2CB792B97305C5", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PAIMP_C01_U005790_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PAIMP_C01_U005790_EQ_DC-0001", "dc_job": "PK_C4_PAIMP_C01_U005790_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c01_u005790_entryq_dc", "dc_manifest_sha": "3C950C48D70ED0C60E2D2A5524BC4709830CAED771FC0B613D578D4B859510B6", "dc_attempt_prefix": "pk_c4_paimp_c01_u005790_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PAIMP_C01_U005790"},
    'PK_C4_PA_C01_U005790_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PA_C01_U005790_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c01_u005790_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "CF642BB255A6AB25685EB0E61399F06DB17C199557AF12F25746E56A477FFC6C", "pbs_sha": "F1738D674BE9D24F492CED3BDAFDF61FD54D9AE205E0E483C981B279611C8DB9", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PA_C01_U005790_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PA_C01_U005790_EQ_DC-0001", "dc_job": "PK_C4_PA_C01_U005790_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c01_u005790_entryq_dc", "dc_manifest_sha": "92D02AD833E5E58F901ABC9E751E1D3419660CBB035D54C9B3BA7DC7418E424E", "dc_attempt_prefix": "pk_c4_pa_c01_u005790_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PA_C01_U005790"},
    'PK_C1_PAIMP_C03_U007266_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PAIMP_C03_U007266_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c03_u007266_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "D1C94E9A87E9D038694D8286FE7D866CFE3581F015FA312347E87C0E45EDA8E7", "pbs_sha": "6266F08FD719292F97FC730A70936B1924DE68DC498810CB4C6FACF6B5822F74", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PAIMP_C03_U007266_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PAIMP_C03_U007266_EQ_DC-0001", "dc_job": "PK_C1_PAIMP_C03_U007266_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c03_u007266_entryq_dc", "dc_manifest_sha": "111155B641F2F101A4338121B1D071F454B5F01B1FFAD7EBDD9835553048F9C0", "dc_attempt_prefix": "pk_c1_paimp_c03_u007266_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PAIMP_C03_U007266"},
    'PK_C2_PAIMP_C06_U006059_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C06_U006059_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c06_u006059_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "97BFAA248E60AFEADEDD471F4455709E023AEF74808DC3B0A4A1FE996EE969C0", "pbs_sha": "0B1035ACF49866650D60BEBBFFCC7DA104AEDDCE4BA3031A335F5F95DD5347E5", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C06_U006059_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C06_U006059_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C06_U006059_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c06_u006059_entryq_dc", "dc_manifest_sha": "01C3625E12F483097CBA1EC63241F135FDCD68EA4D850159631DADC3AA892654", "dc_attempt_prefix": "pk_c2_paimp_c06_u006059_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C06_U006059"},
    'PK_C1_PA_C03_U007175_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C03_U007175_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c03_u007175_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "29A07358697E7E9807669802A92CE3ADD0515DA19F88026C51B8EC4F8B9FC78A", "pbs_sha": "22CA7F26D21595611284591FB5B516C391A1BFF0A462022E82D98AE71D5A395E", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C03_U007175_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C03_U007175_EQ_DC-0001", "dc_job": "PK_C1_PA_C03_U007175_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c03_u007175_entryq_dc", "dc_manifest_sha": "FADF139D67EA1277ABD348CB78D115C93FEE30117CA9B6467540DF9A78300C0D", "dc_attempt_prefix": "pk_c1_pa_c03_u007175_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C03_U007175"},
    'PK_C2_PAIMP_C07_U006187_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C07_U006187_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c07_u006187_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "66177D7A348091ECF12395B35DF40D0D541A99885F5C0FD76504F9A1E5C6DABA", "pbs_sha": "99692E6592806404DDAF8C1C0D7A9ADF42A86A3DA27080D2299AD9D1BB18B1DF", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C07_U006187_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C07_U006187_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C07_U006187_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c07_u006187_entryq_dc", "dc_manifest_sha": "9E3E7F7E399DF526BFEB3C2DB9CE52CD332C92A771FC950E5F76F2BD5AA0E7AE", "dc_attempt_prefix": "pk_c2_paimp_c07_u006187_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C07_U006187"},
    'PK_C4_PA_C02_U006290_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PA_C02_U006290_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c02_u006290_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "D10D3032C6395EDF3C95C61BE32360A26A05B2A2BD84019470BA77AC2066CFD8", "pbs_sha": "EAA2128AC96A2421D571BA9831F5579F728B5540B9FC7B1DB84542D832C97029", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PA_C02_U006290_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PA_C02_U006290_EQ_DC-0001", "dc_job": "PK_C4_PA_C02_U006290_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c02_u006290_entryq_dc", "dc_manifest_sha": "7A9C09609227C404752090D6870E628DF3EBA0CEA47BCA205140F7AEEBA62971", "dc_attempt_prefix": "pk_c4_pa_c02_u006290_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PA_C02_U006290"},
    'PK_C4_PAIMP_C02_U006290_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PAIMP_C02_U006290_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c02_u006290_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "16DB3CCE104F2734BC628F89F76A1FC0BA5F69D4463671D63C9181BE38ADE6F5", "pbs_sha": "9E5680E54A559DE0C9E0E088722C4CCB768D29EA293B93C6D3F61C18AC8161C7", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PAIMP_C02_U006290_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PAIMP_C02_U006290_EQ_DC-0001", "dc_job": "PK_C4_PAIMP_C02_U006290_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c02_u006290_entryq_dc", "dc_manifest_sha": "7FE14E0425C968EF568E8F8D9B60E9E600A0A6AE4D61E7134EFC1C27B942934B", "dc_attempt_prefix": "pk_c4_paimp_c02_u006290_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PAIMP_C02_U006290"},
    'PK_C2_PAIMP_C08_U006387_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C08_U006387_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c08_u006387_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "69FF2C7A73CB433F40C7794EC709872281D0C27A013A8197CEF9A65AB87D53DB", "pbs_sha": "CA1D0503B725FE5FFCBA1B7EC082A61B3CAE254ED67A57D739EF7EE0F0D87635", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C08_U006387_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C08_U006387_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C08_U006387_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c08_u006387_entryq_dc", "dc_manifest_sha": "AE53D8194F1095650917108531F9AFA7875E27F94A4EBF415B189BE588936E2A", "dc_attempt_prefix": "pk_c2_paimp_c08_u006387_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C08_U006387"},
    'PK_C2_PAIMP_C09_U006604_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C09_U006604_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c09_u006604_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "3395527A36DD8B71EE55CF91D67547459641A2CDABED2667501FCE6DFB97CD09", "pbs_sha": "58BBBC922A49EFEA338646A961D824517ECA28A84911EA4571F8AD620C2A1634", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C09_U006604_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C09_U006604_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C09_U006604_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c09_u006604_entryq_dc", "dc_manifest_sha": "861E40DB0246C257A1EE042F899712AE240F36219BAE80DFF640515271787080", "dc_attempt_prefix": "pk_c2_paimp_c09_u006604_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C09_U006604"},
    'PK_C4_PA_C03_U006790_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PA_C03_U006790_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c03_u006790_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "22AE1CCA47172BC6EC2E573ADAD5E7A66663C10D65BEDF2F32E5724050755E22", "pbs_sha": "9380ECFD62EE7544B1D38F23B623F3B27CB43B61CF47A64BC0E7515F5BAFAE19", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PA_C03_U006790_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PA_C03_U006790_EQ_DC-0001", "dc_job": "PK_C4_PA_C03_U006790_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c03_u006790_entryq_dc", "dc_manifest_sha": "660A46CE8B84AC3E55CD3CBDB98E5B2CD99DB80E9967DB1C1DE857F3298FE1C5", "dc_attempt_prefix": "pk_c4_pa_c03_u006790_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PA_C03_U006790"},
    'PK_C2_PAIMP_C10_U007104_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C10_U007104_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c10_u007104_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "7E2A4DB6A4A2FE97E64390870B2C5A98D3DBBD7810F6A39452964E8A2D685C9A", "pbs_sha": "15C29A1EDFF4F22E647239383B98E9FBF21C5424EC2468F13E8A20859457B157", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C10_U007104_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C10_U007104_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C10_U007104_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c10_u007104_entryq_dc", "dc_manifest_sha": "49ED1EDE978167D5D93B5A26A42A7B76E6CC48AD47FD235C033B706929778415", "dc_attempt_prefix": "pk_c2_paimp_c10_u007104_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C10_U007104"},
    'PK_C4_PAIMP_C03_U006790_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PAIMP_C03_U006790_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c03_u006790_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "DC929CD7BB2E15D72B0EAD8303FFFC709DCA70EB4ADA7EE32E118F2507D296CC", "pbs_sha": "2E25388E06D72C059697DBB985644FEFDF0862B7F8B28DA77040BF19601FF1F5", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PAIMP_C03_U006790_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PAIMP_C03_U006790_EQ_DC-0001", "dc_job": "PK_C4_PAIMP_C03_U006790_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c03_u006790_entryq_dc", "dc_manifest_sha": "7EEF6D3EFB9AEAC17E0A226EEF234C5B91370140FAEDEF8E3AAFCFDAEB3049D1", "dc_attempt_prefix": "pk_c4_paimp_c03_u006790_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PAIMP_C03_U006790"},
    'PK_C1_PAIMP_C04_U007566_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PAIMP_C04_U007566_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c04_u007566_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "E7A55C2037656A7554F497156D8F78BF07BC6AE8E6DD8E8D5A897D39231F7F02", "pbs_sha": "B1BEC5A97866F23CBFB1B5658EB5BBAB0AB231198274DB264B20529008183A99", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PAIMP_C04_U007566_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PAIMP_C04_U007566_EQ_DC-0001", "dc_job": "PK_C1_PAIMP_C04_U007566_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c04_u007566_entryq_dc", "dc_manifest_sha": "3BCB6169773A526D244D217E672E34EEB802B907F46256BBF141AA84E9DFA70C", "dc_attempt_prefix": "pk_c1_paimp_c04_u007566_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PAIMP_C04_U007566"},
    'PK_C1_PA_C04_U007375_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C04_U007375_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c04_u007375_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "8864BC2302F232F423E6810961A905F4F9DCB7B51A9CB0D72A5B5FCE5343C5A8", "pbs_sha": "571912A4BA383D52D725507D2BA2FACE5B4C0D9CB2AE2B13BB0E9FC08CA8E827", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C04_U007375_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C04_U007375_EQ_DC-0001", "dc_job": "PK_C1_PA_C04_U007375_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c04_u007375_entryq_dc", "dc_manifest_sha": "D8ACBE1029402CF3894116E4AE2F1CEDAD84CD867467FBA0380D8051BCAD84B8", "dc_attempt_prefix": "pk_c1_pa_c04_u007375_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C04_U007375"},
    'PK_C4_PA_C03R1_U006540_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PA_C03R1_U006540_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c03r1_u006540_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "58808EE8D466965C48E96030E33E9F531DFC431A54CF3FE4FF79979F95FD306F", "pbs_sha": "B40DC602DBE52F2473185321AC085103CC9A2154CB2415218DAD8801512DCCDC", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PA_C03R1_U006540_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PA_C03R1_U006540_EQ_DC-0001", "dc_job": "PK_C4_PA_C03R1_U006540_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c03r1_u006540_entryq_dc", "dc_manifest_sha": "44F9821BBFF55ED1756F60F1B8CDB05F20C95B442CBA2385395AA49ACED2287E", "dc_attempt_prefix": "pk_c4_pa_c03r1_u006540_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PA_C03R1_U006540"},
    'PK_C2_PAIMP_C11_U007604_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C11_U007604_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c11_u007604_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "30D6067CDD4F508A3C2E7AD50FC2A3C25AB64D67BF2C0623E39482AAC2FBD6C5", "pbs_sha": "C7F56D0EACF896D4CA53254E4EF3A5DC7EEE4F60AE505FD670FBF22223A31EC2", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C11_U007604_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C11_U007604_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C11_U007604_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c11_u007604_entryq_dc", "dc_manifest_sha": "1EED1F570D9451E21A097B5750F46FA4C636DF4B5436929F5E6F934B4EC6D605", "dc_attempt_prefix": "pk_c2_paimp_c11_u007604_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C11_U007604"},
    'PK_C4_PAIMP_C04_U007040_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PAIMP_C04_U007040_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c04_u007040_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "A2FDF01131D08924433D5C76E4280D3A5AB5FC898ABD0848FACB06A7582AFD73", "pbs_sha": "21F0656BD37617157C0C89A5955A248429351BCB189D9391597ACB30911F4B9B", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PAIMP_C04_U007040_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PAIMP_C04_U007040_EQ_DC-0001", "dc_job": "PK_C4_PAIMP_C04_U007040_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c04_u007040_entryq_dc", "dc_manifest_sha": "A1FD5A2CCE3D79B1534AB59D338C1125E766B436F28CBD3188A697D5FC6155FE", "dc_attempt_prefix": "pk_c4_paimp_c04_u007040_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PAIMP_C04_U007040"},
    'PK_C1_PAIMP_C05_U008091_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PAIMP_C05_U008091_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c05_u008091_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "497A27F3DD5D3C2DC70620A923EF327C8F0F6CB53693B83E4555A802A0708390", "pbs_sha": "CF3D391B659F017B82A323CB0E8CA1D44F46541CAD051766F4A76D35B3944483", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PAIMP_C05_U008091_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PAIMP_C05_U008091_EQ_DC-0001", "dc_job": "PK_C1_PAIMP_C05_U008091_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c05_u008091_entryq_dc", "dc_manifest_sha": "94172EB8A7ACB5E0B15DE594B8F2F60472FCA37D510768C85D89F48BF40FE6EA", "dc_attempt_prefix": "pk_c1_paimp_c05_u008091_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PAIMP_C05_U008091"},
    'PK_C1_PA_C05_U007663_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C05_U007663_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c05_u007663_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "DA0F637C4AB86B82DB8CB6BB53165CBAFF5061E3DD7BF32CBB5970FE5B366EF5", "pbs_sha": "563C114BFBC99E00AE9FFC93E53AE6A4547C1760F793DF8C323CC533D2B3E4EE", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C05_U007663_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C05_U007663_EQ_DC-0001", "dc_job": "PK_C1_PA_C05_U007663_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c05_u007663_entryq_dc", "dc_manifest_sha": "870CFD5B51A442D5410E236146005CDA4BED52927D231D904F48A2B8031CA303", "dc_attempt_prefix": "pk_c1_pa_c05_u007663_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C05_U007663"},
    'PK_C2_PAIMP_C12_U008104_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C12_U008104_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c12_u008104_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "FDBF90E58A834A9C3E7F52666E9D88A53F352F734049110E66AC54296833C5A6", "pbs_sha": "2E288B20232291A529F5DB5BD252413905A5407711DED7A614B53CE38A28E49D", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C12_U008104_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C12_U008104_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C12_U008104_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c12_u008104_entryq_dc", "dc_manifest_sha": "765BF545B370E8FA25656281021436C616A21B49A8F3F8B71963DF13DF7E398E", "dc_attempt_prefix": "pk_c2_paimp_c12_u008104_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C12_U008104"},
    'PK_C4_PAIMP_C05_U007290_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PAIMP_C05_U007290_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c05_u007290_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "4A29CE8D2CC3C3E78E3890E595480E69608CD93D273425BF56774DEF748C2E19", "pbs_sha": "D933F41B390107DA3AB4E39682D0276470C41AE74377BFEA8F7A56E589B57399", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PAIMP_C05_U007290_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PAIMP_C05_U007290_EQ_DC-0001", "dc_job": "PK_C4_PAIMP_C05_U007290_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_paimp_c05_u007290_entryq_dc", "dc_manifest_sha": "20B67B22BB72495F3E4A05DD6370151222B9E81A538A9A83CD360A1E4C16763B", "dc_attempt_prefix": "pk_c4_paimp_c05_u007290_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PAIMP_C05_U007290"},
    'PK_C4_PA_C04_U006790_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PA_C04_U006790_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c04_u006790_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "0B8AA060732B4A3E90DFDC35568152B12BF34D157D77545342F68930A3C74487", "pbs_sha": "8BC30D70008B97719B1C90AF3090F9560AAA4F36A0AA7318F0B61D948CE18A46", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PA_C04_U006790_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PA_C04_U006790_EQ_DC-0001", "dc_job": "PK_C4_PA_C04_U006790_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c04_u006790_entryq_dc", "dc_manifest_sha": "54D05E535A0C98E66AAA6E4B0F30BA71C85FB16ACBDFF754D755B73503D83F70", "dc_attempt_prefix": "pk_c4_pa_c04_u006790_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PA_C04_U006790"},
    'PK_C1_PAIMP_C06L5_U009500_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PAIMP_C06L5_U009500_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c06l5_u009500_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "389508FB3351DB1FAA1C5AC7C259AF3057EA0C60B6C6E58EEDFD68822F9B4460", "pbs_sha": "89081B2A99E2C69808942626DD17F021DD760DAB00F0324697EBB23AD2C029EF", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PAIMP_C06L5_U009500_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PAIMP_C06L5_U009500_EQ_DC-0001", "dc_job": "PK_C1_PAIMP_C06L5_U009500_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_paimp_c06l5_u009500_entryq_dc", "dc_manifest_sha": "994045E72B848A131DE0327F69EFAC2D918882BD4A3982A0CA92D5EF961F510B", "dc_attempt_prefix": "pk_c1_paimp_c06l5_u009500_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PAIMP_C06L5_U009500"},
    'PK_C1_PA_C06L5_U008663_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C1_PA_C06L5_U008663_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c06l5_u008663_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "028241F21FFB27F511516478C5C50EF339866F5127D01E510C1FEA29D1EEA92F", "pbs_sha": "379FD47BC78A918D51D34DED25F5257464769A6CD4F8C5F8E0B000BB38A0CA65", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C1_PA_C06L5_U008663_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C1_PA_C06L5_U008663_EQ_DC-0001", "dc_job": "PK_C1_PA_C06L5_U008663_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_pa_c06l5_u008663_entryq_dc", "dc_manifest_sha": "A933BD2E200B988FE7DEB0248F95C7F5C3AE89D6FFDCD05E5450DB25F48BBBFC", "dc_attempt_prefix": "pk_c1_pa_c06l5_u008663_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C1_PA_C06L5_U008663"},
    'PK_C2_PAIMP_C13L5_U008604_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_PAIMP_C13L5_U008604_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c13l5_u008604_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "EC714AA8014FF3912B6AC806BC7D6858FEEE6F53825D7EF46F3E3761C278D1C1", "pbs_sha": "DA39FD35560CB0BBD0485AE72ED321D26A5F6D3CBCA56EF8143153C91E58E597", "queue": "entryq", "walltime_hours": 3, "dc_contract_id": "PK_C2_PAIMP_C13L5_U008604_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_PAIMP_C13L5_U008604_EQ_DC-0001", "dc_job": "PK_C2_PAIMP_C13L5_U008604_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_paimp_c13l5_u008604_entryq_dc", "dc_manifest_sha": "04D1C517FF0A5E4ECAC18D21BE3716137619778F8504D198B8FF72FA14F6BE63", "dc_attempt_prefix": "pk_c2_paimp_c13l5_u008604_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_PAIMP_C13L5_U008604"},
    'PK_C4_PA_C05A8_U008040_EQ_EXACT_BINDING_V1': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_PA_C05A8_U008040_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c05a8_u008040_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "AA58F39D853A83CD3B1E3E6BABEE48CE78C6E013C56DC9325BAD98DAD3853812", "pbs_sha": "EB74C23C57D93BFE526F6E37A09B1C3E4ED7AB749AF8305FC7583B5652974A9E", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_PA_C05A8_U008040_EQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_PA_C05A8_U008040_EQ_DC-0001", "dc_job": "PK_C4_PA_C05A8_U008040_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_case4_pa_c05a8_u008040_entryq_dc", "dc_manifest_sha": "CE826B63E2C060440EA1A73839B2FDD52FE52E8BF9E48E448EC07C641FEA4ED3", "dc_attempt_prefix": "pk_c4_pa_c05a8_u008040_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_PA_C05A8_U008040"},
}

STALLED_NORMAL_IMFD_JOB_IDS = frozenset({
    '1429337.mmaster02',
    '1429358.mmaster02',
    '1429359.mmaster02',
    '1429361.mmaster02',
})
STALLED_NORMAL_IMFD_REROUTE_CONTRACTS = frozenset({
    'EXP_V5_R1_P0_C1_C00_V4_ENTRYQ_SOLVE_EXACT_BINDING_V1',
    'PK_EXP5R1_PATCH_RESTART_V1_ENTRYQ_DC_EXACT_BINDING_V1',
    'PK_C2_C00_EXP5R1_DONOR_ENTRYQ_DC_EXACT_BINDING_V1',
    'PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_DC_EXACT_BINDING_V1',
})


def rc03v4_stage1_preflight_binding(contract_id=RC03V4_STAGE1_CONTRACT_ID):
    is_r3 = (contract_id == RC03V4_R3_STAGE1_CONTRACT_ID)
    return {
        'adapter': RC03V4_STAGE1_ADAPTER, 'campaign': RC03V4_CAMPAIGN,
        'operation': RC03V4_R3_OPERATION if is_r3 else RC03V4_OPERATION, 'stage': 1,
        'job': RC03V4_R3_STAGE_JOB if is_r3 else 'c3_c07q_a1_s1_hold_dc',
        'uel_sha256': RC03V4_R3_UEL_SHA if is_r3 else RC03V4_UEL_SHA,
        'uel_content_anchor_sha256': RC03V4_R3_UEL_ANCHOR if is_r3 else RC03V4_UEL_ANCHOR,
        'launched_deck_sha256': RC03V4_HOLD_DECK_SHA,
        'source_model_deck_sha256': RC03V4_SOURCE_DECK_SHA,
        'canonical_mesh_inventory_sha256': RC03V4_MESH_SHA,
        'nphys': 16335, 'schema': 'A6CBSTATE_v2', 'marker_bytes': 4,
        'reservation_status': 'NOT_YET_RESERVED',
    }


def validate_rc03v4_stage1_preflight(batch, payload, facts, pbs_text=None):
    require(batch.get('adapter') == RC03V4_STAGE1_ADAPTER,
            'RC03 V4 stage-1 adapter required')
    require(batch.get('technical_stage') == RC03V4_STAGE1_TECHNICAL_STAGE,
            'RC03 V4 stage-1 technical stage mismatch')
    cid = str(batch.get('stage1_qualification_contract') or '')
    require(cid in (RC03V4_STAGE1_CONTRACT_ID, RC03V4_R3_STAGE1_CONTRACT_ID),
            'RC03 V4 stage-1 opt-in contract identifier missing')
    exp = rc03v4_stage1_preflight_binding(cid)
    require(batch.get('campaign_id') == RC03V4_CAMPAIGN
            and batch.get('operation_id') == exp['operation'],
            'RC03 V4 stage-1 campaign/operation identity mismatch')
    require(batch.get('stage') == 1 and batch.get('stage_kind') == 'HOLD_DATACHECK'
            and batch.get('stage_job_name') == exp['job'],
            'RC03 V4 stage-1 manifest stage identity mismatch')
    require(str(batch.get('uel_sha256') or '').upper() == exp['uel_sha256']
            and str(batch.get('uel_content_anchor_sha256') or '').upper() == exp['uel_content_anchor_sha256'],
            'RC03 V4 stage-1 UEL/anchor identity mismatch')
    require(str(batch.get('source_model_deck_sha256') or '').upper() == RC03V4_SOURCE_DECK_SHA
            and str(batch.get('launched_deck_sha256') or '').upper() == RC03V4_HOLD_DECK_SHA,
            'RC03 V4 stage-1 deck binding mismatch')
    require(str(batch.get('canonical_mesh_inventory_sha256') or '').upper() == RC03V4_MESH_SHA,
            'RC03 V4 stage-1 canonical mesh identity mismatch')
    require(int(batch.get('nphys', -1)) == 16335 and batch.get('schema') == 'A6CBSTATE_v2'
            and int(batch.get('marker_bytes', -1)) == 4,
            'RC03 V4 stage-1 state ABI binding mismatch')
    require(not batch.get('external_predecessor_required')
            and not batch.get('predecessor_required')
            and not batch.get('standalone_solve_contract'),
            'RC03 V4 stage-1 must not carry a predecessor requirement')
    require(batch.get('max_submissions') == 1 and batch.get('automatic_retry') is False,
            'RC03 V4 stage-1 must be one-shot with automatic_retry=false')
    mode_contract = batch.get('execution_mode_contract') or {}
    required = [str(entry).split()[0] for entry in (mode_contract.get('required_files') or [])]
    require(required == RC03V4_CONTRACT_FILES,
            'RC03 V4 stage-1 four-file contract inventory mismatch')
    criteria = batch.get('acceptance_criteria')
    require(isinstance(criteria, list) and criteria
            and any(str(c).strip().upper().startswith('AC1-') for c in criteria),
            'RC03 V4 stage-1 acceptance criteria required')
    resources = batch.get('resources') or {}
    require(resources.get('ncpus') == 1 and resources.get('memory_gb_max') == 16
            and resources.get('walltime') == '00:30:00'
            and resources.get('mpi', False) is False and resources.get('smp', False) is False,
            'RC03 V4 stage-1 exact resource declaration mismatch')
    jobs = batch.get('jobs') or []
    require(len(jobs) == 1, 'RC03 V4 stage-1 requires exactly one job')
    job = jobs[0]
    require(job.get('id') == exp['job'] and job.get('job_kind') == 'DATACHECK'
            and job.get('cpus') == 1 and job.get('memory_gb') == 16
            and job.get('walltime_hours') == 0.5
            and job.get('execution') == 'single-rank serial'
            and job.get('queue') == 'entry_imfdfkmq'
            and job.get('mpi', False) is False and job.get('smp', False) is False
            and job.get('max_submissions') == 1 and not job.get('depends_on'),
            'RC03 V4 stage-1 job/resource envelope mismatch')
    require(job.get('input') in facts and job.get('user_subroutine') in facts
            and job.get('pbs') in facts and 'job_notifications.sh' in facts,
            'RC03 V4 stage-1 required staged files missing')
    require(facts[job['input']].upper() == RC03V4_HOLD_DECK_SHA,
            'RC03 V4 stage-1 launched input is not the hold-only deck 64450983')
    require(facts[job['user_subroutine']].upper() == exp['uel_sha256'],
            'RC03 V4 stage-1 staged UEL hash mismatch')
    for name in RC03V4_CONTRACT_FILES:
        require(name not in batch.get('files', {}),
                'RC03 V4 stage-1 contract files are controller-written only: ' + name)
    if pbs_text is not None:
        for directive in (
                '#PBS -q entry_imfdfkmq',
                '#PBS -l select=1:ncpus=1:mem=16gb',
                '#PBS -l walltime=00:30:00',
                '#PBS -r n'):
            require(directive in pbs_text,
                    'RC03 V4 stage-1 PBS contract missing: ' + directive)
    return exp
CASE3_STANDALONE_SOLVE_PINS = {
    'C07': {
        'adapter': 'mode1-qualified-batch-v2',
        'job_kind': 'SOLVE',
        'pbs_file': 'submit_C3_PROSP_C07_SOLVE.pbs',
        'authorization_correlation_id': 'HND-C22R-C07B45K-20261215-001',
        'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-C07B45K-20261215-001.validated-response.json',
        'authorization_review_sha256': '75F913236CA25BC9354A4EBA6B75524117A657CB7BD02E2F25C6528F633921EC',
        'authorization_schema': 'C07_DECISION_A_GRANT_V1',
        'authorization_grant_key': 'C07_forward_solve',
        'authorization_grant_value': 'GRANT',
        'authorization_status_key': 'C07_forward_solve_status',
        'authorization_status_value': 'CONDITIONAL_RELEASE_NOT_YET_EXECUTABLE',
        'external_predecessor_pbs_job_id': '1428732.mmaster02',
        'external_predecessor_reservation': 'RES-C3PROSP-C07-DC-325',
        'external_predecessor_executed_manifest_prefix': 'C0AAB3F7',
        'external_predecessor_executed_manifest_sha256': 'C0AAB3F73293472AF58837F0DB59BC65A2D5473F2899C3C2858B064488731D0D',
        'external_predecessor_executed_manifest_field_form': 'PREFIX',
        'external_predecessor_compliance_classification': 'TECHNICAL_PASS_WITH_DISCLOSED_PRE_R2_NONCOMPLIANCE',
        'predecessor_schema': 'C07_DATACHECK_RECEIPT_JSON_V1',
        'predecessor_receipt_file': 'C3_PROSP_C07_DC_RECEIPT.json',
        'predecessor_receipt_sha256': '3E5B6BF8D2C50909592920A3DEA697C28CBB2D96922CE1F9E729D7FF8AC59724',
        'predecessor_dat_sha256': '45F1D8ACBC6538EE4990F76242497BF7C024AAC47DE0B467AF388640761D6052',
        'predecessor_msg_sha256': 'E6CBBBACEE2ADC486A9001D80AD638A3A71EBD40D07D5D3666CDE3FE477A9C15',
        'predecessor_named_job_identity': 'CASE3_PROSPECTIVE_VALIDATION::C3_PROSP_C07::DATACHECK',
        'input_sha256': '684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366',
        'uel_sha256': 'CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6',
        'allowance_id': 'C07_FORWARD_SOLVE_CONDITIONAL_HND-C22R-C07B45K-20261215-001',
        'allowance_max_submissions': 1,
        'verifier_file': CASE3_STANDALONE_SOLVE_VERIFIER_FILE,
        'verifier_sha256': CASE3_STANDALONE_SOLVE_VERIFIER_SHA256,
    },
    # B45K fixed-mesh reference forward RIKS SOLVE (ORCH45 next_b45k_contract).
    # Every value is recovered from authenticated canonical records:
    #   Decision A origin     HND-C22R-B45KOUT-20261215-001 (A03C6730...)
    #   Decision A continuation HND-C22R-C07B45K-20261215-001 (75F91323...)
    #   predecessor PBS       1428728.mmaster02
    #   compute reservation   RES-C3B45K-RIKS-DC-B3E249 (exec_record / DC_OUTCOME)
    #   controller reservation RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC (ledger/receipt)
    #   executed manifest     7FC4768112A3E2B900DF96770D475225D26B5888422024848523AAF3B022B016
    #   raw-hash closure      4D204188DA6FF44F1A7EDC0AE11C9542CFE2336AE5D8F9C9C6A40BB6A8FADA4E
    #   allowance identity    B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001
    #     derivation: '<KEY>_FORWARD_SOLVE_CONDITIONAL_<correlation of the Decision A
    #     record that granted the one-shot allowance>' (for B45K the granting
    #     record is HND-C22R-B45KOUT-20261215-001: execution_authorization
    #     max_new_pbs_submissions=1, max_forward_solves=1, consumed=0,
    #     remaining=1; continued without new allowance by HND-C22R-C07B45K-20261215-001
    #     additional_B45K_forward_allowance=0). Maximum 1, consumed 0.
    # The manifest digest itself is NEVER pinned: reserve() derives
    # RES-M1C3-N2-<manifest_sha[:12]>-<job_id> from the live bytes.
    'B45K': {
        'adapter': 'mode1-qualified-batch-v2',
        'job_kind': 'SOLVE',
        'job_id': 'C3_B45K_RIKS_SOLVE',
        'operation_id': 'B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V1',
        'campaign_id': 'CASE3_FIXED_MESH_RIKS_REFERENCE',
        'remote_run_dir': '/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1',
        'pbs_file': 'submit_C3_B45K_RIKS_SOLVE.pbs',
        'pbs_job_name': 'C3_B45K_RIKS_SOLVE',
        'pbs_guard_reservation_id': 'RES-C3B45K-RIKS-SOLVE-B3E249',
        'authorization_correlation_id': 'HND-C22R-B45KOUT-20261215-001',
        'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-B45KOUT-20261215-001.validated-response.json',
        'authorization_review_sha256': 'A03C67306FFE0614568B9CA1F5F6119CADDC623787FD9FED036AD1BE558017FB',
        'authorization_schema': 'B45K_SINGLE_EXECUTION_OUTCOME_REVIEW_V1',
        'authorization_operation_id': 'B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V1',
        'authorization_grant_value': 'GRANT',
        'authorization_status_value': 'CONDITIONAL_EXACT_SINGLE_JOB_RELEASE',
        'continuation_authorization_correlation_id': 'HND-C22R-C07B45K-20261215-001',
        'continuation_authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-C07B45K-20261215-001.validated-response.json',
        'continuation_authorization_review_sha256': '75F913236CA25BC9354A4EBA6B75524117A657CB7BD02E2F25C6528F633921EC',
        'continuation_authorization_status_value': 'CONTINUATION_OF_PREVIOUS_SINGLE_JOB_RELEASE_NOT_ADDITIONAL_AUTHORIZATION',
        'external_predecessor_pbs_job_id': '1428728.mmaster02',
        'external_predecessor_reservation': 'RES-C3B45K-RIKS-DC-B3E249',
        'external_predecessor_controller_reservation': 'RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC',
        'external_predecessor_executed_manifest_prefix': '7FC47681',
        'external_predecessor_executed_manifest_sha256': '7FC4768112A3E2B900DF96770D475225D26B5888422024848523AAF3B022B016',
        'external_predecessor_executed_manifest_field_form': 'FULL_SHA256',
        'external_predecessor_compliance_classification': 'TECHNICAL_DATACHECK_PASS_ATTEMPT_LOCAL_IDENTITY_CONSISTENT_ARTIFACT_HASH_CLOSURE_COMPLETE_BOUND_V2',
        'external_predecessor_attempt_dir': '/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/attempts/c3b45k_riks_dc_1428728.mmaster02',
        'predecessor_schema': 'B45K_ATTEMPT_LOCAL_RAW_HASH_CLOSURE_V1',
        'predecessor_job_id': 'C3_B45K_RIKS_DC',
        'predecessor_receipt_file': 'B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json',
        'predecessor_receipt_sha256': '4D204188DA6FF44F1A7EDC0AE11C9542CFE2336AE5D8F9C9C6A40BB6A8FADA4E',
        'predecessor_outcome_file': 'DC_OUTCOME.json',
        'predecessor_outcome_sha256': '27F3999575E618B0754D67EBD881835437B8A82C71F7E43CCAAEB8F799AF802C',
        'predecessor_attempt_verification_file': 'DC_ATTEMPT_LOCAL_VERIFICATION.json',
        'predecessor_attempt_verification_sha256': '1AF7C7F879DE983FA684C8FB389AA4A859BEA743B18FDD0896CDBBDAE850D338',
        'predecessor_submission_receipt_file': 'DC_SUBMISSION_RECEIPT.json',
        'predecessor_submission_receipt_sha256': 'A2BD7553AC337C1FA5EBFB20731CEBE265B4DD773895A91AEBC953792E576997',
        'predecessor_executed_pbs_sha256': '299FB71B60557518994FE6B064B76B6190C726D4FBC76379AC9918C398E3D38B',
        'predecessor_command_sha256': 'cad9f054c272dc7ca47a77c8e611daab5e1d0c8cb5e6a738087ccba6fc70fc62',
        'predecessor_dat_sha256': 'F45E42BB8B8C2CF6F5942E135C1DDF3F42080ED072E3B898C590DE7DAA286B3B',
        'predecessor_msg_sha256': 'D4EE1B7DE2C543CDEBCF11777F30FB7B46DA0E828E7C075F18E1362929FABB0F',
        'predecessor_stdout_sha256': '8EC02E44B6A8FE3B69DF900FE079AC92162AFEFABF21BFDD4BC882F33EE8B349',
        'predecessor_exec_record_sha256': '3E10653666100876FC955BE0407EDA39BE2F282C025F4C58D8E5B98C694A06D3',
        'predecessor_energy_sha256': '378271BB8AB1CB377980B1642752C1E04833B85E86471066B022F7A23ADE7AD5',
        'predecessor_named_job_identity': 'CASE3_FIXED_MESH_RIKS_REFERENCE::C3_B45K_RIKS::DATACHECK',
        'input_sha256': 'B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9',
        'uel_sha256': 'CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6',
        'job_notifications_sha256': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'n2_execution_guard_sha256': 'E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21',
        'allowance_id': 'B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001',
        'allowance_max_submissions': 1,
        'cpus': 1,
        'memory_gb_max': 16,
        'walltime_hours_max': 8,
        'verifier_file': CASE3_STANDALONE_SOLVE_VERIFIER_FILE,
        'verifier_sha256': CASE3_STANDALONE_SOLVE_VERIFIER_SHA256,
    },
    'B45K_V6': {
        'adapter': 'mode1-qualified-batch-v2',
        'job_kind': 'SOLVE',
        'job_id': 'C3_B45K_RIKS_SOLVE_V4',
        'variant_id': 'C3_B45K_RIKS_V6',
        'operation_id': 'B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY',
        'campaign_id': 'CASE3_FIXED_MESH_RIKS_REFERENCE',
        'remote_run_dir': '/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1',
        'pbs_file': 'submit_C3_B45K_RIKS_SOLVE_V6.pbs',
        'pbs_sha256': 'DE6D305AED5F0F82F36D1416CAA2323C76F19FE87DF0B450621ECF1AE295157C',
        'pbs_job_name': 'C3_B45K_RIKS_SOLVE_V4',
        'pbs_guard_reservation_id': 'RES-C3B45K-RIKS-SOLVE-V4-B3E249',
        'authorization_correlation_id': 'HND-C22R-B45KV6-20261216-001',
        'canonical_manifest_relpath': 'models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json',
        'manifest_sha256': '0BAB3D876DA85046AEB0C34FBCBED2BE2E9AB738A95EC0CE111E2847D0B497DD',
        'predecessor_verification_correlation_id': 'HND-C22R-B45KOUT-20261215-001',
        'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-B45KV6-20261216-001.validated-response.json',
        'authorization_schema': 'B45K_V6_SINGLE_EXECUTION_RELEASE_V1',
        'authorization_operation_id': 'B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY',
        'external_predecessor_pbs_job_id': '1428728.mmaster02',
        'external_predecessor_reservation': 'RES-C3B45K-RIKS-DC-B3E249',
        'external_predecessor_controller_reservation': 'RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC',
        'external_predecessor_executed_manifest_prefix': '7FC47681',
        'external_predecessor_executed_manifest_sha256': '7FC4768112A3E2B900DF96770D475225D26B5888422024848523AAF3B022B016',
        'external_predecessor_executed_manifest_field_form': 'FULL_SHA256',
        'external_predecessor_compliance_classification': 'TECHNICAL_DATACHECK_PASS_ATTEMPT_LOCAL_IDENTITY_CONSISTENT_ARTIFACT_HASH_CLOSURE_COMPLETE_BOUND_V2',
        'external_predecessor_attempt_dir': '/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/attempts/c3b45k_riks_dc_1428728.mmaster02',
        'predecessor_schema': 'B45K_ATTEMPT_LOCAL_RAW_HASH_CLOSURE_V1',
        'predecessor_job_id': 'C3_B45K_RIKS_DC',
        'predecessor_receipt_file': 'B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json',
        'predecessor_receipt_sha256': '4D204188DA6FF44F1A7EDC0AE11C9542CFE2336AE5D8F9C9C6A40BB6A8FADA4E',
        'predecessor_outcome_file': 'DC_OUTCOME.json',
        'predecessor_outcome_sha256': '27F3999575E618B0754D67EBD881835437B8A82C71F7E43CCAAEB8F799AF802C',
        'predecessor_attempt_verification_file': 'DC_ATTEMPT_LOCAL_VERIFICATION.json',
        'predecessor_attempt_verification_sha256': '1AF7C7F879DE983FA684C8FB389AA4A859BEA743B18FDD0896CDBBDAE850D338',
        'predecessor_submission_receipt_file': 'DC_SUBMISSION_RECEIPT.json',
        'predecessor_submission_receipt_sha256': 'A2BD7553AC337C1FA5EBFB20731CEBE265B4DD773895A91AEBC953792E576997',
        'predecessor_executed_pbs_sha256': '299FB71B60557518994FE6B064B76B6190C726D4FBC76379AC9918C398E3D38B',
        'predecessor_command_sha256': 'cad9f054c272dc7ca47a77c8e611daab5e1d0c8cb5e6a738087ccba6fc70fc62',
        'predecessor_dat_sha256': 'F45E42BB8B8C2CF6F5942E135C1DDF3F42080ED072E3B898C590DE7DAA286B3B',
        'predecessor_msg_sha256': 'D4EE1B7DE2C543CDEBCF11777F30FB7B46DA0E828E7C075F18E1362929FABB0F',
        'predecessor_stdout_sha256': '8EC02E44B6A8FE3B69DF900FE079AC92162AFEFABF21BFDD4BC882F33EE8B349',
        'predecessor_exec_record_sha256': '3E10653666100876FC955BE0407EDA39BE2F282C025F4C58D8E5B98C694A06D3',
        'predecessor_energy_sha256': '378271BB8AB1CB377980B1642752C1E04833B85E86471066B022F7A23ADE7AD5',
        'predecessor_named_job_identity': 'CASE3_FIXED_MESH_RIKS_REFERENCE::C3_B45K_RIKS::DATACHECK',
        'input_sha256': 'B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9',
        'uel_sha256': 'CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6',
        'job_notifications_sha256': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'n2_execution_guard_sha256': 'E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21',
        'allowance_id': 'B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV6-20261216-001',
        'allowance_max_submissions': 1,
        'cpus': 1,
        'memory_gb_max': 16,
        'walltime_hours_max': 8,
        'verifier_file': 'case3_standalone_solve_binding_v5.py',
        'verifier_sha256': '9C246FB9E2D38174242BADE813038E2932E80E89AC2194B568BB03EE0BC3B82D',
    },
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(command):
    return ' '.join(command.strip().split())


def load(path):
    with Path(path).open(encoding='utf-8-sig') as stream:
        try:return json.load(stream)
        except json.JSONDecodeError as error:raise ValueError('Malformed execution metadata: '+str(path)) from error


def _standalone_executed_manifest_field_matches(value, pin):
    value = str(value or '').upper()
    if pin.get('external_predecessor_executed_manifest_field_form') == 'FULL_SHA256':
        return value == pin['external_predecessor_executed_manifest_sha256'].upper()
    return value == pin['external_predecessor_executed_manifest_prefix'].upper()


def _require_pinned_files(files, pin, standalone):
    marker = 'Standalone SOLVE' if standalone else 'External predecessor'
    for file_key, sha_key, label in (
            ('predecessor_receipt_file', 'predecessor_receipt_sha256', 'accepted predecessor receipt'),
            ('predecessor_outcome_file', 'predecessor_outcome_sha256', 'predecessor outcome record'),
            ('predecessor_attempt_verification_file', 'predecessor_attempt_verification_sha256',
             'predecessor attempt-local verification record'),
            ('predecessor_submission_receipt_file', 'predecessor_submission_receipt_sha256',
             'predecessor submission receipt')):
        if file_key in pin:
            require(files.get(pin[file_key]) == pin[sha_key].lower(),
                    marker + ' ' + label + ' missing or hash mismatch: ' + pin[file_key])
    if 'verifier_file' in pin:
        require(pin['verifier_file'] in (CASE3_STANDALONE_SOLVE_VERIFIER_FILE, 'case3_standalone_solve_binding_v5.py'),
                'Standalone SOLVE verifier file pin mismatch')
        require(files.get(pin['verifier_file']) == pin['verifier_sha256'].lower(),
                'Standalone SOLVE verifier source hash differs from the pinned verifier')
    for sha_key, file_name in (('job_notifications_sha256', 'job_notifications.sh'),
                               ('n2_execution_guard_sha256', 'n2_execution_guard.py')):
        if sha_key in pin:
            require(files.get(file_name) == pin[sha_key].lower(),
                    'Standalone SOLVE pinned support file hash mismatch: ' + file_name)


def case3_standalone_solve_pin(batch):
    """Exact opt-in predicate for the standalone Case 3 SOLVE external predecessor.

    Returns (key, pin) only when the manifest explicitly opts in AND every
    pinned physical/authorization field matches exactly. Returns (None, None)
    for any manifest that does not opt in (existing routes unchanged). Raises
    ValueError whenever opt-in fields are present but wrong or incomplete, so a
    partially/incorrectly marked manifest can never fall back to the generic
    depends_on=[] route.
    """
    contract = batch.get('standalone_solve_contract')
    opted_in = (contract is not None
                or batch.get('external_predecessor_required') is True
                or batch.get('external_predecessor_pbs_job_id') is not None
                or batch.get('external_predecessor_reservation') is not None)
    if not opted_in:
        return None, None
    require(contract == CASE3_STANDALONE_SOLVE_CONTRACT, 'Unknown standalone SOLVE contract')
    key = str(batch.get('standalone_solve_contract_key') or '').strip()
    require(key in CASE3_STANDALONE_SOLVE_PINS, 'Unknown standalone SOLVE contract identity')
    pin = CASE3_STANDALONE_SOLVE_PINS[key]
    jobs = batch.get('jobs') or []
    require(batch.get('adapter') == pin['adapter'] and len(jobs) == 1,
            'Standalone SOLVE requires adapter mode1-qualified-batch-v2 and exactly one job')
    job = jobs[0]
    require(job.get('job_kind') == pin['job_kind'] and job.get('depends_on') == [],
            'Standalone SOLVE job must be SOLVE with depends_on=[]')
    require(batch.get('max_submissions') == 1 and job.get('max_submissions') == 1
            and batch.get('automatic_retry') is False
            and batch.get('allowance_max_submissions') == pin.get('allowance_max_submissions', 1)
            and job.get('retry', False) is False,
            'Standalone SOLVE must be one-shot with automatic_retry=false')
    require(batch.get('external_predecessor_required') is True,
            'Standalone SOLVE requires external_predecessor_required=true')
    require(str(batch.get('authorization_correlation_id') or '') == pin['authorization_correlation_id'],
            'Standalone SOLVE Decision A correlation identity mismatch')
    if 'authorization_review_sha256' in pin:
        require(str(batch.get('authorization_review_sha256') or '').upper()
                == pin['authorization_review_sha256'].upper(),
                'Standalone SOLVE Decision A review record hash mismatch')
    require(str(batch.get('external_predecessor_pbs_job_id') or '') == pin['external_predecessor_pbs_job_id'],
            'Standalone SOLVE external predecessor PBS job id mismatch')
    require(str(batch.get('external_predecessor_reservation') or '') == pin['external_predecessor_reservation'],
            'Standalone SOLVE external predecessor reservation mismatch')
    if 'external_predecessor_controller_reservation' in pin:
        require(str(batch.get('external_predecessor_controller_reservation') or '')
                == pin['external_predecessor_controller_reservation'],
                'Standalone SOLVE external predecessor controller reservation mismatch')
    require(_standalone_executed_manifest_field_matches(
                batch.get('external_predecessor_executed_manifest'), pin),
            'Standalone SOLVE external predecessor executed-manifest identity mismatch')
    require(str(batch.get('external_predecessor_compliance_classification') or '')
            == pin['external_predecessor_compliance_classification'],
            'Standalone SOLVE external predecessor compliance classification mismatch')
    require(str(batch.get('external_predecessor_receipt_file') or '') == pin['predecessor_receipt_file'],
            'Standalone SOLVE external predecessor receipt file mismatch')
    require(str(batch.get('external_predecessor_receipt_sha256') or '').upper()
            == pin['predecessor_receipt_sha256'].upper(),
            'Standalone SOLVE external predecessor receipt hash mismatch')
    for field, sha_key in (('external_predecessor_outcome_file', 'predecessor_outcome_file'),
                           ('external_predecessor_outcome_sha256', 'predecessor_outcome_sha256'),
                           ('external_predecessor_attempt_verification_file', 'predecessor_attempt_verification_file'),
                           ('external_predecessor_attempt_verification_sha256', 'predecessor_attempt_verification_sha256'),
                           ('external_predecessor_submission_receipt_file', 'predecessor_submission_receipt_file'),
                           ('external_predecessor_submission_receipt_sha256', 'predecessor_submission_receipt_sha256')):
        if sha_key in pin:
            expected = pin[sha_key]
            got = str(batch.get(field) or '')
            if sha_key.endswith('_sha256'):
                got, expected = got.upper(), expected.upper()
            require(got == expected,
                    'Standalone SOLVE external predecessor evidence identity mismatch: ' + field)
    require(str(batch.get('input_sha256') or '').lower() == pin['input_sha256'].lower(),
            'Standalone SOLVE immutable input hash mismatch')
    require(str(batch.get('uel_sha256') or '').lower() == pin['uel_sha256'].lower(),
            'Standalone SOLVE immutable UEL hash mismatch')
    require(str(batch.get('allowance_id') or '') == pin['allowance_id'],
            'Standalone SOLVE one-shot allowance identity mismatch')
    require(str(batch.get('review_correlation_id') or '') == pin['authorization_correlation_id'],
            'Standalone SOLVE review_correlation_id must equal the Decision A correlation identity')
    if 'continuation_authorization_correlation_id' in pin:
        require(str(batch.get('continuation_review_correlation_id') or '')
                == pin['continuation_authorization_correlation_id'],
                'Standalone SOLVE continuation Decision A correlation identity mismatch')
        require(str(batch.get('continuation_authorization_review_sha256') or '').upper()
                == pin['continuation_authorization_review_sha256'].upper(),
                'Standalone SOLVE continuation Decision A review record hash mismatch')
    if 'job_id' in pin:
        require(str(job.get('id') or '') == pin['job_id'],
                'Standalone SOLVE job identity mismatch')
    if 'operation_id' in pin:
        require(str(batch.get('operation_id') or '') == pin['operation_id'],
                'Standalone SOLVE operation identity mismatch')
    if 'campaign_id' in pin:
        require(str(batch.get('campaign_id') or '') == pin['campaign_id'],
                'Standalone SOLVE campaign identity mismatch')
    if 'remote_run_dir' in pin:
        require(str(batch.get('remote_run_dir') or '') == pin['remote_run_dir'],
                'Standalone SOLVE remote run directory mismatch')
    if 'pbs_file' in pin:
        require(str(job.get('pbs') or '') == pin['pbs_file'],
                'Standalone SOLVE PBS script identity mismatch')
    if 'cpus' in pin:
        require(job.get('cpus') == pin['cpus'],
                'Standalone SOLVE resource envelope mismatch: cpus')
    if 'memory_gb_max' in pin:
        require(type(job.get('memory_gb')) is int and 1 <= job['memory_gb'] <= pin['memory_gb_max'],
                'Standalone SOLVE resource envelope mismatch: memory_gb')
    if 'walltime_hours_max' in pin:
        require(type(job.get('walltime_hours')) is int
                and 1 <= job['walltime_hours'] <= pin['walltime_hours_max'],
                'Standalone SOLVE resource envelope mismatch: walltime_hours')
    require(job.get('execution') == 'single-rank serial' and job.get('queue') == 'entry_imfdfkmq',
            'Standalone SOLVE must remain single-rank serial on entry_imfdfkmq')
    # Mirrored per-job predecessor fields (canonical B45K V2 carries both
    # top-level and jobs[0] copies) must never disagree with the top-level pins.
    for field in ('external_predecessor_pbs_job_id', 'external_predecessor_reservation',
                  'external_predecessor_controller_reservation',
                  'external_predecessor_executed_manifest',
                  'external_predecessor_compliance_classification',
                  'external_predecessor_receipt_file', 'external_predecessor_receipt_sha256',
                  'external_predecessor_outcome_file', 'external_predecessor_outcome_sha256',
                  'external_predecessor_attempt_verification_file',
                  'external_predecessor_attempt_verification_sha256',
                  'external_predecessor_submission_receipt_file',
                  'external_predecessor_submission_receipt_sha256'):
        if field in job and batch.get(field) is not None:
            got, top = str(job.get(field) or ''), str(batch.get(field) or '')
            if field.endswith('_sha256') or field == 'external_predecessor_executed_manifest':
                got, top = got.upper(), top.upper()
            require(got == top, 'Standalone SOLVE job/top-level predecessor field mismatch: ' + field)
    for field, pin_key in (('input_sha256', 'input_sha256'), ('uel_sha256', 'uel_sha256')):
        if field in job:
            require(str(job.get(field) or '').lower() == pin[pin_key].lower(),
                    'Standalone SOLVE job-level ' + field + ' mismatch')
    files = batch.get('files') or {}
    require(files.get(job.get('input')) == pin['input_sha256'].lower(),
            'Standalone SOLVE job input hash differs from the pinned immutable deck')
    require(files.get(job.get('user_subroutine')) == pin['uel_sha256'].lower(),
            'Standalone SOLVE UEL hash differs from the pinned frozen UEL')
    _require_pinned_files(files, pin, standalone=True)
    return key, pin


def verify_standalone_pbs_contract(text, pin):
    """Unconditional fail-closed verifier invocation before Abaqus in the PBS body.

    Shared textual contract enforced by gate.validate_manifest and
    preflight_package49_authorization.check on the exact staged PBS bytes
    (ORCH45-A3-08). Any PBS that reaches `abaqus job=` without first invoking
    the pinned binding verifier with every required evidence argument is
    rejected fail-closed.
    """
    require(isinstance(text, str) and 'set -euo pipefail' in text,
            'Standalone SOLVE PBS must run under set -euo pipefail')
    if pin.get('pbs_job_name'):
        require('#PBS -N ' + pin['pbs_job_name'] in text,
                'Standalone SOLVE PBS job name directive mismatch')
    if pin.get('pbs_guard_reservation_id'):
        require(pin['pbs_guard_reservation_id'] in text,
                'Standalone SOLVE PBS guard reservation identity missing')
    logical = text.replace('\\\r\n', ' ').replace('\\\n', ' ').splitlines()
    verifier = pin['verifier_file']
    required_flags = ['--attempt-dir', '--manifest', '--binding', '--inp', '--uel',
                      '--review', '--receipt']
    if pin.get('predecessor_schema') == 'B45K_ATTEMPT_LOCAL_RAW_HASH_CLOSURE_V1':
        required_flags += ['--outcome', '--verification', '--submission-receipt']
    verifier_idx = None
    for idx, line in enumerate(logical):
        if verifier in line and 'python3' in line:
            require(all(flag in line for flag in required_flags),
                    'Standalone SOLVE PBS verifier invocation missing required evidence argument')
            verifier_idx = idx
            break
    require(verifier_idx is not None,
            'Standalone SOLVE PBS must invoke the fail-closed binding verifier before Abaqus')
    abaqus_idx = None
    for idx, line in enumerate(logical):
        stripped = line.strip()
        if stripped.startswith('#'):
            continue
        if ('--' in line and 'abaqus job=' in line) or (
                'n2_execution_guard.py' in line and 'abaqus job=' in line):
            abaqus_idx = idx
            break
    require(abaqus_idx is not None,
            'Standalone SOLVE PBS must contain the guarded Abaqus launch line')
    require(verifier_idx < abaqus_idx,
            'Standalone SOLVE PBS verifier must execute before the Abaqus launch')
    return verifier_idx, abaqus_idx


def standalone_solve_pin(batch):
    return case3_standalone_solve_pin(batch)[1]


def _remote_fs_path(posix_path):
    return Path(posix_path)


def _stat_mode(path):
    return path.stat().st_mode & 0o777


def run_shell(body, expected_status=0):
    with tempfile.TemporaryDirectory(prefix='p49-preflight-') as directory:
        script = Path(directory) / 'check.sh'
        script.write_text('set -euo pipefail\n' + body)
        result = subprocess.run(['bash', str(script)], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, universal_newlines=True, timeout=75)
        require(result.returncode == expected_status, 'Notification transport/lifecycle check failed')
        return result.stdout.strip()


def _count_effective_active_jobs(qstat_stdout, allow_stalled_reroute_exclusion=False):
    source_text = qstat_stdout
    if 'Job Id:' not in source_text:
        # PBSPro overrides -f with compact table when -u is passed; query exact job IDs via qselect.
        try:
            qs = subprocess.run(['qselect', '-u', 'pr21vyci'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=20)
            if qs.returncode == 0:
                jids = [ln.strip() for ln in qs.stdout.splitlines() if ln.strip()]
                if not jids:
                    return 0, 0
                qf = subprocess.run(['qstat', '-f'] + jids, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=20)
                if qf.returncode == 0 and 'Job Id:' in qf.stdout:
                    source_text = qf.stdout
        except FileNotFoundError:
            pass
    stanzas = []
    cur = []
    for line in source_text.splitlines():
        if line.startswith('Job Id:'):
            if cur:
                stanzas.append('\n'.join(cur))
            cur = [line]
        elif cur:
            cur.append(line)
    if cur:
        stanzas.append('\n'.join(cur))
    total = 0
    effective = 0
    for stanza in stanzas:
        jm = re.search(r'^Job Id:\s*(\S+)', stanza, flags=re.MULTILINE)
        sm = re.search(r'\bjob_state\s*=\s*([QRHTWESB])\b', stanza)
        if not jm or not sm:
            continue
        jid = jm.group(1)
        state = sm.group(1)
        qm = re.search(r'\bqueue\s*=\s*(\S+)', stanza)
        qname = qm.group(1) if qm else ''
        total += 1
        if allow_stalled_reroute_exclusion and jid in STALLED_NORMAL_IMFD_JOB_IDS and state == 'Q' and qname == 'normal_imfdfkmq':
            continue
        effective += 1
    if total == 0:
        total = len(re.findall(r'\bjob_state\s*=\s*[Q R H T W E S B]\b', source_text))
        effective = total
    return total, effective


def _parse_pbs_walltime_seconds(text):
    m = re.search(r'resources_max\.walltime\s*=\s*(\d+):(\d{2}):(\d{2})', text)
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))


def _user_in_acl_groups(query_stdout):
    if 'acl_group_enable = True' not in query_stdout:
        return True
    grps = subprocess.run(['id', '-Gn'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=15)
    if grps.returncode != 0:
        return False
    held = set(grps.stdout.split())
    m = re.search(r'acl_groups\s*=\s*([\s\S]*?)(?:\n\s*[A-Za-z_]+(?:\.[A-Za-z_]+)?\s*=|$)', query_stdout)
    if not m:
        return False
    allowed = {tok.strip() for tok in m.group(1).replace(',', ' ').split() if tok.strip()}
    return bool(held & allowed)


def check(payload):
    global RUN
    if payload.get('batch', {}).get('adapter') in ('mode1-qualified-batch-v2', 'mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1', 'mode1-experimental-offset-v1', 'mode1-continuum-preanalysis-v1', 'mode1-pdas-iterative-v1', 'mode1-experimental-irrev-v1', 'mode1-experimental-12dof-v1', 'mode1-experimental-staggered-v1', 'mode1-five-hole-amor-v1', 'mode1-five-hole-amor-v2', 'mode1-five-hole-staggered-v1', 'five-hole-qualified-batch-v1', 'mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1', 'mode1-rc03v4-stage1-qualification-v1', G0_EXP5_ADAPTER):
        target=payload['batch'].get('remote_run_dir','')
        require(re.fullmatch(r'/scratch(?:9|temp)/pr21vyci/runs/mode1_[a-z0-9_/]+',target) and '..' not in target, 'Unsafe Mode-I scratch path')
        if payload.get('batch', {}).get('adapter') == G0_EXP5_ADAPTER:
            g0_cid = str(payload.get('batch', {}).get('g0_qualification_contract') or '')
            require(g0_cid in G0_EXP5_PREFLIGHT_PROFILES, 'Unknown EXP_V5 G0 contract: ' + g0_cid)
            g0_pf = G0_EXP5_PREFLIGHT_PROFILES[g0_cid]
            g0_jobs = payload.get('batch', {}).get('jobs') or []
            require(len(g0_jobs) == 1, 'EXP_V5 G0 requires exactly one job')
            require(g0_jobs[0].get('job_kind') == g0_pf['job_kind'] and g0_jobs[0].get('id') == g0_pf['job'],
                    'EXP_V5 G0 job_kind/id mismatch for contract ' + g0_cid)
            require(target == g0_pf['run_dir'], 'EXP_V5 G0 remote_run_dir mismatch for contract ' + g0_cid)
        RUN=_remote_fs_path(target)
    # Live scheduler capacity is a technical resource check, not an approval.
    active=subprocess.run(['qstat','-f','-u','pr21vyci'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,universal_newlines=True,timeout=20)
    require(active.returncode==0,'Cannot verify live scheduler capacity')
    g0_contract_id = str(payload.get('batch', {}).get('g0_qualification_contract') or '')
    is_g0_exp5_entryq = (
        payload.get('batch', {}).get('adapter') == G0_EXP5_ADAPTER
        and g0_contract_id in G0_EXP5_PREFLIGHT_PROFILES
        and G0_EXP5_PREFLIGHT_PROFILES[g0_contract_id].get('queue') == 'entryq'
    )
    allow_stalled_reroute = is_g0_exp5_entryq and g0_contract_id in STALLED_NORMAL_IMFD_REROUTE_CONTRACTS
    total_active_count, active_count = _count_effective_active_jobs(active.stdout, allow_stalled_reroute_exclusion=allow_stalled_reroute)
    is_case3_mc = payload.get('batch', {}).get('adapter') in ('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1')
    is_python_cn = payload.get('batch', {}).get('adapter') in ('mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1')
    if is_case3_mc:
        require(active_count == 0, 'Case 3 single-job scheduler exclusivity violated: active PBS job present')
    else:
        if allow_stalled_reroute:
            require(total_active_count < 8, 'Reroute total scheduler ceiling (>=8) reached')
    facts = {}
    queue = payload.get('submission_queue', 'entry_imfdfkmq')
    allowed_queues = ('entryq',) if is_g0_exp5_entryq else ('normal_imfdfkmq', 'entry_imfdfkmq')
    require(queue in allowed_queues, 'Unapproved queue')
    query = subprocess.run(['qstat', '-Qf', queue], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True, timeout=20)
    require(query.returncode == 0, 'Queue query failed')
    require('from_route_only = True' not in query.stdout,
            'Direct submission prohibited: use authorized routing queue')
    for key in ('enabled', 'started'):
        require(re.search(r'\b' + key + r'\s*=\s*True', query.stdout), 'Queue not ' + key)
    if queue == 'entry_imfdfkmq':
        require('queue_type = Route' in query.stdout and
                'normal_imfdfkmq' in query.stdout, 'Routing destination mismatch')
    elif queue == 'entryq':
        require('queue_type = Route' in query.stdout and
                re.search(r'\bshortq\b', query.stdout), 'entryq routing destination shortq missing')
        require(_user_in_acl_groups(query.stdout), 'User lacks ACL group access for entryq')
        sq = subprocess.run(['qstat', '-Qf', 'shortq'], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, universal_newlines=True, timeout=20)
        require(sq.returncode == 0, 'shortq query failed')
        require('queue_type = Execution' in sq.stdout and
                re.search(r'\benabled\s*=\s*True', sq.stdout) and
                re.search(r'\bstarted\s*=\s*True', sq.stdout), 'shortq execution queue not active')
        max_wt_s = _parse_pbs_walltime_seconds(sq.stdout)
        require(max_wt_s is not None and max_wt_s >= 12 * 3600, 'shortq max walltime below 12h')
        require(_user_in_acl_groups(sq.stdout), 'User lacks ACL group access for shortq')
    for name, digest in payload['files'].items():
        require(Path(name).name == name, 'Invalid package filename')
        path = RUN / name
        require(path.is_file(), 'Missing staged file: ' + name)
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        require(actual == digest.lower(), 'Staged hash mismatch: ' + name)
        facts[name] = actual

    manifest_filename = payload.get('manifest_filename')
    if manifest_filename:
        require(Path(manifest_filename).name == manifest_filename, 'Invalid manifest filename')
        mpath = RUN / manifest_filename
        require(mpath.is_file(), 'Missing staged runtime dependency (manifest): ' + manifest_filename)
        m_actual = hashlib.sha256(mpath.read_bytes()).hexdigest()
        require(m_actual == payload['manifest_sha256'].lower(), 'Staged manifest hash mismatch: ' + manifest_filename)

    batch = payload.get('batch')
    require(batch is not None, 'Batch specification required')
    if batch.get('runtime_source_hashes'):
        if batch.get('runtime_execution_model') == 'pinned-git-checkout':
            path = batch.get('pinned_checkout_path', '')
            commit = batch.get('pinned_checkout_commit', '')
            require(re.fullmatch(r'/home/pr21vyci/projects/adaptive-remeshing-worktrees/[a-z0-9_-]+', path),
                    'Unsafe isolated checkout path')
            require(re.fullmatch(r'[0-9a-f]{40}', commit), 'Full pinned commit required')
            checkout = Path(path).resolve(strict=True)
            require(str(checkout) == path and batch.get('runtime_root') == path,
                    'Checkout path must be canonical and equal runtime root')
            def git(*args):
                return subprocess.run(['git', *args], cwd=checkout, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, universal_newlines=True, timeout=30)
            rev = git('rev-parse', '--verify', 'HEAD')
            top = git('rev-parse', '--show-toplevel')
            detached = git('symbolic-ref', '-q', 'HEAD')
            status = git('status', '--porcelain', '--ignored', '--untracked-files=all')
            require(rev.returncode == 0 and rev.stdout.strip() == commit and
                    top.returncode == 0 and top.stdout.strip() == path and
                    detached.returncode == 1 and status.returncode == 0 and not status.stdout.strip(),
                    'Pinned checkout must be exact, detached and clean including ignored files')
            runtime_root = checkout
            facts['pinned_checkout_commit'] = commit
        else:
            require(not batch.get('runtime_execution_model'), 'Unknown Python runtime model')
            require(batch.get('runtime_root') == str(RUN / 'runtime'), 'Runtime must be isolated within exact package')
            runtime_root = RUN / 'runtime'
        for name, expected in batch['runtime_source_hashes'].items():
            require(not Path(name).is_absolute() and '..' not in Path(name).parts, 'Unsafe runtime dependency')
            source = (runtime_root / name).resolve(strict=True)
            require(runtime_root.resolve() in source.parents, 'Runtime dependency escapes its root')
            require(source.is_file() and hashlib.sha256(source.read_bytes()).hexdigest().upper() == expected.upper(), 'Staged runtime dependency changed: '+name)
    require((batch['batch_name'].startswith('MODE1_') or batch['batch_name'].startswith('M1_') or batch['batch_name'].startswith('FIVE_HOLE_')) and batch.get('scientific_scope') in ('MODE1', 'FIVE_HOLE'), 'Outside registered scientific scope (MODE1, FIVE_HOLE)')
    require(1 <= len(batch['jobs']) == batch['max_submissions'] <= 2, 'Invalid batch size')
    standalone_pin = standalone_solve_pin(batch)
    is_rc03v4_stage1 = (batch.get('adapter') == RC03V4_STAGE1_ADAPTER)
    rc03v4_binding = None
    if is_rc03v4_stage1:
        require(not standalone_pin, 'RC03 V4 stage-1 must not activate the standalone SOLVE route')
        rc03v4_binding = validate_rc03v4_stage1_preflight(batch, payload, facts)

    for job in batch['jobs']:
        pbs_path = RUN / job['pbs']
        require(pbs_path.is_file(), 'Missing PBS script: ' + job['pbs'])
        text = pbs_path.read_text()
        cpus = job.get('cpus', 1)
        if cpus == 1:
            select_directive = '#PBS -l select=1:ncpus=1:mem='+str(job['memory_gb'])+'gb'
        else:
            select_directive = '#PBS -l select=1:ncpus='+str(cpus)+':mpiprocs=1:ompthreads='+str(cpus)+':mem='+str(job['memory_gb'])+'gb'
        if is_python_cn:
            directives = ['#PBS -q entry_imfdfkmq', '#PBS -m abe',
                          '#PBS -M pr21vyci@mailserver.tu-freiberg.de',
                          select_directive,
                          '#PBS -l walltime='+('00:30:00' if is_rc03v4_stage1 else str(job['walltime_hours']).zfill(2)+':00:00'),
                          '#PBS -r n', 'cd "${RUN_DIR}"', 'notification_load_config',
                          'module load python/gcc/11.4.0/3.11.7',
                          'export OPENBLAS_NUM_THREADS=1', 'export OMP_NUM_THREADS=1',
                          'notification_install_terminal_trap', 'notify_start']
        else:
            exp_pbs_q = 'entryq' if is_g0_exp5_entryq else 'entry_imfdfkmq'
            directives = ['#PBS -q ' + exp_pbs_q, '#PBS -m abe',
                          '#PBS -M pr21vyci@mailserver.tu-freiberg.de',
                          select_directive,
                          '#PBS -l walltime='+('00:30:00' if is_rc03v4_stage1 else str(job['walltime_hours']).zfill(2)+':00:00'),
                          '#PBS -r n', 'cd "${RUN_DIR}"', 'notification_load_config', 'command -v ifort',
                          'module load gcc/11.4.0 intel/2024.2.0 abaqus/2023',
                          'notification_install_terminal_trap', 'notify_start']
        for directive in directives:
            require(directive in text, 'Batch PBS contract missing: ' + job['pbs'])
        require(subprocess.call(['bash', '-n', str(pbs_path)]) == 0,
                'Batch PBS syntax failure: ' + job['pbs'])
        if standalone_pin is not None:
            verify_standalone_pbs_contract(text, standalone_pin)
            if standalone_pin.get('pbs_sha256'):
                require(hashlib.sha256(text.encode('utf-8')).hexdigest().upper() == standalone_pin['pbs_sha256'].upper(), 'Standalone SOLVE PBS hash mismatch')
        if batch.get('adapter') == G0_EXP5_ADAPTER:
            g0_cid = str(batch.get('g0_qualification_contract') or '')
            require(g0_cid in G0_EXP5_PREFLIGHT_PROFILES, 'Unknown EXP_V5 G0 contract: ' + g0_cid)
            g0_pf = G0_EXP5_PREFLIGHT_PROFILES[g0_cid]
            require(job['input'] in facts and facts.get(g0_pf['uel_file'], '').upper() == g0_pf['uel_sha'],
                    'EXP_V5 G0 staged input or UEL mismatch')
            require(facts.get('job_notifications.sh', '').upper() == G0_EXP5_NOTIF_SHA
                    and facts.get('n2_execution_guard.py', '').upper() == G0_EXP5_WATCHDOG_SHA,
                    'EXP_V5 G0 notification or watchdog script hash mismatch')
            pbs_raw_sha = hashlib.sha256(pbs_path.read_bytes()).hexdigest().upper()
            require(job.get('job_kind') == g0_pf['job_kind']
                    and payload.get('manifest_sha256', '').upper() == g0_pf['manifest_sha']
                    and pbs_raw_sha == g0_pf['pbs_sha'],
                    'EXP_V5 G0 manifest or PBS hash mismatch for contract ' + g0_cid)
        if is_rc03v4_stage1:
            validate_rc03v4_stage1_preflight(batch, payload, facts, pbs_text=text)
        for m_auth in re.findall(r'open\(\s*["\']([A-Za-z0-9_.-]+AUTHORIZATION\.json)["\']', text):
            ap = RUN / m_auth
            require(ap.is_file(), 'Missing staged runtime dependency (manifest): ' + m_auth)
            require(hashlib.sha256(ap.read_bytes()).hexdigest().lower() == payload['manifest_sha256'].lower(),
                    'Staged manifest hash mismatch: ' + m_auth)
        for dep in re.findall(r'(?:source|python3?|cp\s+(?:-p\s+)?)\s+["\']?\$\{RUN_DIR\}/([A-Za-z0-9_.-]+)["\']?', text):
            if batch.get('adapter') == G0_EXP5_ADAPTER and dep == 'M1_G0_DC_BINDING.json':
                continue
            require((RUN / dep).is_file(), 'Missing staged runtime dependency: ' + dep)

    helper = RUN / 'job_notifications.sh'
    require(helper.is_file(), 'Missing staged notification helper')
    cfg = Path.home() / '.config/adaptive-remeshing/notifications.env'
    require(cfg.is_file() and _stat_mode(cfg) == 0o600,
            'Notification configuration must exist with mode 600')
    require(shutil.which('sendmail'), 'sendmail unavailable; email acceptance unverified')

    python_env = None
    prefix = 'export NOTIFICATION_CONFIG=' + str(cfg) + '\nsource ' + str(helper) + '\n'
    if is_python_cn:
        python_env_out = run_shell('''if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load python/gcc/11.4.0/3.11.7
python3 -c 'import numpy, scipy, matplotlib; print("PYOK", numpy.__version__, scipy.__version__, matplotlib.__version__)'
''')
        require('PYOK' in python_env_out, 'Python environment verification failed (numpy/scipy/matplotlib unavailable)')
        python_env = {'versions': python_env_out.strip().split()[-3:], 'raw': python_env_out.strip()}
    else:
        run_shell('''if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort
''')

    lifecycle = prefix + '''
notification_send_telegram() { printf '%s\\n' "$1" >> "$CAPTURE"; }
notification_send_email() { :; }
export PBS_JOBID=PREFLIGHT_TEST PBS_JOBNAME=P49_PREFLIGHT_TEST
notify_submitted PREFLIGHT_TEST P49_PREFLIGHT_TEST Synthetic
notify_start
notify_completed P49_PREFLIGHT_TEST PREFLIGHT_TEST 0
notify_failed P49_PREFLIGHT_TEST PREFLIGHT_TEST 1 0
notify_terminated P49_PREFLIGHT_TEST PREFLIGHT_TEST TERM 0
NOTIFICATION_TERMINAL_SENT=0
notification_terminal_trap 0
notification_terminal_trap 0
'''
    with tempfile.TemporaryDirectory(prefix='p49-events-') as directory:
        capture = Path(directory) / 'events'
        run_shell('export CAPTURE=' + str(capture) + '\n' + lifecycle)
        text = capture.read_text()
        for event, count in [('SUBMITTED', 1), ('STARTED', 1), ('COMPLETED', 2),
                             ('FAILED', 1), ('TERMINATED', 1)]:
            require(text.count(' - ' + event + ']') == count,
                    'Lifecycle/exactly-once contract failed: ' + event)
        for ending, rc, event in [('exit 0', 0, 'COMPLETED'),
                                 ('exit 1', 1, 'FAILED'),
                                 ('kill -TERM $$', 143, 'TERMINATED')]:
            capture.write_text('')
            run_shell('export CAPTURE=' + str(capture) + '\n' + prefix + '''
notification_send_telegram() { printf '%s\\n' "$1" >> "$CAPTURE"; }
notification_send_email() { :; }
export PBS_JOBID=PREFLIGHT_TEST PBS_JOBNAME=P49_PREFLIGHT_TEST
notification_install_terminal_trap
''' + ending + '\n', expected_status=rc)
            require(capture.read_text().count(' - ' + event + ']') == 1,
                    'Installed terminal trap failed: ' + event)

    # Real transport tests: helper requires Telegram HTTP 200 and JSON ok=true.
    run_shell(prefix + '''
unset NOTIFICATION_MOCK_TELEGRAM NOTIFICATION_MOCK_FAIL
notification_load_config
notification_send_telegram_once 'Package 49 authorization PREFLIGHT TEST; no PBS job submitted.'
notification_send_email_once 'Package 49 authorization PREFLIGHT TEST' 'No PBS job submitted. Mail transport verification.'
''')

    # Bind actual checked datacheck artifacts to the unchanged candidate inputs.
    datachecks={}
    for job in batch['jobs']:
        if standalone_pin is not None and job.get('job_kind') == 'SOLVE' and not job.get('depends_on'):
            # Case 3 standalone SOLVE: the predecessor datacheck was executed
            # outside this manifest. Verify the STAGED accepted predecessor
            # evidence bytes against the pinned identity before accepting it.
            if standalone_pin.get('predecessor_schema') == 'B45K_ATTEMPT_LOCAL_RAW_HASH_CLOSURE_V1':
                def staged_json(file_key, sha_key):
                    name = standalone_pin[file_key]
                    require(name in facts, 'Accepted external predecessor evidence not staged: ' + name)
                    require(facts[name] == standalone_pin[sha_key].lower(),
                            'Accepted external predecessor evidence staged hash mismatch: ' + name)
                    raw = (RUN / name).read_bytes()
                    require(hashlib.sha256(raw).hexdigest().upper()
                            == standalone_pin[sha_key].upper(),
                            'Accepted external predecessor evidence hash mismatch: ' + name)
                    return json.loads(raw.decode('utf-8'))
                closure = staged_json('predecessor_receipt_file', 'predecessor_receipt_sha256')
                require(str(closure.get('job_id') or '') == standalone_pin['external_predecessor_pbs_job_id'],
                        'External predecessor PBS job id mismatch')
                require(str(closure.get('verdict') or '') == 'CLOSED',
                        'External predecessor raw-hash closure verdict is not CLOSED')
                require(str(closure.get('attempt_dir') or '').rstrip('/')
                        == standalone_pin['external_predecessor_attempt_dir'].rstrip('/'),
                        'External predecessor raw-hash closure attempt dir mismatch')
                matches = closure.get('matches_expected') or {}
                require(matches.get(job['input']) is True and matches.get(job['user_subroutine']) is True,
                        'External predecessor raw-hash closure deck/UEL match not affirmative')
                shas = closure.get('sha256') or {}
                for name, expected in (
                        (job['input'], standalone_pin['input_sha256']),
                        (job['user_subroutine'], standalone_pin['uel_sha256']),
                        ('C3_B45K_RIKS_DC.dat', standalone_pin['predecessor_dat_sha256']),
                        ('C3_B45K_RIKS_DC.msg', standalone_pin['predecessor_msg_sha256']),
                        ('C3_B45K_RIKS_DC_stdout.log', standalone_pin['predecessor_stdout_sha256']),
                        ('C3_B45K_RIKS_DC_exec_record.json', standalone_pin['predecessor_exec_record_sha256']),
                        ('uel_energy_balance.csv', standalone_pin['predecessor_energy_sha256'])):
                    require(str(shas.get(name) or '').lower() == expected.lower(),
                            'External predecessor raw-hash closure hash mismatch: ' + name)
                require(facts[job['input']] == standalone_pin['input_sha256'].lower()
                        and facts[job['user_subroutine']] == standalone_pin['uel_sha256'].lower(),
                        'External predecessor deck/UEL staged hash mismatch')
                outcome = staged_json('predecessor_outcome_file', 'predecessor_outcome_sha256')
                require(str(outcome.get('pbs_job_id') or '')
                        == standalone_pin['external_predecessor_pbs_job_id']
                        and outcome.get('job_state') == 'F' and outcome.get('exit_status') == 0
                        and outcome.get('verdict') == 'PASS',
                        'External predecessor outcome record is not an accepted completed datacheck')
                oev = outcome.get('evidence') or {}
                require('ANALYSIS DATACHECK COMPLETE' in str(oev.get('dat') or ''),
                        'External predecessor outcome DAT banner missing')
                require('Abaqus JOB C3_B45K_RIKS_DC COMPLETED' in str(oev.get('stdout') or ''),
                        'External predecessor outcome stdout banner missing')
                require(('reservation_id ' + standalone_pin['external_predecessor_reservation'])
                        in str(oev.get('exec_record') or ''),
                        'External predecessor outcome compute reservation mismatch')
                verification = staged_json('predecessor_attempt_verification_file',
                                           'predecessor_attempt_verification_sha256')
                require(str(verification.get('job') or '')
                        == standalone_pin['external_predecessor_pbs_job_id']
                        and str(verification.get('attempt_dir') or '').rstrip('/')
                        == standalone_pin['external_predecessor_attempt_dir'].rstrip('/')
                        and str(verification.get('correlation') or '')
                        == standalone_pin.get('predecessor_verification_correlation_id', standalone_pin['authorization_correlation_id']),
                        'External predecessor attempt-local verification identity mismatch')
                require(verification.get('match') is True
                        and verification.get('datacheck_completed') is True
                        and verification.get('datacheck_repeated') is False
                        and verification.get('error_lines') == 0
                        and str(verification.get('decision_B') or '') == 'ACCEPT'
                        and str(verification.get('decision_A') or '').upper().startswith('GRANT'),
                        'External predecessor attempt-local verification outcome invalid')
                executed_hashes = verification.get('executed_hashes') or {}
                require(str(executed_hashes.get(job['input']) or '').lower()
                        == standalone_pin['input_sha256'].lower()
                        and str(executed_hashes.get(job['user_subroutine']) or '').lower()
                        == standalone_pin['uel_sha256'].lower(),
                        'External predecessor attempt-local executed hash mismatch')
                artifacts = set(verification.get('artifacts_present') or [])
                require({'C3_B45K_RIKS_DC.dat', 'C3_B45K_RIKS_DC.msg',
                         'C3_B45K_RIKS_DC_exec_record.json', 'C3_B45K_RIKS_DC_stdout.log'}
                        <= artifacts,
                        'External predecessor attempt-local artifacts missing')
                submission = staged_json('predecessor_submission_receipt_file',
                                         'predecessor_submission_receipt_sha256')
                require(str(submission.get('pbs_job_id') or '')
                        == standalone_pin['external_predecessor_pbs_job_id']
                        and str(submission.get('candidate_sha256') or '').lower()
                        == standalone_pin['input_sha256'].lower()
                        and str(submission.get('uel_sha256') or '').lower()
                        == standalone_pin['uel_sha256'].lower()
                        and str(submission.get('pbs_sha256') or '').upper()
                        == standalone_pin['predecessor_executed_pbs_sha256'].upper(),
                        'External predecessor submission receipt identity/hash mismatch')
                datachecks[job['id']] = {
                    'status': 'EXTERNAL_PREDECESSOR_ACCEPTED', 'job_kind': 'SOLVE',
                    'external_predecessor': True,
                    'input_sha256': facts[job['input']],
                    'dat_sha256': standalone_pin['predecessor_dat_sha256'].lower(),
                    'receipt_sha256': standalone_pin['predecessor_receipt_sha256'].upper(),
                    'receipt_reservation_id': standalone_pin['external_predecessor_reservation'],
                    'receipt_pbs_job_id': standalone_pin['external_predecessor_pbs_job_id'],
                    'artifact_hashes': {
                        'dat': standalone_pin['predecessor_dat_sha256'].lower(),
                        'msg': standalone_pin['predecessor_msg_sha256'].lower(),
                        'stdout': standalone_pin['predecessor_stdout_sha256'].lower(),
                        'exec_record': standalone_pin['predecessor_exec_record_sha256'].lower(),
                        'energy': standalone_pin['predecessor_energy_sha256'].lower(),
                        'inp': facts[job['input']],
                        'uel': facts[job['user_subroutine']],
                    },
                }
                continue
            rf = standalone_pin['predecessor_receipt_file']
            require(rf in facts, 'Accepted external predecessor receipt not staged')
            rbytes = (RUN / rf).read_bytes()
            require(hashlib.sha256(rbytes).hexdigest().upper()
                    == standalone_pin['predecessor_receipt_sha256'].upper(),
                    'Accepted external predecessor receipt hash mismatch')
            rcpt = json.loads(rbytes.decode('utf-8'))
            require(str(rcpt.get('pbs_job_id') or '') == standalone_pin['external_predecessor_pbs_job_id'],
                    'External predecessor PBS job id mismatch')
            ev = rcpt.get('evidence') or {}
            require(str(ev.get('reservation') or '') == standalone_pin['external_predecessor_reservation'],
                    'External predecessor reservation mismatch')
            require(str(rcpt.get('deck_sha256') or '').lower()
                    == standalone_pin['input_sha256'].lower() == facts[job['input']],
                    'External predecessor deck hash mismatch')
            require(str(rcpt.get('uel_sha256') or '').lower()
                    == standalone_pin['uel_sha256'].lower(),
                    'External predecessor UEL hash mismatch')
            require(str(((rcpt.get('executed_package') or {}).get('manifest_sha256')) or '').upper()
                    == standalone_pin['external_predecessor_executed_manifest_sha256'].upper(),
                    'External predecessor executed manifest mismatch')
            require(ev.get('rc') == 0 and ev.get('banner') == 'ANALYSIS DATACHECK COMPLETE',
                    'External predecessor datacheck not accepted')
            require(str(ev.get('dat_sha256') or '').lower()
                    == standalone_pin['predecessor_dat_sha256'].lower(),
                    'External predecessor DAT hash mismatch')
            require('DATACHECK_PASSED' in str(rcpt.get('classification') or ''),
                    'External predecessor compliance classification missing')
            require((rcpt.get('accounting') or {}).get('ledger_reconciled') is True,
                    'External predecessor not reconciled')
            datachecks[job['id']] = {
                'status': 'EXTERNAL_PREDECESSOR_ACCEPTED', 'job_kind': 'SOLVE',
                'external_predecessor': True,
                'input_sha256': facts[job['input']],
                'dat_sha256': standalone_pin['predecessor_dat_sha256'].lower(),
                'receipt_sha256': hashlib.sha256(rbytes).hexdigest().upper(),
                'receipt_reservation_id': standalone_pin['external_predecessor_reservation'],
                'receipt_pbs_job_id': standalone_pin['external_predecessor_pbs_job_id'],
                'artifact_hashes': {
                    'dat': standalone_pin['predecessor_dat_sha256'].lower(),
                    'msg': str(ev.get('msg_sha256') or '').lower(),
                    'inp': facts[job['input']],
                    'uel': facts[job['user_subroutine']],
                },
            }
            continue
        if is_rc03v4_stage1:
            rc03v4_binding = validate_rc03v4_stage1_preflight(batch, payload, facts)
            require(job['input'] in facts, 'Unbound RC03 V4 stage-1 input')
            datachecks[job['id']] = {
                'status': 'RC03V4_STAGE1_READY', 'job_kind': 'DATACHECK',
                'input_sha256': facts[job['input']], 'dat_sha256': None,
                'rc03v4_stage1_binding': rc03v4_binding,
                'contract_files': list(RC03V4_CONTRACT_FILES),
            }
            continue
        if batch.get('adapter') == G0_EXP5_ADAPTER:
            g0_pf = G0_EXP5_PREFLIGHT_PROFILES[str(batch.get('g0_qualification_contract') or '')]
            if job.get('job_kind') == 'DATACHECK':
                datachecks[job['id']] = {'status': 'BOOTSTRAP_READY', 'job_kind': 'DATACHECK', 'input_sha256': facts[job['input']], 'dat_sha256': None}
                continue
            rcpt_path = RUN / 'g0_stage1_terminal_receipt.json'
            require(rcpt_path.is_file(), 'G0 Stage-2 missing authenticated g0_stage1_terminal_receipt.json (no blind DAT fallback)')
            rcpt = json.loads(rcpt_path.read_text(encoding='utf-8'))
            dc_run_dir = g0_pf['dc_run_dir']
            dc_job = g0_pf['dc_job']
            require(rcpt.get('schema') == 'G0_EXP5_STAGE1_TERMINAL_RECEIPT_V3'
                    and rcpt.get('contract_id') == g0_pf['dc_contract_id']
                    and rcpt.get('reservation_id') == g0_pf['dc_reservation_id']
                    and rcpt.get('job') == dc_job
                    and rcpt.get('run_dir') == dc_run_dir
                    and str(rcpt.get('manifest_sha256') or '').upper() == g0_pf['dc_manifest_sha']
                    and rcpt.get('exit_status') == 0 and rcpt.get('datacheck_complete') is True
                    and rcpt.get('submission_receipt_verified') is True
                    and rcpt.get('scheduler_terminal_verified') is True
                    and rcpt.get('notification_verified') is True
                    and re.fullmatch(r'\d+\.mmaster02', str(rcpt.get('pbs_job_id') or ''))
                    and str(rcpt.get('attempt_id') or '').startswith(g0_pf['dc_attempt_prefix'] + str(rcpt.get('pbs_job_id') or ''))
                    and rcpt.get('remote_attempt_dat_path') == f"{dc_run_dir}/attempts/{rcpt.get('attempt_id')}/{dc_job}.dat"
                    and rcpt.get('remote_dat_path') == f"{dc_run_dir}/{dc_job}.dat"
                    and re.fullmatch(r'[0-9A-Fa-f]{64}', str(rcpt.get('command_sha256') or ''))
                    and re.fullmatch(r'[0-9A-Fa-f]{64}', str(rcpt.get('deck_sha256') or ''))
                    and re.fullmatch(r'[0-9A-Fa-f]{64}', str(rcpt.get('uel_sha256') or ''))
                    and re.fullmatch(r'[0-9A-Fa-f]{64}', str(rcpt.get('dat_sha256') or ''))
                    and re.fullmatch(r'[0-9A-Fa-f]{64}', str(rcpt.get('exec_record_sha256') or ''))
                    and re.fullmatch(r'[0-9A-Fa-f]{64}', str(rcpt.get('dc_guard_receipt_sha256') or ''))
                    and re.fullmatch(r'[0-9A-Fa-f]{64}', str(rcpt.get('scheduler_terminal_sha256') or ''))
                    and re.fullmatch(r'[0-9A-Fa-f]{64}', str(rcpt.get('notification_evidence_sha256') or ''))
                    and re.fullmatch(r'[0-9A-Fa-f]{64}', str(rcpt.get('stdout_sha256') or ''))
                    and re.fullmatch(r'[0-9A-Fa-f]{64}', str(rcpt.get('receipt_sha256') or '')),
                    'G0 Stage-1 terminal receipt incomplete/unauthenticated')
            _rcpt_core = {
                'schema': rcpt.get('schema'),
                'contract_id': rcpt.get('contract_id'),
                'manifest_sha256': str(rcpt.get('manifest_sha256') or '').upper(),
                'reservation_id': rcpt.get('reservation_id'),
                'controller_res_id': rcpt.get('controller_res_id'),
                'pbs_job_id': rcpt.get('pbs_job_id'),
                'job': rcpt.get('job'),
                'attempt_id': rcpt.get('attempt_id'),
                'command_sha256': str(rcpt.get('command_sha256') or '').upper(),
                'run_dir': rcpt.get('run_dir'),
                'deck_sha256': str(rcpt.get('deck_sha256') or '').upper(),
                'uel_sha256': str(rcpt.get('uel_sha256') or '').upper(),
                'exit_status': rcpt.get('exit_status'),
                'datacheck_complete': rcpt.get('datacheck_complete'),
                'remote_attempt_dat_path': rcpt.get('remote_attempt_dat_path'),
                'remote_dat_path': rcpt.get('remote_dat_path'),
                'dat_sha256': str(rcpt.get('dat_sha256') or '').upper(),
                'exec_record_sha256': str(rcpt.get('exec_record_sha256') or '').upper(),
                'dc_guard_receipt_sha256': str(rcpt.get('dc_guard_receipt_sha256') or '').upper(),
                'scheduler_terminal_sha256': str(rcpt.get('scheduler_terminal_sha256') or '').upper(),
                'notification_evidence_sha256': str(rcpt.get('notification_evidence_sha256') or '').upper(),
                'stdout_sha256': str(rcpt.get('stdout_sha256') or '').upper(),
                'submission_receipt_verified': bool(rcpt.get('submission_receipt_verified')),
                'scheduler_terminal_verified': bool(rcpt.get('scheduler_terminal_verified')),
                'notification_verified': bool(rcpt.get('notification_verified')),
            }
            _expected_rcpt_sha = hashlib.sha256(json.dumps(_rcpt_core, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest().upper()
            require(str(rcpt['receipt_sha256']).upper() == _expected_rcpt_sha, 'G0 Stage-1 terminal receipt digest tampered/invalid')
            attempt_guard_p = _remote_fs_path(f"{dc_run_dir}/attempts/{rcpt['attempt_id']}/G0_EXP5_DATACHECK_RECEIPT.json")
            require(attempt_guard_p.is_file(), 'G0 Stage-1 remote attempt guard receipt missing: ' + str(attempt_guard_p))
            require(hashlib.sha256(attempt_guard_p.read_bytes()).hexdigest().upper() == str(rcpt['dc_guard_receipt_sha256']).upper(),
                    'G0 Stage-1 remote attempt guard receipt hash mismatch')
            dc_p = _remote_fs_path(str(rcpt.get('remote_attempt_dat_path') or ''))
            require(dc_p.is_file(), 'G0 Stage-1 DAT in authenticated remote attempt directory missing: ' + str(dc_p))
            dc_bytes = dc_p.read_bytes()
            dc_sha = hashlib.sha256(dc_bytes).hexdigest()
            require(dc_sha.upper() == str(rcpt['dat_sha256']).upper(),
                    'G0 Stage-1 DAT hash disagrees with authenticated terminal receipt')
            dc_txt = dc_bytes.decode(errors='replace')
            require('ANALYSIS DATACHECK COMPLETE' in dc_txt and '***ERROR' not in dc_txt
                    and g0_pf['deck_heading'] in dc_txt,
                    'G0 Stage-1 datacheck incomplete, error, or foreign DAT')
            datachecks[job['id']] = {
                'status': 'PASS',
                'job_kind': 'SOLVE',
                'input_sha256': facts[job['input']],
                'remote_attempt_dat_path': str(rcpt['remote_attempt_dat_path']),
                'dat_sha256': dc_sha,
                'receipt_sha256': str(rcpt['receipt_sha256']),
            }
            continue
        if is_python_cn:
            require(job['input'] in facts, 'Unbound Python entrypoint input')
            datachecks[job['id']] = {'status':'PYTHON_ENV_PASS', 'input_sha256':facts[job['input']],
                                     'dependency_hashes':{d: facts[d] for d in job.get('dependency_files',[]) if d in facts},
                                     'python_env': python_env or {}}
            continue
        require(Path(job['datacheck']).name == job['datacheck'], 'Unsafe datacheck filename')
        dat_file=RUN/job['datacheck']
        # R2 job-scoped bootstrap predicate (iter30 APPROVE): used ONLY at this branch.
        is_bootstrap_dc = (job.get('job_kind') == 'DATACHECK_BOOTSTRAP' and payload.get('batch', {}).get('adapter') in ('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1', 'mode1-qualified-batch-v2') and not job.get('depends_on'))
        if is_bootstrap_dc:
            require(job['input'] in facts, 'Unbound datacheck input')
            dc_rec = {'status':'BOOTSTRAP_READY','job_kind':'DATACHECK_BOOTSTRAP','input_sha256':facts[job['input']],'dat_sha256':None}
            if dat_file.is_file():
                dbytes = dat_file.read_bytes()
                dtxt = dbytes.decode(errors='replace')
                if 'ANALYSIS DATACHECK COMPLETE' in dtxt and '***ERROR' not in dtxt:
                    dc_rec['dat_sha256'] = hashlib.sha256(dbytes).hexdigest()
            datachecks[job['id']] = dc_rec
            continue
        if is_case3_mc and not dat_file.is_file() and job.get('depends_on'):
            require(job['input'] in facts, 'Unbound solve input')
            datachecks[job['id']] = {'status':'PENDING_PREDECESSOR_DATACHECK','job_kind':'SOLVE','input_sha256':facts[job['input']],'dat_sha256':None}
            continue
        require(dat_file.is_file(), 'Datacheck output missing: '+job['datacheck'])
        data=dat_file.read_bytes()
        text=data.decode(errors='replace')
        require('ANALYSIS DATACHECK COMPLETE' in text and '***ERROR' not in text, 'Datacheck failed')
        require(job['input'] in facts,'Unbound datacheck input')
        entry = {'status':'PASS','input_sha256':facts[job['input']], 'dat_sha256':hashlib.sha256(data).hexdigest()}
        if is_case3_mc:
            rcpt_path = RUN / 'N2_DATACHECK_RECEIPT.json'
            require(rcpt_path.is_file(), 'Missing N2_DATACHECK_RECEIPT.json on compute scratch')
            rcpt_bytes = rcpt_path.read_bytes()
            rcpt = json.loads(rcpt_bytes.decode('utf-8'))
            require(rcpt.get('passed') is True and rcpt.get('dc_rc') == 0 and rcpt.get('solver_process_exited') is True and rcpt.get('timed_out_reason') is None, 'N2_DATACHECK_RECEIPT failed')
            require(str(rcpt.get('manifest_sha256','')).upper() == payload['manifest_sha256'].upper(), 'DC receipt manifest mismatch')
            require(bool(rcpt.get('reservation_id')), 'DC receipt missing mandatory reservation_id')
            require(bool(str(rcpt.get('pbs_job_id') or '').strip()), 'DC receipt missing mandatory pbs_job_id')
            require(str(rcpt.get('inp_sha256','')).lower() == facts[job['input']], 'DC receipt input hash mismatch')
            art_hashes = {}
            for ak, pk, hk in (
                ('dat', 'dc_dat_path', 'dat_sha256'),
                ('msg', 'dc_msg_path', 'msg_sha256'),
                ('stdout', 'dc_stdout_path', 'stdout_sha256'),
                ('exec_record', 'exec_record_path', 'exec_record_sha256'),
                ('inp', 'attempt_inp_path', 'inp_sha256'),
                ('uel', 'attempt_uel_path', 'uel_sha256'),
            ):
                ap = Path(rcpt.get(pk) or '')
                eh = str(rcpt.get(hk) or '').upper()
                require(ap.is_file() and hashlib.sha256(ap.read_bytes()).hexdigest().upper() == eh, 'DC receipt reopened artifact hash mismatch: ' + ak)
                art_hashes[ak] = eh.lower()
            entry['job_kind'] = 'SOLVE'
            entry['receipt_sha256'] = hashlib.sha256(rcpt_bytes).hexdigest().upper()
            entry['receipt_reservation_id'] = rcpt.get('reservation_id')
            entry['receipt_pbs_job_id'] = rcpt.get('pbs_job_id')
            entry['artifact_hashes'] = art_hashes
        datachecks[job['id']] = entry
        for extra in job.get('additional_datachecks', []):
            require(Path(extra).name == extra, 'Unsafe additional datacheck')
            require(extra.endswith('.dat'), 'Additional datacheck must be a DAT file')
            inp = extra[:-4] + '.inp'
            require(inp in facts, 'Unbound additional datacheck input')
            extra_path = RUN / extra
            require(extra_path.is_file(), 'Additional datacheck missing: '+extra)
            extra_data = extra_path.read_bytes()
            extra_text = extra_data.decode(errors='replace')
            require('ANALYSIS DATACHECK COMPLETE' in extra_text and '***ERROR' not in extra_text, 'Additional datacheck failed')
            datachecks[job['id']].setdefault('additional', {})[extra] = {'status':'PASS', 'input_sha256':facts[inp], 'dat_sha256':hashlib.sha256(extra_data).hexdigest()}

    adapter_name = payload.get('batch', {}).get('adapter', 'mode1-qualified-batch-v2')
    if is_rc03v4_stage1:
        dc_summary_status = 'RC03V4_STAGE1_READY'
    elif standalone_pin is not None:
        dc_summary_status = 'EXTERNAL_PREDECESSOR_ACCEPTED'
    elif adapter_name == G0_EXP5_ADAPTER:
        dc_summary_status = datachecks[batch['jobs'][0]['id']]['status']
    elif is_python_cn:
        dc_summary_status = 'PYTHON_ENV_PASS'
    else:
        dc_summary_status = 'BOOTSTRAP_DC_READY__SOLVE_PENDING' if any(isinstance(v, dict) and v.get('status') == 'PENDING_PREDECESSOR_DATACHECK' for v in datachecks.values()) else 'PASS_BOTH'
    proof = dict(active_job_count=active_count, adapter_contract=adapter_name, datachecks=datachecks,
                batch_spec_sha256=hashlib.sha256(json.dumps(batch,sort_keys=True,separators=(",",":")).encode()).hexdigest(), passed=True, pbs_email_verified=True, telegram_verified=True,
                submission_queue=queue, queue_access_preflight='PASS',
                compiler_environment='PASS_LOGIN_NODE',
                python_environment=python_env or {},
                datacheck_verified=dc_summary_status,
                candidate_manifest_sha256=payload['manifest_sha256'],
                authorized_command_sha256=payload['command_sha256'],
                checked_at=datetime.now(timezone.utc).isoformat(),
                config_path=str(cfg), config_mode='600', file_hashes=facts,
                helper_sha256=hashlib.sha256(helper.read_bytes()).hexdigest(),
                email_evidence='sendmail accepted test message; PBS abe directives verified',
                telegram_notification_contract='PASS_LOGIN_NODE',
                compute_node_delivery='UNRESOLVED', lifecycle_tests='PASS')
    if is_rc03v4_stage1:
        proof['rc03v4_stage1_binding'] = rc03v4_binding
    return proof


if __name__ == '__main__':
    import base64
    import gzip
    import sys
    try:
        data = base64.b64decode(sys.argv[1], validate=True)
        payload = json.loads(gzip.decompress(data) if data.startswith(b'\x1f\x8b') else data)
        print(json.dumps(check(payload)))
    except Exception as error:
        print(json.dumps({'passed': False, 'reason': str(error)}))
        sys.exit(1)
