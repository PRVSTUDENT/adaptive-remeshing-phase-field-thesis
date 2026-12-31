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
AUTODRV_ADAPTER = 'mode1-autonomous-driver-v1'
AUTODRV_CONTRACT_ID = 'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V5'
AUTODRV_PROFILES = {
    'AUTODRV_V1_CASE2_PREDICTIVE_V3_R1': {
        'job': 'PK_AUTODRV_C2_PREDICTIVE_V3_R1', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_predictive_v3_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_PREDICTIVE_V3_R1_MANIFEST.json', 'manifest_sha': '8861F84446AABA3B850CD98D271860059351E764B4622B2B23E5D1FCDFE70192',
        'pbs': 'submit_PK_AUTODRV_C2_PREDICTIVE_V3_R1.pbs', 'pbs_sha': 'DE91C4E6785C46506CBFCEC688D19F90EDFDF8E104414F74C37084F68CD74B28',
        'bundle_filename': 'AUTODRV_C2_PREDICTIVE_V3_R1_BUNDLE.tar.gz', 'bundle_sha': 'F272DF4E84139E9071DD4AD54068542AE34C8232FF4911C4C605B2EE0F109233',
        'config_filename': 'case2_consolidated_v2_d030_predictive_v3_r1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': 'CD02DEC3872C06B52DAB47720196221361C93E59511C29EA6B6BCDA030893C86',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2D030_LPC_C4_R6_C9CONT_C1': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LPC_C4_R6_C9CONT_C1', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LPC_C4_R6_C9CONT_C1_MANIFEST.json', 'manifest_sha': '72A4F8D547B8070C7E57A8CA9B8664429AA416AD2E4CAE7140B69A6D06397862',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LPC_C4_R6_C9CONT_C1.pbs', 'pbs_sha': '2E61432FBEA518F9BEAE54719B9B7A73D64FB316965B36DF44080F047C10C5B4',
        'bundle_filename': 'AUTODRV_C3_LPC_C4_R6_C9CONT_C1_BUNDLE.tar.gz', 'bundle_sha': '2C3268BA92255401D6B94AEE87B8F2478A79190AA6B7B944D43CC7799B0240B6',
        'config_filename': 'case3_consolidated_v2_d030_lpc_c4_c9cont_c1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': '572FEDD5CE6D5C9BBEEDC7A8C5C91B2AB1420DF8EC0AE324963E6CF984433357',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2D030_REDUCED_FRESH_R1_C9CONT_C1': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1_C9CONT_C1', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_reduced_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1_C9CONT_C1_MANIFEST.json', 'manifest_sha': '82AB75C16AAE68FE80B0377A4834868CA058DCA204D8B9F149CB575EEF7C768F',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1_C9CONT_C1.pbs', 'pbs_sha': '383ACFBE8AA79E99AB5251A8E8662FFE5588D82504DD38A637404CE1BEB46A92',
        'bundle_filename': 'AUTODRV_C3_REDUCED_FRESH_R1_C9CONT_C1_BUNDLE.tar.gz', 'bundle_sha': '7666CECFABB0650298ADBA40CD6ABD4B9379899DED0FD365B975D112B92895B3',
        'config_filename': 'case3_consolidated_v2_d030_reduced_fresh_r1_c9cont_c1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': 'C05C2A2FFA7A79BC94F01EE49A7BF81645BED473E63D5DED7C52FC26613540EC',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE2_PREDICTIVE_V2_R1': {
        'job': 'PK_AUTODRV_C2_PREDICTIVE_V2_R1', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_predictive_v2_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_PREDICTIVE_V2_R1_MANIFEST.json', 'manifest_sha': 'B7B90556321060992A811A9F5D3CFAD158BC4661DB4C3FE06FEF06AE3521DA0E',
        'pbs': 'submit_PK_AUTODRV_C2_PREDICTIVE_V2_R1.pbs', 'pbs_sha': 'ED07CE6738B5948A0B10441A72304CC3D80B039EA0BF53DEFF77DA79118F6F7F',
        'bundle_filename': 'AUTODRV_C2_PREDICTIVE_V2_R1_BUNDLE.tar.gz', 'bundle_sha': '33ADB10346DA8E51C4CEF7C6942E85453BA9D8835BE8AD40DC3B350AE277E811',
        'config_filename': 'case2_consolidated_v2_d030_predictive_v2_r1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': 'D2C76C2569DE0DDB11298A5931C1366B34B521138D0D55A9EF21E2FCC442F618',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE2_PREDICTIVE_R1': {
        'job': 'PK_AUTODRV_C2_PREDICTIVE_R1', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_predictive_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_PREDICTIVE_R1_MANIFEST.json', 'manifest_sha': '53692B6809F44DC93CD1F83F0C34E465346315B77DFFDF90D409B069585AA687',
        'pbs': 'submit_PK_AUTODRV_C2_PREDICTIVE_R1.pbs', 'pbs_sha': '2EB671C84AE99D630CE5F2CF40DF8A29623F2C28DA2A53D0816DA37EFAB176D0',
        'bundle_filename': 'AUTODRV_C2_PREDICTIVE_R1_BUNDLE.tar.gz', 'bundle_sha': '7470DFA6FBDFE514977F8361B7425FCBC7D8DE1BC9B7AFC486E0A7940CBCD801',
        'config_filename': 'case2_consolidated_v2_d030_predictive_r1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': '5DD8CA3921520FBEDF3ABF90D263CBBAC9903200546663A5269A980613D807EC',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2D030_REDUCED_FRESH_R1': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_reduced_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1_MANIFEST.json', 'manifest_sha': '835D62F5BDA80F712FD448391FC7715C80FB152493117F824120FB15CEC6858F',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1.pbs', 'pbs_sha': '0EECDF061A161D139D619CA19E13914139363071C9805C1EC7A628BBB150E71E',
        'bundle_filename': 'AUTODRV_C3_REDUCED_FRESH_R1_BUNDLE.tar.gz', 'bundle_sha': 'A57F16FDFE1876168774B540F4C968B05E7E2FC08AE524402C50E46647B0959A',
        'config_filename': 'case3_consolidated_v2_d030_reduced_fresh_r1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': 'C0A9617842CA0387D56B0FC120446155D898FE0AAD267763B0D15795480B71B0',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V2D030_REDUCED_FRESH_R2': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R2', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v2d030_reduced_fresh_r2_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R2_MANIFEST.json', 'manifest_sha': '9DEFA5C977F203B51505659A74A3ECB3C2EF55F485BF23F365927FD6D0A8031E',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R2.pbs', 'pbs_sha': 'E9F79C59AFDB5D61BAD23BAFB4CDDC7B64E1777F39F5B07BD14CEA4185F1D91B',
        'bundle_filename': 'AUTODRV_C2_REDUCED_FRESH_R2_BUNDLE.tar.gz', 'bundle_sha': '92C2105538BF350DC22B12E843B88116340D1E510B89DE30E50D28F83591DA81',
        'config_filename': 'case2_consolidated_v2_d030_reduced_fresh_r1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': '1D95D6199A374F3E924D3475A54B2FB152F9CE2D6866C553293834B0CBEB6FCB',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V2D030_REDUCED_FRESH_R1': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v2d030_reduced_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1_MANIFEST.json', 'manifest_sha': '7D937073DFA35A788DFDA75E40A1C69BA4E5AB28A79B0422FA0B04073594C31E',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1.pbs', 'pbs_sha': 'FD9D6AC56E6AD24B478C87363A5EE68983A96941673ED14908348EBC2D533C5C',
        'bundle_filename': 'AUTODRV_C2_REDUCED_FRESH_R1_BUNDLE.tar.gz', 'bundle_sha': 'B18BC279F9782FA44F98B6A1FD64590C8F3F32A47596CBF199AF72496F4FB965',
        'config_filename': 'case2_consolidated_v2_d030_reduced_fresh_r1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': 'EFE3A383B3A90E8E352832597E94A711CDFD9E98A9D826BF0416A705945105FE',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V2D030_LPC_FRESH_R1': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V2D030_LPC_FRESH_R1', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_v2d030_lpc_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V2D030_LPC_FRESH_R1_MANIFEST.json', 'manifest_sha': '9B4E7458D8094FFF8A3D3DA2F383CD99B5B37EA6D055D99E173B40008790015F',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V2D030_LPC_FRESH_R1.pbs', 'pbs_sha': '056037C97FDF2775690FE3EBAE12F56FEA6FD7F79464A3F090A7B02923BFFF6B',
        'bundle_filename': 'AUTODRV_C1_LPC_FRESH_R1_BUNDLE.tar.gz', 'bundle_sha': 'C80FCCF64E9CFC387939F9751D56A5D57EC78C0D2E36BA55F6EB5F693FD5A941',
        'config_filename': 'case1_consolidated_v2_d030_lpc_fresh_r1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': 'AE0780188D5E1DAAA159098D1D3D1F6EFE1806C8D426D03B5697066818D85E3D',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V2D030_LPC_FRESH_R1': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V2D030_LPC_FRESH_R1', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_v2d030_lpc_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V2D030_LPC_FRESH_R1_MANIFEST.json', 'manifest_sha': '17348EDDB13586A0B8B7289CC3F7FD6DA267B558224970FB2C841ECDBE853183',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V2D030_LPC_FRESH_R1.pbs', 'pbs_sha': '45BF685B4F315D62A7B4F0AE93D21769930DB1B04C770A4BE2D7831F05E36BAD',
        'bundle_filename': 'AUTODRV_C4_LPC_FRESH_R1_BUNDLE.tar.gz', 'bundle_sha': '4B6DC3E6A90403D21531A40183A71DBAD4EE6C1C68DDD200275319BC43DA2213',
        'config_filename': 'case4_consolidated_v2_d030_lpc_fresh_r1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': '76806328B34FCB1BF977E6238B9D43DD8237002B2DAEAB25EA95B042513DA4A6',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2D030_LPC_C26_R6': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LPC_C26_R6', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LPC_C26_R6_MANIFEST.json', 'manifest_sha': 'A37AEBFBA86B3C24D710B51B6304A509D1B2DA66C177034F5D97FF5F2C470C08',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LPC_C26_R6.pbs', 'pbs_sha': '7BB26A098207A975B4596431772C1DEFCF081DAB629FD193CEDEEFB6477529F1',
        'bundle_filename': 'AUTODRV_C3_LPC_C26_R6_BUNDLE.tar.gz', 'bundle_sha': '656A82D3047CC7F2D9FEAF9DBAB855D670B02C780FCD65E25C9F1D823B79795C',
        'config_filename': 'case3_consolidated_v2_d030_lpc_c26.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': '85DB72924B8F0250C9E2C7D55156BE549A7260899A0C9B5718105E52891F31D7',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2D030_LPC_C4_R6': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LPC_C4_R6', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LPC_C4_R6_MANIFEST.json', 'manifest_sha': 'BDFD2E6E846464992044CAF2915DBF487DFFBA6A30865640D7A94E4BBF9E2BCA',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LPC_C4_R6.pbs', 'pbs_sha': '7D21B0EC25D3BB9A05E4F8C367D00BE92510D4E8FE12447D62E8F6B4557D661A',
        'bundle_filename': 'AUTODRV_C3_LPC_C4_R6_BUNDLE.tar.gz', 'bundle_sha': '2FBF8F7BBA30D80F110036D17CF22E569570106F3EC668A3643F749A556FA0C2',
        'config_filename': 'case3_consolidated_v2_d030_lpc_c4.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': '059BC21983FC334DC1EB9DE4318B582158873295172556EC9E832823C7514DF6',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V2D030_LPC_C6_R12': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LPC_C6_R12', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_r5_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LPC_C6_R12_MANIFEST.json', 'manifest_sha': 'EB5C8FB303F7EB107FAEA572E3270BF3AA23690868FDB842459451999024CD1C',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LPC_C6_R12.pbs', 'pbs_sha': '11C050FEB5556785FABDB5660AAF8C999E2CDFCB66EEDC31016ADDD672191DED',
        'bundle_filename': 'AUTODRV_C2_LPC_C6_R12_BUNDLE.tar.gz', 'bundle_sha': 'DA1F0E5D6C202F7F49146DD9800D67CC801781A293A7170EB8F4EF78EE569D52',
        'config_filename': 'case2_consolidated_v2_d030_lpc_c6.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': '8CC98E9BE9A16BA064CAFE11937485297A5AD6656D57700EC18F055B97FB5CC6',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V2D030_LP_C7_R4': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LP_C7_R4', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v2d030_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LP_C7_R4_MANIFEST.json', 'manifest_sha': '8811B9CF18EAF4960C759B0887947977C9782424F5EF036EFBE3CE92A91D0393',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LP_C7_R4.pbs', 'pbs_sha': 'EDDAE52C4EB7B5A620A216FA0E3418969E657316D5A42B99A60C33F663A1EF98',
        'bundle_filename': 'AUTODRV_C2_LP_C7_R4_BUNDLE.tar.gz', 'bundle_sha': 'D29E8B8FB3929948AD81A2F350FB737D7506D7AF59E18060B8BEBB13BA431B3C',
        'config_filename': 'case2_consolidated_v2_d030_lp_c7_r4.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': 'C925B83A40AAED4DA5C787D2F87D494DDE597E04966F240F020CF65D2F03F974',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V2D030_LP_C7_R3': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LP_C7_R3', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v2d030_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LP_C7_R3_MANIFEST.json', 'manifest_sha': 'BDA0B68F4939FFDED7565851A43214B1CE3AB89D5136262F00D25DFE73EF06E8',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LP_C7_R3.pbs', 'pbs_sha': '8F0E40D0ADC70A96D465EC61A508FFFC40832DAFB2AE029385EA2261A5EA7C24',
        'bundle_filename': 'AUTODRV_C2_LP_C7_R3_BUNDLE.tar.gz', 'bundle_sha': '41AABD17607C7DB1AB048B3CA6D53782728B0FDA83E96A8A09A698181E7EC2C3',
        'config_filename': 'case2_consolidated_v2_d030_lp_c7.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': '8DBBA585F3B7452FBA436E8CDA9F4209F35744AC5515235DDEE341BB34A187A9',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V2D030_LP_C6_R11': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LP_C6_R11', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_r5_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LP_C6_R11_MANIFEST.json', 'manifest_sha': '925BB45507BF66BCF014A47A0FD084DAD2320459FB5F01D88DD1B20F2584BB5D',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LP_C6_R11.pbs', 'pbs_sha': '3F7F1D00B2D71EEF77EFC7FF94D22C7D5EC9736E65CE783E7B2FE57A1EE7A958',
        'bundle_filename': 'AUTODRV_C2_LP_C6_R11_BUNDLE.tar.gz', 'bundle_sha': '73D459A081B30406DA2B4B420F7D4A0A07925C04D806834C93963BE7AAEA95A0',
        'config_filename': 'case2_consolidated_v2_d030_lp_r11.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': '5B3BF11B1B0F3C47456D7BEC395DE6E91B028D5EDE43DAEB1AC0876E730563C8',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2D030_LP_C4_R5': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LP_C4_R5', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LP_C4_R5_MANIFEST.json', 'manifest_sha': 'ADB074526A78FC18F2090C170FB5553F851A9DF645A3887F1AAFBE3C5D165D10',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LP_C4_R5.pbs', 'pbs_sha': '7A487325585E72C055DF7E088BD4BAD80513082C40A1DECE2F9573A82BA9E953',
        'bundle_filename': 'AUTODRV_C3_LP_C4_R5_BUNDLE.tar.gz', 'bundle_sha': '382243C0B96BAB9573D8F8841D8D52FD40D7273B85FFA2CE72E6DF3D6C484D36',
        'config_filename': 'case3_consolidated_v2_d030_lp_c4.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': 'E478C78B5CFC10BD823B02DE25BD1F1627F26C2B6A42E1CBC0780BFDABBCFA38',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2D030_LPEP_C26_R5': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LPEP_C26_R5', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LPEP_C26_R5_MANIFEST.json', 'manifest_sha': '5EB13F7CC90EC33E8C2A4E1A15F0133F46FA026526ADC54584D38765CB58148E',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LPEP_C26_R5.pbs', 'pbs_sha': 'FFE6431F309A060AF001046011C4C29F9F3F677350DE7EC4B2BFF717A64984CC',
        'bundle_filename': 'AUTODRV_C3_LPEP_C26_R5_BUNDLE.tar.gz', 'bundle_sha': 'FD99D3EE87A79150D54DCBC925F4EBE2880BF1B632142BD44107A65C1BF11156',
        'config_filename': 'case3_consolidated_v2_d030_lp_epoch_c26.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': 'FAD02C8FF9FB13B0410060E6FD38175F610515D06E11F21198F6F5D079260334',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V5': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V5',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v5_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V5_MANIFEST.json',
        'manifest_sha': 'D389E2FB33590FEBBD612DD5D9FA7763671F42DEC958AA4D84D901C21C3E9A35',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V5.pbs',
        'pbs_sha': '3AD6C6F8BA2348EDC642C2381D276C4CE9047061D03A7E05E81F75C9325D3566',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '8A770581949660DA182DF9CB5986A4DE2C30B5E9C421CAA59E0F7E0612BB7BA7',
        'config_filename': 'case2_v5.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'A1B6F02D86E30866BE6EC5EB8F8A421CEC10947F49CF0399C155CD4833B68AE8',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V1': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V1',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V1_MANIFEST.json',
        'manifest_sha': '9F6085F686A909FEA91DDF3236E24C888F48AB71F4D0EA5907084285ACDD5D64',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V1.pbs',
        'pbs_sha': 'B29888C0BC6F40C988A32773D140C2BE1F28B7D1F1F90735A4CBFF80535B494F',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '6D2CC5E53AC90F1D69813FA54C0CDF702F1E47823B0975B12A745772DB0C34E4',
        'config_filename': 'case1_v1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '1AF38F5F03D1C6CB914EE50169154C8A333CD93CE01B04E199ECFA03E6E6C48E',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V1': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V1',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V1_MANIFEST.json',
        'manifest_sha': '34606DBCEAA019D3CD1C3DE39B16723D1E8B0139FE2433290657F264D12736AC',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V1.pbs',
        'pbs_sha': 'D48EC6149668C4D03396A49E76F26606CE805C1DB3486EEBC0CAE1D23F980540',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '4AD28B251316D553F1A6CE8351115A91854B387E3E1A1088471F62897DEF1AE4',
        'config_filename': 'case4_v1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '2145305F92A17BE1E56507F7D5DEBE070AEFDEEF781767144E4272C8AC918166',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V2': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V2',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v2_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V2_MANIFEST.json',
        'manifest_sha': 'A3DC903097825B2A5D0DB2DF4046953D874F513903B0F34BBDA68EF70521C922',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V2.pbs',
        'pbs_sha': '08F16A9FADEEAB51CE7E0133D988BA9E318923A65F6CE4C3C358EDFD9FE1B183',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '940CA3DCF00C8D11DB21E7F9D1AF487421ECB75618C654928E321E1F557B9368',
        'config_filename': 'case1_v2.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'D411B444992FF74E60E25BB71BD039399F90551B3EE078EC05B4340E29FED3A9',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V2': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V2',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v2_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V2_MANIFEST.json',
        'manifest_sha': 'A4B32E960901F42E4111A5ABFE9FF6121E4E810F141C2803BE45CB1DA650BC8F',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V2.pbs',
        'pbs_sha': '8BCD33D89D9E2ECEBB5E4E8B7BF026984FD16237394F646BB1A51AAB4CF5280D',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': 'D948A1758BF1912B1F9B8FAE21CA81545883D83F435CF7D11B60B28E07223660',
        'config_filename': 'case4_v2.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '905D6D72370A6BA5CE99DDD67443B05EE55130E3CEF0BF871483EB49F2DB2928',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V1': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V1',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V1_MANIFEST.json',
        'manifest_sha': '906A0D55874F47912EB1606DC4A8B48FF797893C594E7FEFA199BE8C2712B329',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V1.pbs',
        'pbs_sha': 'C3522559E5ED608F23FF8C7DE5A730000F4EB462D47BE8400F03AD94FDA30B4E',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': 'CF70A2715774EF5806921D1FF33BB98BEE80BF574056FAB070C399CB57748315',
        'config_filename': 'case3_v1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'A156109789BDDB11B24FA0BA800AA8AC1BC62AE4647FB1B2FED81974D14A3100',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V3': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V3',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v3_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V3_MANIFEST.json',
        'manifest_sha': 'EC4DFA3403A18EDFE6520756A48D9885CD1721FA46B880617EC1947CBB750759',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V3.pbs',
        'pbs_sha': '82E3E6ADD1C6BCFB710FA466D570251A97E52045D4BB84406CB28D836694F8A7',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': 'CA0A562802E1198D44E8969D073EB86C36C1D79D3545DDC4A5D326D94A562A3E',
        'config_filename': 'case1_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'FE8C87E886777CC81A008A044C2E6C73500378C786D67CE82F7D779309C862AA',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V3': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V3',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v3_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V3_MANIFEST.json',
        'manifest_sha': '58B25E8E9C83F7EC9C6E05087205616A5D5142929F25BDD619B6875B259818CD',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V3.pbs',
        'pbs_sha': '0BBFEBF572066A1B742237D95F5D7B845C9A80DED1A8C0903AE7F1F1AAE454FA',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': 'A45868934D9C10A78B054BA46FE2863AFDCC96186A18515F28633659248269F4',
        'config_filename': 'case4_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '04AFA5E25CB8C253DB5EFA1BF165E6541990C35836D46C592007ADD45307ADBE',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V2',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v2_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2_MANIFEST.json',
        'manifest_sha': '373C7467B02E04095B256DA79F3F718DA6B705FEEAF0919D6232DABD48885EE6',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2.pbs',
        'pbs_sha': '76C2AE9EF4E587BC72EC952F39EF790525B192C569C642B5060D13D91DB24996',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '86DC116AE1A8F2F832CFB3EDECD12C7BE490B2620475DE159C69BAEE1BDA6D9B',
        'config_filename': 'case3_v2.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'E1433D821C22EB563F74B1E28417DFA69763399CCB17F000E4D23F7B4B77CA78',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V4': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V4',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v4_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V4_MANIFEST.json',
        'manifest_sha': '2646B37D56D71BE8718B175CF310E6BD64966EBC54EB31156ADC83BA6363F1D4',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V4.pbs',
        'pbs_sha': '3FB9191011AC63BA8BAD795D6C0A2D7EDA7F99588467672D9C9C76039D3D2CA9',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '724995DE836A9E04C01CE764AEACE82E671072AF91A51319A040A4DE54F5FDC2',
        'config_filename': 'case1_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'D4B7238EBDED85AA8FAF4C77356792F5D3EF96F903C546135FD6E9DF82353D92',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V4': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V4',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v4_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V4_MANIFEST.json',
        'manifest_sha': 'F7FBFE416B4DF7C8092CA1E8BB3355DF2E41F5FE64329E20E9FD8D557D2CBA31',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V4.pbs',
        'pbs_sha': 'E47D00B713CA80EED97ECD39617EE2A63581FFAF3DBD4AAC55A8A6A1E96BAF14',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': 'ED80DBC0CA3932D005D0D88C4369AE5394F95125482D0B02E61050FAF61304A4',
        'config_filename': 'case4_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '83144921F93D10F02F94E0C591A27A748B6B8D4F703E3A983319545A6112651B',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V3': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V3',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v3_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MANIFEST.json',
        'manifest_sha': '1BF2F3F6490D0B12B3B4AE8043F9DF37FA3418E4332E6F126921AA286A4EB652',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V3.pbs',
        'pbs_sha': '12CF1C651DECC6B28FA1722CE9AD233A61EC2482DBAF91D333106076257BF1DA',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '0D1A2861F458D5A8F923143A85FE921B687315425CD88AFBB059345D4198DD4A',
        'config_filename': 'case3_v2.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'F1915158159A385BFB623955EC96BEB7DAFD8D97D2B90FDB1F11619F87730B05',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V3_MQ36': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MQ36',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v3_mediumq36_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MQ36_MANIFEST.json',
        'manifest_sha': 'F63242CBE319ADBFD34FF17A67129C7079253530D5BA7965CC70AD15AF343398',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MQ36.pbs',
        'pbs_sha': '7BFCC0B46BAE44F48436E8D9C0375BCC9F9114059B293788057F7250062FBA1D',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '0D1A2861F458D5A8F923143A85FE921B687315425CD88AFBB059345D4198DD4A',
        'config_filename': 'case3_v2.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '99E70F657B7F2BEB4400131E279DE163295100DA2F4F20EDB23A169FB374A834',
        'walltime_hours': 36,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V5': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V5',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v5_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V5_MANIFEST.json',
        'manifest_sha': '0E8F034D34B2C113EBDF60D89B34A6364079179F196ACC572D8866EF63340497',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V5.pbs',
        'pbs_sha': '81B898B6A5A988AF7FB4F4226B810223100E9E954CC75A104DACF18C28AB37A4',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '6B5E19FE70DF49F069DD7E1C15D01C8F8CE35297F94C5DA69C49BC86D9C3D0FC',
        'config_filename': 'case1_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'D9F2C758F3B0B81D7C6C6352CBBAAB1384FA6ED918009F3172240184BA85CFB0',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V5': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V5',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v5_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V5_MANIFEST.json',
        'manifest_sha': '62DAAAF742C80291E20E55F148F2312B133C3E493BE32927C533B7F575E1EF51',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V5.pbs',
        'pbs_sha': '4DAA4352D19DC1CFCA2C019D960E3B7C45C96D874C35DD3A0FE2B36BF9FCE9B0',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': 'AF3ECE6F80BB1C18715A3821D0EB72A42F45A6C73C6112BA624B08F92B29C76B',
        'config_filename': 'case4_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '417D4FB48B69930D97CC82C260C73222F2CBEDCAC672EA90CD52C1E097A75A80',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V6': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V6',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v6_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V6_MANIFEST.json',
        'manifest_sha': '5BC9BA6FBFE9B9480FAC633BE58551ED0FADFCD703E096D9FEDA92DD324531EB',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V6.pbs',
        'pbs_sha': '7C9D7BB1E651BBEB8C260F14CA16B3F0D0A166CB1A78CE3A0D2451B8E4BDF20A',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': 'C19D1DCB75479F1E7A84B1AECDDFE7B65AF7936021E0AE3B79D4CF61377BFB13',
        'config_filename': 'case1_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'B1796894190C40B8380FD10248F30450CAD6C64625986B40736FFE5604BF20C5',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V6': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V6',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v6_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V6_MANIFEST.json',
        'manifest_sha': 'D5503E3A313E26C9D9B46D1D38AFB7C64713017084EF271BE2C1CC0848D3249E',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V6.pbs',
        'pbs_sha': '7A6671AAA6EAF4921E007681D8D34B3A5F641EE731DEAF21BAC3F546D1E9908E',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': 'A47C30A2B92910D6BA1EE1DBA12F83EDAF1DFDCC960D5912FA6957112FF9A628',
        'config_filename': 'case4_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'BD677F7741447AF9659D15B09B4F49AE376BB14BF04C107F6798DFDBC7E6DDDE',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V4_MQ36': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V4_MQ36',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v4_mediumq36_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V4_MQ36_MANIFEST.json',
        'manifest_sha': 'AC2B4E6F681F561DE27A0C86DF7976342ECD3211CB56297DE566BA282EE53FE7',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V4_MQ36.pbs',
        'pbs_sha': 'F85E6AEF40ABA3D641165FA1C5C42562780869BDA911DEF56252A4CB680E5053',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '9CB65A47520E74849D68C63099D3FE9AA03B6C06CAC6014300267D9CDA06D807',
        'config_filename': 'case3_v2.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '71184C414789DD554BA89E77D4AC3DEC340C0E09F32062DEE05FFA6449C6C81A',
        'walltime_hours': 36,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V7': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V7',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v7_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V7_MANIFEST.json',
        'manifest_sha': '4AEAF9931F974E9DDE64D384B6A4382F2C22F2149D22E6D1A5D1A6174421A5C3',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V7.pbs',
        'pbs_sha': '96584FCE5F17A08EC4F142B27B502F74D01DA91C8D2959F9A3884408650D4047',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '11B35AFFF7E66ADF5D8C29F7C25531A11D4EE57D8C826E7EE8A0C4896FAE1AA9',
        'config_filename': 'case1_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '93822883507E684F3D2D63EDEB10FEA2A0094C098BADA58AC97DC297D9689349',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V7': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V7',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v7_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V7_MANIFEST.json',
        'manifest_sha': '31565300657A1059C38E1D52086D6E8DECDE5165628775160FA953CB2B14623F',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V7.pbs',
        'pbs_sha': 'CF9B24CED92107F314882F8A84543635BF17639AE7CE45ED7DD7925801D05634',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '44100F109BB1694729C706A3F2F5479C259633A9B8D3F28FA73C4C0406C3B149',
        'config_filename': 'case4_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'A40E90CE2183BB3987634668869640ACF6761866B52807951A3E8B13DA23B553',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V5_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V5_MQ64',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v5_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V5_MQ64_MANIFEST.json',
        'manifest_sha': '2D5F3BE651A5D6ED6214239E03110319C91392F52382D3CD9BDEFA3A17517DEC',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V5_MQ64.pbs',
        'pbs_sha': 'F198A1C41F73552240011940BEF6C4DF4F339AA1A746011E5607AC9379962177',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': 'F24C3C8C8F90A8FF8D6ABBDDE3CA5588B8ABFAC1B3CFCE67B72B315119C1AE11',
        'config_filename': 'case3_v2.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '813AD3DAFD9061F897E3DED867734D3D20828C3C6E7E82BF8A2370BFD7298A54',
        'walltime_hours': 36,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V8': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V8',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v8_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V8_MANIFEST.json',
        'manifest_sha': '8F70FA07DC1DD33C7AB40D9E2DBE99E7BD057CFA8A4512A0E32A7DBF7E52A3C5',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V8.pbs',
        'pbs_sha': '82906EE0D2CEAC9B4014B26EB7D8534B08B06B64004EA0CBEF80B312B60418BF',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '0656DD6F5B3003B0E19D2FC5227E78727C809D4215FDB02E145BBDADD4D7E4C9',
        'config_filename': 'case1_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '657C14A450DE6D22F2BADB9F493210BC28814E3B386C0F1DF5DE8BA8401E6A8F',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V8': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V8',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v8_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V8_MANIFEST.json',
        'manifest_sha': 'E048C9E84095EA51D6C5DB6D621E3007E43304D5F3B347D2B9566C9F56CF2BAA',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V8.pbs',
        'pbs_sha': '1FB61FA68506D63DDB8641661F2AD5B14F0C632750A81DAA5749D200E7265BBE',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': 'D44FF425BAAFCB42A996190E1D2EB34B5F0FC71FB111E81177FF0CDA0C057AF8',
        'config_filename': 'case4_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'EC12B9CEEEA69865306ED0C5945B1015FEAABD527513755C50EE48BA472651A3',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V9': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V9',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v9_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V9_MANIFEST.json',
        'manifest_sha': 'B6E87D1368ABEC7A6D5363EEBEEB34652E3B26EEB63CC2517F0449423934F5AB',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V9.pbs',
        'pbs_sha': '1C8D16327B10398D6B6FD95B325D4F09B0DF29A5BA5F5628E7720B170458A72D',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '0656DD6F5B3003B0E19D2FC5227E78727C809D4215FDB02E145BBDADD4D7E4C9',
        'config_filename': 'case1_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '83BDF1799749D5A50CAA83968D762344FDB1D97F3A06FED1036AA2F37A41972E',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V9': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V9',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v9_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V9_MANIFEST.json',
        'manifest_sha': 'D3ACA479EA9ADE34D78DE4FE4A38CF5F9AE755231E3AF18900D559E96CFBFD02',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V9.pbs',
        'pbs_sha': 'DC4E2DD4344FBBA27B5DCAA7728A20D9786540A7AD6E8F94EE2D83FBEC12384D',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': 'D44FF425BAAFCB42A996190E1D2EB34B5F0FC71FB111E81177FF0CDA0C057AF8',
        'config_filename': 'case4_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '2463F66292D2D2C1A65295AD23E660D2253259360A38E2D3FA33473FC5087213',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V10': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V10',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v10_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V10_MANIFEST.json',
        'manifest_sha': '1DD0724AAB75F1B3144B78F4E34765A20C3A2F81BF7F94ABBD885A09912BF345',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V10.pbs',
        'pbs_sha': 'E3C88ADD05D5ED3C046CCC77AA09C2E55197B5E4674736103D6711F8BE674E78',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '1B9861484CAAC235DDAD1ACE3AEDFADBA5CFE627A9772DCCDAFE290E4308D703',
        'config_filename': 'case1_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '3976AE3DE5BC2426868DCFCA9880DC660AA5920B27D34E29392D075F66FDF9AA',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V10': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V10',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v10_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V10_MANIFEST.json',
        'manifest_sha': '80CBEE170C7B61E03362342DC7995EABC659B30A2557F2FFBD4A54FB0105E399',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V10.pbs',
        'pbs_sha': '14B4E16651DB7134688D922747429D9A95F0B13A1DA482B73AE72EAEA887CB54',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '21F0197690837AEBA01FBA4D9C5597FEFDEDF77B7092573D75856D4277609E25',
        'config_filename': 'case4_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'FFE99084D2163D1EF3DB5FF2B13AF2CF1F4CDF84B9573C537E96E28D7E9B6536',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V11': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V11',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v11_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V11_MANIFEST.json',
        'manifest_sha': 'D13E0959F1C2945C57BE5C817FF9770B71582BFC04F373E18D302AE30912A522',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V11.pbs',
        'pbs_sha': 'B4A4B60657847E22F954959E855E149B7BAF5CCE98BBC20AA78D8B75B8824C69',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '04418C21E020123D3E22323D946EE09E75E6587982B0C3895AC7A48C01044469',
        'config_filename': 'case1_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '318DFB418C83E2BF24C18E70E321A6C03A9E7A70CACCE83745C341A894C847C2',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V11': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V11',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v11_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V11_MANIFEST.json',
        'manifest_sha': 'DE8875F9E847DD9D66CAC3B605D75344432040E768A262F1FC2C775E8B786C7B',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V11.pbs',
        'pbs_sha': '73F93A1730996007FED22FACA5497CFF0F8C7B866B4E8327698CDCC2C7194336',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '054E8CEE67B068CEB349C24096D4F29B8DFD7D47E21ED456185AF9E7526ED8D9',
        'config_filename': 'case4_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'B253978B8A14A980F80E1B92DC68B19BD0384C5FA8C1167EA7992DA0798C28E3',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V12': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V12',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v12_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V12_MANIFEST.json',
        'manifest_sha': '09B917A5A0C9D0C1518C4933C379DB68ABD65A5F2D2ECD2BB3CBFDA9FE7535BC',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V12.pbs',
        'pbs_sha': 'DBB6D2F756F10BCF6FDEA5417C7657D2898E2D13399DC16CF4E16560B80A4EF3',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': 'AEBA23ACCBF3A4A15DC73128FF506756268978D71658B0CF65C9CE26A6A0649C',
        'config_filename': 'case1_v4.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'DA9BB5B487B04FB25A77CC06991139FF7E1E3FEE551064F56C8CF34218B65E9A',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V12': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V12',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v12_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V12_MANIFEST.json',
        'manifest_sha': '9FA4E4CEA72535657E64A0FF51AD3B17617DF0827F695C4468873E4EC6F82A3B',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V12.pbs',
        'pbs_sha': '6EE15EFF135E41C67BDBF8AB9F71641AB154D6B724E7E17EA77C60B9EF3008E1',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '60D3F10C8CAE70C41D36248FA6EFADC862E57D4D9605DA68140AFBB793F9A770',
        'config_filename': 'case4_v4.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'A5C582EF88017F24664FA361E80A9C7195587A9605C4DA7C4DD16ACC1BEF0510',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V13': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V13',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v13_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V13_MANIFEST.json',
        'manifest_sha': '3502D662FCB2A71171137C87A397CF0F5CC6094D73222A9D8315C677465D225E',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V13.pbs',
        'pbs_sha': 'AA283ED28C0BDB2C5BFC7AD949C8E7CB1EE8C7B7842664B32BDA4DA91AB4ADB9',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '5962F646F900C5BEB82C45406729EE8D1F7F4B6758B27D092F23C3C1346758C7',
        'config_filename': 'case1_v5.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '4B37AAA14D6579D90B7F17C69C25DFA53E3419EE690DE3670374D142C0EBB4A8',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V13': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V13',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v13_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V13_MANIFEST.json',
        'manifest_sha': 'C189DDDE3D77A3F26FBE8BB4975BB0A6A59531B3B610FFD89199A8E6224B82E9',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V13.pbs',
        'pbs_sha': 'BAD7BD0848E43C5539FFBCA520F02461773512F38A3F81E459E4208C13319E6D',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': 'DAF27A62DD6FF14B286A7087D60B21FA0774EE4BEAB27C8F5D32124C0E089A65',
        'config_filename': 'case4_v5.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'B6E83D66EE4D648360CA73DED90B2F8316A9DE2CE77ED79C82A5C21B2F63FE09',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V14': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V14',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v14_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V14_MANIFEST.json',
        'manifest_sha': 'D7BAA5F52117854E0D57D6CEB82704BAECEE6A020F8A9B161EAA5DB8004B2FD4',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V14.pbs',
        'pbs_sha': '8EB2D7AF6EEC12B5199829AE29B58DCE7E8145D4CE6138F97CFEECD1C6BBF918',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '904F63BF5B5C76535CE1E4B984EEA96FD162502A32AC62FBCE4C9060933F870A',
        'config_filename': 'case1_v6.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '03F2FB1E78D8CF8767BEC7DE9285A2F3FFD945B86277633B4783D2E94B47B6FE',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V14': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V14',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v14_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V14_MANIFEST.json',
        'manifest_sha': '832D902AA93087AFB7044827B6213849A5129F2B4B4CE3903641D7C791AB1A29',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V14.pbs',
        'pbs_sha': 'C694DD95A7D9098BA25BC4AF65C851CBA49F043A3D62C5F888C1AA3828AFD838',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '96C114165EEE1069285379840E3898B498FD384C19CC6E61DE3A6C94FD8608F1',
        'config_filename': 'case4_v6.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'BEF130D9F71C226E8F7B5E0E68FD1B9D65ABF338F137C20E692A1E26ADEB55F4',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V15': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V15',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v15_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V15_MANIFEST.json',
        'manifest_sha': '9AEBAD0D62F21775E4273B9E3C6F6FF07B4A653C7BA029D4C2BBD54FAD3C547A',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V15.pbs',
        'pbs_sha': 'BDF03852A12B3FFDD1CBF70D1CBA8C118CC9AA840C27EE0FE2B875D128720C8F',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': 'B5C7CF8DC582A3E8ED211BA460A49099BA90BE476DCE2D252640E3D1131D6FFD',
        'config_filename': 'case4_v7.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '093D34E0754602102EDA7B02E29AB11150F66114E858E381D6112E381EB65A26',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V15': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V15',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v15_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V15_MANIFEST.json',
        'manifest_sha': '63807A7E42FC2BDB991849491BAA9D34F5C4A97581D611DE2EA03A8EF9897B06',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V15.pbs',
        'pbs_sha': 'BD493FF34D8B90D91FFF98F3C29DE5D7CBDAEC396EE38D5143DF3F5D2BB27577',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': 'AA850F203E6F9DF104D706D966E92EED1CB56B22C976784F6802FA45401F6088',
        'config_filename': 'case1_v7.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '5D1A3E5EC4A2312F0DDA16B34C032A19EB252D2D070967B2CC5286FED902F5DC',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V16': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V16',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v16_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V16_MANIFEST.json',
        'manifest_sha': '3B8F2CBB76F7B9E8FDAFF06510390A028F05A380978D84EBAB4F6679364E5AB0',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V16.pbs',
        'pbs_sha': '13A08DAD6EC54BFAC44DC213B616B9EC09F2BBEA1CFE8FAB090F0A5C735C08EB',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '68E314FB806A9288E0170834AA4667681B746A0B1A64BE3DF59C9C7594579834',
        'config_filename': 'case4_v8.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '21E773311B52160A3059EFB6401A6A1876FDFCEFC84297231B2434B5163FE464',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V17': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V17',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v17_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V17_MANIFEST.json',
        'manifest_sha': 'FB26FE07EAD57A307AD04EA9251677ECB6E8E1D784EC378BEC322340EE094F76',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V17.pbs',
        'pbs_sha': 'AAC86449F70E3D2E80EE5B02036D940FDBBE137A87F5BE0BF2BFF145F4BB113C',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '4043E71B1C019CCBD40D7D9CFFD579595C23534A1CF07144038A617E63B77CE1',
        'config_filename': 'case4_v9.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '60E3850A813CA73657007C1A946B34BDAEAF5B1C73C77AA8A797DF7AB5C37CD8',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V18': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V18',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v18_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V18_MANIFEST.json',
        'manifest_sha': '3C29A987C82F0141F206078DDD006650A8E22E1C6EBA9FA79D3BBA1843F8B5EA',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V18.pbs',
        'pbs_sha': '7E135DCAEAC504296CDEA7F85D5897E5F5F2103A4B25BD0E0954C4DFFE9F8B99',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '9C8ABC9A62A4B1E6D6568DB0FB6B13B231F185ADDB59076B5DDF6EAE47E78E87',
        'config_filename': 'case4_v10.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'D982FA6281CA6FFE14614ABB1C21A3FB8DEB43E5C4E00CD28C561324FA313951',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V19': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V19',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v19_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V19_MANIFEST.json',
        'manifest_sha': '13E8A0D5298069D064CECBF27486BCAD4256A9F88A94A05C2FDFA3EB6FF4946A',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V19.pbs',
        'pbs_sha': '36645B433E9ABB15730A0D1D0AB4748E646F60E0B31E5DFB5EF0DE4F56C41F7E',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '9AEDB736CFF9FD5BB4051E9B25887888CD5673DD333B8E01D61BAAD0259874CE',
        'config_filename': 'case4_v11.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '3710AB34164AA3ADED2B7ED3F5F526A7E0FDA579C110F93FE3D1319195A808C0',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V19R1': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V19R1',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v19r1_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V19R1_MANIFEST.json',
        'manifest_sha': '54FC52EAC1EDD748105FC74929379DA3A8BB5784ED122CD181B133B5B36585F2',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V19R1.pbs',
        'pbs_sha': 'C9B4A1BBF546A4494CD9CD32FC5101C59989A0EF8C62034B7C2C3554BC3B09F7',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '6B18CFE57D0243200B3C932B95FF145E1F3A9D0460DDC7AC79595ECEBF174E9A',
        'config_filename': 'case4_v11.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'E8E6558600AB8EB63813FA7373D7C598B7A900201B44BA6BBD0758CDA6581B3D',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V20': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V20',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v20_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V20_MANIFEST.json',
        'manifest_sha': '430F7B20F3BCBF724B06F23A529154BAB306602A61C1B78D1B5D3C6165A11860',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V20.pbs',
        'pbs_sha': '418763D6320D73D7FC5B31849BF4BADB9D09CF3410F8772023DE8ACE59FC2F04',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '52E7BE07263BDE51249639E8B1BED3845A62BACF11321C75CF94B5E2E3CEEEDB',
        'config_filename': 'case4_v12.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'AFC6C3F1D164DA8BB328DBD82CB62CFBCE480F93DF537CDF1B2C99591B12536E',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V6_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V6_MQ64',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v6_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V6_MQ64_MANIFEST.json',
        'manifest_sha': '9A0DCE8AD0A2F58D44AC52820539DBA36C7FB0293E6C6E3E2B25DE992DA24354',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V6_MQ64.pbs',
        'pbs_sha': 'D90D03B9B745BD8981F6E9ECDE607958511B2D331364E02C5884D9666C621560',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '09E8366572CF144AEAF5B83074157266E5419C542C8169A7374469CF4FFC9726',
        'config_filename': 'case3_v3.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'A8A5AD377B5ECCD1FBE406FBE377CB3EDE3247DC5A5B5BD5F162A1AAD373C5A9',
        'walltime_hours': 36,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V7_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V7_MQ64',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v7_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V7_MQ64_MANIFEST.json',
        'manifest_sha': 'E743D72C686CE874F32B911F038707EA72B5CB9F13C75ABE4B48977621A9AA9A',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V7_MQ64.pbs',
        'pbs_sha': '4BE33DED95E7F7CFD732927E8F54294DF56465DC1F0E2A7C8EF8A961B6834FBF',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': 'ACF251029B17EBEB5BC300FADD17FFAA84705A69C1141B8E3E2832C0F31B51C9',
        'config_filename': 'case3_v4.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '3EEF4E10A8EEBE11DD9D11C59960AA6B405F6AE17A4D6124E3CB1B8542E12B8C',
        'walltime_hours': 36,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V8_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V8_MQ64',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v8_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V8_MQ64_MANIFEST.json',
        'manifest_sha': '35E35C18C108FCE03A756EE1CDA0740D357537613E277BADB7A66029FB74664D',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V8_MQ64.pbs',
        'pbs_sha': '8327C5645BD78914135D676B849980D8773F0B7EFE41125C5053AA1A3411289E',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': 'CED175629DB8295FF48B71ABC0F9D2392AE778082E744590936600F3B687C3BA',
        'config_filename': 'case3_v5.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '6AA36ED8827FC836BAD0A8FB52D0366CCBFEF3B3D15C063316787844EB238DB5',
        'walltime_hours': 36,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V16': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V16',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v16_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V16_MANIFEST.json',
        'manifest_sha': '97B5B3A13B069C83F4B8D5A96579338D92FCB969D321A51B3C97C057197DCE46',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V16.pbs',
        'pbs_sha': 'A2A46FDE087BD4611ABD639969930E3755B9CEEFB62EB339B6576974E6515191',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '192EBA5F0E8E6E0D223CD2440866A8BE6B4BC9FD37D2447CC0D94F57AA5A427C',
        'config_filename': 'case1_v8.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '56183453E60A45492233E5BD35FD56DDA87728FF2289A3260A909A0E582682B3',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V17': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V17',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v17_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V17_MANIFEST.json',
        'manifest_sha': 'DBFB1FC3CF8AF11C2F860CFCB806929D8DA5F5CCF0C72BEDE1699FE4090F9C04',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V17.pbs',
        'pbs_sha': 'CA93A6AE4084F50C005FE3F08D4F9A0F116E0D6D095B735FBE742ADB9122A2F6',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': 'A7A33AD507E82361B1978FC3498DD51E1BCB1BE2CF8FDE187938779E6B6FB6FE',
        'config_filename': 'case1_v9.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '0E5FB360E6D483A7890C33BB2BE0C44559133EA1A4F626EE043FA3D5D8550340',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V18': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V18',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v18_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V18_MANIFEST.json',
        'manifest_sha': 'E70CF8E3E10D930A8384C66B518C21E2B4A9B10617D76D1B0DA8EFBE2031EBCD',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V18.pbs',
        'pbs_sha': 'DE81746F381DF1AE8DD96B555C08F153442DDE128017BCDFD3F8EE2EA0B84D91',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '90E1BEB5130C861247A3F50777042C1F322F5D7843D6435115E7AA625AD8AB9E',
        'config_filename': 'case1_v10.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '5692095EE264F435AC7613E8033BDAD1D4E261A3EE231514949B2032C833BE76',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V19': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V19',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v19_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V19_MANIFEST.json',
        'manifest_sha': '1ED87DC0798C7857F592CBFBE1195EE9AD419E3324C325D29650469957E4D6B7',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V19.pbs',
        'pbs_sha': 'B8B98C2BB353B9595FA8E2AD0AF88D8244A5492FC9A4D1CB72AC3F61C34A2598',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '3F75C4A509FA6246FE3367DEC2E0C9014120D3620E33E22F9A254CEA6A6D18D0',
        'config_filename': 'case1_v11.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'DB97C373C39EA6F4A69F89F9C66C6FA9CFEE4E069BDAF4592F92599E12DA68CF',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V19R1': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V19R1',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v19r1_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V19R1_MANIFEST.json',
        'manifest_sha': 'D8A7E3B4ACB96E6CADE8550CF4801BA36472D5822C9600421022C64677CE435E',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V19R1.pbs',
        'pbs_sha': '75FCF9C9B4ADAAC255921AEBF6D560955E0666693F4E35A6A6CC7B22139D3743',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '4478006A95679E70B9AE56BF428C8F78BC63509DF602CEE571D8C6C4E50DDA47',
        'config_filename': 'case1_v11.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '45237115C6AD434CCF0F59980A4CA88FCE3EC19747CCDC498219A852FA4F496C',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V20': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V20',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v20_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V20_MANIFEST.json',
        'manifest_sha': 'F1931B73A2E0944474876BD375E28B5BF20E91F3689E27C7E154830D1C42D994',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V20.pbs',
        'pbs_sha': 'A873BB09CA9F76F81118B9F5E1FE92B9481478B387352C96D45387F4C08C8046',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '0EAE26D24A492E73A36F0CC92B0393BFCBCD4593F28F7466649F9ADD033A789B',
        'config_filename': 'case1_v12.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '1BF8FE8F2043691C14952072639CC9DD9E55B5F3BCA467DF56B9402A1603EA59',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V21',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21_MANIFEST.json',
        'manifest_sha': 'C041DAA9A0064D83FAD79F3B7C1C22F550381008C987C14AFC46CC6F7E228687',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21.pbs',
        'pbs_sha': '9FDF31930AE2E70337FF94F31663312D5621B2A2084226C77688416026B627D4',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '219D3345750D6C035DC1F3B3F3C125E319378E51B81F9D0D6406B605AE6D4025',
        'config_filename': 'case1_v13.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '728814BECC6CD21CE72E5BFD40268B543AE1C62A32BE2BFC8CE528B38760A94E',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V21',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21_MANIFEST.json',
        'manifest_sha': '509CF633F4ECFC785F763FF0BE90AC14061EF308E260A025D49A6182689AF44B',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21.pbs',
        'pbs_sha': '47B90BF06585E347550869D1A58B58AB2C8F9C6BE06D4AEE8448EE9D1D978DBE',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '319541F0413940BC78CB99A8DBA83928EDC63793BB7D4D14F00C4CC8C5E27467',
        'config_filename': 'case4_v13.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'D156DAC6B1FB3E6512EF2929BD7368A4AAA01456177AFE720AFEF0A068B62F77',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21_MANIFEST.json',
        'manifest_sha': 'F6477ADFE401BEC1533D331A6F71877CA647F034D6A78F981F156BED03CA5504',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21.pbs',
        'pbs_sha': 'F8364D8AB1E80C0F8DE3C1D6D939AF2C1EB51BEC603245AE00EE7F6BD652F50F',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'C0D071815BA94DFD2CF5411099DD46DEC7CD654BB333453B9E5D79053C4CE3BD',
        'config_filename': 'case2_v6.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '30645A8DCD62F7BF3C306BB85071EB71F749BC9A9BFC070E50DF96EFE0D8E7B3',
        'walltime_hours': 12,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21_MQ64',
        'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21_MQ64_MANIFEST.json',
        'manifest_sha': '1A4D99085C2B83DB961796FC664FB55CE905A332DCE57116D5CEB8F2A46135AF',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21_MQ64.pbs',
        'pbs_sha': '190EA606F6E408E50CD3FCCAC3D5891F15DA221D94CE7485FCD1420EDC4AFFEE',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': 'DA8285F3A9BD7E5E5A4CD9A3299CEF3E85642F2C944BC6AA3DD707E73FFF90FF',
        'config_filename': 'case3_v6.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '08D2895054A6E9836024D348C74A67A5D5000F774C8DFD80EF95EA27C6D22F4F',
        'walltime_hours': 36,
        'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21RFD': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFD', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21rfd_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFD_MANIFEST.json',
        'manifest_sha': 'D719F3053DE49ACA8DCD9ADD6B0E1D6B7A1941795776E89BA258A05F06B29298',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFD.pbs',
        'pbs_sha': '9EF1CB6765A46EA992296F556B2F60E169D2F400485241DB19E078A248669547',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': 'B17B38B7648A876D0C57227530C5EFC3ED5AA11F30D56CADE90B455682FB738D',
        'config_filename': 'case1_v14.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'FFD9F6A7D4BB80F5C0085AB1C0AAF14FC4FC24D6D4A1F79C6BF4C327395E671E',
        'walltime_hours': 12, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21RFD': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V21RFD', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21rfd_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21RFD_MANIFEST.json',
        'manifest_sha': '2F0DE6D43768EA229934F4BE8C450E2E5BEB2969142145AD998524047A06FFBF',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21RFD.pbs',
        'pbs_sha': 'C32D52DD84726DABEA37EAB2BB1190C30C442B45D7DB559FE5EB97D0C3FCBAFC',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '94C51254D8B99262C9854332F95D355EBC10E041EECDD6500EA1D09515C015DA',
        'config_filename': 'case4_v14.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'D8950417762293C846E59CAB037B4A1EBCC8FA3A50AE588E3938A144FCBFE47B',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21RFD': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFD', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21rfd_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFD_MANIFEST.json',
        'manifest_sha': '943E0E3DBFD626DBC8B9EF3917664A8521DBC31A08C3730496C9C8335798F333',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFD.pbs',
        'pbs_sha': '2BF7280684DE6B575EDBEBE52FDF8A08AD640FB13419DDEF0E9CF741B194AC94',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '7BC73235CCE9C9F9B5672B841DFE29CE2F370007C6310B14F5EEEE998DE6DC10',
        'config_filename': 'case2_v7.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'F9A7F866CD0BD20F2B2AC58D0A1F284A0C9175EAD4ED89744D04857099787FE6',
        'walltime_hours': 12, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21RFD_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD_MQ64', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21rfd_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD_MQ64_MANIFEST.json',
        'manifest_sha': '2969D593CB4EE874E62DDA78FC48FD9B957A6512E9675CF76CF42B97631C3AF0',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD_MQ64.pbs',
        'pbs_sha': '2E4FD2AF67F8AFD10E981584B719852AB54A1F0F7A9B334E81A45AE1759AAE12',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '92CA85CAFE47471C128F92DC754467701E17F7F35E787D3BCED805A581C2BD32',
        'config_filename': 'case3_v7.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'DEF0A3559A870CD07AE1524D7EE5DC96CE1F9874573E60A9225774A006427C5B',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21RFD2_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD2_MQ64', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21rfd2_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD2_MQ64_MANIFEST.json',
        'manifest_sha': 'B46886F897875BAC38A1C372F0BEC94DA022C77DC4AF1CF96ACBF69D0823507A',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD2_MQ64.pbs',
        'pbs_sha': '1009A04945885FC97231BF2919C63C9B4CBA5ACCF73224CD44BC5595754EB20D',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '92CA85CAFE47471C128F92DC754467701E17F7F35E787D3BCED805A581C2BD32',
        'config_filename': 'case3_v7.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '17CE9932CA23B36638BA555A15CF47CFB074059A0AE70C11E118DBC7DFBB07EB',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21RFD3_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD3_MQ64', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21rfd3_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD3_MQ64_MANIFEST.json',
        'manifest_sha': 'DA8E1719BE775545E8525D7ED53FE80D1DFC28D563AA720C6884859BF66810B8',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD3_MQ64.pbs',
        'pbs_sha': '0FFBC2973AA7D9B63E745537680F4CADE7ECA1586E0911EC3C159BA8FB13717E',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '9453973F70FDA9593B31C8123A205FEB487776DFF687CD830B138C8348475B77',
        'config_filename': 'case3_v8.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'D86E2D11A7B8A3BA44DAB488F8620AFA20537B20C302D4B7A733E3C93F80DC4E',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21RFDB': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21rfdb_broad_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB_MANIFEST.json',
        'manifest_sha': '14F26A928B1AEDB8011C67D26097FDCA1AFF6C1FFD9EA1C12D0928B3388EB283',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB.pbs',
        'pbs_sha': '717823DD34CDF3803E62FB219215DC64FBD0993E5FDACC300E6C2E9E03A6ECEC',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': 'CAA7EFC4ACEA2ACCEACAB54642D4BB3C3F92480B70BE83F4BE218F379625C841',
        'config_filename': 'case1_v15.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '03D3B5CA4AF1BC95369F77DBAD5AC9FB17B59B2B479223F2EF408CD83D395476',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21RFDB_R1': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB_R1', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21rfdb_broad_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB_R1_MANIFEST.json',
        'manifest_sha': 'AAAB12A623F615914D2878C095562D6F61686A3532DC15E3762B16637412B985',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB_R1.pbs',
        'pbs_sha': '568DE8D13F3215A0A622722AC06B397ECCB920669CE08EDE1C44207E5EA54E6E',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': 'B61E3208429C20B550185E3050315ED3140FBD61DD1AF45B71DB243E4837F7DA',
        'config_filename': 'case1_v15.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '829123AB241311EB397C80C05940E19E201EBD55E17DD76DB046F8F4FD04A3B1',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21RFDB': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21rfdb_broad_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB_MANIFEST.json',
        'manifest_sha': '08E16ED8002866BE6BF413A1D984F53AF474E671D6444ABF8EEB54223E47D8C8',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB.pbs',
        'pbs_sha': '02E6637437AABC57A29767E38071E2EE28ADE3AC38846A1D7DADA64B6615FA31',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'FD6E6CD0402269C7BF469E5FDBFC9CEBF5183838658A293EDE1D6C3CB6732735',
        'config_filename': 'case2_v8.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '7ABA987402ABB03E034EA569DF6BD07D80C1E1F4772D44A21898B12730988FA8',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21RFDB_R1': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB_R1', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21rfdb_r1_broad_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB_R1_MANIFEST.json',
        'manifest_sha': '918A4879F2714A59E7CE5493CC08A662905217A61334E9858678967497B8974C',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB_R1.pbs',
        'pbs_sha': '91181FBFA67F2B8AE3085C4DF9925241C956F8CD85AB664B2D937CDF3D9795EC',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '0C6F951B5F4EFE0A8C45404A7DE97B27181DE9EEE1C3ACC891E519A35442D8E7',
        'config_filename': 'case2_v8.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '3869A27A96683434A465AC9B858086F7404D1692BCF19DD3F350A748B4732D91',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21RFDB_R2': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB_R2', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21rfdb_r2_broad_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB_R2_MANIFEST.json',
        'manifest_sha': 'ACF7607F365A3B433834065FCE12BADC34D7418E3931722213E88DDC1F51DB53',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB_R2.pbs',
        'pbs_sha': '11428D01970B83A46C779666D156E81FC08554CF4ECED3A51B8FF5C5DDE104B7',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '3A855FE9CC843422C5D84409C9B1B4BFF153F84C2F8BE4013AB956CC51B178CF',
        'config_filename': 'case2_v9.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '7A0DD5E1DE99AFD0C6DCAE6F24C4B38CC99C35CBC4E8A1DD87F3DE664ED9DF35',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21RFD4_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD4_MQ64', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21rfd4_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD4_MQ64_MANIFEST.json',
        'manifest_sha': 'D310121C7383FB32D5E963CEE1B5EF46E7102D1D6FC2490EE7F8A8CFB6853425',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD4_MQ64.pbs',
        'pbs_sha': '480905CFC7BC9505BC5FCA2F2246D903A8E2B6FE955F32EED340EFABFC9C128C',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': 'FA8D38C94B3810F956593DE45EA43293AD2B783789E61E6BC0D3C78AF7AD9603',
        'config_filename': 'case3_v8.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '046F737335698D23F46BB5EB7F175EA66E23CF4A508D255F48BEFD349A2726E9',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21RFD_R1': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V21RFD_R1', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21rfd_r1_pathahead_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21RFD_R1_MANIFEST.json',
        'manifest_sha': 'A5538A0A8E2EA10965956071441CE1061B3C538ECCB3D5C29C74B09DF869DB91',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21RFD_R1.pbs',
        'pbs_sha': 'C23E08233B6FB22724D2D6A33BECED97FB59A82FCFB6FAA3DBE86277BF5B5E5B',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '5FAF146ED2FCC07DF2412785DD610A72EAFED3B21BCF70D92CFA0B5C664DAFE7',
        'config_filename': 'case4_v15.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '0D7CC188CA659CFD7E91DB791A68CED1C94880C88000E2C5464D8EC192CC2A1F',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_MANIFEST.json',
        'manifest_sha': '1163D59BB0FD0957CED0052E64717520DE8EDE50FBA1310DC087BF63810B5C01',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0.pbs',
        'pbs_sha': '76E63A436054BCE1D45CE29E0B79E903C00853EF947C0F495D0BAAC222766CDD',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '799D4D2B57748BBA8C50E6928B3A881141BA598B0C5EB6D7E4B57C5A746A5CA7',
        'config_filename': 'case1_v16.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '8F80A324915EE58D4C63B5191A91CFF58F1CB84D9B50241D6773DF881C003895',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_MANIFEST.json',
        'manifest_sha': 'F7E87DCB5CF841FCF37A9F101963BEF734196D72192728E70166B18D2BD52F67',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0.pbs',
        'pbs_sha': 'E782BB25526F724753E8D151D56E439A9AF5BF844A3964CC5974219572DBD1B4',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'BDE0A37B3014051B494F5C481FD609A0987415C65F5AC71083982057597013D4',
        'config_filename': 'case2_v10.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '46EE488E419658844AE2F672C0B51D4993D020284909F73ED2E60D8E7ED0D8D1',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC4L0_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_MQ64', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21disc4l0_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_MQ64_MANIFEST.json',
        'manifest_sha': '34503B63F93F2DB6C0704653292180967ED73D4DB5BBE107032280D34A332917',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_MQ64.pbs',
        'pbs_sha': '641E3BA34A1514CE1B2E5A48CECF1A175C2060EEF1ECB2BFDE83C3186D1D732B',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': 'D0581BAE34E37C144119764C19207A88975117EFC7510EA34511EAFDC66AF8F7',
        'config_filename': 'case3_v9.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'A33FB2298128EFA301768CB51658672969A108A09B4E47C9A4468963BCC93997',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_annuli_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_MANIFEST.json',
        'manifest_sha': '4AC9902460D14AF96AB82B35BD69D44DCE5A52B3CD4AE69165724FAD41E51EDC',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0.pbs',
        'pbs_sha': '822FC8A08E94C62BCB9D83AA35779E996D52C624D664F7C16A405550663C491D',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '2EF3F473B9B248C9B2963B697F7D7D59ED7F95BC48E72D854D7F6A688B68B6C0',
        'config_filename': 'case4_v16.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '9EC760CEB90A22BFBA2867469BD82BF389DC74B014607AEBE94445BBF4B56FCA',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R1': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R1', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R1_MANIFEST.json',
        'manifest_sha': '262E3B32C5CFEA95C1E9DB26958FB63D6CB0095D3305A8B9D7798764B71C7142',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R1.pbs',
        'pbs_sha': 'B4D95A2A681C291723DE69962E02D125A124854D5B2B0A70CEC7D8F1D8A937AC',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '26D253F7ECE03456233181CF0FF7E3A035761DAA02F1D34D1FF71693AEE649EB',
        'config_filename': 'case2_v11.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'F5AE3323F78554D0F39935DD8B24DC4BB3F1902087DA9B76E84FBBCB374A6820',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R1_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R1_MQ64', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21disc4l0_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R1_MQ64_MANIFEST.json',
        'manifest_sha': '8EB8060F0A85F0AFC3742B321C2B3ACED5C9F4E93B9D6CB1812C5521D2798D4F',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R1_MQ64.pbs',
        'pbs_sha': '9E5CB3F03481EC07406DE79F6DDDF9D15BF38A16507731673C6FC05BEC61061F',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '79148897257B6B8DE0ABEA5742CBB5EB4C541C4F34416773191E695E0D4ADE7A',
        'config_filename': 'case3_v10.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '0549AD046423A9E78B7513ED7E47135961D24632BFE47F4758F673BFBE9FE1D9',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R1': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R1', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_annuli_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R1_MANIFEST.json',
        'manifest_sha': '22847275E7945CD5F6FF5DDE2D6237E1F09CB0BDD4BD6C897912F9C23AEDF093',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R1.pbs',
        'pbs_sha': 'C60BEBE094190BF31B7ADE950B5061AB3F0F0623A3A5C784F87B8050A8022407',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '4461A6052A1804319C3D7DA1D41EB765779C43F7CC61D3E1F3E088DB5D67A29E',
        'config_filename': 'case4_v17.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '9CDA80806EB5382E5032755724BE41926F448EA303289BAF7CD3BDF9EBE11636',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R2': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R2', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R2_MANIFEST.json',
        'manifest_sha': '41A7F14300BE7CDF69563B74BC63FE1D2AB978752C44D08445A6FA5738E29B03',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R2.pbs',
        'pbs_sha': 'AD97206175EFB22953C7D63E4E6D4E47110E275B8D332D0BF7E291A96F7A6E19',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'B4822E0DDCA4FC3A3B45B3FCEE0AF9AA5EBD5F57EECF5422463DA336FA3BD8A4',
        'config_filename': 'case2_v11.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '697B3D8DC65E37D2A1720800E425A331E03708548EF6FDF3F16FB18368ADB54D',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R2_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R2_MQ64', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21disc4l0_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R2_MQ64_MANIFEST.json',
        'manifest_sha': '60EE4CCF105660E187850E4557BADE9973A93A9F46D2D5F5FF7647B6723A73B5',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R2_MQ64.pbs',
        'pbs_sha': '8046A62628C2EE950BAFEC070E0BE71BDB9F7E9984B4501C8DB8E85027E54496',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '36CAAC5F9DAA117A98D11EB69CB1B307C9C833D646EA8A740CECD1E4EC34D683',
        'config_filename': 'case3_v11.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'F2450387E6251FE3D37774C5DE7B083609069299765F7B0901E62A2F4EF69AA3',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R4_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R4_MQ64', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21disc4l0_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R4_MQ64_MANIFEST.json',
        'manifest_sha': 'F036BD81FAE9FA2DE513F98F3574F595637A4B890B1CA274C534061CD7D158E3',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R4_MQ64.pbs',
        'pbs_sha': '843A033F28290B309645A450FD13004E92288CE1E9A70423C0E623E354BFDCD3',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': 'E7A6CC35267A02910075B90B0124333204E2607252E2239BDF9DE64BB6829778',
        'config_filename': 'case3_v13.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'F70505F9801D0601061E86B0972349BCEC059267E02CA92642E774585795632A',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R3_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R3_MQ64', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21disc4l0_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R3_MQ64_MANIFEST.json',
        'manifest_sha': '50A131DC6F14FCACBA9087A38128BE4FBA3C14B0CA8F839CE68F74A36DDCBF7C',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R3_MQ64.pbs',
        'pbs_sha': '4D96D30C2856658004D63C73FAD27B8A3C48B6BA4A59F3D560B28C5EABC08659',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '8CFBBEAD2D1D8371C2D4CB180E816BD085B0E563A111088B0156CECA8D19F6DA',
        'config_filename': 'case3_v12.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '5C6BF2D7A802311EF7A619DD0A2FAADD4A3ADA377B213569CAA0D0054B11263E',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R2': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R2', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_annuli_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R2_MANIFEST.json',
        'manifest_sha': 'AD324E918A2B126E3187F06121EBF49D638BEA33FF3A86C1306D0DA9159EB31B',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R2.pbs',
        'pbs_sha': '7A33D415FA9904904239EE4F62734BEBE62708BC105223A95347571461D3AA11',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': 'A578EBA52A6C0D4399F471BE8BECBE97EAD9BBAF6DD1A93DF374B91A0306488B',
        'config_filename': 'case4_v18.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '5732BC69E319CA3260A2F0456E84847F363E8D675DB55025E0EB8C23139C42EF',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R3': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R3', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_annuli_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R3_MANIFEST.json',
        'manifest_sha': '4A34815B759DE83DB4822A5E0E8798EF85DAF335FF2D143F91963305D423E382',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R3.pbs',
        'pbs_sha': '84139B5652F28078811CD4EA2C7489CE9832C51FAB191BD819C2E5D213BE1475',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '8DA43AAD29B30B75A768408C322A4C297114BA0F7876FCCAF4095114A69BCCBF',
        'config_filename': 'case4_v19.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '9FF09BCBBC1898489B8093D00A3F67E934E63B0C19DA9509261935B6372C06EE',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R4': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R4', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_annuli_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R4_MANIFEST.json',
        'manifest_sha': '1DA68EC709F696978852ABB2775E8E0BD76BEE9527C75944FFDC3B1A097925B9',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R4.pbs',
        'pbs_sha': '4BEA81626F9B422FC00269022F72FFB34476FA72C939AA29CF9D26866CC36A26',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '3830CC61E41963C380C8E85388F4E16314857F356382905599E927C62AD00D9D',
        'config_filename': 'case4_v19.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '1F4EB535EC06663BB208B75B735BA7650B422FA12C1C800DF7858C3544DA8945',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R6': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R6', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R6_MANIFEST.json',
        'manifest_sha': '8FD72B85FE03BC129831E31D652FC46E85EA33024162B7A5AC5FB8851BCD76B2',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R6.pbs',
        'pbs_sha': 'AAD48C74D75D7B40235E72090A0AF5FB2F80A94C591517D0F39E0C61C8043720',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'CFE8E35FAD6C2FEB0A4C0B2E9CC496DE205A24CA9D2FB30D04DCFC9C27011018',
        'config_filename': 'case2_v15.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '0BE1401DFB26B1110CD4D5E077F5ED352C4FEF98B12E2C8B5C9CEA6BD6E094FD',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R7': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R7', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R7_MANIFEST.json',
        'manifest_sha': 'EA196822436A583F7FBA3540381EE9BECD6F7DB8A5BCD01E828FD7F2789D5DF6',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R7.pbs',
        'pbs_sha': '36D0FEBC3A8718875C2D5FBF7B1DAEAAF1EFBEC8A3792D1C0035688D70048116',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'BE26B1741760B84767D3B04E1F86A53178E7812F409120DB43E860F3FC592E70',
        'config_filename': 'case2_v16.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '97F151B6CD2EBC2CBAC0F02F595043E364CA13EB0B4B4F5F126F03405FDC0F48',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R8': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R8', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R8_MANIFEST.json',
        'manifest_sha': 'B45B9C6D2BFA9F2649CA9AA27B66C8C62388BD5FF1958FDB6A923ADE26AD5157',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R8.pbs',
        'pbs_sha': '4883899C74835D2E2785D8D770853493F87C4111D9740FD5CA9D9E9A9FF18AC0',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'C0DF6D6DBF72C7F01EAD96AFBF90B7EE2FE19145B08AF511BC1BDA953AFE8D77',
        'config_filename': 'case2_v17.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '094D061B30F4CC9EDBE5299A1F2F51E892DC2D0B5D3EB5390C57E70F244BD846',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R9': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R9', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R9_MANIFEST.json',
        'manifest_sha': '4B4BA37344B9E5D3AF5A5BC86D69F01427CD76EFA6AEDC9A5FED300ADB33CD27',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R9.pbs',
        'pbs_sha': '7AD173DC91ED26DA7D01801A1707B33A63BB126335470C2C71291FFDEC5E5590',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '5429F3906E565375E2AD10DD4EBB0AAFAF15C8FE133A0A41B256D643F0C3BFA0',
        'config_filename': 'case2_v18.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '84BD87CAC8DF819459148F2069439DB3FEC2107F4BC0C46E19BB8C8CF50F9271',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC4L0_PEAKA': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_PEAKA_MQ64', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc4l0_peaka_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_PEAKA_MQ64_MANIFEST.json',
        'manifest_sha': 'D0D558D22848F263C94883EBE404167372FCAFAF7A270D7D0D2B232C68388671',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_PEAKA_MQ64.pbs',
        'pbs_sha': 'EE2D426BF2BF30ED08EDD73855B44F00D335510ECEBB7DBAC3471F51A50A90F9',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '4A448CD5D3065179DCC98AE061A9519A42630A3A0F21390BE2CE2F4CDBC9F420',
        'config_filename': 'case3_v15.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'A6F728127C0158048F6108FCE8CF1AD8E27C60CE7F3EB74A44A81EF100BEC958',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_MQ64', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_MQ64_MANIFEST.json',
        'manifest_sha': '6CFA203A0F28427AEA6153FFCCDE1A6A85A94C93D96CA219C897930B900AA541',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_MQ64.pbs',
        'pbs_sha': '2E3376CD17766244F2DDB86062BF931107626A1DE8EE216D31F41F751E6BB7A4',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '68789FB42EEE741952F0596494D4CAC2F62BCB59492E22BE112BC28374492A65',
        'config_filename': 'case3_v16.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'F4DE0FAC06D6CB80356827060E03FFD92D4DF2C6C283F9EDEC37D8C81E5E134F',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_MANIFEST.json',
        'manifest_sha': '8C116F5E3F555D007A5072C989F9D3C69160737DFE96DE46FAF569718F1B93DC',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64.pbs',
        'pbs_sha': '8439E8CD529068E76A2A4199995CB48782F2F7208BC8639A86727DAE6277E661',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': 'FF05108CFB8E7D0247F78CA459BC18DD9D91BAA27F36C627BD8E861EB1C02D1A',
        'config_filename': 'case3_v17.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'F8F2FAA00571292030C284DF10F72E7C7539629C81E7279A73EA7CED6DA4E3C1',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R2': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R2', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R2_MANIFEST.json',
        'manifest_sha': '7DC1FF249BD1484242196251445B5C7BF106727D8A910F45A99FF53DA23CB5D8',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R2.pbs',
        'pbs_sha': 'DE35419A9E61B26639F255CCDA561CB145EBFF7C4FF6A35AE85A8391D68E70F6',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '48C9E1121658AF5C483F89771E0A3CFB3257172611088D4D23FE66B886949552',
        'config_filename': 'case3_v17.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '5B1F0E7C00E05C3E78E6D33426A90B30E6ABE5D123482DE21462F6C32016F080',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R5_MQ64': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R5_MQ64', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v21disc4l0_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R5_MQ64_MANIFEST.json',
        'manifest_sha': 'BC3D70DA53A96C219A3963DCA94A13609F6D419E74C383876B9422A6153A798F',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R5_MQ64.pbs',
        'pbs_sha': '9910BEEEC5AEBC20ECCE78A1AAF950ADEEC1FAB7EE812ED1C1D9DA387B5CF5E1',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '3E7281C7E798EFB7DBF5D9A81C7AD0C8869384DC44FD9FCAE2C3B7CB912F22E2',
        'config_filename': 'case3_v14.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '3B801F1E05CE41748C539C28535E5136F16A8FD0DC081B3ABBB77F2332AFDF35',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_TAIL': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_TAIL', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_TAIL_MANIFEST.json',
        'manifest_sha': '22AB74B0225962AC5FB4A5A248C48F50F1E935C1063ADF26026F64776F216926',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_TAIL.pbs',
        'pbs_sha': 'C73C653A14C70BD0FCFF2F4C1F0C44C6B801AC3CF789C27183091472AE2F281B',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '920AE7C7FDD7811AD83AFB095AC31EC06D68129C7287AF86F61F69D04177F635',
        'config_filename': 'case1_v17.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '9DA8ADE0985E106CA216DB6A150D4D407F905644BEF697276832E2813DACAC79',
        'walltime_hours': 12, 'memory_gb': 16, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_DIAG2_GUARD': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2_GUARD', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2_GUARD_MANIFEST.json',
        'manifest_sha': 'B202485747CDD04F1BC1D4D38B5109B6409F14BBC06C814937E0A7C2F22ABC9B',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2_GUARD.pbs',
        'pbs_sha': '726699A8F9C698E9F2A68C740921FBF05306FC2EC560DE92B9A54F0CD0592F73',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '55BE82380BC9BF7B8604D6CB4F66B7C0D26781343243227103EAD21D857F7366',
        'config_filename': 'case1_v20.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'CFB80E118963C11EDB6E4E06CBA37F64FA4C9EB82A9F39F91D3F6FF5737D84C1',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_GUARDFIX': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_MANIFEST.json',
        'manifest_sha': 'A8FD383132486EEE11F6F491B580E3AA61F2646F1EFEA2535048F9D7E17FBAFE',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX.pbs',
        'pbs_sha': 'C648BA8EC6A216D8C8346EFB48354F3F408ED8F8D0139F14861B3CD54EA77838',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '9DD3F6F4FFF3478FF17D77147849F320D01129437D9DDCA284918E7BC13E9151',
        'config_filename': 'case1_v21.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '1D9D79C4BB13B468DF7CA58D4B22EC32EFC932A36E0518997F1FFA51EAB5B700',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_DIAG2': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2_MANIFEST.json',
        'manifest_sha': 'DDD2FD175C8B5C663D210F9912B4CBD31DFF2C584936ECAD665418A1E4B5C910',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DIAG2.pbs',
        'pbs_sha': '651FA6FF4A118E43F7B200B59EC9356FA5363CA723CB9D98B19CFE1CDE226629',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': 'BACD3E61A726DAA8BC60C1E9CA406B6F1B4DE17DEF0408C1A314B91360A10C39',
        'config_filename': 'case1_v19.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '363F640C0A45A6A5AFEBBD5830C69288CEEBF55EA089FC74A1F461B3EC3B5A7F',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_POSTPEAK': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_POSTPEAK', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_POSTPEAK_MANIFEST.json',
        'manifest_sha': '3DE38FC5054D4B11350BEE1E86A5A7AD15A89DB7AB374B8551CD5FE18BD34618',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_POSTPEAK.pbs',
        'pbs_sha': '696D884BC700A90DC6A268791BDD7350637DFCA4B2E79F66D3C957E50D09E817',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '0BF9B5AB1EE6EC625E5675DA1EC37F67E1F877D700DAB09E30BD1CC1A12999F3',
        'config_filename': 'case1_v18.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'F32D1BEFAFBEBC4A6C214F0CCC883E21924AE81B3DDCC9F380B86B3C5101CBC5',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R14_TAIL': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14_TAIL', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r14_tail_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14_TAIL_MANIFEST.json',
        'manifest_sha': '2DC132BA3794FF33CD065C50525BA5D1E470E0235168A3788EC40588C03FFB6C',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14_TAIL.pbs',
        'pbs_sha': '238572862BD18EAC7CAF7A078535BD434D02D565B5D66395304F5319352E53C3',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'D6F5ABA759661D4F1C2FD4C35F9A1BC3CCCA11A7C8464AF59518D475999972D7',
        'config_filename': 'case2_v25.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'E1B2874878B7C21C9455B8BDDCD2137DDE3A8756DC64E022A322C9C462E3E76F',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R5_TAIL': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R5_TAIL', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_annuli_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R5_TAIL_MANIFEST.json',
        'manifest_sha': '72D1E390EF8DABB3E6BAC184488C9BA09EEA21118DEA2EBAEAD05DD8A611DBDF',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R5_TAIL.pbs',
        'pbs_sha': '686839CBD08059BFC68D36328E6DE81EF4FD33D049CB0C6D9F3EE2212CF077ED',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '21920DC717477AF76F80BEB723F348AE4D277A03C04A647A2F0DCCF6F774231C',
        'config_filename': 'case4_v20.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '1F879F587C04BA7C19BD73BFD4D5605717975160186FA95ABE4817CE89EB1A6C',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_GUARDFIX': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_guardfix_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_MANIFEST.json',
        'manifest_sha': '7B246DBEC626DC88D749BF47AFAD83591D92F49496077E815EC8C3207CCE65D7',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX.pbs',
        'pbs_sha': '8BF2E0B13E9A4953E5B2F1C6155F409BDF4CA11D03C2C9EBB62E265841CD1472',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': 'FEC5F68C2A009BD712CF55309ECB4C4311AAC75B8BA606C52B56333DE662F242',
        'config_filename': 'case4_v21.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '42FD3A5655E05B11BD4FB05C1333ED1EDEF8391532AEDFB3639A0C910CE2293A',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2D030_PBEP_C26_R4': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PBEP_C26_R4', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PBEP_C26_R4_MANIFEST.json', 'manifest_sha': 'C0A21AD727BAA7F18A43E5D0CF93609423AAC0526CB877D81BBFE2200CC76E97',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PBEP_C26_R4.pbs', 'pbs_sha': '36B284C8512BD13967FA592CBFE36B931D0DCC81857DDAE1041108B9D052F982',
        'bundle_filename': 'AUTODRV_C3_PBEP_C26_R4_BUNDLE.tar.gz', 'bundle_sha': '0778324C3A77BE3C9AFF5C241342BBF760AB2563D8A5B6051BA973226E39B342',
        'config_filename': 'case3_consolidated_v2_d030_pb_epoch_c26.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': '832E88AEBD06B8F43B7D17A0357DB6968EE08AD2777689CD35C4C1703AEC3880',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2D030_PBC_C4_R3': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PBC_C4_R3', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PBC_C4_R3_MANIFEST.json', 'manifest_sha': 'B49F8B468DE62B53A6203A38DD9A2A7F5F51B11669E4EE197D4D5C1506742EEE',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PBC_C4_R3.pbs', 'pbs_sha': '81BE822EAF549C3E20EDA110628F9F375F816F3086D974EF9A13A34BD50915D4',
        'bundle_filename': 'AUTODRV_C3_PB_CONV_C4_R3_BUNDLE.tar.gz', 'bundle_sha': '95836628B417B34CF4289EE492666D7078EA6D7B7D1AECB1AA42B4099601B99B',
        'config_filename': 'case3_consolidated_v2_d030_pb_conv_c4.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': 'B1AC157836F360229562BA15628076D4617E685CDAFF8C15B0E51737CC433713',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2D030_PB_C4_R2': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PB_C4_R2', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PB_C4_R2_MANIFEST.json', 'manifest_sha': 'DCDD827B0630EF44DEFD321CB566A268C1E15D0143866D0445187DB205EF1989',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PB_C4_R2.pbs', 'pbs_sha': '1423FB528150AE256672EDD09B6DECD8BB6B11ADE60C190A8DB947D23FA667FB',
        'bundle_filename': 'AUTODRV_C3_PB_C4_R2_BUNDLE.tar.gz', 'bundle_sha': '2F3AAAC62526D7CCAD83A4F06503CF48ECE0B6ADC565AB8D44B01D763E3C5745',
        'config_filename': 'case3_consolidated_v2_d030_pb_migrated_c4.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': 'B4331EB9FAAD778A09BF6DCF0ED40EF5068ADB11F1341D53426315903E5DB36C',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2D030_PB_R10': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PB_R10', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PB_R10_MANIFEST.json', 'manifest_sha': '7950474DA8F699B6C23660C70EDE8602C8C1CA7194537F06C0879857C4A17670',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PB_R10.pbs', 'pbs_sha': '362F986DD6AA7ADCDE02C963CD93281045D2A768640C3919E2553A0A6E33E9E6',
        'bundle_filename': 'AUTODRV_C3_PB_R10_BUNDLE.tar.gz', 'bundle_sha': 'D557A5291745E76415162152B94F72FB7FE5838E0EBAF3B5C5078290F4BF3236',
        'config_filename': 'case3_consolidated_v2_d030_pb_v25.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': 'EB191A54A170A25BF1E9B1AE7C1CF7A4A8C1F227E4EAB408C15EBB8F7C3F00B6',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2D030_FRESH_R1': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_FRESH_R1', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_FRESH_R1_MANIFEST.json', 'manifest_sha': '08F25A243BB7DC0FE2F6AEA2016529C3C79F1A6AC64D29B49D98E739FD57D090',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_FRESH_R1.pbs', 'pbs_sha': '2B5591DEC834EE6242EDC9E7F8D6A588A4A96B72E239B99AA259385F8ABCE317',
        'bundle_filename': 'AUTODRV_C3_FRESH_R1_BUNDLE.tar.gz', 'bundle_sha': 'F465D56A7FA22ABBCFC736320F2FA28AE449FD59E46E8B022B797B76B9F97D1C',
        'config_filename': 'case3_consolidated_v2_d030_fresh_r1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': '60D165131CEE7DDF3E3186484A11DC03A858900BAAC6B17B24677BAA1CAA577E',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R9': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R9', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R9_MANIFEST.json', 'manifest_sha': '80F30F74CAEF75E5B3B93435BB15A30B6DD76F9DB6E1F4F57CCF2D8BD97399F7',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R9.pbs', 'pbs_sha': 'AE5B6811195BF94F8759B811DC39F347F5F2CDBF4B1FCCB4C69AE3BB9B4C57D7',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz', 'bundle_sha': '00261C5CEBEB3BDCEA59CE9CB57BC842C6C62B9EB0BFAB07A1248EDBC3BD014A',
        'config_filename': 'case3_consolidated_v2_d030_v24.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': '27C1844D3243269395963C8E729496A1CA2EDB818F0876502EB868767889CEEB',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R8': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R8', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R8_MANIFEST.json',
        'manifest_sha': '085EC993CC86DA542A85084C1E4CCF9394B90316C33B4AD7701ED9D88116CFD8',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R8.pbs',
        'pbs_sha': 'A82C7B8966AE9EE45449A3C6DE1A1EAF9D21ED91A1B56FEDCF0538B5E881B049',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': 'A9B1B30F9E014C213393827736B6B03479CF0A9A50414406CA9C998537BA9326',
        'config_filename': 'case3_consolidated_v23.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '7F1F51CC4F43AF4C3CE5D4C6DC042ADACFB5BA25BEBC65A7E947F530700E1048',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R7': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R7', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_r7_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R7_MANIFEST.json',
        'manifest_sha': '1BA68878E15743D4AAB989806345B1B877CAF99975B0A240E911FF54107F450F',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R7.pbs',
        'pbs_sha': '5F30A3BAE164E0D853E1DB530C25FF9C22EC197DF9F211FAEF3E0AE9C0F48D58',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '609ADFA85C3BE82E4C002054E0BB231FC40B7C793876CE947A15F4945D77FF3B',
        'config_filename': 'case3_v22.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'D2B8651F1130D5A26B3C4CD7D049954863AB1200FC724BA2B935B0C2B9DB8988',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R6': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R6', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R6_MANIFEST.json',
        'manifest_sha': '6F013EFC2B64D5CF52F617911D8029CDEB777713F0F7ECE2951B5D7A7DA9ED49',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R6.pbs',
        'pbs_sha': 'A77B35FB3EC51D1049FD97C72AE42F544435A0998AF4F1383EDA719A0D99C831',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '13118E6621465E284345D6BD3DA0F24007C03A19768EA616F116E4C67B259F11',
        'config_filename': 'case3_v21.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'F30CE5B51C82414F9B4BF12130AA053C3F8EC7B16485EEACA913D1D2682486D6',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R5': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R5', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R5_MANIFEST.json',
        'manifest_sha': '06D70A8A72B0AC9F4728440A1C77DE6D577151A28BAC82048597F762A29EEF6C',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R5.pbs',
        'pbs_sha': 'C15F02ACA87E69CECEDF6EECE65FAA3D9862FAF84095A242D323B8F1AC6207B6',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '93E15674818CF6E3EE9724624CC8CBF87499B9B62D352859A197C3B17E588039',
        'config_filename': 'case3_v20.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'F5BC785885E86E2A66E765E22A12389D789B5651C789A153BC9267E21C120263',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R4': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R4', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R4_MANIFEST.json',
        'manifest_sha': 'E12234435D4528B5ECDEAB9928552D835FEEBBC39F02615F3668309529E4A863',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R4.pbs',
        'pbs_sha': '294CF7FBE3BEA108CB7850FEB57C5E22124CFE4B4EEA69BF237D632BEA4B7B7C',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '72778DB8EEF4AAEB0DD89810E55779B77336EE5B1B77305853C39F5E4D91D486',
        'config_filename': 'case3_v19.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '7D92FF2B720718134A49310FC1EFCC0BE4FBD3CE9A34039B5AD3C08AB2D12677',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V21DISC6L0_PEAKB_FIX_LQ64_R3': {
        'job': 'PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R3', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R3_MANIFEST.json',
        'manifest_sha': 'D75E0A4B5FFDF4529A92F8081F7D312A1A25ED6B8A9EF23C6C2983CB394767BA',
        'pbs': 'submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R3.pbs',
        'pbs_sha': 'DD5FE0FBCAFF29BB6AC8453A3FF8CF12CD530954A239B4442F7FD4689F19FECA',
        'bundle_filename': 'AUTODRV_C3_BUNDLE.tar.gz',
        'bundle_sha': '2AE8B56D6F5513F6CDBC656CB15BF3F199780273E04B6957A957DFF74D78A86A',
        'config_filename': 'case3_v18.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '59AEEB0F3F3776D665DADC117883B16A1964D24E9A07CB01766851F9CF90A848',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_GUARDFIX_R5': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R5', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_guardfix_r4_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R5_MANIFEST.json',
        'manifest_sha': 'BF7F47CD8CBF8C0F8CA4C8033C6FAEBA5410EC224E0FC0A29D17F9D20A0DA1D5',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R5.pbs',
        'pbs_sha': 'E0E9839183951CE81CF097B317778863D65874D7822C659D4DCB82A4800A084E',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '89BCBEA837D915E92D866A0BC8901F70C45CEF6F9D7141B5AE367E8526278416',
        'config_filename': 'case4_consolidated_v24.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'DB41F31C77536AA6F44BA4CD8CD2D3CAB738741F9F0C86B8BBC9B7C5EBE5E5DD',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_GUARDFIX_R4': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R4', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_guardfix_r4_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R4_MANIFEST.json',
        'manifest_sha': 'ECD14274C2714A1097A8F1B19C17C8BA8241C52F75562353ECEA9B060A775C17',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R4.pbs',
        'pbs_sha': 'F5B80781C76F087C3613FCF74ACC9A13A1F3EEFC93D4AAFA48882700C6394CE2',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '2D028F0EF39C3576D957A2B0055355EBBB4F520E428262C64FE82CD3410638D7',
        'config_filename': 'case4_v23.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '72B2E0F7090C3F319DE50F3FF591EB2B3790B796AD892A095313D3BA03322540',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_GUARDFIX_R3': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R3', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_guardfix_r3_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R3_MANIFEST.json',
        'manifest_sha': 'FE0DC7F5C0B8508625AD67B017EE09B9453995337DDCA271ADF557100F457832',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R3.pbs',
        'pbs_sha': '6252DD57607D2549A97053A38A8F95EB59A87F18536F42D441C953187371C174',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': '10F59EFF59CF19368911B92A5A7F6362A0E1C66134C38BC6B6CB9A27A69EACAB',
        'config_filename': 'case4_v22.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '784D27A514EA7631402B07B1120016B4EFAB777A9C9D981E73B684BBC69E5599',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V21DISC4L0_GUARDFIX_R2': {
        'job': 'PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v21disc4l0_guardfix_r2_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2_MANIFEST.json',
        'manifest_sha': 'F0A3028A8586EDD3E95C3DB47AE35CA9EE1342AA89643557812BB576415E8AFC',
        'pbs': 'submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2.pbs',
        'pbs_sha': '3D118DCFE90ADE74521E98E7E8AE71173F251A6627A0FD74365143678DCEB554',
        'bundle_filename': 'AUTODRV_C4_BUNDLE.tar.gz',
        'bundle_sha': 'CC3A638D40E04605FF6B5DC2F1B276FC3F46DBFD56B913D92AC4524CC40248CE',
        'config_filename': 'case4_v22.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '4E56249C851E9CB0C313915C66A42C3311F603B597A91A95ECF56CAC3CB70B9F',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V2D030_PB_C7_R2': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_PB_C7_R2', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v2d030_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_PB_C7_R2_MANIFEST.json', 'manifest_sha': '05C852A9B186A0D9B07EBD13B4E5B825D3588E5365625A2A34F946C642F73F8E',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_PB_C7_R2.pbs', 'pbs_sha': '271179797B2972CEEDCDBC9886FA5346DB552EB9574E0228B7C725309F057633',
        'bundle_filename': 'AUTODRV_C2_PB_C7_R2_BUNDLE.tar.gz', 'bundle_sha': '7E3166B8D5E65F7D3BDBBF43EECDB58B46A6CC1D47D33C33613DE53E96B53746',
        'config_filename': 'case2_consolidated_v2_d030_pb_migrated_c7.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': '5FBA20CDB4D906DE691D9EDE1E276445E2821F8B7BB3AA0890B888CB63DB3C17',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V2D030_PB_R10': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_PB_R10', 'job_kind': 'SOLVE', 'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_r5_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_PB_R10_MANIFEST.json', 'manifest_sha': '2003B1FEF7ADB58568BB7D48E966620DA6DB12F75A0ED83F4B1B0EE18CD81E9A',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_PB_R10.pbs', 'pbs_sha': 'E0399922D37EF2A8D4D75F5DE6367B65593BFC9E5B4969BF57CDF48443389903',
        'bundle_filename': 'AUTODRV_C2_PB_R10_BUNDLE.tar.gz', 'bundle_sha': '96E29C7202935FC822EED7C97DDBCEF427FC3F743D1CE36907467476D6D145B2',
        'config_filename': 'case2_consolidated_v2_d030_pb_v34.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': 'AD5C49866B2E3ECF8FFA66C48BB0470D5E42AC927394728DB831DF26EE205549',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V2D030_FRESH_R1': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_FRESH_R1', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v2d030_fresh_r1_lq64_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_FRESH_R1_MANIFEST.json', 'manifest_sha': '7FF1032ADAE7F8DA85CC498E3516559D6286E905D6E3C1B7398331AA2C341177',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_FRESH_R1.pbs', 'pbs_sha': '4E5C142CA3F583C2C6440CE620D033732933503F253734D572617BE0B345584A',
        'bundle_filename': 'AUTODRV_C2_FRESH_R1_BUNDLE.tar.gz', 'bundle_sha': '36293FD0F908529BE71BF0063C14896EAECEFE87ED49478AA84C1C5D1D95FBAC',
        'config_filename': 'case2_consolidated_v2_d030_fresh_r1.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': '7C79DF38D7401A8FA83D97B577AAB6C674C73AC84E4B17671F873DCD2DB8CBE9',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX_R9': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R9', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_r5_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R9_MANIFEST.json', 'manifest_sha': '4EA1AF02083C9ADED4850D129F913737A80291FD4D9EC83BA0C52196B2109FF4',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R9.pbs', 'pbs_sha': '8795D7DE4F30A8D19414803E1E8DF971CD4E3066359A4F4333CEB4F73E170F51',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz', 'bundle_sha': '3534852B4BF39DDBE7ADB9A3D8E636DE20C85ADFF9BD94FA26441DF73E75D7FE',
        'config_filename': 'case2_consolidated_v2_d030_v33.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11', 'command_sha': 'D3E691166527526B5F41C7B580D5570C6BF613B13DBF9885D068B341FEB3F98F',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX_R8': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R8', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_r5_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R8_MANIFEST.json', 'manifest_sha': '65F7EED15874E9A968EB79A17E0D0F92F607B82E3824BFEC6E5C9FE3D275F3C2',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R8.pbs', 'pbs_sha': '270D3D2D8860D969487ED6026828727A9E7FF8402A56B6ACE193DD4C1FA4B21D',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz', 'bundle_sha': 'B7B15DAA29CDF39584AB691963A114AD1BD04FB36E8391FEE155CB7D7FA7CC48',
        'config_filename': 'case2_consolidated_v32.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'E990DF9EFE4800BCFD881B17DD1A217CB96EBAD4AFEE074A1BD6A543C5C17754',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX_R7': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R7', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_r5_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R7_MANIFEST.json',
        'manifest_sha': '58410D55E7F8F75390EFAEB56D79B3A5D171996D1AA6313C6C8F765726B15B88',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R7.pbs',
        'pbs_sha': '74F5A43C3DAD4B2F1FDA8117F18C8466A3931666654B9EECC546B471BED3FD4B',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'CFD85D78B807C4EB168C0638F608AF9A18C79B59825F7F9C5C7EC10B4583F1D6',
        'config_filename': 'case2_consolidated_v32.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '57432A4A6E092FCAFDD671224F82342FCC5002EF5ECA60773AE77C8EE6404F9C',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX_R6': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R6', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_r5_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R6_MANIFEST.json',
        'manifest_sha': '0CADC98507F2BC00FF9FE0FDF0979201058C7018B7EAEEB544D192D80573F5BB',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R6.pbs',
        'pbs_sha': 'A14DBD2898A61819EC3A82DF1E448DCA57A6287CBF281EDFDA2D4823D7739EDA',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '9459AB88B5631F85E9678FB8DB854B30AD0BA31632F76A1BE730E28D5DA1AFB9',
        'config_filename': 'case2_v31.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '837C2C2166E7CD9FFFAB0BC1409A39E3F4C68449589CAF929140FABD463241F9',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX_R5': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R5', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_r5_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R5_MANIFEST.json',
        'manifest_sha': '0554A4FE389699ECAE6B60B931FDD8EEF70C76393541AB53A9B9EB69B4E1D398',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R5.pbs',
        'pbs_sha': 'CC4549D7E13222E244F4244CF08A90329FC798971A0E40DE58096FAC695FD8FA',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '907691936423CEC522294B54914EED08D2B8E8C09F7BF899CD8CE8D9CD3740DB',
        'config_filename': 'case2_v30.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '5172D888CDF0B536EFDC9787902F10F8E9210F97C3125BFE1835E3C9E5F7C98C',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX_R4': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R4', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R4_MANIFEST.json',
        'manifest_sha': '531FD61C33415036E3FB19F5C4144474847E7FD9BB1C4073D04063A8A4AA5C39',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R4.pbs',
        'pbs_sha': '8A82BAC19DA12F73BBDD1591C9A52EDAD6402B99735E5B808A46C5DC3CFD727E',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'BBF77C763E83DD9D6B4BC93EE2E82411B0C8E564BDF378B89F0F3B5780BAF9B1',
        'config_filename': 'case2_v29.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '217067170E7B156826B2A6BC403B0071AC8C2BD6D1027F9BB1BC80A132ABFDFB',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX_R3': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R3', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R3_MANIFEST.json',
        'manifest_sha': 'C27C42AF4CEA6F8F71D54EBA2247215ECD02EFDA1DC060ECB7791702DE412CEB',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R3.pbs',
        'pbs_sha': '3749D202C520E0E8C4AAA15AC3E0DA64D294CB55EC69DC83A25B07D62F127F19',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '930C1F1E6B9A4BDCCEF5D8E26A12E4668C14FFF637A0A85C3EA67E1BC7108883',
        'config_filename': 'case2_v28.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '03229C17C6C695D77FF5831C04924C84B474B55BF2E4D2774E3A2C128CFAF39E',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX_R2': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R2', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R2_MANIFEST.json',
        'manifest_sha': 'D318DCA0387B4DCB2936BE9BC1B5A5C7D1DDE8224FF49A1CEA6822AF0F8E2403',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R2.pbs',
        'pbs_sha': '277570D2DD432B8053B2600779E47EA3D2C4DF2C8236FC3F0011BC96184A0FC2',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '779B1109EB6EFDEB2A002F8412BA79343C8772DA4F39818C2DD745A5D21C97BE',
        'config_filename': 'case2_v27.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '1D2C829C4155E67FC61C9586A9E362C1615A3E980A97712E9C5753DD29505295',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_DOCSNAP_R3': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DOCSNAP_R3', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DOCSNAP_R3_MANIFEST.json',
        'manifest_sha': '89A96E751DA3EEA979EEF4BF9419EEB3787AC1785C72C4F7A1FF6B661D04504F',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DOCSNAP_R3.pbs',
        'pbs_sha': 'B276E3E507527B88C3647865F58C055DE5BDA07A885D342391A0C7ADDBD8113C',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '4BDCEA4C467DBF5CD550FFF797038A6828844B9395655BC5C07C5772F6F41362',
        'config_filename': 'case1_v23.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'E119803999E1F7A787242A2CFD14302C71847D5DF2A41FC0C130CC4F6EAB7783',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_GUARDFIX_R2': {
        'job': 'PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2_MANIFEST.json',
        'manifest_sha': '949C45CF09ACAF5BD33FE9213520D2C2A460EFDB531926BAEA5DDD218E00CFF5',
        'pbs': 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2.pbs',
        'pbs_sha': '6ED3240E6DF4BF926B0C95A7A0E7B1BFB7B9499717F59FFD431A37E829402AD9',
        'bundle_filename': 'AUTODRV_C1_BUNDLE.tar.gz',
        'bundle_sha': '777787BA800C6A110AF3DFFAE26AB1260BAB5BE78C91744E5DA5736D4A7FBB57',
        'config_filename': 'case1_v22.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'CDAA8FD32DE10BAF0824CE5CE504E1FB69B83B81432D40599BD935B4628278E4',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC6L0_GUARDFIX': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc6l0_guardfix_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_MANIFEST.json',
        'manifest_sha': 'D3D154B963D560DAFE35F19E8939C9926A389CFEF57EF06C0680ED27AA5B83F5',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX.pbs',
        'pbs_sha': 'E0CC9310694C18B66E647A1ADCA6CFD321753901392CB5236BB02E3D1772E4EB',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'A55461C476B3F8A7A5D932A45DA8A1EB67C01D1C57FB1AF35FBCAADBCD82A1FE',
        'config_filename': 'case2_v26.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '4DCA174156A46FCF7B63FE1972612D784EEE891A88BE48F578AE416BD7854163',
        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R15': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R15', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_fresh_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R15_MANIFEST.json',
        'manifest_sha': 'B6EB40B7936E147D1BE14EB797F670AD07815C4AB02C3CC52383DBFCF464DC29',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R15.pbs',
        'pbs_sha': '8398704182BDA18B65F5A42ADA8E0A1E05E4530201B7BAF2C64BE836A1FCDEC5',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '844FE784DE07A86AAF390FC41E44C7F1797BA402D6DA67A2C1D944E6D1B71D75',
        'config_filename': 'case2_v24.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '2C7C7C57ACCF6FF3385591792E24F19EEAF2132D42E8B0CF2E839D6402DF3459',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R14': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_fresh_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14_MANIFEST.json',
        'manifest_sha': '5438129FDBC0D86995787FBF5F94849551AAFD96195D6EB01C805E23FE2C9D43',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14.pbs',
        'pbs_sha': '9BACD1DA2DD8894437084E5AB30EBD40E4E1EA98053612CE8BDA5BD9C452F02E',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'BB802CA65F97AF3540178382EBCD3443E1B7A98343E648154A48C756CCACE6DF',
        'config_filename': 'case2_v23.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'D2D37C8DA7DAFF1A34A204819E0803263996A615BEED6E36A771F00D6595D34F',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_FRESH': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_FRESH', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_fresh_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_FRESH_MANIFEST.json',
        'manifest_sha': '6D61D9703FCB95BC59FB4F0F7B9AFDC03B32799EBF0FCD263097809C140F7440',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_FRESH.pbs',
        'pbs_sha': 'ACDF68F58385351822B3FD3CE3704A9A194B66F4A3DB03A23C3375F75A6DECE1',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '51219425328F4F5EF569C24F118D4EA6F6BC328866D3D115EC3CD2237DEF444E',
        'config_filename': 'case2_v22.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '4057B401E0006B2288FBC8398A0E5E577DDD45393A1690D70C4D21015C310A22',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R13': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R13', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R13_MANIFEST.json',
        'manifest_sha': 'D6FB88AE18733EB424C8ECEBB47B1C8EBD222DA27F8DF21A54C76526BA3C50B8',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R13.pbs',
        'pbs_sha': 'A23B9B28E4829F5B21398EE4D05A09C5D786957AF761FE0014A1073B62758C43',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '1EED4B3681366EF72DD6E582469D80C1661FA29DF03C2C75F1126633F3438A06',
        'config_filename': 'case2_v21.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '8C20DEA0127E58A9EB4A91028F21B9E3E77F002ED97EC9AB6180925648DE61DB',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R12': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R12', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R12_MANIFEST.json',
        'manifest_sha': '7A66FCB3922D08A7E80CB4EF0076A2122D58A7A972F511B7A15ABF06C67881E2',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R12.pbs',
        'pbs_sha': '8A1D5132BA0B273C60BCA0F8FB379714B534FD6519EAD6B14B06EF38C88ED52D',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'F11FE6E530BB7790E2B10A22F16F4C0A7A98E6986EA8F5235A430EDAF5851612',
        'config_filename': 'case2_v20.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'F1C719AA15328BAFE0DF53F4786C8B532276A09CC4445C1CBEF17C7C3B13E36A',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R11': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R11', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R11_MANIFEST.json',
        'manifest_sha': 'E9E85200C49B8A64FB77E969D78582F1559BDAA50D25CCC94E25945275926F97',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R11.pbs',
        'pbs_sha': '90F24AEA99706E74D1B6932601AD430631DDFD238E74679E145F2A9981670714',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'FE6878036A172F5CC498DED082EE907053632770EAA0C2899EF19A6BFD647FE7',
        'config_filename': 'case2_v19.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '85F09AADB58A620B80A40573D37E69F4E396813EE4E3D23D00C1F68DE9A301E4',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R10': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R10', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R10_MANIFEST.json',
        'manifest_sha': '6543CEC7055AE70348744C6CED103A5960639F7ED13757A9C5F9B25C64D13FBD',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R10.pbs',
        'pbs_sha': 'F4317135FAAD52C478AB9DDB336F74E4CC474DF22634B4BFDAA0399F9E1B12D8',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '693CB02CB86E356FF9744953D605FA4E13ADB98F705C4F1A92B3C7B9E2D618D9',
        'config_filename': 'case2_v19.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '239A5CEF7B1CCDA9E3AB4D642F58E006AB8E61A75F3F250DE2D3A61EFD050368',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R3': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R3', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R3_MANIFEST.json',
        'manifest_sha': '7624EA8E40E843BC051D67583D1006464C0F7D96228143714B9594E081C9FF2E',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R3.pbs',
        'pbs_sha': '9FB76BB167CF47C4EB04DD368D18E749803AD4B2E138D167028FF85602C7FE1C',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '31E62AD8511D460DAAECDD94A888D05CB528524B2FA07902A735E40ACAAE3372',
        'config_filename': 'case2_v12.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': '3723BDFAA37A20F56A33B5C528BD0F128DC437A9D7585A4AAF922327188CE8A1',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R4': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R4', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R4_MANIFEST.json',
        'manifest_sha': 'EE2FD2E4374073686DBD9FF2F900F30CEB0633753E84F8F662AE24BCFFF09340',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R4.pbs',
        'pbs_sha': '6DC5255B38560BE300C9847FCBFC82BC7987A5542E34F488BB1C4B9A9F4BD311',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': 'D965BCD7101E636A4363E42624FC316F43C6D119EC0B443D84F60AE627FC1199',
        'config_filename': 'case2_v13.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'F7798CE46444F46BADE81F7D0D233E3EF3ED5DDAEA1C6C837D71B2931918E805',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
    'AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V21DISC4L0_R5': {
        'job': 'PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R5', 'job_kind': 'SOLVE',
        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v21disc4l0_r1_entryq',
        'manifest_filename': 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R5_MANIFEST.json',
        'manifest_sha': 'AD695321F9793778A09679BD0FDB53B73A17874473672C72B60B3EC63B750DDC',
        'pbs': 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R5.pbs',
        'pbs_sha': 'D7BB7A20B6C488AA40802B61F696E550DDE8B79A669E57F37C372CF8488EEE1C',
        'bundle_filename': 'AUTODRV_C2_BUNDLE.tar.gz',
        'bundle_sha': '422EE5E7C89B9B9FCDD190F0D0A533B80F3EEEF65D2922FEDBEA781F88EF49A3',
        'config_filename': 'case2_v14.json',
        'notif_sha': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'command_sha': 'E90EAE2A5DD3E8F9B4F3FDA815C06D5721C5D9F3FEAFA93F9096B35BA9F1E98D',
        'walltime_hours': 36, 'memory_gb': 64, 'queue': 'entryq',
    },
}
AUTODRV_PROFILE = AUTODRV_PROFILES[AUTODRV_CONTRACT_ID]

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
        require(result.returncode == expected_status, 'Notification transport/lifecycle check failed: rc=%s stdout=%s stderr=%s' % (result.returncode, result.stdout, result.stderr))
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
    ad_cid = str((payload.get('batch') or {}).get('g0_qualification_contract') or '')
    ad_profile = AUTODRV_PROFILES.get(ad_cid) if (payload.get('batch') or {}).get('adapter') == AUTODRV_ADAPTER else None
    if payload.get('batch', {}).get('adapter') in ('mode1-qualified-batch-v2', 'mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1', 'mode1-experimental-offset-v1', 'mode1-continuum-preanalysis-v1', 'mode1-pdas-iterative-v1', 'mode1-experimental-irrev-v1', 'mode1-experimental-12dof-v1', 'mode1-experimental-staggered-v1', 'mode1-five-hole-amor-v1', 'mode1-five-hole-amor-v2', 'mode1-five-hole-staggered-v1', 'five-hole-qualified-batch-v1', 'mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1', 'mode1-rc03v4-stage1-qualification-v1', G0_EXP5_ADAPTER, AUTODRV_ADAPTER):
        target=payload['batch'].get('remote_run_dir','')
        require(re.fullmatch(r'/scratch(?:9|temp)/pr21vyci/runs/mode1_[a-z0-9_/]+',target) and '..' not in target, 'Unsafe Mode-I scratch path')
        if payload.get('batch', {}).get('adapter') == AUTODRV_ADAPTER:
            require(ad_profile is not None, 'Unknown AUTODRV contract: ' + ad_cid)
            ad_jobs = payload.get('batch', {}).get('jobs') or []
            require(len(ad_jobs) == 1 and ad_jobs[0].get('id') == ad_profile['job']
                    and ad_jobs[0].get('job_kind') == ad_profile['job_kind'],
                    'AUTODRV job mismatch for contract')
            require(target == ad_profile['run_dir'], 'AUTODRV remote_run_dir mismatch')
            require(str(payload.get('manifest_sha256') or '').upper() == ad_profile['manifest_sha'],
                    'AUTODRV manifest sha mismatch')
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
    is_autodrv = payload.get('batch', {}).get('adapter') == AUTODRV_ADAPTER
    if is_case3_mc:
        require(active_count == 0, 'Case 3 single-job scheduler exclusivity violated: active PBS job present')
    else:
        if allow_stalled_reroute:
            require(total_active_count < 8, 'Reroute total scheduler ceiling (>=8) reached')
    facts = {}
    queue = payload.get('submission_queue', 'entry_imfdfkmq')
    allowed_queues = ('entryq',) if (is_g0_exp5_entryq or is_autodrv) else ('normal_imfdfkmq', 'entry_imfdfkmq')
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
        if is_python_cn or is_autodrv:
            exp_pbs_q = 'entryq' if is_autodrv else 'entry_imfdfkmq'
            directives = ['#PBS -q ' + exp_pbs_q, '#PBS -m abe',
                          '#PBS -M pr21vyci@mailserver.tu-freiberg.de',
                          select_directive,
                          '#PBS -l walltime='+('00:30:00' if is_rc03v4_stage1 else str(job['walltime_hours']).zfill(2)+':00:00'),
                          '#PBS -r n', 'cd "${RUN_DIR}"', 'notification_load_config',
                          'module load python/gcc/11.4.0/3.11.7',
                          'export OPENBLAS_NUM_THREADS=1', 'export OMP_NUM_THREADS=1',
                          'notification_install_terminal_trap', 'notify_start']
            if is_autodrv:
                directives += ['module load gcc/11.4.0 intel/2024.2.0 abaqus/2023',
                               'tar -xzf', ad_profile['bundle_filename'], '--mode real',
                               '--repo-root', '--config', ad_profile['config_filename'], '--run-dir', '--resume']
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
        if batch.get('adapter') == AUTODRV_ADAPTER:
            pbs_raw_sha = hashlib.sha256(pbs_path.read_bytes()).hexdigest().upper()
            require(payload.get('manifest_sha256', '').upper() == ad_profile['manifest_sha']
                    and pbs_raw_sha == ad_profile['pbs_sha']
                    and facts.get(job['input'], '').lower() == ad_profile['bundle_sha'].lower()
                    and facts.get('job_notifications.sh', '').lower() == ad_profile['notif_sha'].lower(),
                    'AUTODRV manifest/PBS/bundle/notif hash mismatch')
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
    if is_python_cn or is_autodrv:
        _ad_mods = 'gcc/11.4.0 intel/2024.2.0 abaqus/2023 python/gcc/11.4.0/3.11.7' if is_autodrv else 'python/gcc/11.4.0/3.11.7'
        _ad_extra = ' && command -v ifort && command -v abaqus' if is_autodrv else ''
        python_env_out = run_shell('''if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load ''' + _ad_mods + '''
python3 -c 'import numpy, scipy, matplotlib; print("PYOK", numpy.__version__, scipy.__version__, matplotlib.__version__)' ''' + _ad_extra + '''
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
        if batch.get('adapter') == AUTODRV_ADAPTER:
            require(job['id'] == ad_profile['job'] and job.get('input') in facts, 'Unbound AUTODRV bundle')
            require(facts.get(job['input'], '').lower() == ad_profile['bundle_sha'].lower()
                    and facts.get('job_notifications.sh', '').lower() == ad_profile['notif_sha'].lower(),
                    'AUTODRV staged bundle/notification hash mismatch')
            datachecks[job['id']] = {
                'status': 'AUTODRV_ENV_PASS',
                'input_sha256': facts[job['input']],
                'python_env': python_env or {},
                'pbs_syntax': 'PASS',
                'dsh_check': 'PASS',
                'notification_evidence': True,
                'contract_id': ad_cid,
                'manifest_sha256': payload['manifest_sha256'].upper(),
                'pbs_sha256': hashlib.sha256((RUN / job['pbs']).read_bytes()).hexdigest().upper(),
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
