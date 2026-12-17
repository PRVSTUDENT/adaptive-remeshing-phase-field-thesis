#!/usr/bin/env python
"""EXP_V5 G0 Patch Exact Experimental Qualification Adapter and Trust Root.

ISOLATED CANDIDATE under results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/.
NOT deployed to live scripts/hpc/ pending independent review.

Narrowly pins exclusively the small G0 native patch (PK_EXP5_PATCH_EQ_Q1_DC
and PK_EXP5_PATCH_EQ_Q1) using isolated EXP_V5 (457CBAA0..., anchor 71DCF4AD...),
authenticates Stage-1 -> Stage-2 binding against production controller
submission receipts (MODE1_BATCH_SUBMISSIONS.json), scheduler terminal observation
(qstat -xf), watchdog exec_record, DAT provenance, and notification payload, and
preserves FROZEN_UEL CE8D5EDC, B45K_V6, and RC03_V4_R3 completely untouched.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

G0_ADAPTER = "mode1-exp-v5-g0-patch-v1"
G0_TECHNICAL_STAGE = "G0_EXP5_PATCH_EQ_Q1_QUALIFICATION"
G0_CAMPAIGN = "CROSSBENCH_EXP_V5_G0"

G0_DC_CONTRACT_ID = "EXP_V5_G0_PATCH_DC_EXACT_BINDING_V1"
G0_SOLVE_CONTRACT_ID = "EXP_V5_G0_PATCH_SOLVE_EXACT_BINDING_V1"
G0_R1_DC_CONTRACT_ID = "EXP_V5_R1_G0_PATCH_DC_EXACT_BINDING_V1"
G0_R1_SOLVE_CONTRACT_ID = "EXP_V5_R1_G0_PATCH_SOLVE_EXACT_BINDING_V1"
P0_C1_R1_V2_DC_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V2_DC_EXACT_BINDING_V1"
P0_C1_R1_V2_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V2_SOLVE_EXACT_BINDING_V1"
P0_C1_R1_V3_DC_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V3_DC_EXACT_BINDING_V1"
P0_C1_R1_V3_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V3_SOLVE_EXACT_BINDING_V1"
P0_C1_R1_V4_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V4_SOLVE_EXACT_BINDING_V1"
LANE_B_G0_RESTART_DC_CONTRACT_ID = "PK_EXP5R1_PATCH_RESTART_V1_DC_EXACT_BINDING_V1"
LANE_B_P1_CASE2_DC_CONTRACT_ID = "PK_C2_C00_EXP5R1_DONOR_DC_EXACT_BINDING_V1"
LANE_B_P2_CASE4_7HOLE_DC_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_DC_EXACT_BINDING_V1"
P0_C1_R1_V4_ENTRYQ_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V4_ENTRYQ_SOLVE_EXACT_BINDING_V1"
LANE_B_G0_RESTART_ENTRYQ_DC_CONTRACT_ID = "PK_EXP5R1_PATCH_RESTART_V1_ENTRYQ_DC_EXACT_BINDING_V1"
LANE_B_P1_CASE2_ENTRYQ_DC_CONTRACT_ID = "PK_C2_C00_EXP5R1_DONOR_ENTRYQ_DC_EXACT_BINDING_V1"
LANE_B_P2_CASE4_7HOLE_ENTRYQ_DC_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_DC_EXACT_BINDING_V1"
LANE_B_P1_CASE2_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C2_C00_EXP5R1_DONOR_ENTRYQ_EXACT_BINDING_V1"
LANE_B_P2_CASE4_7HOLE_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_EXACT_BINDING_V1"
LANE_B_P1_CASE2_V2_ENTRYQ_DC_CONTRACT_ID = "PK_C2_C00_EXP5R1_DONOR_V2_ENTRYQ_DC_EXACT_BINDING_V1"
LANE_B_P2_CASE4_7HOLE_V2_ENTRYQ_DC_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_ENTRYQ_DC_EXACT_BINDING_V1"
LANE_B_G0_RESTART_V2_ENTRYQ_DC_CONTRACT_ID = "PK_EXP5R1_PATCH_RESTART_V2_ENTRYQ_DC_EXACT_BINDING_V1"
P0_C1_R1_V5_ENTRYQ_DC_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_DC_EXACT_BINDING_V1"
LANE_B_P1_CASE2_V2_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C2_C00_EXP5R1_DONOR_V2_ENTRYQ_EXACT_BINDING_V1"
LANE_B_P2_CASE4_7HOLE_V2_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_ENTRYQ_EXACT_BINDING_V1"
LANE_B_G0_RESTART_V2_ENTRYQ_SOLVE_CONTRACT_ID = "PK_EXP5R1_PATCH_RESTART_V2_ENTRYQ_EXACT_BINDING_V1"
P0_C1_R1_V5_ENTRYQ_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_SOLVE_EXACT_BINDING_V1"
P0_C1_R1_V6_ENTRYQ_DC_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V6_ENTRYQ_DC_EXACT_BINDING_V1"
LANE_B_P1_CASE2_V3_ENTRYQ_DC_CONTRACT_ID = "PK_C2_C00_EXP5R1_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1"
LANE_B_P2_CASE4_7HOLE_V3_ENTRYQ_DC_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1"
P0_C1_R1_V6_ENTRYQ_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V6_ENTRYQ_SOLVE_EXACT_BINDING_V1"
LANE_B_P1_CASE2_V3_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C2_C00_EXP5R1_DONOR_V3_ENTRYQ_EXACT_BINDING_V1"
LANE_B_P2_CASE4_7HOLE_V3_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_EXACT_BINDING_V1"
LANE_B_P1_CASE2_V3_NOLS_ENTRYQ_DC_CONTRACT_ID = "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_ENTRYQ_DC_EXACT_BINDING_V1"
P0_C1_R1_V6_NOLS_ENTRYQ_DC_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_DC_EXACT_BINDING_V1"
LANE_B_P1_CASE2_V3_NOLS_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_ENTRYQ_EXACT_BINDING_V1"
P0_C1_R1_V6_NOLS_ENTRYQ_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_SOLVE_EXACT_BINDING_V1"
LANE_B_P1_CASE2_V4_R2_ENTRYQ_DC_CONTRACT_ID = "PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1"
LANE_B_P1_CASE2_V4_R2_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_EXACT_BINDING_V1"
P0_C1_R2_V7_ENTRYQ_DC_CONTRACT_ID = "EXP_V5_R2_P0_C1_C00_V7_ENTRYQ_DC_EXACT_BINDING_V1"
LANE_B_P2_CASE4_7HOLE_V4_R2_ENTRYQ_DC_CONTRACT_ID = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1"
P0_C1_R2_V7_ENTRYQ_SOLVE_CONTRACT_ID = "EXP_V5_R2_P0_C1_C00_V7_ENTRYQ_SOLVE_EXACT_BINDING_V1"
LANE_B_P2_CASE4_7HOLE_V4_R2_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_EXACT_BINDING_V1"
LANE_B_P2_CASE4_7HOLE_V5_R2_ENTRYQ_DC_CONTRACT_ID = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_ENTRYQ_DC_EXACT_BINDING_V1"
LANE_B_P1_CASE2_C01_EARLY_U0055_R2_ENTRYQ_DC_CONTRACT_ID = "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC_EXACT_BINDING_V1"
LANE_B_P2_CASE4_7HOLE_V5_R2_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_ENTRYQ_EXACT_BINDING_V1"
LANE_B_P1_CASE2_C01_EARLY_U0055_R2_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_EXACT_BINDING_V1"

LANE_B_P1_CASE2_C01_CONF_U0055_R2_ENTRYQ_DC_CONTRACT_ID = "PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC_EXACT_BINDING_V1"
LANE_B_P1_CASE2_C01_CONF_U0055_R2_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C2_C01_EXP5R2_CONF_U0055_EQ_EXACT_BINDING_V1"
LANE_B_P1_CASE2_C01_CONF_U0055_R2_OPT_DC_CONTRACT_ID = "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC_EXACT_BINDING_V1"
LANE_B_P1_CASE2_C01_CONF_U0055_R2_OPT_SOLVE_CONTRACT_ID = "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_EXACT_BINDING_V1"
LANE_B_P1_CASE2_C02_CONF_U0058_R2_DC_CONTRACT_ID = "PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC_EXACT_BINDING_V1"
LANE_B_P1_CASE2_C02_CONF_U0058_R2_SOLVE_CONTRACT_ID = "PK_C2_C02_EXP5R2_CONF_U0058_EQ_EXACT_BINDING_V1"
LANE_B_P1_CASE2_C03_CONF_R2_DC_CONTRACT_ID = "PK_C2_C03_EXP5R2_CONF_EQ_DC_EXACT_BINDING_V1"
LANE_B_P1_CASE2_C03_CONF_R2_SOLVE_CONTRACT_ID = "PK_C2_C03_EXP5R2_CONF_EQ_EXACT_BINDING_V1"
LANE_B_P2_CASE4_7HOLE_V6_COSINE_DC_CONTRACT_ID = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_ENTRYQ_DC_EXACT_BINDING_V1"
LANE_B_P1_CASE2_C01_R125_U0055_DC_CONTRACT_ID = "PK_C2_C01_R125_U0055_EQ_DC_EXACT_BINDING_V1"
LANE_B_P2_CASE4_7HOLE_V6_COSINE_SOLVE_CONTRACT_ID = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_ENTRYQ_EXACT_BINDING_V1"
LANE_B_P1_CASE2_C01_R125_U0055_SOLVE_CONTRACT_ID = "PK_C2_C01_R125_U0055_EQ_EXACT_BINDING_V1"
LANE_B_P1_CASE2_C01_R125_NOLS_U0055_DC_CONTRACT_ID = "PK_C2_C01_R125_NOLS_U0055_EQ_DC_EXACT_BINDING_V1"
LANE_B_P1_CASE2_C01_R125_NOLS_U0055_SOLVE_CONTRACT_ID = "PK_C2_C01_R125_NOLS_U0055_EQ_EXACT_BINDING_V1"
LANE_B_P1_C2_C02_R125_NOLS_U00565_DC_CONTRACT_ID = "PK_C2_C02_R125_NOLS_U00565_EQ_DC_EXACT_BINDING_V1"
LANE_B_P1_C2_C02_R125_NOLS_U00565_SOLVE_CONTRACT_ID = "PK_C2_C02_R125_NOLS_U00565_EQ_EXACT_BINDING_V1"
LANE_B_P1_C2_C03_R125_NOLS_U0058_DC_CONTRACT_ID = "PK_C2_C03_R125_NOLS_U0058_EQ_DC_EXACT_BINDING_V1"
LANE_B_P1_C2_C03_R125_NOLS_U0058_SOLVE_CONTRACT_ID = "PK_C2_C03_R125_NOLS_U0058_EQ_EXACT_BINDING_V1"
LANE_B_P1_C2_C04_R125_NOLS_U0061_DC_CONTRACT_ID = "PK_C2_C04_R125_NOLS_U0061_EQ_DC_EXACT_BINDING_V1"
LANE_B_P1_C2_C04_R125_NOLS_U0061_SOLVE_CONTRACT_ID = "PK_C2_C04_R125_NOLS_U0061_EQ_EXACT_BINDING_V1"
EXP_V5_FILENAME = "f42_mixed_uel_committed_obstacle_exp_v5.for"
EXP_V5_UEL_SHA = "457CBAA00A8D8FC8465A9A8ADA605F69DF410280DA2F9369FC7AB52B565A3E6D"
EXP_V5_ANCHOR_SHA = "71DCF4ADAD5A6AC3741A7A3845F27B050FBC5D6F3AEDA7164C314E3F76B6B96B"
EXP_V5_R1_FILENAME = "f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
EXP_V5_R1_UEL_SHA = "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120"
EXP_V5_R1_ANCHOR_SHA = "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F"
EXP_V5_R2_FILENAME = "f42_mixed_uel_committed_obstacle_exp_v5_r2.for"
EXP_V5_R2_UEL_SHA = "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35"
EXP_V5_R2_ANCHOR_SHA = "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111"
FROZEN_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
EXP_V4_SHA = "69C6F15BE9C9D6DD13BC79AD3C0C8A90BBFC74660897EFE4863EDD8E8C1655B4"

G0_DECK_SHA = "E9FE59F0D4C61C242B03770A3F8CD21675A7FA9C7AC0EC35F8C7AA033EF3A3EA"
G0_DECK_HEADING = "EXP_V5 Method C PK_EXP5_PATCH_EQ_Q1"
G0_R1_DECK_FILENAME = "PK_EXP5R1_PATCH_EQ_Q1.inp"
G0_R1_DECK_SHA = "6C47B65AC6DF28952EE3565910CD54377CC39FD56ED84550B0078AE7C8BD3875"
G0_R1_DECK_HEADING = "EXP_V5_R1 Method C PK_EXP5R1_PATCH_EQ_Q1"
G0_MESH_SHA = "8209275C8D95D4AD1A07F2B7855C634521598823AA14E312480764BE45CD2D09"
G0_DLB_DIGEST = "D0BA01339D6B8AED"
G0_CONN_DIGEST = "AD3E4D5B94200FEB"
G0_NOTIF_SHA = "41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11"
G0_WATCHDOG_SHA = "E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21"
G0_OBST_TXT_SHA = "CE6AEDEB653CC449E04145419CAC09633090C31C780249DC3BBF679A9E5635C5"
G0_R1_OBST_TXT_SHA = "7CE81BFEC451C6A0E968C3FED5371F04B5D4FF91CC85F48996BF82256FA3A6F8"
G0_NPHYS = 10
G0_NNODE = 18
G0_SCHEMA = "A6CBSTATE_v3"
G0_MARKER_BYTES = 4

G0_CONTRACT_FILES = (
    "cb_exec_mode_v3.txt",
    "cb_exec_mode_v3.sha256",
    "cb_attempt_auth_v1.txt",
    "cb_attempt_auth_v1.sha256",
    "cb_obstacle_v1.txt",
    "cb_obstacle_v1.sha256",
)

G0_PROFILES = {
    G0_DC_CONTRACT_ID: {
        "contract_id": G0_DC_CONTRACT_ID,
        "manifest_sha256": "D4A766C47148297480F04C0D837EF163426C9313A1B1AD8BEBE47976005DCFA0",
        "stage": 1,
        "stage_kind": "HOLD_DATACHECK",
        "job": "PK_EXP5_PATCH_EQ_Q1_DC",
        "job_kind": "DATACHECK",
        "execution_mode": "DATACHECK",
        "operation": "G0_EXP5_HANGING_PATCH_Q1_DC",
        "attempt_id": "G0-EXP5-PATCH-DC-0001",
        "auth_id": "G0-EXP5-PATCH-DC-AUTH-0001",
        "reservation_id": "RES-M1G0-EXP5-PATCH-DC-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc",
        "pbs": "submit_PK_EXP5_PATCH_EQ_Q1_DC.pbs",
        "pbs_sha256": "9E9C22B31F111CE2A8CB44A0E995040F7A7B2E235C97A3535F25F5F7E45E4FE8",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/submit_PK_EXP5_PATCH_EQ_Q1_DC.pbs"',
        "cb_exec_mode_sha256": "2174F02F3B7530E5B39B0892D5AE8F8CBC6B06395B75B0B6A7F863F936FC7F0A",
        "cb_attempt_auth_sha256": "02E9ACE89581D55FA7C36D8E7A59F9026928FE490B11DB0557668E105AAB6857",
        "uel_filename": EXP_V5_FILENAME,
        "uel_sha256": EXP_V5_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_ANCHOR_SHA,
        "deck_filename": "PK_EXP5_PATCH_EQ_Q1.inp",
        "deck_sha256": G0_DECK_SHA,
        "deck_heading": G0_DECK_HEADING,
        "obst_txt_sha256": G0_OBST_TXT_SHA,
        "attempt_prefix": "pk_exp5_patch_eq_q1_dc_",
        "abaqus_mode_flag": "datacheck",
    },
    G0_SOLVE_CONTRACT_ID: {
        "contract_id": G0_SOLVE_CONTRACT_ID,
        "manifest_sha256": "F63F3EA5FDDEB1F075A74E771E204951D4AE5B54E61B5EAEE1620241FCB89DDD",
        "stage": 2,
        "stage_kind": "PATCH_SOLVE",
        "job": "PK_EXP5_PATCH_EQ_Q1",
        "job_kind": "SOLVE",
        "execution_mode": "SOLVE",
        "operation": "G0_EXP5_HANGING_PATCH_Q1_SOLVE",
        "attempt_id": "G0-EXP5-PATCH-SOLVE-0001",
        "auth_id": "G0-EXP5-PATCH-SOLVE-AUTH-0001",
        "reservation_id": "RES-M1G0-EXP5-PATCH-SOLVE-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_solve",
        "pbs": "submit_PK_EXP5_PATCH_EQ_Q1.pbs",
        "pbs_sha256": "8AFFA70004D705F335EF53DF56B1051BCF522D3DE61934CACAA71EE15D3520EE",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_solve/submit_PK_EXP5_PATCH_EQ_Q1.pbs"',
        "cb_exec_mode_sha256": "70637F1BB0EEF3CA17FD59FBCA6637C37CBB942014DDEB33ED6CF97FD10A8FDC",
        "cb_attempt_auth_sha256": "B9991ABE10AA19CC39BF3114C31AFC4B3D3AAB94034DCD69CECFD2FF245B2F0D",
        "uel_filename": EXP_V5_FILENAME,
        "uel_sha256": EXP_V5_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_ANCHOR_SHA,
        "deck_filename": "PK_EXP5_PATCH_EQ_Q1.inp",
        "deck_sha256": G0_DECK_SHA,
        "deck_heading": G0_DECK_HEADING,
        "obst_txt_sha256": G0_OBST_TXT_SHA,
        "predecessor_job": "PK_EXP5_PATCH_EQ_Q1_DC",
        "predecessor_contract_id": G0_DC_CONTRACT_ID,
        "abaqus_mode_flag": "interactive",
    },
    G0_R1_DC_CONTRACT_ID: {
        "contract_id": G0_R1_DC_CONTRACT_ID,
        "manifest_sha256": "D968CD3C3E9630F820A3417F3AFA3F9781C0A24C690A744E73E0E7569CD503CF",
        "stage": 1,
        "stage_kind": "HOLD_DATACHECK",
        "job": "PK_EXP5R1_PATCH_EQ_Q1_DC",
        "job_kind": "DATACHECK",
        "execution_mode": "DATACHECK",
        "operation": "G0_EXP5_R1_HANGING_PATCH_Q1_DC",
        "attempt_id": "G0-EXP5R1-PATCH-DC-0001",
        "auth_id": "G0-EXP5R1-PATCH-DC-AUTH-0001",
        "reservation_id": "RES-M1G0-EXP5R1-PATCH-DC-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_dc",
        "pbs": "submit_PK_EXP5R1_PATCH_EQ_Q1_DC.pbs",
        "pbs_sha256": "10932A0A84EDE7789C5500B48556D1AAC908341DEE6DCBF6C2F28794D25EAB34",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_dc/submit_PK_EXP5R1_PATCH_EQ_Q1_DC.pbs"',
        "cb_exec_mode_sha256": "BDE6BE53169FC574DE16EEC3640B25E9D7EF358B55F6F4F91771D8FCA087A7E3",
        "cb_attempt_auth_sha256": "FA002A0678B95B09B6298054E4AB342C36B81E0992679ED60A87348A7CA8F9D6",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": G0_R1_DECK_FILENAME,
        "deck_sha256": G0_R1_DECK_SHA,
        "deck_heading": G0_R1_DECK_HEADING,
        "obst_txt_sha256": G0_R1_OBST_TXT_SHA,
        "attempt_prefix": "pk_exp5r1_patch_eq_q1_dc_",
        "abaqus_mode_flag": "datacheck",
    },
    G0_R1_SOLVE_CONTRACT_ID: {
        "contract_id": G0_R1_SOLVE_CONTRACT_ID,
        "manifest_sha256": "B32504E21E981D44D415C65B8711C65B200C31DE022EDC20637D6E59B4C62B1E",
        "stage": 2,
        "stage_kind": "PATCH_SOLVE",
        "job": "PK_EXP5R1_PATCH_EQ_Q1",
        "job_kind": "SOLVE",
        "execution_mode": "SOLVE",
        "operation": "G0_EXP5_R1_HANGING_PATCH_Q1_SOLVE",
        "attempt_id": "G0-EXP5R1-PATCH-SOLVE-0001",
        "auth_id": "G0-EXP5R1-PATCH-SOLVE-AUTH-0001",
        "reservation_id": "RES-M1G0-EXP5R1-PATCH-SOLVE-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_solve",
        "pbs": "submit_PK_EXP5R1_PATCH_EQ_Q1.pbs",
        "pbs_sha256": "799FEEDA7742506931266A03F886D7B86FEF5E5D5DD9BAC459F1733D3A449110",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_solve/submit_PK_EXP5R1_PATCH_EQ_Q1.pbs"',
        "cb_exec_mode_sha256": "8BEE255114E9E3B4786680634DA6154C3BDD2C985E49AEC26E4E5B48C9C50522",
        "cb_attempt_auth_sha256": "56C7797895E0816DD9C1F0D6C6C45E155F79DEDAF0982D284227162E5A43B67D",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": G0_R1_DECK_FILENAME,
        "deck_sha256": G0_R1_DECK_SHA,
        "deck_heading": G0_R1_DECK_HEADING,
        "obst_txt_sha256": G0_R1_OBST_TXT_SHA,
        "predecessor_job": "PK_EXP5R1_PATCH_EQ_Q1_DC",
        "predecessor_contract_id": G0_R1_DC_CONTRACT_ID,
        "abaqus_mode_flag": "interactive",
    },
    P0_C1_R1_V2_DC_CONTRACT_ID: {
        "contract_id": P0_C1_R1_V2_DC_CONTRACT_ID,
        "manifest_sha256": "84CFF4E506A180F3943D0CD69A5712FD54A512E36C4EE46744393826576DBF02",
        "technical_stage": "C1-2",
        "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1_V2",
        "stage": 1,
        "stage_kind": "HOLD_DATACHECK",
        "job": "PK_C1_C00_EXP5R1_DONOR_V2_DC",
        "job_kind": "DATACHECK",
        "execution_mode": "DATACHECK",
        "operation": "P0_C1_C00_EXP5R1_DONOR_V2_DC",
        "attempt_id": "P0-C1-C00-EXP5R1-V2-DC-0001",
        "auth_id": "P0-C1-C00-EXP5R1-V2-DC-AUTH-0001",
        "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V2-DC-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_dc",
        "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V2_DC.pbs",
        "pbs_sha256": "93F1CCA2E1BA859EC57996BF4CB6DEEB1220C822E89D406E384DC1A9A1C850D9",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_dc/submit_PK_C1_C00_EXP5R1_DONOR_V2_DC.pbs"',
        "cb_exec_mode_sha256": "111C556B494590C3BE08190E1EA94C80A1DCFC8779A42358F63B66A18A3D23CE",
        "cb_attempt_auth_sha256": "15441EE6815A8A719C6472BD1B5FFD491A763E1D70284918F1E4EB8CF58FA892",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V2.inp",
        "deck_sha256": "B34C933B4EC2C2CE744BFD3EDF034D20BE92E73C0188C799695E5B129C40C7CF",
        "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V2",
        "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
        "d_lb_digest": "EFBF2E29EC1089B9",
        "conn_digest": "BC3A71AE5B72C41A",
        "nphys": 2906,
        "nnode": 2988,
        "walltime_hours": 1,
        "obst_txt_sha256": "21930AC3681D5F0A721E0C7A9BC2A429248094E48E2B9764BDE942F290C1F0F3",
        "attempt_prefix": "pk_c1_c00_exp5r1_donor_v2_dc_",
        "abaqus_mode_flag": "datacheck",
    },
    P0_C1_R1_V2_SOLVE_CONTRACT_ID: {
        "contract_id": P0_C1_R1_V2_SOLVE_CONTRACT_ID,
        "manifest_sha256": "AE19859E3067A3D6941D55A06B57EC1DB108D37F850C25B22923386152E2D2F9",
        "technical_stage": "C1-2",
        "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1_V2",
        "stage": 2,
        "stage_kind": "DONOR_SOLVE",
        "job": "PK_C1_C00_EXP5R1_DONOR_V2",
        "job_kind": "SOLVE",
        "execution_mode": "SOLVE",
        "operation": "P0_C1_C00_EXP5R1_DONOR_V2_SOLVE",
        "attempt_id": "P0-C1-C00-EXP5R1-V2-SOLVE-0001",
        "auth_id": "P0-C1-C00-EXP5R1-V2-SOLVE-AUTH-0001",
        "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V2-SOLVE-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_solve",
        "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V2.pbs",
        "pbs_sha256": "E889D6768761C9E11205942219321AFBC165B1B07E4732EAE35ABDA8AABB3E86",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_solve/submit_PK_C1_C00_EXP5R1_DONOR_V2.pbs"',
        "cb_exec_mode_sha256": "6F1389F6D7A165C9322AAD8F8B29EB5EBCC80216EAD144575BBCCEA76252FB88",
        "cb_attempt_auth_sha256": "A43687F73ED871FDB9528222FE352F6E5D835732165F1129F4B30853118503C7",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V2.inp",
        "deck_sha256": "B34C933B4EC2C2CE744BFD3EDF034D20BE92E73C0188C799695E5B129C40C7CF",
        "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V2",
        "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
        "d_lb_digest": "EFBF2E29EC1089B9",
        "conn_digest": "BC3A71AE5B72C41A",
        "nphys": 2906,
        "nnode": 2988,
        "walltime_hours": 2,
        "obst_txt_sha256": "21930AC3681D5F0A721E0C7A9BC2A429248094E48E2B9764BDE942F290C1F0F3",
        "predecessor_job": "PK_C1_C00_EXP5R1_DONOR_V2_DC",
        "predecessor_contract_id": P0_C1_R1_V2_DC_CONTRACT_ID,
        "abaqus_mode_flag": "interactive",
    },
    P0_C1_R1_V3_DC_CONTRACT_ID: {
        "contract_id": P0_C1_R1_V3_DC_CONTRACT_ID,
        "manifest_sha256": "2DFF8484DA9BBB05F16E22DA2EBDB6AF08AE39B4EC0B9FAC1E55A98727E51585",
        "technical_stage": "C1-2",
        "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1_V3",
        "stage": 1,
        "stage_kind": "HOLD_DATACHECK",
        "job": "PK_C1_C00_EXP5R1_DONOR_V3_DC",
        "job_kind": "DATACHECK",
        "execution_mode": "DATACHECK",
        "operation": "P0_C1_C00_EXP5R1_DONOR_V3_DC",
        "attempt_id": "P0-C1-C00-EXP5R1-V3-DC-0001",
        "auth_id": "P0-C1-C00-EXP5R1-V3-DC-AUTH-0001",
        "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V3-DC-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc",
        "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V3_DC.pbs",
        "pbs_sha256": "555FEAA540999F9ACB37D3D6CF918AA1ED9F132A3F739784B6828F946F15F702",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc/submit_PK_C1_C00_EXP5R1_DONOR_V3_DC.pbs"',
        "cb_exec_mode_sha256": "10B759F69A4D343567BD07891FD138477028F7AE17C7A0FB310CABE72BBB6AD9",
        "cb_attempt_auth_sha256": "0E199FECC484F18B010689517ECB5D69A3F455F590DC3558F9610B04A49AC0A1",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V3.inp",
        "deck_sha256": "FC10EA02B48E24043FC2F7D5D4A94B293A0284A5771D24C26012A7F6E70AFF24",
        "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3",
        "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
        "d_lb_digest": "EFBF2E29EC1089B9",
        "conn_digest": "BC3A71AE5B72C41A",
        "nphys": 2906,
        "nnode": 2988,
        "walltime_hours": 1,
        "obst_txt_sha256": "21930AC3681D5F0A721E0C7A9BC2A429248094E48E2B9764BDE942F290C1F0F3",
        "attempt_prefix": "pk_c1_c00_exp5r1_donor_v3_dc_",
        "abaqus_mode_flag": "datacheck",
    },
    P0_C1_R1_V3_SOLVE_CONTRACT_ID: {
        "contract_id": P0_C1_R1_V3_SOLVE_CONTRACT_ID,
        "manifest_sha256": "5E5842D18EAD25A0C5ED0F23D9B2071AD503E0994F9AB098EA80D11315C5F432",
        "technical_stage": "C1-2",
        "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1_V3",
        "stage": 2,
        "stage_kind": "DONOR_SOLVE",
        "job": "PK_C1_C00_EXP5R1_DONOR_V3",
        "job_kind": "SOLVE",
        "execution_mode": "SOLVE",
        "operation": "P0_C1_C00_EXP5R1_DONOR_V3_SOLVE",
        "attempt_id": "P0-C1-C00-EXP5R1-V3-SOLVE-0001",
        "auth_id": "P0-C1-C00-EXP5R1-V3-SOLVE-AUTH-0001",
        "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V3-SOLVE-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_solve",
        "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V3.pbs",
        "pbs_sha256": "F8416F26F743A4FD19E0F5DC96EC1456B374734B784030C40B4B271D890B606D",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_solve/submit_PK_C1_C00_EXP5R1_DONOR_V3.pbs"',
        "cb_exec_mode_sha256": "DADC644D545AC9B804D2B7B67A7D8DED187B516947D2C3635DEF8D35CA3180EF",
        "cb_attempt_auth_sha256": "89590C271415FF3F6736AEEE4A0C0C093A31198725CDC8C3040B64B34D73A257",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V3.inp",
        "deck_sha256": "FC10EA02B48E24043FC2F7D5D4A94B293A0284A5771D24C26012A7F6E70AFF24",
        "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3",
        "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
        "d_lb_digest": "EFBF2E29EC1089B9",
        "conn_digest": "BC3A71AE5B72C41A",
        "nphys": 2906,
        "nnode": 2988,
        "walltime_hours": 2,
        "obst_txt_sha256": "21930AC3681D5F0A721E0C7A9BC2A429248094E48E2B9764BDE942F290C1F0F3",
        "predecessor_job": "PK_C1_C00_EXP5R1_DONOR_V3_DC",
        "predecessor_contract_id": P0_C1_R1_V3_DC_CONTRACT_ID,
        "abaqus_mode_flag": "interactive",
    },
    P0_C1_R1_V4_SOLVE_CONTRACT_ID: {
        "contract_id": P0_C1_R1_V4_SOLVE_CONTRACT_ID,
        "manifest_sha256": "3B5981F153C942B00C55BCB7CD5FFB065C4FBD9D456B009CFE58137A482766A8",
        "technical_stage": "C1-2",
        "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1_V4",
        "stage": 2,
        "stage_kind": "DONOR_SOLVE",
        "job": "PK_C1_C00_EXP5R1_DONOR_V4",
        "job_kind": "SOLVE",
        "execution_mode": "SOLVE",
        "operation": "P0_C1_C00_EXP5R1_DONOR_V4_SOLVE",
        "attempt_id": "P0-C1-C00-EXP5R1-V4-SOLVE-0001",
        "auth_id": "P0-C1-C00-EXP5R1-V4-SOLVE-AUTH-0001",
        "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V4-SOLVE-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve",
        "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V4.pbs",
        "pbs_sha256": "5DF9EB1120F76B30A6FD257AA697BAD9ECDE45D31163E9006F302316FE914267",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve/submit_PK_C1_C00_EXP5R1_DONOR_V4.pbs"',
        "cb_exec_mode_sha256": "4BCF4E5B9E3CA1523E8CBA781DF6BF2B5B388E84D2BBDC5F062C5F25CDAEA852",
        "cb_attempt_auth_sha256": "9BF2D87FD6FF784B76712B7A41574232E5531646DEAC9B5D14380EC455737E11",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V3.inp",
        "deck_sha256": "FC10EA02B48E24043FC2F7D5D4A94B293A0284A5771D24C26012A7F6E70AFF24",
        "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3",
        "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
        "d_lb_digest": "EFBF2E29EC1089B9",
        "conn_digest": "BC3A71AE5B72C41A",
        "nphys": 2906,
        "nnode": 2988,
        "walltime_hours": 2,
        "obst_txt_sha256": "21930AC3681D5F0A721E0C7A9BC2A429248094E48E2B9764BDE942F290C1F0F3",
        "predecessor_job": "PK_C1_C00_EXP5R1_DONOR_V3_DC",
        "predecessor_contract_id": P0_C1_R1_V3_DC_CONTRACT_ID,
        "abaqus_mode_flag": "interactive",
    },
    LANE_B_G0_RESTART_DC_CONTRACT_ID: {
        "contract_id": LANE_B_G0_RESTART_DC_CONTRACT_ID,
        "manifest_sha256": "7BAEDDA055E59A52E989EBA78647D6CCF6B20389B42485EDF4CAB6542E91283B",
        "technical_stage": "C1-2",
        "campaign_id": "METHOD_C_LANE_B_NATIVE_V1",
        "stage": 1,
        "stage_kind": "HOLD_DATACHECK",
        "job": "PK_EXP5R1_PATCH_RESTART_V1_DC",
        "job_kind": "DATACHECK",
        "execution_mode": "DATACHECK",
        "operation": "NB_RESTART_QUAL_G0_EXP5R1_V1_DC",
        "attempt_id": "pk_exp5r1_patch_restart_v1_dc-0001",
        "auth_id": "PK_EXP5R1_PATCH_RESTART_V1_DC-AUTH-0001",
        "reservation_id": "RES-PK_EXP5R1_PATCH_RESTART_V1_DC-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v1_dc",
        "pbs": "submit_PK_EXP5R1_PATCH_RESTART_V1_DC.pbs",
        "pbs_sha256": "53D411A453169779C3A7E407904074F750F1F0EBD1173B6BE037352C04A6B22F",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v1_dc/submit_PK_EXP5R1_PATCH_RESTART_V1_DC.pbs"',
        "cb_exec_mode_sha256": "59EDE9A944EDC0B5ED9F9CC2A0ABB1DEFD86C6B229EC717519446E50C2C2A4F1",
        "cb_attempt_auth_sha256": "24DCB86E8838BC3ED0A15A07C8171382DE392B95C2B8427D73A6C62AE37B697A",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": "PK_EXP5R1_PATCH_RESTART_V1.inp",
        "deck_sha256": "94FD2F8534B87FBF3CE00290F74AA827C388812F8E72A4DD164DED5B3ABC391E",
        "deck_heading": "EXP_V5_R1 Restart Continuation PK_EXP5R1_PATCH_RESTART_V1 from STEP=1, INC=1",
        "mesh_sha256": "8209275C8D95D4AD1A07F2B7855C634521598823AA14E312480764BE45CD2D09",
        "d_lb_digest": "D0BA01339D6B8AED",
        "conn_digest": "AD3E4D5B94200FEB",
        "nphys": 10,
        "nnode": 18,
        "walltime_hours": 1,
        "obst_txt_sha256": "7CE81BFEC451C6A0E968C3FED5371F04B5D4FF91CC85F48996BF82256FA3A6F8",
        "attempt_prefix": "pk_exp5r1_patch_restart_v1_dc_",
        "abaqus_mode_flag": "datacheck",
        "oldjob": "PK_EXP5R1_PATCH_EQ_Q1",
    },
    LANE_B_P1_CASE2_DC_CONTRACT_ID: {
        "contract_id": LANE_B_P1_CASE2_DC_CONTRACT_ID,
        "manifest_sha256": "565EC19275392F0A654EE3A520D506CB23B8A9F4431BE378558CDF83475EBFE5",
        "technical_stage": "C1-2",
        "campaign_id": "CROSSBENCH_EXP_V5_R1_P1_CASE2",
        "stage": 1,
        "stage_kind": "HOLD_DATACHECK",
        "job": "PK_C2_C00_EXP5R1_DONOR_DC",
        "job_kind": "DATACHECK",
        "execution_mode": "DATACHECK",
        "operation": "CROSSBENCH_EXP_V5_R1_P1_CASE2_DC",
        "attempt_id": "pk_c2_c00_exp5r1_donor_dc-0001",
        "auth_id": "PK_C2_C00_EXP5R1_DONOR_DC-AUTH-0001",
        "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_DC-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_dc",
        "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_DC.pbs",
        "pbs_sha256": "1F29EBB5B68C9A0F503149AEBE95F375DD136A9EC4DB86E8628EB10AF8B30E2B",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_dc/submit_PK_C2_C00_EXP5R1_DONOR_DC.pbs"',
        "cb_exec_mode_sha256": "FFCD82EC542E56E9EA9BDF579295A5093A53CF863FA4CAFCCF089E138E01D59D",
        "cb_attempt_auth_sha256": "18D3852E15FA1EF5530AE3C440F09DE70C955B2516A67489446012D69388FD4E",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": "PK_C2_C00_EXP5R1_DONOR.inp",
        "deck_sha256": "4EA0B119A294C16ADA8BC32EC87160ABBEE43026C25469DF0AA637677569312A",
        "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR",
        "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
        "d_lb_digest": "D6FD6D2EFB65F3D1",
        "conn_digest": "28FF100BA7A75518",
        "nphys": 2906,
        "nnode": 3010,
        "walltime_hours": 1,
        "obst_txt_sha256": "8C034BEEF2703DE373E71F10351B5B8698FD440C0F41A182C9FBAAA31A045201",
        "attempt_prefix": "pk_c2_c00_exp5r1_donor_dc_",
        "abaqus_mode_flag": "datacheck",
    },
    LANE_B_P2_CASE4_7HOLE_DC_CONTRACT_ID: {
        "contract_id": LANE_B_P2_CASE4_7HOLE_DC_CONTRACT_ID,
        "manifest_sha256": "72BF83D97D887B595D828D2B3347B7266439209A8CC17C9BB34C9A5708600BE3",
        "technical_stage": "C1-2",
        "campaign_id": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE",
        "stage": 1,
        "stage_kind": "HOLD_DATACHECK",
        "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_DC",
        "job_kind": "DATACHECK",
        "execution_mode": "DATACHECK",
        "operation": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE_DC",
        "attempt_id": "pk_c4_exp5r1_sevenhole_donor_dc-0001",
        "auth_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_DC-AUTH-0001",
        "reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_DC-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_dc",
        "pbs": "submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_DC.pbs",
        "pbs_sha256": "52B372617F52E6CD33450CAADB7024094F705A528FF6C65E4C2D8436845A8415",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_dc/submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_DC.pbs"',
        "cb_exec_mode_sha256": "EE75534BB2A2160A315A52D9F014A9A8E28704D64FA9B9A8D1AF7AB6C22D9E3B",
        "cb_attempt_auth_sha256": "C113F2644F46C940AFA72003A6A1A673EFF7E810EE380E610AF68350F394C620",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": "PK_C4_EXP5R1_SEVENHOLE_DONOR.inp",
        "deck_sha256": "1939FE048FE250C0598B1A41FFC7D9A2C1E373CB8DDFA5FF032D6268133BCEC2",
        "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR",
        "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
        "d_lb_digest": "FFFFFFBC7BFFFFFF",
        "conn_digest": "2045CD942DCF9FB5",
        "nphys": 2566,
        "nnode": 2688,
        "walltime_hours": 1,
        "obst_txt_sha256": "BCF69768720F2E28E1491C099665D92083F44617AD9D9BC90186CD94886426A8",
        "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_dc_",
        "abaqus_mode_flag": "datacheck",
    },
    P0_C1_R1_V4_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "EXP_V5_R1_P0_C1_C00_V4_ENTRYQ_SOLVE_EXACT_BINDING_V1",
            "manifest_sha256": "2D182B13AD062F2289BEF212EB0FF469FB5162BA8EFFEEF1F5CE041BC4B79B82",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1_V4",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C1_C00_EXP5R1_DONOR_V4_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "P0_C1_C00_EXP5R1_DONOR_V4_EQ_SOLVE",
            "attempt_id": "P0-C1-C00-EXP5R1-V4-EQ-SOLVE-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V4-EQ-SOLVE-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V4-EQ-SOLVE-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_entryq_solve",
            "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V4_EQ.pbs",
            "pbs_sha256": "9DFD97559873F8187B2D611B369D6470CFAB4C1AD1400437311F86E1F8EF45FC",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_entryq_solve/submit_PK_C1_C00_EXP5R1_DONOR_V4_EQ.pbs\"",
            "cb_exec_mode_sha256": "4FE27349EE3BD7568E6D4898D7FA8F1E9AB150BCB0A72422890DD9A8BA868C78",
            "cb_attempt_auth_sha256": "915D97782168A6F68D80D5A96BB84AC5A24DAD6E0C7962FAF59C5CC1CCFCA202",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V3.inp",
            "deck_sha256": "FC10EA02B48E24043FC2F7D5D4A94B293A0284A5771D24C26012A7F6E70AFF24",
            "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3",
            "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
            "d_lb_digest": "EFBF2E29EC1089B9",
            "conn_digest": "BC3A71AE5B72C41A",
            "nphys": 2906,
            "nnode": 2988,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "21930AC3681D5F0A721E0C7A9BC2A429248094E48E2B9764BDE942F290C1F0F3",
            "attempt_prefix": "pk_c1_c00_exp5r1_donor_v4_eq_",
            "abaqus_mode_flag": "interactive",
            "predecessor_job": "PK_C1_C00_EXP5R1_DONOR_V3_DC",
            "predecessor_contract_id": "EXP_V5_R1_P0_C1_C00_V3_DC_EXACT_BINDING_V1"
    },
    LANE_B_G0_RESTART_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "PK_EXP5R1_PATCH_RESTART_V1_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "15E0918AABC3F4AE5E3EDD8E650540ECF3F97CB709AF89F1959E0C973A83EAED",
            "technical_stage": "C1-2",
            "campaign_id": "METHOD_C_LANE_B_NATIVE_V1",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_EXP5R1_PATCH_RESTART_V1_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "NB_RESTART_QUAL_G0_EXP5R1_V1_EQ_DC",
            "attempt_id": "pk_exp5r1_patch_restart_v1_eq_dc-0001",
            "auth_id": "PK_EXP5R1_PATCH_RESTART_V1_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_EXP5R1_PATCH_RESTART_V1_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v1_entryq_dc",
            "pbs": "submit_PK_EXP5R1_PATCH_RESTART_V1_EQ_DC.pbs",
            "pbs_sha256": "A443DC2C7DC2CC06920101B122C841435D835C8CB660153DB74CEF6F934F370C",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v1_entryq_dc/submit_PK_EXP5R1_PATCH_RESTART_V1_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "8407C51D0FB7A66A16C9109D98D7EFDC1787C341C793A0C31BCF7F8135AA7FB1",
            "cb_attempt_auth_sha256": "DB5F3C40B5C23B3FD61C77CBB97B4180EBE58008AEFD8637773F7C976AA420CF",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_EXP5R1_PATCH_RESTART_V1.inp",
            "deck_sha256": "94FD2F8534B87FBF3CE00290F74AA827C388812F8E72A4DD164DED5B3ABC391E",
            "deck_heading": "EXP_V5_R1 Restart Continuation PK_EXP5R1_PATCH_RESTART_V1 from STEP=1, INC=1",
            "mesh_sha256": "8209275C8D95D4AD1A07F2B7855C634521598823AA14E312480764BE45CD2D09",
            "d_lb_digest": "D0BA01339D6B8AED",
            "conn_digest": "AD3E4D5B94200FEB",
            "nphys": 10,
            "nnode": 18,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "7CE81BFEC451C6A0E968C3FED5371F04B5D4FF91CC85F48996BF82256FA3A6F8",
            "attempt_prefix": "pk_exp5r1_patch_restart_v1_eq_dc_",
            "abaqus_mode_flag": "datacheck",
            "oldjob": "PK_EXP5R1_PATCH_EQ_Q1"
    },
    LANE_B_P1_CASE2_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C00_EXP5R1_DONOR_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "1F204CCC09CFE74522354EFD407A764E630950B99BFB130C07151854E0F8BF2B",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R1_P1_CASE2",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C2_C00_EXP5R1_DONOR_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R1_P1_CASE2_EQ_DC",
            "attempt_id": "pk_c2_c00_exp5r1_donor_eq_dc-0001",
            "auth_id": "PK_C2_C00_EXP5R1_DONOR_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_entryq_dc",
            "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_EQ_DC.pbs",
            "pbs_sha256": "DACF99FD5F44C7C3C80FA6D26A1A8E9ADE071AE69B11F63C41B4252D705EE3C4",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_entryq_dc/submit_PK_C2_C00_EXP5R1_DONOR_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "151557A74C5502E2C5ABA901D7362421AD84158074CEAFFF2C90E7F7A74C9B4F",
            "cb_attempt_auth_sha256": "E3A70E1DCC10431CCF4731C9AB81C547A6A609ED4C4B8F35F210E325331FEEB4",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C2_C00_EXP5R1_DONOR.inp",
            "deck_sha256": "4EA0B119A294C16ADA8BC32EC87160ABBEE43026C25469DF0AA637677569312A",
            "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR",
            "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
            "d_lb_digest": "D6FD6D2EFB65F3D1",
            "conn_digest": "28FF100BA7A75518",
            "nphys": 2906,
            "nnode": 3010,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "8C034BEEF2703DE373E71F10351B5B8698FD440C0F41A182C9FBAAA31A045201",
            "attempt_prefix": "pk_c2_c00_exp5r1_donor_eq_dc_",
            "abaqus_mode_flag": "datacheck"
    },
    LANE_B_P2_CASE4_7HOLE_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "5A973A37318992D4F69EF79D14AF45EB7587A038A784D3DA76DE4188B2827335",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE_EQ_DC",
            "attempt_id": "pk_c4_exp5r1_sevenhole_donor_eq_dc-0001",
            "auth_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_dc",
            "pbs": "submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC.pbs",
            "pbs_sha256": "DA75674BED38366BE82E14D862A830035DA9363C1D1DA57D7C1064854787866B",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_dc/submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "72A80E9797403C6A266113273305308E0210275AFF2DA0A84B2BCAF3AA1646C9",
            "cb_attempt_auth_sha256": "35CD7FC3D1FDE35DF3259C7B10DCA5894CF096D030F078A972A97C86E0A5D4DC",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C4_EXP5R1_SEVENHOLE_DONOR.inp",
            "deck_sha256": "1939FE048FE250C0598B1A41FFC7D9A2C1E373CB8DDFA5FF032D6268133BCEC2",
            "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR",
            "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
            "d_lb_digest": "FFFFFFBC7BFFFFFF",
            "conn_digest": "2045CD942DCF9FB5",
            "nphys": 2566,
            "nnode": 2688,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "BCF69768720F2E28E1491C099665D92083F44617AD9D9BC90186CD94886426A8",
            "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_eq_dc_",
            "abaqus_mode_flag": "datacheck"
    },
    LANE_B_P1_CASE2_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C00_EXP5R1_DONOR_ENTRYQ_EXACT_BINDING_V1",
            "manifest_sha256": "5D4ADDBA81BC0B435211B9FBDD8970D3993BE3AC31A9EE659432782CBDACEB2A",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R1_P1_CASE2",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C2_C00_EXP5R1_DONOR_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R1_P1_CASE2_EQ_SOLVE",
            "attempt_id": "pk_c2_c00_exp5r1_donor_eq-0001",
            "auth_id": "PK_C2_C00_EXP5R1_DONOR_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_entryq_solve",
            "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_EQ.pbs",
            "pbs_sha256": "D85CCEE0121EAEE01C91476EF1AA376A3E32574E2DC624936A0FEF2AF676F609",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_entryq_solve/submit_PK_C2_C00_EXP5R1_DONOR_EQ.pbs\"",
            "cb_exec_mode_sha256": "05CA9A6A1F5C3AF4DB1EC347B91FFCBFE34536333BFCD32C69287BF5E652EF85",
            "cb_attempt_auth_sha256": "E07D16C88BC6BCBBEC962C725C149E01E82A62124961CE0C09E03ADB097A060F",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C2_C00_EXP5R1_DONOR.inp",
            "deck_sha256": "4EA0B119A294C16ADA8BC32EC87160ABBEE43026C25469DF0AA637677569312A",
            "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR",
            "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
            "d_lb_digest": "D6FD6D2EFB65F3D1",
            "conn_digest": "28FF100BA7A75518",
            "nphys": 2906,
            "nnode": 3010,
            "walltime_hours": 4,
            "queue": "entryq",
            "obst_txt_sha256": "8C034BEEF2703DE373E71F10351B5B8698FD440C0F41A182C9FBAAA31A045201",
            "predecessor_job": "PK_C2_C00_EXP5R1_DONOR_EQ_DC",
            "predecessor_contract_id": "PK_C2_C00_EXP5R1_DONOR_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
    },
    LANE_B_P2_CASE4_7HOLE_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_EXACT_BINDING_V1",
            "manifest_sha256": "AC6A6DF441501F0F411C73E31E1935426E85247B76BCD1D9FBE25B1148601D47",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE_EQ_SOLVE",
            "attempt_id": "pk_c4_exp5r1_sevenhole_donor_eq-0001",
            "auth_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_solve",
            "pbs": "submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ.pbs",
            "pbs_sha256": "19A5766886FA4C758B03B358833255D536A6E8D21A8F38C83925A16A7C8907F2",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_solve/submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ.pbs\"",
            "cb_exec_mode_sha256": "E4D22EE2D183EB6C3274B155C95D3C4B1F56D5458478AD41C18DC1FB0647B768",
            "cb_attempt_auth_sha256": "58B52F98D026B18B8B2EAF3EE57AAA64DD85F6921E5AA62127BF44667A599FCA",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C4_EXP5R1_SEVENHOLE_DONOR.inp",
            "deck_sha256": "1939FE048FE250C0598B1A41FFC7D9A2C1E373CB8DDFA5FF032D6268133BCEC2",
            "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR",
            "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
            "d_lb_digest": "FFFFFFBC7BFFFFFF",
            "conn_digest": "2045CD942DCF9FB5",
            "nphys": 2566,
            "nnode": 2688,
            "walltime_hours": 4,
            "queue": "entryq",
            "obst_txt_sha256": "BCF69768720F2E28E1491C099665D92083F44617AD9D9BC90186CD94886426A8",
            "predecessor_job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC",
            "predecessor_contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
    },
    LANE_B_P1_CASE2_V2_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C00_EXP5R1_DONOR_V2_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "F90DC1E8C9B3ABBC6858B62D5FED234E22BB21D7179657D27403A75F9BF8EFDD",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R1_P1_CASE2",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R1_P1_CASE2_V2_EQ_DC",
            "attempt_id": "pk_c2_c00_exp5r1_donor_v2_eq_dc-0001",
            "auth_id": "PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v2_entryq_dc",
            "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC.pbs",
            "pbs_sha256": "875CE8358D94FAF2D06F44AB7988231D56C8036156AED06C0FB7BE6707AEC470",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v2_entryq_dc/submit_PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "8615625B90699147D0EF9A84956F6EB607E8E02E97E572B25ACC25E827EA2758",
            "cb_attempt_auth_sha256": "5E134D26D694195CED1003FF7D4FA79A8051B192ABAD9069E60335C074B30A7B",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C2_C00_EXP5R1_DONOR_V2.inp",
            "deck_sha256": "0AC5BB149693A8E0C2950A8CB6791FF3055A12D92D4424EB2D570C6BB96C9816",
            "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR_V2",
            "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
            "d_lb_digest": "D6FD6D2EFB65F3D1",
            "conn_digest": "28FF100BA7A75518",
            "nphys": 2906,
            "nnode": 3010,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "8C034BEEF2703DE373E71F10351B5B8698FD440C0F41A182C9FBAAA31A045201",
            "attempt_prefix": "pk_c2_c00_exp5r1_donor_v2_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P2_CASE4_7HOLE_V2_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "4BA2093069453C171786F923EC2666ACBC69DD8811624AF5482854799EFAE3DD",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE_V2_EQ_DC",
            "attempt_id": "pk_c4_exp5r1_sevenhole_donor_v2_eq_dc-0001",
            "auth_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v2_entryq_dc",
            "pbs": "submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC.pbs",
            "pbs_sha256": "0E46859EB6CD9B2C72D74EBFC85BCC1B1025A35580D140E43017F3793E516889",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v2_entryq_dc/submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "F8528BECB562DF5B2201ADB9825CBCC3720AADD15D9559EF470C1CEF66DC796F",
            "cb_attempt_auth_sha256": "E8C334024C08FBA570996C289417A2FF5425D33024E8A3105BE542A0121FAA3C",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2.inp",
            "deck_sha256": "C82D9F8D06959FF3D58B75B10B98DAE6EB508873D3DC6F775B6F10848CA8FD8A",
            "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR_V2",
            "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
            "d_lb_digest": "FFFFFFBC7BFFFFFF",
            "conn_digest": "2045CD942DCF9FB5",
            "nphys": 2566,
            "nnode": 2688,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "BCF69768720F2E28E1491C099665D92083F44617AD9D9BC90186CD94886426A8",
            "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_v2_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_G0_RESTART_V2_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "PK_EXP5R1_PATCH_RESTART_V2_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "539A98B81154FEBFFC578464DD4074E7384112F923E6BE50BD76E9DF5F193D58",
            "technical_stage": "C1-2",
            "campaign_id": "METHOD_C_LANE_B_NATIVE_V1",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_EXP5R1_PATCH_RESTART_V2_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "NB_RESTART_QUAL_G0_EXP5R1_V2_EQ_DC",
            "attempt_id": "pk_exp5r1_patch_restart_v2_eq_dc-0001",
            "auth_id": "PK_EXP5R1_PATCH_RESTART_V2_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_EXP5R1_PATCH_RESTART_V2_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v2_entryq_dc",
            "pbs": "submit_PK_EXP5R1_PATCH_RESTART_V2_EQ_DC.pbs",
            "pbs_sha256": "A4A2214F9BD0C270EF12AD4D91FF0CE9DD8B211CEF7E6C384772FB06C3A09DF4",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v2_entryq_dc/submit_PK_EXP5R1_PATCH_RESTART_V2_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "CE5D0CCA674A243496DAE76D2B7C3BEF0AA4D60CAA8F589E66AF13BC4C77080D",
            "cb_attempt_auth_sha256": "55DFC7527529B606E0326D22B72A27D61984CA7D70B001ED3BC9B9C14CFEF2DA",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_EXP5R1_PATCH_RESTART_V2.inp",
            "deck_sha256": "61D2B6150A3907F902592C0D56417CA3235C2CE5B05628DE956B5BAB79CC1891",
            "deck_heading": "EXP_V5_R1 Restart Continuation PK_EXP5R1_PATCH_RESTART_V2 from STEP=1, INC=1",
            "mesh_sha256": "8209275C8D95D4AD1A07F2B7855C634521598823AA14E312480764BE45CD2D09",
            "d_lb_digest": "D0BA01339D6B8AED",
            "conn_digest": "AD3E4D5B94200FEB",
            "nphys": 10,
            "nnode": 18,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "7CE81BFEC451C6A0E968C3FED5371F04B5D4FF91CC85F48996BF82256FA3A6F8",
            "attempt_prefix": "pk_exp5r1_patch_restart_v2_eq_dc_",
            "abaqus_mode_flag": "datacheck",
            "oldjob": "PK_EXP5R1_PATCH_EQ_Q1"
},
    P0_C1_R1_V5_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "4ED2F024882AF24C43331C03A15AD1335F62399F6B24B946F60983C5446593A3",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1_V5",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C1_C00_EXP5R1_DONOR_V5_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "P0_C1_C00_EXP5R1_DONOR_V5_EQ_DC",
            "attempt_id": "P0-C1-C00-EXP5R1-V5-EQ-DC-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V5-EQ-DC-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V5-EQ-DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v5_entryq_dc",
            "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V5_EQ_DC.pbs",
            "pbs_sha256": "651CF0BBC96299B7E54FC5BE47D20F55BD23ACA4BD187D609F14C820B3F67C98",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v5_entryq_dc/submit_PK_C1_C00_EXP5R1_DONOR_V5_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "68AB7C50F0024CC01D6B19DE18B59945FF4FD70DA0502E3E6D4A69055E4E63FA",
            "cb_attempt_auth_sha256": "DB2387C5680F96B4FC6550C037A3408BDCF3D1CCF06116AB5161B79F5EC05FC1",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V5.inp",
            "deck_sha256": "EA6A2D3807A01B89475389AAFD4C0DECE9573BD3056564F7CDE0D6A5BCE93CAF",
            "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V5",
            "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
            "d_lb_digest": "EFBF2E29EC1089B9",
            "conn_digest": "BC3A71AE5B72C41A",
            "nphys": 2906,
            "nnode": 2988,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "21930AC3681D5F0A721E0C7A9BC2A429248094E48E2B9764BDE942F290C1F0F3",
            "attempt_prefix": "pk_c1_c00_exp5r1_donor_v5_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P1_CASE2_V2_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C00_EXP5R1_DONOR_V2_ENTRYQ_EXACT_BINDING_V1",
            "manifest_sha256": "7C3433DE19845CEDF0C5E56902855C0742F630B6C1EFA8F5DB2499ACCD976CCF",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R1_P1_CASE2",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C2_C00_EXP5R1_DONOR_V2_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R1_P1_CASE2_V2_EQ_SOLVE",
            "attempt_id": "pk_c2_c00_exp5r1_donor_v2_eq-0001",
            "auth_id": "PK_C2_C00_EXP5R1_DONOR_V2_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V2_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v2_entryq_solve",
            "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_V2_EQ.pbs",
            "pbs_sha256": "741B663465E4B1C657593E6A8CAB0C7B0252BBAC0E75ADA05C1F8DE06E0AC366",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v2_entryq_solve/submit_PK_C2_C00_EXP5R1_DONOR_V2_EQ.pbs\"",
            "cb_exec_mode_sha256": "C985B8306771AA3B04FC7FD06B2749E199A64703EEB2C2D6642891CA6103DEC3",
            "cb_attempt_auth_sha256": "D471297F5B541EFF8E426879BFCAA25A5468C5377AA5B1D42B1D6AEF5977E343",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C2_C00_EXP5R1_DONOR_V2.inp",
            "deck_sha256": "0AC5BB149693A8E0C2950A8CB6791FF3055A12D92D4424EB2D570C6BB96C9816",
            "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR_V2",
            "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
            "d_lb_digest": "D6FD6D2EFB65F3D1",
            "conn_digest": "28FF100BA7A75518",
            "nphys": 2906,
            "nnode": 3010,
            "walltime_hours": 4,
            "queue": "entryq",
            "obst_txt_sha256": "8C034BEEF2703DE373E71F10351B5B8698FD440C0F41A182C9FBAAA31A045201",
            "predecessor_job": "PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC",
            "predecessor_contract_id": "PK_C2_C00_EXP5R1_DONOR_V2_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P2_CASE4_7HOLE_V2_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_ENTRYQ_EXACT_BINDING_V1",
            "manifest_sha256": "9C4C9DD8EBAC50418D9B6226848E8CA426117292987D07189BB92185576A7B0A",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE_V2_EQ_SOLVE",
            "attempt_id": "pk_c4_exp5r1_sevenhole_donor_v2_eq-0001",
            "auth_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v2_entryq_solve",
            "pbs": "submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ.pbs",
            "pbs_sha256": "7F96EE4F42AEA0FDEAE07ACC93A1F25A3F5146665A66A760B4D02A813009BAE4",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v2_entryq_solve/submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ.pbs\"",
            "cb_exec_mode_sha256": "BE48BB97E2758F1CD26BCF7DAAD181B26D9B4F7A8A2D779F876D8BB98FDAFC23",
            "cb_attempt_auth_sha256": "ADEF8C756B72C96CCDE81F4F77267DEBA13FA1D5CB31B29F313F78BFB1142177",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2.inp",
            "deck_sha256": "C82D9F8D06959FF3D58B75B10B98DAE6EB508873D3DC6F775B6F10848CA8FD8A",
            "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR_V2",
            "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
            "d_lb_digest": "FFFFFFBC7BFFFFFF",
            "conn_digest": "2045CD942DCF9FB5",
            "nphys": 2566,
            "nnode": 2688,
            "walltime_hours": 4,
            "queue": "entryq",
            "obst_txt_sha256": "BCF69768720F2E28E1491C099665D92083F44617AD9D9BC90186CD94886426A8",
            "predecessor_job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC",
            "predecessor_contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_G0_RESTART_V2_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_EXP5R1_PATCH_RESTART_V2_ENTRYQ_EXACT_BINDING_V1",
            "manifest_sha256": "284A82B01B85B323FDE7B6B52A40B2F50ABCDF62A9310857F64EB3C4C10669E7",
            "technical_stage": "C1-2",
            "campaign_id": "METHOD_C_LANE_B_NATIVE_V1",
            "stage": 2,
            "stage_kind": "PATCH_SOLVE",
            "job": "PK_EXP5R1_PATCH_RESTART_V2_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "NB_RESTART_QUAL_G0_EXP5R1_V2_EQ_SOLVE",
            "attempt_id": "pk_exp5r1_patch_restart_v2_eq-0001",
            "auth_id": "PK_EXP5R1_PATCH_RESTART_V2_EQ-AUTH-0001",
            "reservation_id": "RES-PK_EXP5R1_PATCH_RESTART_V2_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v2_entryq_solve",
            "pbs": "submit_PK_EXP5R1_PATCH_RESTART_V2_EQ.pbs",
            "pbs_sha256": "D161DDF496F0F993C6953A2642F205A7929EC7234D2E29375A330832C5CEC9A2",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v2_entryq_solve/submit_PK_EXP5R1_PATCH_RESTART_V2_EQ.pbs\"",
            "cb_exec_mode_sha256": "1B50AB2FA5C2D2441CC764F9D46AE627F8C21A566C3BBA4DFE767C310143F408",
            "cb_attempt_auth_sha256": "9051B71862DAF64A6E8D893A305E16E9DCBBF52C306FC64423BBF7FD70394D0F",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_EXP5R1_PATCH_RESTART_V2.inp",
            "deck_sha256": "61D2B6150A3907F902592C0D56417CA3235C2CE5B05628DE956B5BAB79CC1891",
            "deck_heading": "EXP_V5_R1 Restart Continuation PK_EXP5R1_PATCH_RESTART_V2 from STEP=1, INC=1",
            "mesh_sha256": "8209275C8D95D4AD1A07F2B7855C634521598823AA14E312480764BE45CD2D09",
            "d_lb_digest": "D0BA01339D6B8AED",
            "conn_digest": "AD3E4D5B94200FEB",
            "nphys": 10,
            "nnode": 18,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "7CE81BFEC451C6A0E968C3FED5371F04B5D4FF91CC85F48996BF82256FA3A6F8",
            "predecessor_job": "PK_EXP5R1_PATCH_RESTART_V2_EQ_DC",
            "predecessor_contract_id": "PK_EXP5R1_PATCH_RESTART_V2_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive",
            "oldjob": "PK_EXP5R1_PATCH_EQ_Q1"
},
    P0_C1_R1_V5_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_SOLVE_EXACT_BINDING_V1",
            "manifest_sha256": "E997F46F387284DA78A4616878268AFB97776764D1FA38E3D3A2E56D5F38CDBA",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1_V5",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C1_C00_EXP5R1_DONOR_V5_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "P0_C1_C00_EXP5R1_DONOR_V5_EQ_SOLVE",
            "attempt_id": "P0-C1-C00-EXP5R1-V5-EQ-SOLVE-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V5-EQ-SOLVE-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V5-EQ-SOLVE-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v5_entryq_solve",
            "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V5_EQ.pbs",
            "pbs_sha256": "E56A55B735A42E6ACCD45D341A23EF4302BF6AA247723149CDE154094774483D",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v5_entryq_solve/submit_PK_C1_C00_EXP5R1_DONOR_V5_EQ.pbs\"",
            "cb_exec_mode_sha256": "65B253CE91B5FE291422E7FD9F8C290D577719793EF24F697B2B7E9909179E28",
            "cb_attempt_auth_sha256": "F4E8332DB0E15F02E4E8E40053E3A073917B86F3132B6F537F46009A058D547F",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V5.inp",
            "deck_sha256": "EA6A2D3807A01B89475389AAFD4C0DECE9573BD3056564F7CDE0D6A5BCE93CAF",
            "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V5",
            "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
            "d_lb_digest": "EFBF2E29EC1089B9",
            "conn_digest": "BC3A71AE5B72C41A",
            "nphys": 2906,
            "nnode": 2988,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "21930AC3681D5F0A721E0C7A9BC2A429248094E48E2B9764BDE942F290C1F0F3",
            "predecessor_job": "PK_C1_C00_EXP5R1_DONOR_V5_EQ_DC",
            "predecessor_contract_id": "EXP_V5_R1_P0_C1_C00_V5_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    P0_C1_R1_V6_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "EXP_V5_R1_P0_C1_C00_V6_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "2879A91C0C2C94B6273264B2124EA8562A46873C4E6A7A4A8C1BF1B55C2F703A",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V6_R1_P0_CASE1_V6_HOLD_EQ",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C1_C00_EXP5R1_DONOR_V6_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "P0_C1_C00_EXP5R1_DONOR_V6_EQ_DC",
            "attempt_id": "P0-C1-C00-EXP5R1-V6-EQ-DC-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V6-EQ-DC-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V6-EQ-DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_entryq_dc",
            "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V6_EQ_DC.pbs",
            "pbs_sha256": "0C7D4BA3B0EFC6A7823BF271934398C4DED15A7D2160719F9D362EC37B08B99D",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_entryq_dc/submit_PK_C1_C00_EXP5R1_DONOR_V6_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "FF0ABA05DD08EE6FA445D10DBC59A92E04975FF4D48D48744C834355A32EEAFF",
            "cb_attempt_auth_sha256": "4FCAC8DE80A1CBCA53D27AEAA0B955FE924CECCD2D8DD8F75E87813294A967E5",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V6.inp",
            "deck_sha256": "E55A5599F67BB2C82BC48311F745FE8953276DCA07F41E1608952B4246CE96B7",
            "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V6",
            "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
            "d_lb_digest": "EFBF2E29EC1089B9",
            "conn_digest": "BC3A71AE5B72C41A",
            "nphys": 2906,
            "nnode": 2988,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "21930AC3681D5F0A721E0C7A9BC2A429248094E48E2B9764BDE942F290C1F0F3",
            "attempt_prefix": "pk_c1_c00_exp5r1_donor_v6_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P1_CASE2_V3_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C00_EXP5R1_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "7B80C27A022673BA9DF9D6B19E6739FA3A9FA67884B1C27C3C7A3E21CC60FD04",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V6_R1_P1_CASE2_HOLD_EQ",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R1_P1_CASE2_V3_EQ_DC",
            "attempt_id": "pk_c2_c00_exp5r1_donor_v3_eq_dc-0001",
            "auth_id": "PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_entryq_dc",
            "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC.pbs",
            "pbs_sha256": "C27DC671517DB023F8CFC654E87933CC52262828A34E06D4467998AFEBE492B2",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_entryq_dc/submit_PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "0D2B9ECB32E5EC70E344ABA65ADA2FD099BDF878D8191C01DBE0453BB8F7EFA0",
            "cb_attempt_auth_sha256": "65DE30C95C6C35E27EBE6EC3506FA224C7BCB9595CCC67642D2AC50D2C31756E",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C2_C00_EXP5R1_DONOR_V3.inp",
            "deck_sha256": "544D15624794B4823EFD41E6ABE81D50ACF1DCEC7CC6545B700D5F3487DB80F9",
            "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR_V3",
            "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
            "d_lb_digest": "D6FD6D2EFB65F3D1",
            "conn_digest": "28FF100BA7A75518",
            "nphys": 2906,
            "nnode": 3010,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "8C034BEEF2703DE373E71F10351B5B8698FD440C0F41A182C9FBAAA31A045201",
            "attempt_prefix": "pk_c2_c00_exp5r1_donor_v3_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P2_CASE4_7HOLE_V3_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "40BF4BBE256359762B1BDBCEE3CD6F0042EF83ADA207176B07D66DFECB73214F",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V6_R1_P2_CASE4_SEVENHOLE_HOLD_EQ",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE_V3_EQ_DC",
            "attempt_id": "pk_c4_exp5r1_sevenhole_donor_v3_eq_dc-0001",
            "auth_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_dc",
            "pbs": "submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC.pbs",
            "pbs_sha256": "FF6B3C3FCE00BFEAAE2EFD3660C7B39BDCA722E9F4B76BD205F45BD6AEB4CF07",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_dc/submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "2088677A57986A81A909E2C9A6B04344D290D8CC0DFEBC282EE6835801E294B6",
            "cb_attempt_auth_sha256": "B7CA25206E02F4C9A9FA3A2B83598A150D63CA1F9548D2FA1CDDDE307CE606F7",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3.inp",
            "deck_sha256": "2D8848C249F939F26745DE5D33E1D637530D4770014E4060931142D299359B57",
            "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR_V3",
            "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
            "d_lb_digest": "FFFFFFBC7BFFFFFF",
            "conn_digest": "2045CD942DCF9FB5",
            "nphys": 2566,
            "nnode": 2688,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "BCF69768720F2E28E1491C099665D92083F44617AD9D9BC90186CD94886426A8",
            "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_v3_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    P0_C1_R1_V6_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "EXP_V5_R1_P0_C1_C00_V6_ENTRYQ_SOLVE_EXACT_BINDING_V1",
            "manifest_sha256": "3B81D62929A47968BAF14CCD6C3DA9D0BBBF8A8E90782BFAEB1F969405CAD174",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V6_R1_P0_CASE1_V6_HOLD_EQ",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C1_C00_EXP5R1_DONOR_V6_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "P0_C1_C00_EXP5R1_DONOR_V6_EQ_SOLVE",
            "attempt_id": "P0-C1-C00-EXP5R1-V6-EQ-SOLVE-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V6-EQ-SOLVE-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V6-EQ-SOLVE-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_entryq_solve",
            "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V6_EQ.pbs",
            "pbs_sha256": "7765392141D5222C8F6463F3F53DB67BC89DB86522DB600CA756CC2259755E16",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_entryq_solve/submit_PK_C1_C00_EXP5R1_DONOR_V6_EQ.pbs\"",
            "cb_exec_mode_sha256": "8CBA6A8DA3C3B2963F2E2D14A8B3526D4DA2DF950F278C1C0B4C7D1D013B045E",
            "cb_attempt_auth_sha256": "926FE4EC931CB0ABA88BD9956F732FB8923B1B56B8A8DAA51B9D9247BC2437C3",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V6.inp",
            "deck_sha256": "E55A5599F67BB2C82BC48311F745FE8953276DCA07F41E1608952B4246CE96B7",
            "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V6",
            "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
            "d_lb_digest": "EFBF2E29EC1089B9",
            "conn_digest": "BC3A71AE5B72C41A",
            "nphys": 2906,
            "nnode": 2988,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "21930AC3681D5F0A721E0C7A9BC2A429248094E48E2B9764BDE942F290C1F0F3",
            "predecessor_job": "PK_C1_C00_EXP5R1_DONOR_V6_EQ_DC",
            "predecessor_contract_id": "EXP_V5_R1_P0_C1_C00_V6_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P1_CASE2_V3_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C00_EXP5R1_DONOR_V3_ENTRYQ_EXACT_BINDING_V1",
            "manifest_sha256": "98434CDCA6D5D100AD22752D2946BFDF6D3ABD995C2FBD8B9A5D79003B4E0E4C",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V6_R1_P1_CASE2_HOLD_EQ",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C2_C00_EXP5R1_DONOR_V3_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R1_P1_CASE2_V3_EQ_SOLVE",
            "attempt_id": "pk_c2_c00_exp5r1_donor_v3_eq-0001",
            "auth_id": "PK_C2_C00_EXP5R1_DONOR_V3_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V3_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_entryq_solve",
            "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_V3_EQ.pbs",
            "pbs_sha256": "66CF07A52F6D5AEDEB9FD80528DBD36DD55C40957EC855D09284CEB8DBE05BEB",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_entryq_solve/submit_PK_C2_C00_EXP5R1_DONOR_V3_EQ.pbs\"",
            "cb_exec_mode_sha256": "64F0E92218B306A88E21C6A92747ED51C44780907C7BB2F704D2EEE7FB079B90",
            "cb_attempt_auth_sha256": "5F1D067DA14A296F8A21CB8503027CD090B35E1679166228CBA84F28F9329454",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C2_C00_EXP5R1_DONOR_V3.inp",
            "deck_sha256": "544D15624794B4823EFD41E6ABE81D50ACF1DCEC7CC6545B700D5F3487DB80F9",
            "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR_V3",
            "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
            "d_lb_digest": "D6FD6D2EFB65F3D1",
            "conn_digest": "28FF100BA7A75518",
            "nphys": 2906,
            "nnode": 3010,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "8C034BEEF2703DE373E71F10351B5B8698FD440C0F41A182C9FBAAA31A045201",
            "predecessor_job": "PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC",
            "predecessor_contract_id": "PK_C2_C00_EXP5R1_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P2_CASE4_7HOLE_V3_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_EXACT_BINDING_V1",
            "manifest_sha256": "AD030C6E4D1B9E934BD9E3380E7A91F3C8097842C7CB8CDDA804F14789C4E12B",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V6_R1_P2_CASE4_SEVENHOLE_HOLD_EQ",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE_V3_EQ_SOLVE",
            "attempt_id": "pk_c4_exp5r1_sevenhole_donor_v3_eq-0001",
            "auth_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_solve",
            "pbs": "submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ.pbs",
            "pbs_sha256": "4E5C09AB22919300FD834EF9B820C906FB149C418E6CD4D7CA431D33C28299DE",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_solve/submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ.pbs\"",
            "cb_exec_mode_sha256": "00A7065C2DA33D548EF5AAFC62A83654108958A006D8C14E1C95A3A2FC934992",
            "cb_attempt_auth_sha256": "EBC6D9AFFF6BCBA007E6C7FABE415D5D509637ED84FCEE0FD23EFF79C4E69C73",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3.inp",
            "deck_sha256": "2D8848C249F939F26745DE5D33E1D637530D4770014E4060931142D299359B57",
            "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR_V3",
            "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
            "d_lb_digest": "FFFFFFBC7BFFFFFF",
            "conn_digest": "2045CD942DCF9FB5",
            "nphys": 2566,
            "nnode": 2688,
            "walltime_hours": 4,
            "queue": "entryq",
            "obst_txt_sha256": "BCF69768720F2E28E1491C099665D92083F44617AD9D9BC90186CD94886426A8",
            "predecessor_job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC",
            "predecessor_contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P1_CASE2_V3_NOLS_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "0B4DBBADF4C9E36BB97C7681CB3760C93F8D16D71DBAC7AED7E94F8580A5AE04",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V6_R1_P1_CASE2_HOLD_EQ_NOLS",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R1_P1_CASE2_V3_NOLS_EQ_DC",
            "attempt_id": "pk_c2_c00_exp5r1_donor_v3_nols_eq_dc-0001",
            "auth_id": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_nols_entryq_dc",
            "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC.pbs",
            "pbs_sha256": "71AEA9D6164B0E0F082FA0BF16502D386367691BC800806E22518276369E6F4F",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_nols_entryq_dc/submit_PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "888480CB62D6FEEA4C40A1567A869F3ECF598B5C903C42199E8B5981BCF4C7D7",
            "cb_attempt_auth_sha256": "3619D93F0403F9B3CA9F6D74204797FF33A0BF40DBCF56C5201904EA46A1845E",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS.inp",
            "deck_sha256": "0B9DE833470E7C45331317DE329A6325F9586A447E69DB93A8461431BBB794DA",
            "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR_V3_NOLS",
            "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
            "d_lb_digest": "D6FD6D2EFB65F3D1",
            "conn_digest": "28FF100BA7A75518",
            "nphys": 2906,
            "nnode": 3010,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "8C034BEEF2703DE373E71F10351B5B8698FD440C0F41A182C9FBAAA31A045201",
            "attempt_prefix": "pk_c2_c00_exp5r1_donor_v3_nols_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    P0_C1_R1_V6_NOLS_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "42FCA802E2826AB65BD5D3E5BB3156BB0FAC09363D096848E192BCD08A3C85D2",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V6_R1_P0_CASE1_V6_HOLD_EQ_NOLS",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "P0_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC",
            "attempt_id": "P0-C1-C00-EXP5R1-V6-NOLS-EQ-DC-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V6-NOLS-EQ-DC-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V6-NOLS-EQ-DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_nols_entryq_dc",
            "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC.pbs",
            "pbs_sha256": "F4091E2F9CB11170EDF91BEA4DEE76BB5F7F948556B62B347E0FB663802D5D3D",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_nols_entryq_dc/submit_PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "C4E0845D9D834AFA9166DF2ADBF1B34511D92325ED28B560DBE1AB2F24D9B11C",
            "cb_attempt_auth_sha256": "DEBA5B2C50586B9A1DEEC2C2965C7C8B67A98A1A05E24FE50ACB3C99094BBB51",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V6_NOLS.inp",
            "deck_sha256": "FF3DB927A38C7435E27A1F16F6D6D3857965B4251802407C70B9EC8EA6FC81B6",
            "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V6_NOLS",
            "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
            "d_lb_digest": "EFBF2E29EC1089B9",
            "conn_digest": "BC3A71AE5B72C41A",
            "nphys": 2906,
            "nnode": 2988,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "21930AC3681D5F0A721E0C7A9BC2A429248094E48E2B9764BDE942F290C1F0F3",
            "attempt_prefix": "pk_c1_c00_exp5r1_donor_v6_nols_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P1_CASE2_V3_NOLS_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_ENTRYQ_EXACT_BINDING_V1",
            "manifest_sha256": "AB2B497FF31D94C6FCB0DDBE73CD4B8617A1D93EDB9476E6760B30A0148AB44D",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V6_R1_P1_CASE2_HOLD_EQ_NOLS",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R1_P1_CASE2_V3_NOLS_EQ_SOLVE",
            "attempt_id": "pk_c2_c00_exp5r1_donor_v3_nols_eq-0001",
            "auth_id": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_nols_entryq_solve",
            "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ.pbs",
            "pbs_sha256": "AE5F23980FA62248C2B4B48355D4D28BE4B33E345ACA081D80ACE434E32090A2",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_nols_entryq_solve/submit_PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ.pbs\"",
            "cb_exec_mode_sha256": "EC77FA588817EA603AE2030FCE69D2FD70BFE51128FC391D611D0266E61A42CF",
            "cb_attempt_auth_sha256": "3D1A0E341A0F9853D42834D5A67145FB1698CE96E02E3C1E0533CB7464D6EB40",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS.inp",
            "deck_sha256": "0B9DE833470E7C45331317DE329A6325F9586A447E69DB93A8461431BBB794DA",
            "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR_V3_NOLS",
            "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
            "d_lb_digest": "D6FD6D2EFB65F3D1",
            "conn_digest": "28FF100BA7A75518",
            "nphys": 2906,
            "nnode": 3010,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "8C034BEEF2703DE373E71F10351B5B8698FD440C0F41A182C9FBAAA31A045201",
            "predecessor_job": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC",
            "predecessor_contract_id": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    P0_C1_R1_V6_NOLS_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_SOLVE_EXACT_BINDING_V1",
            "manifest_sha256": "24EA10A43B8290F129643E57D524476EBD2AD31195B19259E7FDED51989DE11E",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V6_R1_P0_CASE1_V6_HOLD_EQ_NOLS",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "P0_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_SOLVE",
            "attempt_id": "P0-C1-C00-EXP5R1-V6-NOLS-EQ-SOLVE-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V6-NOLS-EQ-SOLVE-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V6-NOLS-EQ-SOLVE-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_nols_entryq_solve",
            "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ.pbs",
            "pbs_sha256": "0ED23AF034F29115FB8E6A084EA00018C89698B6D1FC00854D27A27CE12D0983",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_nols_entryq_solve/submit_PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ.pbs\"",
            "cb_exec_mode_sha256": "EE1F76261380C446B7487569B6951893482DE762E28654B3F96B3837681D1F09",
            "cb_attempt_auth_sha256": "59552A4C5F7D74564C5EB4A7CADCC59DC05FB3684D1AD350A2A38A5E8AD93E36",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "uel_sha256": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
            "uel_anchor_sha256": "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F",
            "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V6_NOLS.inp",
            "deck_sha256": "FF3DB927A38C7435E27A1F16F6D6D3857965B4251802407C70B9EC8EA6FC81B6",
            "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V6_NOLS",
            "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
            "d_lb_digest": "EFBF2E29EC1089B9",
            "conn_digest": "BC3A71AE5B72C41A",
            "nphys": 2906,
            "nnode": 2988,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "21930AC3681D5F0A721E0C7A9BC2A429248094E48E2B9764BDE942F290C1F0F3",
            "predecessor_job": "PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC",
            "predecessor_contract_id": "EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P1_CASE2_V4_R2_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "D6437F7D7E6182122D32C76AD52CDFF1206842A34B5231C2D0903E53A99A6870",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_HOLD_EQ_V4",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_CASE2_V4_EQ_DC",
            "attempt_id": "pk_c2_c00_exp5r2_donor_v4_eq_dc-0001",
            "auth_id": "PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r2_donor_v4_entryq_dc",
            "pbs": "submit_PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC.pbs",
            "pbs_sha256": "1CAFFE5847792D2A599BBF2251B662C19B6A7FA37C5C6FF7B4893E72B3B216C1",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r2_donor_v4_entryq_dc/submit_PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "6296223B1BEDE10D2F8C971029D1BEBB2B1B9D6B73E5A1ACC32276B3241BFAF6",
            "cb_attempt_auth_sha256": "0D02E897C68ED2CD99A0084885BC535C98F45F048BA7BFC983676E0531DA9C3C",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C00_EXP5R2_DONOR_V4.inp",
            "deck_sha256": "67E4331A5073C9F6A229D50755FB95E6F2F43394301F535FFE5120F4151A41A2",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C00_EXP5R2_DONOR_V4",
            "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
            "d_lb_digest": "D6FD6D2EFB65F3D1",
            "conn_digest": "28FF100BA7A75518",
            "nphys": 2906,
            "nnode": 3010,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "71E2270F1F16DF588551444CFB88347A6ED683E1E7D23DA3A2859F71F6A19B7F",
            "attempt_prefix": "pk_c2_c00_exp5r2_donor_v4_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P1_CASE2_V4_R2_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_EXACT_BINDING_V1",
            "manifest_sha256": "8C072E3D60C1819806CAD3DCB6E1BE5E3DAFC290FEE00683470CEB7FFB02690C",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_HOLD_EQ_V4",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C2_C00_EXP5R2_DONOR_V4_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_CASE2_V4_EQ_SOLVE",
            "attempt_id": "pk_c2_c00_exp5r2_donor_v4_eq-0001",
            "auth_id": "PK_C2_C00_EXP5R2_DONOR_V4_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R2_DONOR_V4_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r2_donor_v4_entryq_solve",
            "pbs": "submit_PK_C2_C00_EXP5R2_DONOR_V4_EQ.pbs",
            "pbs_sha256": "CF3D3A30186209DEF994D00AC18B539DB40AFFA4B4ACA4988F36F6B28889760A",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r2_donor_v4_entryq_solve/submit_PK_C2_C00_EXP5R2_DONOR_V4_EQ.pbs\"",
            "cb_exec_mode_sha256": "FD5609F9FEA62F7D67488056ACA8B339ABDFBA12C61C7A683D5A22D04B51597C",
            "cb_attempt_auth_sha256": "000926AEE4B8FE8298404EB569744CA511C62383780F71FE32EF14CA0A30E6B9",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C00_EXP5R2_DONOR_V4.inp",
            "deck_sha256": "67E4331A5073C9F6A229D50755FB95E6F2F43394301F535FFE5120F4151A41A2",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C00_EXP5R2_DONOR_V4",
            "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
            "d_lb_digest": "D6FD6D2EFB65F3D1",
            "conn_digest": "28FF100BA7A75518",
            "nphys": 2906,
            "nnode": 3010,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "71E2270F1F16DF588551444CFB88347A6ED683E1E7D23DA3A2859F71F6A19B7F",
            "predecessor_job": "PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC",
            "predecessor_contract_id": "PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    P0_C1_R2_V7_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "EXP_V5_R2_P0_C1_C00_V7_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "F6DFA21EFCE3A7205C31ABEF5F7DF510E8713DB79455072FDE25AA71DCA47CA9",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P0_CASE1_HOLD_EQ_V7",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C1_C00_EXP5R2_DONOR_V7_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "P0_C1_C00_EXP5R2_DONOR_V7_EQ_DC",
            "attempt_id": "P0-C1-C00-EXP5R2-V7-EQ-DC-0001",
            "auth_id": "P0-C1-C00-EXP5R2-V7-EQ-DC-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R2-V7-EQ-DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r2_donor_v7_entryq_dc",
            "pbs": "submit_PK_C1_C00_EXP5R2_DONOR_V7_EQ_DC.pbs",
            "pbs_sha256": "F296E11243E4D38972177B6297A1B05AE7149EAA57F1152FE1188382CE95D2AE",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r2_donor_v7_entryq_dc/submit_PK_C1_C00_EXP5R2_DONOR_V7_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "1164C00D1B13EFD2D7C504DFD05C5A2CE25D8697EEB568B5E281630621714757",
            "cb_attempt_auth_sha256": "DD9BDE4C7DC385A236210372699FD3D0C031454CCC686348A9C38CC3CBF39E22",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C1_C00_EXP5R2_DONOR_V7.inp",
            "deck_sha256": "1F228A229A0F5B1B6341FDFD39C762FF5EDEC6A27FEFC990202416011E46AFDD",
            "deck_heading": "EXP_V5_R2 Method C PK_C1_C00_EXP5R2_DONOR_V7",
            "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
            "d_lb_digest": "EFBF2E29EC1089B9",
            "conn_digest": "BC3A71AE5B72C41A",
            "nphys": 2906,
            "nnode": 2988,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "D0CB1932CAF7D562F10267D90EC2CAAC9C1770FE651BF56303C96C1A2596A8AD",
            "attempt_prefix": "pk_c1_c00_exp5r2_donor_v7_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P2_CASE4_7HOLE_V4_R2_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "249E4EDC5E6CC21FE03CD51911A7AC7E0E1460836F8669F1EC43F370138B3CF1",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P2_CASE4_7HOLE_HOLD_EQ_V4",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R2_P2_CASE4_V4_EQ_DC",
            "attempt_id": "pk_c4_exp5r2_sevenhole_v4_eq_dc-0001",
            "auth_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_dc",
            "pbs": "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC.pbs",
            "pbs_sha256": "76E057134C9E6B0CB1970D997AAF13DEDE10404FB527929496DCF0C725AEF9BD",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_dc/submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "D8029A3BCCB1DF65143B15C6336E988F88624D5280705A8774D57DEA7679CCC4",
            "cb_attempt_auth_sha256": "167C4F9CC0D344C354E0B903388A25C1CCD3A20AE98B4E2C887B083CEE1BBD20",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4.inp",
            "deck_sha256": "84CEAC639C67638562AB0047845703DCE64BBC494AB6623376D01E6B83A5340C",
            "deck_heading": "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V4",
            "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
            "d_lb_digest": "FFFFFFBC7BFFFFFF",
            "conn_digest": "2045CD942DCF9FB5",
            "nphys": 2566,
            "nnode": 2688,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "185D99873F79C467970B4EDDDE40F1D188CB3412F6AF4CEE83A6A19A017ED6A0",
            "attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v4_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    P0_C1_R2_V7_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "EXP_V5_R2_P0_C1_C00_V7_ENTRYQ_SOLVE_EXACT_BINDING_V1",
            "manifest_sha256": "2359B52876F1038A292A525222AA861ED467A5FF56987204E796EC0E2C48C997",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P0_CASE1_HOLD_EQ_V7",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C1_C00_EXP5R2_DONOR_V7_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "P0_C1_C00_EXP5R2_DONOR_V7_EQ_SOLVE",
            "attempt_id": "P0-C1-C00-EXP5R2-V7-EQ-SOLVE-0001",
            "auth_id": "P0-C1-C00-EXP5R2-V7-EQ-SOLVE-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R2-V7-EQ-SOLVE-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r2_donor_v7_entryq_solve",
            "pbs": "submit_PK_C1_C00_EXP5R2_DONOR_V7_EQ.pbs",
            "pbs_sha256": "C77306789CDB8C44482CD0473BC42CE2BD53FC2651B354D225A2647C7A456218",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r2_donor_v7_entryq_solve/submit_PK_C1_C00_EXP5R2_DONOR_V7_EQ.pbs\"",
            "cb_exec_mode_sha256": "B97EB9A5A9F47C9137B42DD2B1E231C0E85CE22874206C4361336F7984C08EA5",
            "cb_attempt_auth_sha256": "3A8668444E36CB0AB8EFADA23A1A2C19D8BE7EB1A45A72C8175E044E7F2491A3",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C1_C00_EXP5R2_DONOR_V7.inp",
            "deck_sha256": "1F228A229A0F5B1B6341FDFD39C762FF5EDEC6A27FEFC990202416011E46AFDD",
            "deck_heading": "EXP_V5_R2 Method C PK_C1_C00_EXP5R2_DONOR_V7",
            "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
            "d_lb_digest": "EFBF2E29EC1089B9",
            "conn_digest": "BC3A71AE5B72C41A",
            "nphys": 2906,
            "nnode": 2988,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "D0CB1932CAF7D562F10267D90EC2CAAC9C1770FE651BF56303C96C1A2596A8AD",
            "predecessor_job": "PK_C1_C00_EXP5R2_DONOR_V7_EQ_DC",
            "predecessor_contract_id": "EXP_V5_R2_P0_C1_C00_V7_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P2_CASE4_7HOLE_V4_R2_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_EXACT_BINDING_V1",
            "manifest_sha256": "9C7788082085676CADEDB21221EE0F8F5D7C8AC79704FFD18563E50D51C4A683",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P2_CASE4_7HOLE_HOLD_EQ_V4",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R2_P2_CASE4_V4_EQ_SOLVE",
            "attempt_id": "pk_c4_exp5r2_sevenhole_v4_eq-0001",
            "auth_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_solve",
            "pbs": "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ.pbs",
            "pbs_sha256": "58E541C8DF2703AF822CEBBDC8DBA9DFADFF3A17A5C8EBBC4C6643BDE3C72BE8",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_solve/submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ.pbs\"",
            "cb_exec_mode_sha256": "F806615EF06EFE72D16B1022CE3603F931097FCF08739FA9C913023036648C42",
            "cb_attempt_auth_sha256": "2CC564A5E06E3558CB762F26C7DD19E7B9C1F3C64F3B1E1A087681B705E53C12",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4.inp",
            "deck_sha256": "84CEAC639C67638562AB0047845703DCE64BBC494AB6623376D01E6B83A5340C",
            "deck_heading": "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V4",
            "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
            "d_lb_digest": "FFFFFFBC7BFFFFFF",
            "conn_digest": "2045CD942DCF9FB5",
            "nphys": 2566,
            "nnode": 2688,
            "walltime_hours": 4,
            "queue": "entryq",
            "obst_txt_sha256": "185D99873F79C467970B4EDDDE40F1D188CB3412F6AF4CEE83A6A19A017ED6A0",
            "predecessor_job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC",
            "predecessor_contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P2_CASE4_7HOLE_V5_R2_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "9340C9FE2AED54567461C06139DFC2FCF4F8997900584845B4D82CDD5E624E83",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P2_CASE4_7HOLE_HOLD_EQ_V5",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R2_P2_CASE4_V5_EQ_DC",
            "attempt_id": "pk_c4_exp5r2_sevenhole_v5_eq_dc-0001",
            "auth_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v5_entryq_dc",
            "pbs": "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC.pbs",
            "pbs_sha256": "7D9C090D55F18418DBCC48FE78202FAC64A8F7FAEB0EF7E47424FFD8F5D05262",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v5_entryq_dc/submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "DAFB1C7EAEE00595E12312957EDFB241DFD19BC96BA5BDB8DAA4537EAD271563",
            "cb_attempt_auth_sha256": "F212215850DB3F079A7AAFA6CB2B54215F00E72E4DE039525EEE9AF014F800AB",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5.inp",
            "deck_sha256": "F528B89A2964E8A787F29EE7BA5BDB55E4D2871B07A089EAC92E58A04742E778",
            "deck_heading": "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V5",
            "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
            "d_lb_digest": "FFFFFFBC7BFFFFFF",
            "conn_digest": "2045CD942DCF9FB5",
            "nphys": 2566,
            "nnode": 2688,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "185D99873F79C467970B4EDDDE40F1D188CB3412F6AF4CEE83A6A19A017ED6A0",
            "attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v5_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P1_CASE2_C01_EARLY_U0055_R2_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "8DD394E6D7E342ACC7B31BD05B8F2BA9211C7FF1B6A336A951878C05D49E36ED",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_EARLY_U0055",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_C2_C01_EARLY_U0055_DC",
            "attempt_id": "pk_c2_c01_exp5r2_early_u0055_eq_dc-0001",
            "auth_id": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_early_u0055_entryq_dc",
            "pbs": "submit_PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC.pbs",
            "pbs_sha256": "0AE189A263F706FFE5A2A7ABEAC6968C298F24691B25D015FEA9F4D02EAA1BB9",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_early_u0055_entryq_dc/submit_PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "CFF7414DCEC37E1CC384362756B6BA68566F05F34DB81245C8D657645FF60518",
            "cb_attempt_auth_sha256": "F340BB83AAB9CBF9CB88D2D8860B714C190B06482B46BA8F59F37D91D6090888",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C01_EXP5R2_EARLY_U0055.inp",
            "deck_sha256": "7A4336F07FCC95B2499FA1C2DAE93C09E0698D2396E1F4479058CE41DB19D96A",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_EXP5R2_EARLY_U0055",
            "mesh_sha256": "A302432ECAA8F8CA432F840DDC3C7382FA60E83B2FE590F8321DD58E87C86E15",
            "d_lb_digest": "FA5DE1ED8ADDDA05",
            "conn_digest": "4A5E86BAEAFFE62D",
            "nphys": 3260,
            "nnode": 3439,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "5A00AA297AE14200470AE23F7A326655613F53B20A339A5F02577A398D6F5F1C",
            "attempt_prefix": "pk_c2_c01_exp5r2_early_u0055_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P2_CASE4_7HOLE_V5_R2_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_ENTRYQ_EXACT_BINDING_V1",
            "manifest_sha256": "23609693B5630102AB7C84186D7DD0F95A5D341F0E63D9BEB4358C275434270E",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P2_CASE4_7HOLE_HOLD_EQ_V5",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R2_P2_CASE4_V5_EQ_SOLVE",
            "attempt_id": "pk_c4_exp5r2_sevenhole_v5_eq-0001",
            "auth_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v5_entryq_solve",
            "pbs": "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ.pbs",
            "pbs_sha256": "5CB614062CF8A1711C9B3D703DDBB9A546BEE7EE499B0AFAAA99A1C985471B0E",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v5_entryq_solve/submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ.pbs\"",
            "cb_exec_mode_sha256": "08D39221FBD130FEC1C5EE454CBD570ECEFFB160765C5BAF1093D4361AACECDB",
            "cb_attempt_auth_sha256": "11FF8877EBF7E7C34262E55DACB561ACED239CF3A25C2CA026B26BA420E79B4A",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5.inp",
            "deck_sha256": "F528B89A2964E8A787F29EE7BA5BDB55E4D2871B07A089EAC92E58A04742E778",
            "deck_heading": "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V5",
            "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
            "d_lb_digest": "FFFFFFBC7BFFFFFF",
            "conn_digest": "2045CD942DCF9FB5",
            "nphys": 2566,
            "nnode": 2688,
            "walltime_hours": 4,
            "queue": "entryq",
            "obst_txt_sha256": "185D99873F79C467970B4EDDDE40F1D188CB3412F6AF4CEE83A6A19A017ED6A0",
            "predecessor_job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC",
            "predecessor_contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P1_CASE2_C01_EARLY_U0055_R2_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_EXACT_BINDING_V1",
            "manifest_sha256": "AB061E7C7EC176B6F60299E550C4A8BE6B0E15E8A185227D5166BA908FE0ED3F",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_EARLY_U0055",
            "stage": 2,
            "stage_kind": "NONMATCHING_TRANSFER_SOLVE",
            "job": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_C2_C01_EARLY_U0055_SOLVE",
            "attempt_id": "pk_c2_c01_exp5r2_early_u0055_eq-0001",
            "auth_id": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C01_EXP5R2_EARLY_U0055_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_early_u0055_entryq_solve",
            "pbs": "submit_PK_C2_C01_EXP5R2_EARLY_U0055_EQ.pbs",
            "pbs_sha256": "3790A1DFCD78B205DB5EB10AF8DD05F4282E39808B1E02AA43199629AC4D1091",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_early_u0055_entryq_solve/submit_PK_C2_C01_EXP5R2_EARLY_U0055_EQ.pbs\"",
            "cb_exec_mode_sha256": "CD5C7673477893DE8C81B989BFDDBDF5790F55C1CFCD51D9F3ECD700B5323104",
            "cb_attempt_auth_sha256": "9BC07563CF3A6C8F5D167A652A58988CF582DE04283EBBA01AEE1D5D5CCC7BDC",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C01_EXP5R2_EARLY_U0055.inp",
            "deck_sha256": "7A4336F07FCC95B2499FA1C2DAE93C09E0698D2396E1F4479058CE41DB19D96A",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_EXP5R2_EARLY_U0055",
            "mesh_sha256": "A302432ECAA8F8CA432F840DDC3C7382FA60E83B2FE590F8321DD58E87C86E15",
            "d_lb_digest": "FA5DE1ED8ADDDA05",
            "conn_digest": "4A5E86BAEAFFE62D",
            "nphys": 3260,
            "nnode": 3439,
            "walltime_hours": 4,
            "queue": "entryq",
            "obst_txt_sha256": "5A00AA297AE14200470AE23F7A326655613F53B20A339A5F02577A398D6F5F1C",
            "predecessor_job": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC",
            "predecessor_contract_id": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P1_CASE2_C01_CONF_U0055_R2_ENTRYQ_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "8D6201BDFDFEC8F5AB91201EF79BA586A25F74BE50017E311681053E77EE0E5F",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_CONF_U0055",
            "stage": 1,
            "stage_kind": "NONMATCHING_TRANSFER_DATACHECK",
            "job": "PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_CONF_U0055_DC",
            "attempt_id": "pk_c2_c01_exp5r2_conf_u0055_eq_dc-0001",
            "auth_id": "PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_entryq_dc",
            "pbs": "submit_PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC.pbs",
            "pbs_sha256": "5CF679F0691F20994C4BA40F504840C4A1E3C1C1252D0A395C71E03CC7FE302D",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_entryq_dc/submit_PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "836924AAC73E53F31A437D78074598B42D65A4DA505CA22D42C9967CF8284C53",
            "cb_attempt_auth_sha256": "B882F21C66193478FA0C97CF5419B27CFEE99C19E1B8E5A5DE5F55862572E3E2",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C01_EXP5R2_CONF_U0055.inp",
            "deck_sha256": "324D135292700847C40148F6728575A88AE58F9E7EC274954D7E15F3B28F7D2E",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_EXP5R2_CONF_U0055",
            "mesh_sha256": "3B8D8DB06C92742A1EEA2EA7E61E7A98AB826E21F0D80C5F1CA7AA2E37F185CF",
            "d_lb_digest": "BDC22C0381AD17ED",
            "conn_digest": "7317ADFFAFEDCABA",
            "nphys": 3687,
            "nnode": 3699,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "95BFD7EC6DBD79E963DB60CD5EA15D0B11FE60A1C3E9B7BD810873F411036C73",
            "attempt_prefix": "pk_c2_c01_exp5r2_conf_u0055_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P1_CASE2_C01_CONF_U0055_R2_ENTRYQ_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C01_EXP5R2_CONF_U0055_EQ_EXACT_BINDING_V1",
            "manifest_sha256": "D838A40353224BE2D41A6DE9C59C947975F39C9D2FD3F6F36D00CF3BF23091B4",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_CONF_U0055",
            "stage": 2,
            "stage_kind": "NONMATCHING_TRANSFER_SOLVE",
            "job": "PK_C2_C01_EXP5R2_CONF_U0055_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_CONF_U0055_SOLVE",
            "attempt_id": "pk_c2_c01_exp5r2_conf_u0055_eq-0001",
            "auth_id": "PK_C2_C01_EXP5R2_CONF_U0055_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C01_EXP5R2_CONF_U0055_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_entryq_solve",
            "pbs": "submit_PK_C2_C01_EXP5R2_CONF_U0055_EQ.pbs",
            "pbs_sha256": "B98F2AC9A1E1088AECEB7CCC4A8D94B5FD9A28F2E81239A64E9A84D1FA066469",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_entryq_solve/submit_PK_C2_C01_EXP5R2_CONF_U0055_EQ.pbs\"",
            "cb_exec_mode_sha256": "41F28E48AEC6CD0A67E22C496D621529F733D21AFCC9AD537A8488574AD15373",
            "cb_attempt_auth_sha256": "4A88D86F3027C2DA9317C28136189FEB4B4C1C5FF6A0B738FAAC60C9B6391245",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C01_EXP5R2_CONF_U0055.inp",
            "deck_sha256": "324D135292700847C40148F6728575A88AE58F9E7EC274954D7E15F3B28F7D2E",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_EXP5R2_CONF_U0055",
            "mesh_sha256": "3B8D8DB06C92742A1EEA2EA7E61E7A98AB826E21F0D80C5F1CA7AA2E37F185CF",
            "d_lb_digest": "BDC22C0381AD17ED",
            "conn_digest": "7317ADFFAFEDCABA",
            "nphys": 3687,
            "nnode": 3699,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "95BFD7EC6DBD79E963DB60CD5EA15D0B11FE60A1C3E9B7BD810873F411036C73",
            "predecessor_job": "PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC",
            "predecessor_contract_id": "PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P1_CASE2_C01_CONF_U0055_R2_OPT_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "12D9D652E0ED171D347D1AB0F92713725EC9730F1FD82184A8B6BE45E4BEDBE1",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_CONF_U0055_R2",
            "stage": 1,
            "stage_kind": "NONMATCHING_TRANSFER_DATACHECK",
            "job": "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_CONF_U0055_R2_DC",
            "attempt_id": "pk_c2_c01_exp5r2_conf_u0055_r2_eq_dc-0001",
            "auth_id": "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_r2_entryq_dc",
            "pbs": "submit_PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC.pbs",
            "pbs_sha256": "516084E0EE926721B70FE2BE9C9E5FD29B50565483187F3247EDCE5936D796F0",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_r2_entryq_dc/submit_PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "C2620746E9E8549499FA611DB04B12129E495DC9315976CF0510619E20ADFDF7",
            "cb_attempt_auth_sha256": "37C311E9CE74CEC18590AA55705F349C177A8102A8D97DDD1E4C134CAD9151EB",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C01_EXP5R2_CONF_U0055_R2.inp",
            "deck_sha256": "932F7D9CFF6451A4654DBBC3600116AD3024A2B25952636A239EA82A73BF14EC",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_EXP5R2_CONF_U0055_R2",
            "mesh_sha256": "3B8D8DB06C92742A1EEA2EA7E61E7A98AB826E21F0D80C5F1CA7AA2E37F185CF",
            "d_lb_digest": "BDC22C0381AD17ED",
            "conn_digest": "7317ADFFAFEDCABA",
            "nphys": 3687,
            "nnode": 3699,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "95BFD7EC6DBD79E963DB60CD5EA15D0B11FE60A1C3E9B7BD810873F411036C73",
            "attempt_prefix": "pk_c2_c01_exp5r2_conf_u0055_r2_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P1_CASE2_C01_CONF_U0055_R2_OPT_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_EXACT_BINDING_V1",
            "manifest_sha256": "965975EFA0221AB3D368BA9C3CA4004F855585C204DFA628550D67F5BB12061C",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_CONF_U0055_R2",
            "stage": 2,
            "stage_kind": "NONMATCHING_TRANSFER_SOLVE",
            "job": "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_CONF_U0055_R2_SOLVE",
            "attempt_id": "pk_c2_c01_exp5r2_conf_u0055_r2_eq-0001",
            "auth_id": "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_r2_entryq_solve",
            "pbs": "submit_PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ.pbs",
            "pbs_sha256": "7602E3AFF497F16A0B4F1969C64DFF3B3C4565CA63117D855F05D3465822EE66",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_r2_entryq_solve/submit_PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ.pbs\"",
            "cb_exec_mode_sha256": "36E04D58975C17F8138F5337A868B29C3F088D09343401596F6B1259EE490CFB",
            "cb_attempt_auth_sha256": "84F095CE0773A1B497E688835C30F96D38AD4D220DF6F39032C25B4BE673D555",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C01_EXP5R2_CONF_U0055_R2.inp",
            "deck_sha256": "932F7D9CFF6451A4654DBBC3600116AD3024A2B25952636A239EA82A73BF14EC",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_EXP5R2_CONF_U0055_R2",
            "mesh_sha256": "3B8D8DB06C92742A1EEA2EA7E61E7A98AB826E21F0D80C5F1CA7AA2E37F185CF",
            "d_lb_digest": "BDC22C0381AD17ED",
            "conn_digest": "7317ADFFAFEDCABA",
            "nphys": 3687,
            "nnode": 3699,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "95BFD7EC6DBD79E963DB60CD5EA15D0B11FE60A1C3E9B7BD810873F411036C73",
            "predecessor_job": "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC",
            "predecessor_contract_id": "PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P1_CASE2_C02_CONF_U0058_R2_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "0CD9D02CE3F4CC42C6260351F1890B4C98679507F76FD1C0F9C36320DC0932C8",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C02_CONF_U0058",
            "stage": 1,
            "stage_kind": "NONMATCHING_TRANSFER_DATACHECK",
            "job": "PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C02_CONF_U0058_DC",
            "attempt_id": "pk_c2_c02_exp5r2_conf_u0058_eq_dc-0001",
            "auth_id": "PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c02_exp5r2_conf_u0058_entryq_dc",
            "pbs": "submit_PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC.pbs",
            "pbs_sha256": "26F8CDA7FB24F47616FC58A1F3666E82C8F94276FB0563DB67AD740A89A45403",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c02_exp5r2_conf_u0058_entryq_dc/submit_PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "DD623BD13B058C47A3B8626BA80A314911B1EF1AA38032918DBC23F6128F250A",
            "cb_attempt_auth_sha256": "31E739288AD4086AE6DB8B98A0F5FFCFAFEE9B1D0EC561F2E89DAE3D4193037A",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C02_EXP5R2_CONF_U0058.inp",
            "deck_sha256": "F060B786723774A73A053F13F7DD0CA4DD7DA3CCF11E438E45E016F45E577A73",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C02_EXP5R2_CONF_U0058",
            "mesh_sha256": "6B2F1A2D8E71A7042F74B56369D441BBB16A4617F0FDBECB7C41CD77A1954961",
            "d_lb_digest": "992B957A58972CC0",
            "conn_digest": "84880D322022AAC0",
            "nphys": 4635,
            "nnode": 4569,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "38A39F494929B98CBBEA3EFCE361E0D70DDDCDB3C8DBCE44A9D87D7A834704A6",
            "attempt_prefix": "pk_c2_c02_exp5r2_conf_u0058_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P1_CASE2_C02_CONF_U0058_R2_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C02_EXP5R2_CONF_U0058_EQ_EXACT_BINDING_V1",
            "manifest_sha256": "BCE35A878F2B9390794A8A32C25AE967EA9E520E8511BC50C576D5E5B6C1DEF2",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C02_CONF_U0058",
            "stage": 2,
            "stage_kind": "NONMATCHING_TRANSFER_SOLVE",
            "job": "PK_C2_C02_EXP5R2_CONF_U0058_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C02_CONF_U0058_SOLVE",
            "attempt_id": "pk_c2_c02_exp5r2_conf_u0058_eq-0001",
            "auth_id": "PK_C2_C02_EXP5R2_CONF_U0058_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C02_EXP5R2_CONF_U0058_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c02_exp5r2_conf_u0058_entryq_solve",
            "pbs": "submit_PK_C2_C02_EXP5R2_CONF_U0058_EQ.pbs",
            "pbs_sha256": "AFC254724213829AB2A5E0CDAE480D90AE7E55EA46EAC74CF6A725C74AD95B37",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c02_exp5r2_conf_u0058_entryq_solve/submit_PK_C2_C02_EXP5R2_CONF_U0058_EQ.pbs\"",
            "cb_exec_mode_sha256": "75686C94CFB32DC7C1D2B1ECA9E524F34C3AC60CB488135176B5958322D84DA8",
            "cb_attempt_auth_sha256": "3F83FE89243C126437C359D88B691C03C71C659C908B9C589C11A37973DABE98",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C02_EXP5R2_CONF_U0058.inp",
            "deck_sha256": "F060B786723774A73A053F13F7DD0CA4DD7DA3CCF11E438E45E016F45E577A73",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C02_EXP5R2_CONF_U0058",
            "mesh_sha256": "6B2F1A2D8E71A7042F74B56369D441BBB16A4617F0FDBECB7C41CD77A1954961",
            "d_lb_digest": "992B957A58972CC0",
            "conn_digest": "84880D322022AAC0",
            "nphys": 4635,
            "nnode": 4569,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "38A39F494929B98CBBEA3EFCE361E0D70DDDCDB3C8DBCE44A9D87D7A834704A6",
            "predecessor_job": "PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC",
            "predecessor_contract_id": "PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P1_CASE2_C03_CONF_R2_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C03_EXP5R2_CONF_EQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "C055C84382B430A683441DFF66990F7309B2D4947A4C222DF430CD6F22DCD60A",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C03_CONF",
            "stage": 1,
            "stage_kind": "NONMATCHING_TRANSFER_DATACHECK",
            "job": "PK_C2_C03_EXP5R2_CONF_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C03_CONF_DC",
            "attempt_id": "pk_c2_c03_exp5r2_conf_eq_dc-0001",
            "auth_id": "PK_C2_C03_EXP5R2_CONF_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C03_EXP5R2_CONF_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c03_exp5r2_conf_entryq_dc",
            "pbs": "submit_PK_C2_C03_EXP5R2_CONF_EQ_DC.pbs",
            "pbs_sha256": "F9569C4C5052AD3D5F8F704A6E933B983C278E850944CF5CC2D3CE7F4365C7A2",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c03_exp5r2_conf_entryq_dc/submit_PK_C2_C03_EXP5R2_CONF_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "A08B4C234E1A5FDDC6FD3E5F32C0034F06E4315EB8C547E09088083750426807",
            "cb_attempt_auth_sha256": "D6E3C39D00AE005C70E6390D005827FB28C1497E1EAAA606F95AF5F51AA47991",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C03_EXP5R2_CONF.inp",
            "deck_sha256": "DC8994DDD01F21B62D15B28865EB4EA06B3642857F0ABAA0AF17D70C41D4256E",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C03_EXP5R2_CONF",
            "mesh_sha256": "5476F3D288E2B25B906CE774081FA243577010801DA2F59A883F2791990B96CE",
            "d_lb_digest": "486DE674CB113EE2",
            "conn_digest": "910454753D2A7B01",
            "nphys": 6623,
            "nnode": 6394,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "F73FA836E0CCB1B2C03CDD77B247FDA022F2A984FBEB1B0C7D0FA855A438FDDF",
            "attempt_prefix": "pk_c2_c03_exp5r2_conf_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P1_CASE2_C03_CONF_R2_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C03_EXP5R2_CONF_EQ_EXACT_BINDING_V1",
            "manifest_sha256": "503712D4B79E7FC43258DCDADAE106739DC1795902C2453FCACA342597C18493",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C03_CONF",
            "stage": 2,
            "stage_kind": "NONMATCHING_TRANSFER_SOLVE",
            "job": "PK_C2_C03_EXP5R2_CONF_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C03_CONF_SOLVE",
            "attempt_id": "pk_c2_c03_exp5r2_conf_eq-0001",
            "auth_id": "PK_C2_C03_EXP5R2_CONF_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C03_EXP5R2_CONF_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c03_exp5r2_conf_entryq_solve",
            "pbs": "submit_PK_C2_C03_EXP5R2_CONF_EQ.pbs",
            "pbs_sha256": "AD5A08CB5D073EED6BB010854E7ED0B1B99072CDD20F1FD3FCFE3826731A9BDB",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c03_exp5r2_conf_entryq_solve/submit_PK_C2_C03_EXP5R2_CONF_EQ.pbs\"",
            "cb_exec_mode_sha256": "97CB8CF61E9346DC4D2B46F14EEA86B178DC4BE30F9D440D5C703D33371191E8",
            "cb_attempt_auth_sha256": "C643E65F9F64AEE7BDC26591A312FC036894297BBB045E65D48C296EFDCB64EA",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C03_EXP5R2_CONF.inp",
            "deck_sha256": "DC8994DDD01F21B62D15B28865EB4EA06B3642857F0ABAA0AF17D70C41D4256E",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C03_EXP5R2_CONF",
            "mesh_sha256": "5476F3D288E2B25B906CE774081FA243577010801DA2F59A883F2791990B96CE",
            "d_lb_digest": "486DE674CB113EE2",
            "conn_digest": "910454753D2A7B01",
            "nphys": 6623,
            "nnode": 6394,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "F73FA836E0CCB1B2C03CDD77B247FDA022F2A984FBEB1B0C7D0FA855A438FDDF",
            "predecessor_job": "PK_C2_C03_EXP5R2_CONF_EQ_DC",
            "predecessor_contract_id": "PK_C2_C03_EXP5R2_CONF_EQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P2_CASE4_7HOLE_V6_COSINE_DC_CONTRACT_ID: {
            "contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "5A969ECD636D167E3B476CD3388393C54CED33F72C9E5E0A1DF80854B6B9D9D6",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P2_CASE4_7HOLE_HOLD_EQ_V6_COSINE",
            "stage": 1,
            "stage_kind": "HOLD_DATACHECK",
            "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R2_P2_CASE4_V6_EQ_DC",
            "attempt_id": "pk_c4_exp5r2_sevenhole_v6_eq_dc-0001",
            "auth_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v6_entryq_dc",
            "pbs": "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC.pbs",
            "pbs_sha256": "099A8BA28F94B8DBC6A43FA9AB965D99AF2A08713BA58E0A3C82731EAE440A35",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v6_entryq_dc/submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "6B2E1E83E89EEB82E640592BB83C4B5ADE0807BDB8356F31879CD2F8D4C75109",
            "cb_attempt_auth_sha256": "60F4808A156BB502B4A2EF25C6C7706BA6705510F4E7ACC3FA47E1193F8A4345",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE.inp",
            "deck_sha256": "7626FEC2F8CD14C56D111D520530575D65E2DB9D96E3983E6ED89C79E27234C7",
            "deck_heading": "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE",
            "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
            "d_lb_digest": "FFFFFFBC7BFFFFFF",
            "conn_digest": "2045CD942DCF9FB5",
            "nphys": 2566,
            "nnode": 2688,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "185D99873F79C467970B4EDDDE40F1D188CB3412F6AF4CEE83A6A19A017ED6A0",
            "attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v6_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P1_CASE2_C01_R125_U0055_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C01_R125_U0055_EQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "56AFF36DA0ADA30E06A94139C095E0937A2B847A2886143A451358C46A7B4320",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_R125_U0055",
            "stage": 1,
            "stage_kind": "NONMATCHING_TRANSFER_DATACHECK",
            "job": "PK_C2_C01_R125_U0055_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_R125_U0055_DC",
            "attempt_id": "pk_c2_c01_r125_u0055_eq_dc-0001",
            "auth_id": "PK_C2_C01_R125_U0055_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C01_R125_U0055_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_u0055_entryq_dc",
            "pbs": "submit_PK_C2_C01_R125_U0055_EQ_DC.pbs",
            "pbs_sha256": "D5F39B065B8CC8351D126682093209CC058B13F07350DC6F784E0DF5A07871DD",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_u0055_entryq_dc/submit_PK_C2_C01_R125_U0055_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "4A3562067E48BE9472D3934B91F60C875C07CE71633A6F5F1A8844A7E7E31507",
            "cb_attempt_auth_sha256": "C3FC8DBC73F2009B8506C718575C5D3D68987E0285E0401C4616A19C9FE7A33B",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C01_R125_U0055.inp",
            "deck_sha256": "4678DC25D69EEE434580AF5D210009051381660C71D07463006DFC1773B1D8BF",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_R125_U0055",
            "mesh_sha256": "14C60A224F9A1E81DA958B9DCB58A53807DEFC2266C2B92762FC8F40D126744E",
            "d_lb_digest": "8B03BBC349A471B8",
            "conn_digest": "1D8CF9ABC2D800D7",
            "nphys": 2983,
            "nnode": 3033,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "2BAB13CF7D9210319E085B63513579320F5B40339E85195D07CE8D4B2942AD03",
            "attempt_prefix": "pk_c2_c01_r125_u0055_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P2_CASE4_7HOLE_V6_COSINE_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_ENTRYQ_EXACT_BINDING_V1",
            "manifest_sha256": "8CEB7E50F9107E808C22940555813FE2F42870D01A92B6F0F106C59205A0C8FF",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P2_CASE4_7HOLE_HOLD_EQ_V6_COSINE",
            "stage": 2,
            "stage_kind": "DONOR_SOLVE",
            "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R2_P2_CASE4_V6_EQ_SOLVE",
            "attempt_id": "pk_c4_exp5r2_sevenhole_v6_eq-0001",
            "auth_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v6_entryq_solve",
            "pbs": "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ.pbs",
            "pbs_sha256": "C5029CCC8E57AD8B00C90AD3576779BE6CFD999904F7B7BBDA641F070DBACE25",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v6_entryq_solve/submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ.pbs\"",
            "cb_exec_mode_sha256": "83C7E857C7E4A0D4856D5AD05B04677EE65086FDF83E90297983A1353E01AACC",
            "cb_attempt_auth_sha256": "207905FA870F72A7FEDD4E4BF11D127D94485A7DD94F50A2F276FE52CA770BC9",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE.inp",
            "deck_sha256": "7626FEC2F8CD14C56D111D520530575D65E2DB9D96E3983E6ED89C79E27234C7",
            "deck_heading": "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE",
            "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
            "d_lb_digest": "FFFFFFBC7BFFFFFF",
            "conn_digest": "2045CD942DCF9FB5",
            "nphys": 2566,
            "nnode": 2688,
            "walltime_hours": 4,
            "queue": "entryq",
            "obst_txt_sha256": "185D99873F79C467970B4EDDDE40F1D188CB3412F6AF4CEE83A6A19A017ED6A0",
            "predecessor_job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC",
            "predecessor_contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_ENTRYQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P1_CASE2_C01_R125_U0055_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C01_R125_U0055_EQ_EXACT_BINDING_V1",
            "manifest_sha256": "3270278D3DBBAEFA2D584ED900FBD15EC5CA4247D3A45C6B45C823042D945343",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_R125_U0055",
            "stage": 2,
            "stage_kind": "NONMATCHING_TRANSFER_SOLVE",
            "job": "PK_C2_C01_R125_U0055_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_R125_U0055_SOLVE",
            "attempt_id": "pk_c2_c01_r125_u0055_eq-0001",
            "auth_id": "PK_C2_C01_R125_U0055_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C01_R125_U0055_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_u0055_entryq_solve",
            "pbs": "submit_PK_C2_C01_R125_U0055_EQ.pbs",
            "pbs_sha256": "010A16532C984601A63B5A66958CE548DF31A4F30028A53793AA68D4CFE2521C",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_u0055_entryq_solve/submit_PK_C2_C01_R125_U0055_EQ.pbs\"",
            "cb_exec_mode_sha256": "D7B9A346AD0C05CB444B27DE7E824509241EEB0DD07AC535A54EFF65FC6C10B2",
            "cb_attempt_auth_sha256": "CE1719CBCD0920EEC997BF827D3E37C861A102CC496CC00708FCA78DABB13FE2",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C01_R125_U0055.inp",
            "deck_sha256": "4678DC25D69EEE434580AF5D210009051381660C71D07463006DFC1773B1D8BF",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_R125_U0055",
            "mesh_sha256": "14C60A224F9A1E81DA958B9DCB58A53807DEFC2266C2B92762FC8F40D126744E",
            "d_lb_digest": "8B03BBC349A471B8",
            "conn_digest": "1D8CF9ABC2D800D7",
            "nphys": 2983,
            "nnode": 3033,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "2BAB13CF7D9210319E085B63513579320F5B40339E85195D07CE8D4B2942AD03",
            "predecessor_job": "PK_C2_C01_R125_U0055_EQ_DC",
            "predecessor_contract_id": "PK_C2_C01_R125_U0055_EQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P1_CASE2_C01_R125_NOLS_U0055_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C01_R125_NOLS_U0055_EQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "B6ABE6F227A773C62F1BE577B3C26374530955529841034BEC163A78101334B6",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_PK_C2_C01_R125_NOLS_U0055",
            "stage": 1,
            "stage_kind": "NONMATCHING_TRANSFER_DATACHECK",
            "job": "PK_C2_C01_R125_NOLS_U0055_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_PK_C2_C01_R125_NOLS_U0055_DC",
            "attempt_id": "pk_c2_c01_r125_nols_u0055_eq_dc-0001",
            "auth_id": "PK_C2_C01_R125_NOLS_U0055_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C01_R125_NOLS_U0055_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_nols_u0055_entryq_dc",
            "pbs": "submit_PK_C2_C01_R125_NOLS_U0055_EQ_DC.pbs",
            "pbs_sha256": "02E9AF85DA8E40E289892CFF7C3A9C7420697158FB80E198736940C65D690B6A",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_nols_u0055_entryq_dc/submit_PK_C2_C01_R125_NOLS_U0055_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "8ECE276683627B538AF67067EABDE3F39262F6D9EEF69791357A926A7E103D71",
            "cb_attempt_auth_sha256": "02C677D5B16D694F2169A2EA0C689685A5AE35C893CCA7798B5A2662A606E37D",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C01_R125_NOLS_U0055.inp",
            "deck_sha256": "083BE44EDF287C050E3FE05B3E447E66CE911C36EB8DDDEB5E945B0868A79121",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_R125_NOLS_U0055",
            "mesh_sha256": "14C60A224F9A1E81DA958B9DCB58A53807DEFC2266C2B92762FC8F40D126744E",
            "d_lb_digest": "8B03BBC349A471B8",
            "conn_digest": "1D8CF9ABC2D800D7",
            "nphys": 2983,
            "nnode": 3033,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "2BAB13CF7D9210319E085B63513579320F5B40339E85195D07CE8D4B2942AD03",
            "attempt_prefix": "pk_c2_c01_r125_nols_u0055_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P1_CASE2_C01_R125_NOLS_U0055_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C01_R125_NOLS_U0055_EQ_EXACT_BINDING_V1",
            "manifest_sha256": "2B61A5F72763BF71DB669F2641883B962281949FB7A142F2B7C1CD6CEAD979A2",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_PK_C2_C01_R125_NOLS_U0055",
            "stage": 2,
            "stage_kind": "NONMATCHING_TRANSFER_SOLVE",
            "job": "PK_C2_C01_R125_NOLS_U0055_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_PK_C2_C01_R125_NOLS_U0055_SOLVE",
            "attempt_id": "pk_c2_c01_r125_nols_u0055_eq-0001",
            "auth_id": "PK_C2_C01_R125_NOLS_U0055_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C01_R125_NOLS_U0055_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_nols_u0055_entryq_solve",
            "pbs": "submit_PK_C2_C01_R125_NOLS_U0055_EQ.pbs",
            "pbs_sha256": "6D8E46F30C9550DBC3AE852AD2902B7BD69F91EBD2925CA7C2692B07D0072C93",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_nols_u0055_entryq_solve/submit_PK_C2_C01_R125_NOLS_U0055_EQ.pbs\"",
            "cb_exec_mode_sha256": "F80227104CD24480B4C2A5BA0D0E0B3B640DD2DD92B4EC2F6BB5D96CA3579F60",
            "cb_attempt_auth_sha256": "DA1CEBCBABB56B21A05E4A8EBB3816215E3DBE9C659A0A162B830AA6518F22C6",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C01_R125_NOLS_U0055.inp",
            "deck_sha256": "083BE44EDF287C050E3FE05B3E447E66CE911C36EB8DDDEB5E945B0868A79121",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C01_R125_NOLS_U0055",
            "mesh_sha256": "14C60A224F9A1E81DA958B9DCB58A53807DEFC2266C2B92762FC8F40D126744E",
            "d_lb_digest": "8B03BBC349A471B8",
            "conn_digest": "1D8CF9ABC2D800D7",
            "nphys": 2983,
            "nnode": 3033,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "2BAB13CF7D9210319E085B63513579320F5B40339E85195D07CE8D4B2942AD03",
            "predecessor_job": "PK_C2_C01_R125_NOLS_U0055_EQ_DC",
            "predecessor_contract_id": "PK_C2_C01_R125_NOLS_U0055_EQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P1_C2_C02_R125_NOLS_U00565_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C02_R125_NOLS_U00565_EQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "2D3D465C302519B108722ADF7D6D02B2297E54B23311449E2AB941F52CCF8422",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_C2_C02_R125_NOLS_U00565",
            "stage": 1,
            "stage_kind": "NONMATCHING_TRANSFER_DATACHECK",
            "job": "PK_C2_C02_R125_NOLS_U00565_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_C2_C02_R125_NOLS_U00565_DC",
            "attempt_id": "pk_c2_c02_r125_nols_u00565_eq_dc-0001",
            "auth_id": "PK_C2_C02_R125_NOLS_U00565_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C02_R125_NOLS_U00565_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c02_r125_nols_u00565_entryq_dc",
            "pbs": "submit_PK_C2_C02_R125_NOLS_U00565_EQ_DC.pbs",
            "pbs_sha256": "107F6BDCDE3C5D6947A086442F57DCDB4A5B8B961E27AF20F8205380606401F4",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c02_r125_nols_u00565_entryq_dc/submit_PK_C2_C02_R125_NOLS_U00565_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "82C8119EAAA4DA419FB115640ED6E27E9B785E43A2FFB895790A7EED71F35CAE",
            "cb_attempt_auth_sha256": "2D4A9CF460A01C741865B3F5D8711B243E7FCD0BC56D04376EA9E33CB47133C7",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C02_R125_NOLS_U00565.inp",
            "deck_sha256": "991E46E6B339CC8C3774CEEEDFFE40260553D798B6A72F2E558B40DC58857C17",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C02_R125_NOLS_U00565",
            "mesh_sha256": "BE2D2664F6CE9B2407072B04AE67450CCBCA824714927DE8D5B48E8E01919F6B",
            "d_lb_digest": "420A76BF31DBFA87",
            "conn_digest": "F6D29AB464D7DEEF",
            "nphys": 3204,
            "nnode": 3140,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "0F6C54396318A481ACAE474721F00C720BC1BABF182499A929E8B8028128E82B",
            "attempt_prefix": "pk_c2_c02_r125_nols_u00565_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P1_C2_C02_R125_NOLS_U00565_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C02_R125_NOLS_U00565_EQ_EXACT_BINDING_V1",
            "manifest_sha256": "C69FC5BF81F977D33AAEB9C82F5AE185031635A6EC090ED1A64C26D116F7214E",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_C2_C02_R125_NOLS_U00565",
            "stage": 2,
            "stage_kind": "NONMATCHING_TRANSFER_SOLVE",
            "job": "PK_C2_C02_R125_NOLS_U00565_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_C2_C02_R125_NOLS_U00565_SOLVE",
            "attempt_id": "pk_c2_c02_r125_nols_u00565_eq-0001",
            "auth_id": "PK_C2_C02_R125_NOLS_U00565_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C02_R125_NOLS_U00565_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c02_r125_nols_u00565_entryq_solve",
            "pbs": "submit_PK_C2_C02_R125_NOLS_U00565_EQ.pbs",
            "pbs_sha256": "2DE09A081DEA25140D766C5CE88A61BFF73517DD919ADB01FA379FA3A7358DD1",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c02_r125_nols_u00565_entryq_solve/submit_PK_C2_C02_R125_NOLS_U00565_EQ.pbs\"",
            "cb_exec_mode_sha256": "A1DC49305E19ED467FF0573E1872D515A30005200FA9C3C7F2FB92C0FD27BBCA",
            "cb_attempt_auth_sha256": "58D6B9BEE173F2E5D6868DB84CD94F9FB0C589D28B90990B47043E96D2CD1482",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C02_R125_NOLS_U00565.inp",
            "deck_sha256": "991E46E6B339CC8C3774CEEEDFFE40260553D798B6A72F2E558B40DC58857C17",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C02_R125_NOLS_U00565",
            "mesh_sha256": "BE2D2664F6CE9B2407072B04AE67450CCBCA824714927DE8D5B48E8E01919F6B",
            "d_lb_digest": "420A76BF31DBFA87",
            "conn_digest": "F6D29AB464D7DEEF",
            "nphys": 3204,
            "nnode": 3140,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "0F6C54396318A481ACAE474721F00C720BC1BABF182499A929E8B8028128E82B",
            "predecessor_job": "PK_C2_C02_R125_NOLS_U00565_EQ_DC",
            "predecessor_contract_id": "PK_C2_C02_R125_NOLS_U00565_EQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P1_C2_C03_R125_NOLS_U0058_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C03_R125_NOLS_U0058_EQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "F23E2A978F30D071FD940EC7D127D2588A31CD1BEB2D569F5E25E38DD03895A2",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_C2_C03_R125_NOLS_U0058",
            "stage": 1,
            "stage_kind": "NONMATCHING_TRANSFER_DATACHECK",
            "job": "PK_C2_C03_R125_NOLS_U0058_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_C2_C03_R125_NOLS_U0058_DC",
            "attempt_id": "pk_c2_c03_r125_nols_u0058_eq_dc-0001",
            "auth_id": "PK_C2_C03_R125_NOLS_U0058_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C03_R125_NOLS_U0058_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c03_r125_nols_u0058_entryq_dc",
            "pbs": "submit_PK_C2_C03_R125_NOLS_U0058_EQ_DC.pbs",
            "pbs_sha256": "AC1343A5E5D8B68A100F8FF7D2DD070DA1EC4D9E23273E726608B3FB9029361A",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c03_r125_nols_u0058_entryq_dc/submit_PK_C2_C03_R125_NOLS_U0058_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "40C90ED1C93F686B9572F45404EF7B3606E31DEAECE9223064761CAFB251B941",
            "cb_attempt_auth_sha256": "B98D24606478D4EE1FDA967818688030AFF59429079DE49F3C30439EE1AE734F",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C03_R125_NOLS_U0058.inp",
            "deck_sha256": "94122F06059F3D89DD125626A30E773B9033B83E18E3C700E20F411B0E06E837",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C03_R125_NOLS_U0058",
            "mesh_sha256": "03E0982217461C51BFCEDAE408FFFB09302BDBD92956DDD1297F9E895CE18CE6",
            "d_lb_digest": "9DC70F78E136260E",
            "conn_digest": "A09604F315FAEF1D",
            "nphys": 3211,
            "nnode": 3141,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "24955BCE0952E2C5C7984DBEC1EB6817CA27463B2062A38DAF7653A1CAEEAF4A",
            "attempt_prefix": "pk_c2_c03_r125_nols_u0058_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P1_C2_C03_R125_NOLS_U0058_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C03_R125_NOLS_U0058_EQ_EXACT_BINDING_V1",
            "manifest_sha256": "FF2455F141C89228A87A5B4A39FAEBC89D6A1A1EFCBD77ED07417272A812E6D1",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_C2_C03_R125_NOLS_U0058",
            "stage": 2,
            "stage_kind": "NONMATCHING_TRANSFER_SOLVE",
            "job": "PK_C2_C03_R125_NOLS_U0058_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_C2_C03_R125_NOLS_U0058_SOLVE",
            "attempt_id": "pk_c2_c03_r125_nols_u0058_eq-0001",
            "auth_id": "PK_C2_C03_R125_NOLS_U0058_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C03_R125_NOLS_U0058_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c03_r125_nols_u0058_entryq_solve",
            "pbs": "submit_PK_C2_C03_R125_NOLS_U0058_EQ.pbs",
            "pbs_sha256": "82C6438296A01755708B8968059057CB30493F0AD7E93E6B72B519BCB1825174",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c03_r125_nols_u0058_entryq_solve/submit_PK_C2_C03_R125_NOLS_U0058_EQ.pbs\"",
            "cb_exec_mode_sha256": "1284291A488826D8A4F8AD2D03BD4FAE78040F6FF0AFB44F9E8D6804A04549FF",
            "cb_attempt_auth_sha256": "51C562B5A64DD2C2B6C9B6D5F486F9286E65A076DED1066F3F221DE81C0DDB99",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C03_R125_NOLS_U0058.inp",
            "deck_sha256": "94122F06059F3D89DD125626A30E773B9033B83E18E3C700E20F411B0E06E837",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C03_R125_NOLS_U0058",
            "mesh_sha256": "03E0982217461C51BFCEDAE408FFFB09302BDBD92956DDD1297F9E895CE18CE6",
            "d_lb_digest": "9DC70F78E136260E",
            "conn_digest": "A09604F315FAEF1D",
            "nphys": 3211,
            "nnode": 3141,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "24955BCE0952E2C5C7984DBEC1EB6817CA27463B2062A38DAF7653A1CAEEAF4A",
            "predecessor_job": "PK_C2_C03_R125_NOLS_U0058_EQ_DC",
            "predecessor_contract_id": "PK_C2_C03_R125_NOLS_U0058_EQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
    LANE_B_P1_C2_C04_R125_NOLS_U0061_DC_CONTRACT_ID: {
            "contract_id": "PK_C2_C04_R125_NOLS_U0061_EQ_DC_EXACT_BINDING_V1",
            "manifest_sha256": "695DC835A769CC7B530B7FDC9A8113D6DE35E1C6D12B21076647A22528C5B4F7",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_C2_C04_R125_NOLS_U0061",
            "stage": 1,
            "stage_kind": "NONMATCHING_TRANSFER_DATACHECK",
            "job": "PK_C2_C04_R125_NOLS_U0061_EQ_DC",
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_C2_C04_R125_NOLS_U0061_DC",
            "attempt_id": "pk_c2_c04_r125_nols_u0061_eq_dc-0001",
            "auth_id": "PK_C2_C04_R125_NOLS_U0061_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C04_R125_NOLS_U0061_EQ_DC-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c04_r125_nols_u0061_entryq_dc",
            "pbs": "submit_PK_C2_C04_R125_NOLS_U0061_EQ_DC.pbs",
            "pbs_sha256": "CFDD3DCF04CB6306BEB1899FEE97C78613B7F5BDC40E795CC290ABD26FA9A0AF",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c04_r125_nols_u0061_entryq_dc/submit_PK_C2_C04_R125_NOLS_U0061_EQ_DC.pbs\"",
            "cb_exec_mode_sha256": "6431AE3B53DC303400BEB06B746F485ED66F8D97557BE08C8D593D5A4C7AF4AB",
            "cb_attempt_auth_sha256": "1C77DD7A52631C2C1DA3AF9C77DB53E454E237977B6C843826798D4DE1D31144",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C04_R125_NOLS_U0061.inp",
            "deck_sha256": "1C714C480C19B780566D24CD0B20B098CD052A3D78E78455BF5AA3896D13596D",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C04_R125_NOLS_U0061",
            "mesh_sha256": "B2B8748F2491793A8EB02AF109411546BD7A6EC7762B5D78A21CFD431734FB44",
            "d_lb_digest": "EB84BF61FE6C77DC",
            "conn_digest": "CDF48643A686B6E8",
            "nphys": 3234,
            "nnode": 3151,
            "walltime_hours": 1,
            "queue": "entryq",
            "obst_txt_sha256": "348301EC514BAE72B9BAC2FA878BACC51B2EC0C036D6A71A46DE04D1BC71ECC7",
            "attempt_prefix": "pk_c2_c04_r125_nols_u0061_eq_dc_",
            "abaqus_mode_flag": "datacheck"
},
    LANE_B_P1_C2_C04_R125_NOLS_U0061_SOLVE_CONTRACT_ID: {
            "contract_id": "PK_C2_C04_R125_NOLS_U0061_EQ_EXACT_BINDING_V1",
            "manifest_sha256": "C0BA636DD1BA89C0B9CCE414E8A3F2A1F00763AABC013B6BB9F2645785604B1D",
            "technical_stage": "C1-2",
            "campaign_id": "CROSSBENCH_EXP_V5_R2_P1_C2_C04_R125_NOLS_U0061",
            "stage": 2,
            "stage_kind": "NONMATCHING_TRANSFER_SOLVE",
            "job": "PK_C2_C04_R125_NOLS_U0061_EQ",
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
            "operation": "CROSSBENCH_EXP_V5_R2_P1_C2_C04_R125_NOLS_U0061_SOLVE",
            "attempt_id": "pk_c2_c04_r125_nols_u0061_eq-0001",
            "auth_id": "PK_C2_C04_R125_NOLS_U0061_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C04_R125_NOLS_U0061_EQ-0001",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c04_r125_nols_u0061_entryq_solve",
            "pbs": "submit_PK_C2_C04_R125_NOLS_U0061_EQ.pbs",
            "pbs_sha256": "DCC440CED5FAF2690563F1C97EC7F903FCFB79C16AD45EC24C053DDC62FC4269",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_c2_c04_r125_nols_u0061_entryq_solve/submit_PK_C2_C04_R125_NOLS_U0061_EQ.pbs\"",
            "cb_exec_mode_sha256": "37A349565CA7046D1722A971C461363F3BA6623F660F8E9F46051CF6720D08DB",
            "cb_attempt_auth_sha256": "E4EEBFA731955608B821085A09B94BB66DB76DCD4385EF9A3010508BA6DCFAD6",
            "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
            "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
            "deck_filename": "PK_C2_C04_R125_NOLS_U0061.inp",
            "deck_sha256": "1C714C480C19B780566D24CD0B20B098CD052A3D78E78455BF5AA3896D13596D",
            "deck_heading": "EXP_V5_R2 Method C PK_C2_C04_R125_NOLS_U0061",
            "mesh_sha256": "B2B8748F2491793A8EB02AF109411546BD7A6EC7762B5D78A21CFD431734FB44",
            "d_lb_digest": "EB84BF61FE6C77DC",
            "conn_digest": "CDF48643A686B6E8",
            "nphys": 3234,
            "nnode": 3151,
            "walltime_hours": 2,
            "queue": "entryq",
            "obst_txt_sha256": "348301EC514BAE72B9BAC2FA878BACC51B2EC0C036D6A71A46DE04D1BC71ECC7",
            "predecessor_job": "PK_C2_C04_R125_NOLS_U0061_EQ_DC",
            "predecessor_contract_id": "PK_C2_C04_R125_NOLS_U0061_EQ_DC_EXACT_BINDING_V1",
            "abaqus_mode_flag": "interactive"
},
}

_HEX64 = re.compile(r"^[0-9A-Fa-f]{64}$")


def _req(cond: bool, msg: str) -> None:
    if not cond:
        raise ValueError(msg)


def _sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def _is_hex64(val: object) -> bool:
    return isinstance(val, str) and bool(_HEX64.match(val))


def canonical_stage1_receipt_digest(rec: dict) -> str:
    core = {
        "schema": rec.get("schema"),
        "contract_id": rec.get("contract_id"),
        "manifest_sha256": str(rec.get("manifest_sha256") or "").upper(),
        "reservation_id": rec.get("reservation_id"),
        "controller_res_id": rec.get("controller_res_id"),
        "pbs_job_id": rec.get("pbs_job_id"),
        "job": rec.get("job"),
        "attempt_id": rec.get("attempt_id"),
        "command_sha256": str(rec.get("command_sha256") or "").upper(),
        "run_dir": rec.get("run_dir"),
        "deck_sha256": str(rec.get("deck_sha256") or "").upper(),
        "uel_sha256": str(rec.get("uel_sha256") or "").upper(),
        "exit_status": rec.get("exit_status"),
        "datacheck_complete": rec.get("datacheck_complete"),
        "remote_attempt_dat_path": rec.get("remote_attempt_dat_path"),
        "remote_dat_path": rec.get("remote_dat_path"),
        "dat_sha256": str(rec.get("dat_sha256") or "").upper(),
        "exec_record_sha256": str(rec.get("exec_record_sha256") or "").upper(),
        "dc_guard_receipt_sha256": str(rec.get("dc_guard_receipt_sha256") or "").upper(),
        "scheduler_terminal_sha256": str(rec.get("scheduler_terminal_sha256") or "").upper(),
        "notification_evidence_sha256": str(rec.get("notification_evidence_sha256") or "").upper(),
        "stdout_sha256": str(rec.get("stdout_sha256") or "").upper(),
        "submission_receipt_verified": bool(rec.get("submission_receipt_verified")),
        "scheduler_terminal_verified": bool(rec.get("scheduler_terminal_verified")),
        "notification_verified": bool(rec.get("notification_verified")),
    }
    return hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest().upper()


def resolve_g0_profile(batch: dict) -> dict:
    cid = str(batch.get("g0_qualification_contract") or "")
    _req(cid in G0_PROFILES, f"Unknown or missing EXP_V5 G0 contract: {cid!r}")
    return dict(G0_PROFILES[cid])


def _validate_obstacle_contents(
    obst_txt: str,
    expected_anchor_sha: str = EXP_V5_ANCHOR_SHA,
    *,
    nphys: int = G0_NPHYS,
    nnode: int = G0_NNODE,
    mesh_sha: str = G0_MESH_SHA,
    dlb_digest: str = G0_DLB_DIGEST,
    conn_digest: str = G0_CONN_DIGEST,
) -> None:
    lines = [ln.strip() for ln in obst_txt.splitlines() if ln.strip()]
    _req(lines and lines[0] == "A6OBSTACLE v1", "cb_obstacle_v1 header mismatch")
    _req(f"uel_anchor={expected_anchor_sha}" in lines, "cb_obstacle_v1 uel_anchor mismatch")
    _req(f"nphys={nphys}" in lines and f"nnode={nnode}" in lines, "cb_obstacle_v1 nphys/nnode mismatch")
    _req(f"mesh_sha256={mesh_sha}" in lines, "cb_obstacle_v1 mesh_sha256 mismatch")
    _req(f"d_lb_digest={dlb_digest}" in lines and f"conn_digest={conn_digest}" in lines,
         "cb_obstacle_v1 d_lb/conn digest mismatch")
    try:
        i_lb0, i_lb1 = lines.index("BEGIND_LB"), lines.index("ENDOFD_LB")
        i_c0, i_c1 = lines.index("BEGINCONN"), lines.index("ENDOFCONN")
    except ValueError as exc:
        raise ValueError("cb_obstacle_v1 missing BEGIND_LB/BEGINCONN delimiters") from exc
    _req(i_lb1 - i_lb0 - 1 == nnode, f"cb_obstacle_v1 must declare {nnode} D_LB nodes")
    _req(i_c1 - i_c0 - 1 == nphys, f"cb_obstacle_v1 must declare {nphys} CONN elements")


def validate_g0_manifest(batch: dict, files: dict, job: dict, manifest_path: Path) -> dict:
    prof = resolve_g0_profile(batch)
    _req(_sha256_upper(manifest_path) == prof["manifest_sha256"],
         f"EXP_V5 G0 manifest SHA-256 not pinned ({prof['contract_id']})")
    _req(batch.get("adapter") == G0_ADAPTER, "EXP_V5 G0 adapter required")
    exp_stage = prof.get("technical_stage", G0_TECHNICAL_STAGE)
    exp_camp = prof.get("campaign_id", G0_CAMPAIGN)
    exp_mesh = prof.get("mesh_sha256", G0_MESH_SHA)
    exp_nphys = int(prof.get("nphys", G0_NPHYS))
    exp_nnode = int(prof.get("nnode", G0_NNODE))
    exp_wall_h = int(prof.get("walltime_hours", 1))
    exp_queue = str(prof.get("queue", "entry_imfdfkmq"))
    _req(exp_queue in ("entry_imfdfkmq", "entryq"), "EXP_V5 G0 unapproved queue")
    if exp_queue == "entryq":
        _req(1 <= exp_wall_h <= 12, "EXP_V5 G0 entryq->shortq walltime must be <= 12h")
    _req(batch.get("technical_stage") == exp_stage, "EXP_V5 G0 technical_stage mismatch")
    _req(batch.get("campaign_id") == exp_camp, "EXP_V5 G0 campaign_id mismatch")
    _req(batch.get("operation_id") == prof["operation"], "EXP_V5 G0 operation_id mismatch")
    _req(batch.get("stage") == prof["stage"] and batch.get("stage_kind") == prof["stage_kind"],
         "EXP_V5 G0 stage mismatch")
    _req(batch.get("stage_job_name") == prof["job"], "EXP_V5 G0 stage_job_name mismatch")
    _req(batch.get("remote_run_dir") == prof["run_dir"], "EXP_V5 G0 remote_run_dir mismatch")
    _req(batch.get("max_submissions") == 1 and batch.get("automatic_retry") is False,
         "EXP_V5 G0 requires one-shot execution with automatic_retry=false")
    _req(str(batch.get("uel_sha256") or "").upper() == prof["uel_sha256"], "EXP_V5 G0 uel_sha256 mismatch")
    _req(str(batch.get("uel_content_anchor_sha256") or "").upper() == prof["uel_anchor_sha256"],
         "EXP_V5 G0 uel_content_anchor_sha256 mismatch")
    _req(str(batch.get("launched_deck_sha256") or "").upper() == prof["deck_sha256"], "EXP_V5 G0 deck sha256 mismatch")
    _req(str(batch.get("canonical_mesh_sha256") or "").upper() == exp_mesh, "EXP_V5 G0 mesh sha256 mismatch")
    _req(int(batch.get("nphys", -1)) == exp_nphys and int(batch.get("nnode", -1)) == exp_nnode,
         "EXP_V5 G0 nphys/nnode mismatch")
    _req(batch.get("schema") == G0_SCHEMA and int(batch.get("marker_bytes", -1)) == G0_MARKER_BYTES,
         "EXP_V5 G0 ABI mismatch")
    _req(batch.get("attempt_id") == prof["attempt_id"]
         and batch.get("auth_id") == prof["auth_id"]
         and batch.get("reservation_id") == prof["reservation_id"],
         "EXP_V5 G0 attempt/auth/reservation binding mismatch")

    _req(job.get("id") == prof["job"] and job.get("job_kind") == prof["job_kind"]
         and job.get("execution_mode") == prof["execution_mode"]
         and job.get("pbs") == prof["pbs"],
         "EXP_V5 G0 job definition mismatch")
    _req(job.get("command") == prof["command"], "EXP_V5 G0 exact qsub command mismatch")
    _req(job.get("cpus") == 1 and job.get("memory_gb") == 16 and job.get("walltime_hours") == exp_wall_h
         and job.get("execution") == "single-rank serial"
         and job.get("queue") == exp_queue
         and job.get("mpi", False) is False and job.get("smp", False) is False,
         "EXP_V5 G0 resource limits violated")
    _req(job.get("user_subroutine") == prof["uel_filename"]
         and str(files.get(prof["uel_filename"], "")).upper() == prof["uel_sha256"],
         f"EXP_V5 G0 staged UEL must match pinned {prof['uel_filename']} ({prof['uel_sha256'][:8]})")
    _req(job.get("input") == prof["deck_filename"]
         and str(files.get(job["input"], "")).upper() == prof["deck_sha256"], "EXP_V5 G0 staged input deck sha mismatch")
    _req(str(files.get("job_notifications.sh", "")).upper() == G0_NOTIF_SHA,
         "EXP_V5 G0 job_notifications.sh sha mismatch")
    _req(str(files.get("n2_execution_guard.py", "")).upper() == G0_WATCHDOG_SHA,
         "EXP_V5 G0 n2_execution_guard.py sha mismatch")
    _req(str(files.get(prof["pbs"], "")).upper() == prof["pbs_sha256"],
         "EXP_V5 G0 pinned PBS sha mismatch")

    mdir = manifest_path.parent
    for cf in G0_CONTRACT_FILES:
        _req(cf in files, f"Missing G0 contract file in manifest.files: {cf}")
        _req((mdir / cf).is_file(), f"Missing G0 contract file on disk: {cf}")
    _req(_sha256_upper(mdir / "cb_exec_mode_v3.txt") == prof["cb_exec_mode_sha256"],
         "G0 pinned cb_exec_mode_v3.txt hash mismatch")
    _req(_sha256_upper(mdir / "cb_attempt_auth_v1.txt") == prof["cb_attempt_auth_sha256"],
         "G0 pinned cb_attempt_auth_v1.txt hash mismatch")
    _req(_sha256_upper(mdir / "cb_obstacle_v1.txt") == prof["obst_txt_sha256"],
         "G0 pinned cb_obstacle_v1.txt hash mismatch")
    for stem in ("cb_exec_mode_v3", "cb_attempt_auth_v1", "cb_obstacle_v1"):
        _req(_sha256_upper(mdir / f"{stem}.txt") == (mdir / f"{stem}.sha256").read_text(encoding="ascii").strip().upper(),
             f"G0 sidecar digest mismatch for {stem}")

    _validate_obstacle_contents(
        (mdir / "cb_obstacle_v1.txt").read_text(encoding="ascii"),
        prof["uel_anchor_sha256"],
        nphys=exp_nphys,
        nnode=exp_nnode,
        mesh_sha=exp_mesh,
        dlb_digest=prof.get("d_lb_digest", G0_DLB_DIGEST),
        conn_digest=prof.get("conn_digest", G0_CONN_DIGEST),
    )
    exec_txt = (mdir / "cb_exec_mode_v3.txt").read_text(encoding="ascii")
    auth_txt = (mdir / "cb_attempt_auth_v1.txt").read_text(encoding="ascii")
    _req(f"\njob={prof['job']}\n" in exec_txt, f"cb_exec_mode_v3 job does not match {prof['job']}")
    _req(f"\nattempt={prof['attempt_id']}\n" in exec_txt, "cb_exec_mode_v3 attempt mismatch")
    _req(f"\noperation={prof['operation']}\n" in exec_txt, "cb_exec_mode_v3 operation mismatch")
    _req(f"\nuel_sha256={prof['uel_sha256']}\n" in exec_txt, "cb_exec_mode_v3 UEL sha mismatch")
    _req(f"\nauth_id={prof['auth_id']}\n" in auth_txt and f"\njob={prof['job']}\n" in auth_txt,
         "cb_attempt_auth_v1 job/auth mismatch")

    pbs_path = mdir / prof["pbs"]
    _req(_sha256_upper(pbs_path) == prof["pbs_sha256"], "PBS raw bytes do not match pinned SHA-256")
    pbs_txt = pbs_path.read_text(encoding="utf-8")
    for req_line in (
        "#PBS -l select=1:ncpus=1:mem=16gb",
        f"#PBS -l walltime={exp_wall_h:02d}:00:00",
        f"#PBS -q {exp_queue}",
        "#PBS -r n",
        f'--reservation-id "{prof["reservation_id"]}"',
        f'abaqus job={prof["job"]} input="{prof["deck_filename"]}"' + (f' oldjob="{prof["oldjob"]}"' if prof.get("oldjob") else '') + f' user="{prof["uel_filename"]}" cpus=1 memory="16 gb"',
    ):
        _req(req_line in pbs_txt, f"PBS missing required pinned directive/command: {req_line}")
    return prof


def validate_g0_preflight(batch: dict, proof: dict, dc_entry: dict, files: dict, job: dict) -> None:
    prof = resolve_g0_profile(batch)
    if prof["stage"] == 1:
        _req(dc_entry.get("status") in ("BOOTSTRAP_READY", "PASS")
             and str(dc_entry.get("input_sha256") or "").lower() == str(files[job["input"]]).lower(),
             "EXP_V5 G0 Stage-1 datacheck input mismatch")
    else:
        _req(dc_entry.get("status") == "PASS"
             and str(dc_entry.get("input_sha256") or "").lower() == str(files[job["input"]]).lower()
             and _is_hex64(dc_entry.get("dat_sha256"))
             and _is_hex64(dc_entry.get("receipt_sha256")),
             "EXP_V5 G0 Stage-2 SOLVE requires completed authenticated Stage-1 DAT and terminal receipt digests")


def record_g0_stage1_terminal_outcome(
    data: dict,
    root: Path,
    manifest_path: Path,
    pbs_job_id: str,
    exit_status: int,
    dat_path: Path,
    scheduler_terminal_path: Path,
    exec_record_path: Path,
    notification_evidence_path: Path,
    dc_guard_receipt_path: Path | None = None,
    receipt_out_path: Path | None = None,
) -> dict:
    """G0-R10 / G0-R10A: Authenticate Stage-1 PK_EXP5_PATCH_EQ_Q1_DC terminal outcome against
    existing production controller submission receipt (MODE1_BATCH_SUBMISSIONS.json), scheduler
    terminal record (qstat -xf), real run-watchdog exec_record, strict n2_execution_guard
    verify-datacheck receipt (PKG312_R2_N2_DATACHECK_RECEIPT_V1), DAT provenance, and
    notification payload. Overwrite/replay once recorded is strictly prohibited.
    """
    mpath = Path(manifest_path).resolve()
    _req(mpath.is_file(), f"Missing G0 Stage-1 manifest: {mpath}")
    man_obj = json.loads(mpath.read_text(encoding="utf-8"))
    dc_prof = resolve_g0_profile(man_obj)
    _req(dc_prof["stage"] == 1, f"record_g0_stage1_terminal_outcome requires a Stage-1 DC manifest, got stage={dc_prof['stage']}")
    existing_dc = (data.get("g0_exp5_stage1_dc") or {}).get(dc_prof["job"])
    _req(existing_dc is None, "G0-R10: Stage-1 terminal outcome already recorded; overwrite or replay prohibited")

    man_sha = _sha256_upper(mpath)
    _req(man_sha == dc_prof["manifest_sha256"], "Executed Stage-1 manifest hash mismatch")
    cmd_sha = str(man_obj["jobs"][0].get("command_sha256") or "").upper()

    # 1. Production controller reservation & batch submission receipt binding (MODE1_BATCH_SUBMISSIONS.json)
    res_entry = (data.get("g0_exp5_reservations") or {}).get(dc_prof["reservation_id"])
    _req(isinstance(res_entry, dict) and str(res_entry.get("manifest_sha256") or "").upper() == man_sha,
         f"No matching controller reservation {dc_prof['reservation_id']} for Stage-1 terminal event")
    ctrl_res_id = str(res_entry.get("controller_res_id") or "")
    batch_rec = (data.get("batches") or {}).get(man_sha.lower()) or (data.get("batches") or {}).get(man_sha) or {}
    _req(isinstance(batch_rec, dict) and (batch_rec.get("reservations") or {}).get(dc_prof["job"]) == ctrl_res_id,
         "Batch ledger reservation disagrees with G0 Stage-1 reservation")

    _req(isinstance(pbs_job_id, str) and bool(re.fullmatch(r"\d+\.mmaster02", pbs_job_id)),
         f"Invalid Stage-1 PBS job ID: {pbs_job_id!r}")
    sub_path = Path(root) / "project_coordination" / "MODE1_BATCH_SUBMISSIONS.json"
    _req(sub_path.is_file(), f"G0-R10: Missing production controller MODE1_BATCH_SUBMISSIONS.json at {sub_path}")
    sub_all = json.loads(sub_path.read_text(encoding="utf-8"))
    sub_job = ((sub_all.get(man_sha.lower()) or sub_all.get(man_sha) or {}).get(dc_prof["job"]))
    _req(isinstance(sub_job, dict)
         and sub_job.get("pbs_job_id") == pbs_job_id
         and sub_job.get("reservation_id") == ctrl_res_id
         and str(sub_job.get("command_sha256") or "").upper() == cmd_sha,
         "G0-R10: PBS job ID / reservation / command_sha256 not bound in MODE1_BATCH_SUBMISSIONS.json")

    # 2. Scheduler terminal observation binding (qstat -xf harvested JSON)
    _req(isinstance(exit_status, int) and not isinstance(exit_status, bool) and exit_status == 0,
         f"Stage-1 did not exit 0: {exit_status!r}")
    _req(scheduler_terminal_path is not None, "G0-R10: scheduler_terminal_path is mandatory")
    sched_p = Path(scheduler_terminal_path).resolve()
    _req(sched_p.is_file(), f"Missing scheduler terminal record: {sched_p}")
    sched_obj = json.loads(sched_p.read_text(encoding="utf-8"))
    _req(sched_obj.get("Job_Id") == pbs_job_id or sched_obj.get("pbs_job_id") == pbs_job_id,
         "G0-R10: scheduler terminal record Job_Id mismatch")
    _req(sched_obj.get("job_state") == "F" and sched_obj.get("Exit_status") == 0
         and not isinstance(sched_obj.get("Exit_status"), bool),
         "G0-R10: scheduler terminal record not completed Exit_status=0 (job_state=F)")
    _req(sched_obj.get("Job_Name") == dc_prof["job"] and dc_prof["run_dir"] in str(sched_obj.get("Output_Path") or sched_obj.get("run_dir") or ""),
         "G0-R10: scheduler terminal record Job_Name / run_dir mismatch")
    sched_sha = _sha256_upper(sched_p)

    # 3. Genuine run-watchdog execution record + strict n2_execution_guard verify-datacheck receipt + DAT provenance
    _req(exec_record_path is not None, "G0-R10: exec_record_path is mandatory")
    ex_p = Path(exec_record_path).resolve()
    _req(ex_p.is_file(), f"Missing watchdog exec_record: {ex_p}")
    ex_obj = json.loads(ex_p.read_text(encoding="utf-8"))
    _req(ex_obj.get("reservation_id") == dc_prof["reservation_id"]
         and isinstance(ex_obj.get("returncode"), int)
         and not isinstance(ex_obj.get("returncode"), bool)
         and ex_obj.get("returncode") == 0
         and ex_obj.get("solver_process_exited") is True
         and ex_obj.get("descendants_verified_dead") is True
         and ex_obj.get("timed_out_reason") is None
         and pbs_job_id in str(ex_obj.get("attempt_id") or "")
         and _is_hex64(ex_obj.get("stdout_sha256")),
         "G0-R10A: watchdog exec_record reservation/attempt/returncode/process/stdout mismatch")
    ex_sha = _sha256_upper(ex_p)

    _req(dc_guard_receipt_path is not None, "G0-R10A: dc_guard_receipt_path (G0_EXP5_DATACHECK_RECEIPT.json) is mandatory")
    dg_p = Path(dc_guard_receipt_path).resolve()
    _req(dg_p.is_file(), f"G0-R10A: Missing strict verify-datacheck receipt: {dg_p}")
    dg_obj = json.loads(dg_p.read_text(encoding="utf-8"))
    _req(dg_obj.get("schema") == "PKG312_R2_N2_DATACHECK_RECEIPT_V1"
         and dg_obj.get("passed") is True
         and isinstance(dg_obj.get("dc_rc"), int)
         and not isinstance(dg_obj.get("dc_rc"), bool)
         and dg_obj.get("dc_rc") == 0
         and dg_obj.get("solver_process_exited") is True
         and dg_obj.get("timed_out_reason") is None
         and dg_obj.get("dc_job") == dc_prof["job"]
         and dg_obj.get("reservation_id") == dc_prof["reservation_id"]
         and dg_obj.get("pbs_job_id") == pbs_job_id
         and dg_obj.get("attempt_id") == ex_obj.get("attempt_id")
         and str(dg_obj.get("manifest_sha256") or "").upper() == man_sha
         and str(dg_obj.get("inp_sha256") or "").upper() == dc_prof["deck_sha256"]
         and str(dg_obj.get("uel_sha256") or "").upper() == dc_prof["uel_sha256"],
         "G0-R10A: verify-datacheck receipt schema/status/job/reservation/manifest/input/UEL mismatch")

    att_id = str(dg_obj.get("attempt_id") or "")
    att_norm = str(dg_obj.get("attempt_dir") or "").replace("\\", "/").rstrip("/")
    att_dat_norm = str(dg_obj.get("dc_dat_path") or "").replace("\\", "/")
    expected_att_suffix = f"{dc_prof['run_dir']}/attempts/{att_id}"
    _req(att_norm.endswith(expected_att_suffix) and att_dat_norm == f"{att_norm}/{dc_prof['job']}.dat",
         "G0-R10A: verify-datacheck receipt attempt_dir or dc_dat_path outside reserved attempt directory")
    _req(str(dg_obj.get("exec_record_sha256") or "").upper() == ex_sha,
         "G0-R10A: verify-datacheck receipt exec_record_sha256 disagrees with watchdog exec_record")
    _req(_is_hex64(dg_obj.get("stdout_sha256"))
         and str(dg_obj.get("stdout_sha256") or "").upper() == str(ex_obj.get("stdout_sha256") or "").upper(),
         "G0-R10A: verify-datacheck stdout_sha256 disagrees with watchdog exec_record stdout_sha256")
    dg_sha = _sha256_upper(dg_p)

    dpath = Path(dat_path).resolve()
    _req(dpath.is_file(), f"Missing Stage-1 DAT file: {dpath}")
    dat_bytes = dpath.read_bytes()
    dat_txt = dat_bytes.decode("utf-8", errors="replace")
    _req("ANALYSIS DATACHECK COMPLETE" in dat_txt and "***ERROR" not in dat_txt,
         "Stage-1 DAT missing ANALYSIS DATACHECK COMPLETE or contains ***ERROR")
    _req(dc_prof["deck_heading"] in dat_txt,
         "G0-R10: DAT file lacks authentic G0 Stage-1 heading signature (foreign/generic DAT rejected)")
    dat_sha = hashlib.sha256(dat_bytes).hexdigest().upper()
    _req(_is_hex64(dg_obj.get("dat_sha256")) and str(dg_obj["dat_sha256"]).upper() == dat_sha,
         "G0-R10A: DAT digest disagrees with verify-datacheck receipt dat_sha256")

    # 4. Mandatory notification payload verification
    _req(notification_evidence_path is not None, "G0-R10: notification_evidence_path is mandatory")
    np_path = Path(notification_evidence_path).resolve()
    _req(np_path.is_file(), f"Missing notification evidence path: {np_path}")
    np_bytes = np_path.read_bytes()
    _req(len(np_bytes.strip()) > 0, "G0-R10: notification evidence file is empty")
    np_txt = np_bytes.decode("utf-8", errors="replace")
    _req(pbs_job_id in np_txt and dc_prof["job"] in np_txt
         and ("COMPLETED" in np_txt or (f"{dc_prof['job']}_FINISHED" in np_txt and "[NOTIFICATION] WARNING" not in np_txt)),
         "G0-R10: notification evidence does not bind pbs_job_id + job + COMPLETED/warning-free FINISHED terminal status")
    notif_sha = hashlib.sha256(np_bytes).hexdigest().upper()

    remote_attempt_dat_path = f"{dc_prof['run_dir']}/attempts/{att_id}/{dc_prof['job']}.dat"
    remote_dat_path = f"{dc_prof['run_dir']}/{dc_prof['job']}.dat"
    rec = {
        "schema": "G0_EXP5_STAGE1_TERMINAL_RECEIPT_V3",
        "contract_id": dc_prof["contract_id"],
        "manifest_sha256": man_sha,
        "reservation_id": dc_prof["reservation_id"],
        "controller_res_id": ctrl_res_id,
        "pbs_job_id": pbs_job_id,
        "job": dc_prof["job"],
        "attempt_id": att_id,
        "command_sha256": cmd_sha,
        "run_dir": dc_prof["run_dir"],
        "deck_sha256": dc_prof["deck_sha256"],
        "uel_sha256": dc_prof["uel_sha256"],
        "exit_status": 0,
        "datacheck_complete": True,
        "remote_attempt_dat_path": remote_attempt_dat_path,
        "remote_dat_path": remote_dat_path,
        "local_harvest_dat_path": str(dpath),
        "dat_sha256": dat_sha,
        "exec_record_sha256": ex_sha,
        "dc_guard_receipt_sha256": dg_sha,
        "scheduler_terminal_sha256": sched_sha,
        "notification_evidence_sha256": notif_sha,
        "stdout_sha256": str(ex_obj.get("stdout_sha256") or "").upper(),
        "submission_receipt_verified": True,
        "scheduler_terminal_verified": True,
        "notification_verified": True,
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    rec["receipt_sha256"] = canonical_stage1_receipt_digest(rec)

    if receipt_out_path is not None:
        rp = Path(receipt_out_path).resolve()
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
        rec["receipt_path"] = str(rp)

    data.setdefault("g0_exp5_stage1_dc", {})[dc_prof["job"]] = rec
    return rec


def assert_g0_dependency_ready(batch: dict, data: dict, proof: dict | None = None, root: Path | None = None) -> None:
    prof = resolve_g0_profile(batch)
    res_map = data.setdefault("g0_exp5_reservations", {})
    _req(prof["reservation_id"] not in res_map,
         f"Duplicate G0 reservation prohibited: {prof['reservation_id']}")
    if prof["stage"] == 2:
        pred_job = prof["predecessor_job"]
        dc_prof = G0_PROFILES[prof["predecessor_contract_id"]]
        dc_rec = (data.get("g0_exp5_stage1_dc") or {}).get(pred_job)
        _req(isinstance(dc_rec, dict), f"Missing Stage-1 terminal receipt record for {pred_job}")
        _req(dc_rec.get("contract_id") == dc_prof["contract_id"],
             "Stage-1 receipt contract_id mismatch")
        _req(str(dc_rec.get("manifest_sha256") or "").upper() == dc_prof["manifest_sha256"],
             "Stage-1 receipt executed manifest hash mismatch")
        _req(dc_rec.get("reservation_id") == dc_prof["reservation_id"],
             "Stage-1 receipt reservation_id mismatch")
        _req(str(dc_rec.get("deck_sha256") or "").upper() == prof["deck_sha256"]
             and str(dc_rec.get("uel_sha256") or "").upper() == prof["uel_sha256"],
             "Stage-1 receipt deck/UEL hash mismatch")
        _req(isinstance(dc_rec.get("pbs_job_id"), str) and bool(re.fullmatch(r"\d+\.mmaster02", dc_rec["pbs_job_id"])),
             "Stage-1 receipt missing valid PBS job id")
        _req(dc_rec.get("schema") == "G0_EXP5_STAGE1_TERMINAL_RECEIPT_V3",
             "Stage-1 receipt schema must be G0_EXP5_STAGE1_TERMINAL_RECEIPT_V3")
        _req(dc_rec.get("run_dir") == dc_prof["run_dir"]
             and str(dc_rec.get("attempt_id") or "").startswith(f"{dc_prof['attempt_prefix']}{dc_rec['pbs_job_id']}"),
             "Stage-1 receipt run_dir or attempt_id invalid")
        _req(dc_rec.get("remote_attempt_dat_path") == f"{dc_prof['run_dir']}/attempts/{dc_rec.get('attempt_id')}/{dc_prof['job']}.dat"
             and dc_rec.get("remote_dat_path") == f"{dc_prof['run_dir']}/{dc_prof['job']}.dat",
             "Stage-1 receipt canonical remote DAT paths invalid")
        _req(dc_rec.get("exit_status") == 0 and dc_rec.get("datacheck_complete") is True
             and dc_rec.get("submission_receipt_verified") is True
             and dc_rec.get("scheduler_terminal_verified") is True
             and dc_rec.get("notification_verified") is True,
             f"G0 Stage-2 SOLVE blocked until Stage-1 {pred_job} completes authenticated submission/scheduler/notification/DAT checks")
        _req(_is_hex64(dc_rec.get("dat_sha256")) and _is_hex64(dc_rec.get("receipt_sha256"))
             and _is_hex64(dc_rec.get("exec_record_sha256"))
             and _is_hex64(dc_rec.get("dc_guard_receipt_sha256"))
             and _is_hex64(dc_rec.get("scheduler_terminal_sha256"))
             and _is_hex64(dc_rec.get("notification_evidence_sha256"))
             and _is_hex64(dc_rec.get("stdout_sha256")),
             "Stage-1 receipt missing execution provenance SHA-256 digests")
        _req(str(dc_rec.get("receipt_sha256")).upper() == canonical_stage1_receipt_digest(dc_rec),
             "Stage-1 terminal receipt failed canonical digest integrity check (forged/tampered)")
        if root is not None:
            sub_path = Path(root) / "project_coordination" / "MODE1_BATCH_SUBMISSIONS.json"
            _req(sub_path.is_file(), "MODE1_BATCH_SUBMISSIONS.json missing during Stage-2 dependency check")
            sub_all = json.loads(sub_path.read_text(encoding="utf-8"))
            dk = dc_prof["manifest_sha256"]
            sub_job = ((sub_all.get(dk.lower()) or sub_all.get(dk) or {}).get(pred_job))
            _req(isinstance(sub_job, dict) and sub_job.get("pbs_job_id") == dc_rec["pbs_job_id"],
                 "G0 Stage-2 dependency: Stage-1 receipt pbs_job_id disagrees with MODE1_BATCH_SUBMISSIONS.json")
        if proof is not None:
            dc_pf = (proof.get("datachecks") or {}).get(prof["job"], {})
            _req(str(dc_pf.get("dat_sha256") or "").upper() == str(dc_rec["dat_sha256"]).upper(),
                 "Stage-2 preflight dat_sha256 disagrees with authenticated Stage-1 terminal receipt")
            _req(str(dc_pf.get("receipt_sha256") or "").upper() == str(dc_rec["receipt_sha256"]).upper(),
                 "Stage-2 preflight receipt_sha256 disagrees with authenticated Stage-1 terminal receipt")


def record_g0_reservation(data: dict, batch: dict, manifest_key: str, res_id: str) -> None:
    prof = resolve_g0_profile(batch)
    data.setdefault("g0_exp5_reservations", {})[prof["reservation_id"]] = {
        "manifest_sha256": manifest_key,
        "controller_res_id": res_id,
        "job": prof["job"],
        "stage": prof["stage"],
    }


def verify_pre_reservation_readonly(manifest_path: Path, job_id: str, root: Path) -> dict:
    """Read-only pre-reservation validation for G0/P0 packages; creates NO reservation."""
    mpath = manifest_path.resolve()
    batch = json.loads(mpath.read_text(encoding="utf-8"))
    files = batch.get("files") or {}
    jobs = [j for j in batch.get("jobs", []) if j.get("id") == job_id]
    _req(len(jobs) == 1, "Job missing/ambiguous in G0 manifest")
    prof = validate_g0_manifest(batch, files, jobs[0], mpath)

    lpath = Path(root) / "project_coordination" / "MODE1_EXECUTION_LEDGER.json"
    _req(lpath.is_file(), "MODE1_EXECUTION_LEDGER.json missing for pre-reservation validation")
    data = json.loads(lpath.read_text(encoding="utf-8"))

    ctrl_res_id = f"RES-M1C3-N2-{prof['manifest_sha256'][:12]}-{prof['job']}"
    ctrl_res_map = data.get("reservations") or {}
    _req(ctrl_res_id not in ctrl_res_map, f"Conflicting or consumed controller reservation: {ctrl_res_id}")

    sub_path = Path(root) / "project_coordination" / "MODE1_BATCH_SUBMISSIONS.json"
    if sub_path.is_file():
        sub_all = json.loads(sub_path.read_text(encoding="utf-8"))
        dk = prof["manifest_sha256"]
        existing_sub = ((sub_all.get(dk.lower()) or sub_all.get(dk) or {}).get(prof["job"]))
        _req(existing_sub is None, f"Submission receipt already exists for {prof['job']} ({dk[:12]})")

    # assert_g0_dependency_ready verifies prof['reservation_id'] is NOT in g0_exp5_reservations
    # and, for Stage 2, authenticates the Stage-1 terminal receipt & MODE1_BATCH_SUBMISSIONS binding.
    shadow_data = json.loads(json.dumps(data))
    assert_g0_dependency_ready(batch, shadow_data, root=Path(root))
    return {
        "ok": True,
        "mode": "pre_reservation_read_only",
        "stage": prof["stage"],
        "job": prof["job"],
        "reservation_id": prof["reservation_id"],
        "controller_reservation_id": ctrl_res_id,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-pre-reservation", action="store_true")
    parser.add_argument("--verify-ps-routing", action="store_true")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--job", required=True)
    parser.add_argument("--root", required=True)
    args = parser.parse_args()
    if args.verify_pre_reservation:
        out = verify_pre_reservation_readonly(Path(args.manifest), args.job, Path(args.root))
        print(json.dumps(out))
        return 0
    if args.verify_ps_routing:
        mpath = Path(args.manifest).resolve()
        batch = json.loads(mpath.read_text(encoding="utf-8"))
        files = batch.get("files") or {}
        jobs = [j for j in batch.get("jobs", []) if j.get("id") == args.job]
        _req(len(jobs) == 1, "Job missing/ambiguous in G0 manifest")
        prof = validate_g0_manifest(batch, files, jobs[0], mpath)
        lpath = Path(args.root) / "project_coordination" / "MODE1_EXECUTION_LEDGER.json"
        _req(lpath.is_file(), "MODE1_EXECUTION_LEDGER.json missing for G0 PS routing")
        data = json.loads(lpath.read_text(encoding="utf-8"))
        res_map = data.get("g0_exp5_reservations") or {}
        rrec = res_map.get(prof["reservation_id"])
        _req(isinstance(rrec, dict) and str(rrec.get("manifest_sha256") or "").upper() == prof["manifest_sha256"],
             f"G0 reservation {prof['reservation_id']} not active in ledger")
        if prof["stage"] == 2:
            shadow = dict(data)
            shadow["g0_exp5_reservations"] = {}
            assert_g0_dependency_ready(batch, shadow, root=Path(args.root))
        print(json.dumps({"ok": True, "mode": "post_reservation_active", "stage": prof["stage"], "job": prof["job"], "reservation_id": prof["reservation_id"]}))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
