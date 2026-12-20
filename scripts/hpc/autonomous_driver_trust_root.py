# -*- coding: utf-8 -*-
"""Isolated trust-root validation module for the autonomous Method C driver (Case 2).

Fail-closed validation helpers used by scripts/hpc/mode1_execution_gate.py and
scripts/hpc/preflight_package49_authorization.py.  No live/shared file edits.
"""
ADAPTER = "mode1-autonomous-driver-v1"
CONTRACT_ID = "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V5"
TECHNICAL_STAGE = "AUTONOMOUS_DRIVER_V1"

V5_PROFILE = {
    "contract_id": CONTRACT_ID,
    "adapter": ADAPTER,
    "technical_stage": TECHNICAL_STAGE,
    "campaign_id": "AUTODRV_V1_CASE2_V5",
    "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V5",
    "stage": 1,
    "stage_kind": "AUTONOMOUS_SINGLE_JOB",
    "job": "PK_AUTODRV_C2_SINGLEJOB_EQ_V5",
    "job_kind": "SOLVE",
    "execution_mode": "SOLVE",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v5_entryq",
    "pbs": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V5.pbs",
    "pbs_sha256": "3AD6C6F8BA2348EDC642C2381D276C4CE9047061D03A7E05E81F75C9325D3566",
    "manifest_filename": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V5_MANIFEST.json",
    "manifest_sha256": "D389E2FB33590FEBBD612DD5D9FA7763671F42DEC958AA4D84D901C21C3E9A35",
    "bundle_filename": "AUTODRV_C2_BUNDLE.tar.gz",
    "bundle_sha256": "8A770581949660DA182DF9CB5986A4DE2C30B5E9C421CAA59E0F7E0612BB7BA7",
    "config_filename": "case2_v5.json",
    "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
    "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
    "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
    "walltime_hours": 12,
    "queue": "entryq",
    "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v5_entryq/submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V5.pbs"',
    "command_sha256": "A1B6F02D86E30866BE6EC5EB8F8A421CEC10947F49CF0399C155CD4833B68AE8",
    "notification_helper_filename": "job_notifications.sh",
    "notification_helper_sha256": "41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11",
    "cpus": 1,
    "memory_gb": 16,
    "execution": "single-rank serial",
    "mpi": False,
    "smp": False,
}

def _variant_profile(contract_id, campaign_id, operation_id, job, run_dir, pbs, pbs_sha256,
                     manifest_filename, manifest_sha256, bundle_filename, bundle_sha256,
                     config_filename, command_sha256, walltime_hours=None, memory_gb=None):
    prof = dict(V5_PROFILE)
    if walltime_hours is not None:
        prof["walltime_hours"] = int(walltime_hours)
    if memory_gb is not None:
        prof["memory_gb"] = int(memory_gb)
    prof.update({
        "contract_id": contract_id,
        "campaign_id": campaign_id,
        "operation_id": operation_id,
        "job": job,
        "run_dir": run_dir,
        "pbs": pbs,
        "pbs_sha256": pbs_sha256,
        "manifest_filename": manifest_filename,
        "manifest_sha256": manifest_sha256,
        "bundle_filename": bundle_filename,
        "bundle_sha256": bundle_sha256,
        "config_filename": config_filename,
        "command": V5_PROFILE["command"].split('qsub -q entryq ', 1)[0] + 'qsub -q entryq ' + run_dir + '/' + pbs + '"',
        "command_sha256": command_sha256,
    })
    return prof


PROFILES = {
    CONTRACT_ID: V5_PROFILE,
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V1": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V1",
        "AUTODRV_V1_CASE1_V1",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V1",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V1",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v1_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V1.pbs",
        "B29888C0BC6F40C988A32773D140C2BE1F28B7D1F1F90735A4CBFF80535B494F",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V1_MANIFEST.json",
        "9F6085F686A909FEA91DDF3236E24C888F48AB71F4D0EA5907084285ACDD5D64",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "6D2CC5E53AC90F1D69813FA54C0CDF702F1E47823B0975B12A745772DB0C34E4",
        "case1_v1.json",
        "1AF38F5F03D1C6CB914EE50169154C8A333CD93CE01B04E199ECFA03E6E6C48E",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V1": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V1",
        "AUTODRV_V1_CASE4_V1",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V1",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V1",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v1_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V1.pbs",
        "D48EC6149668C4D03396A49E76F26606CE805C1DB3486EEBC0CAE1D23F980540",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V1_MANIFEST.json",
        "34606DBCEAA019D3CD1C3DE39B16723D1E8B0139FE2433290657F264D12736AC",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "4AD28B251316D553F1A6CE8351115A91854B387E3E1A1088471F62897DEF1AE4",
        "case4_v1.json",
        "2145305F92A17BE1E56507F7D5DEBE070AEFDEEF781767144E4272C8AC918166",
    ),
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V2": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V2",
        "AUTODRV_V1_CASE1_V2",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V2",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V2",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v2_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V2.pbs",
        "08F16A9FADEEAB51CE7E0133D988BA9E318923A65F6CE4C3C358EDFD9FE1B183",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V2_MANIFEST.json",
        "A3DC903097825B2A5D0DB2DF4046953D874F513903B0F34BBDA68EF70521C922",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "940CA3DCF00C8D11DB21E7F9D1AF487421ECB75618C654928E321E1F557B9368",
        "case1_v2.json",
        "D411B444992FF74E60E25BB71BD039399F90551B3EE078EC05B4340E29FED3A9",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V2": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V2",
        "AUTODRV_V1_CASE4_V2",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V2",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V2",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v2_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V2.pbs",
        "8BCD33D89D9E2ECEBB5E4E8B7BF026984FD16237394F646BB1A51AAB4CF5280D",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V2_MANIFEST.json",
        "A4B32E960901F42E4111A5ABFE9FF6121E4E810F141C2803BE45CB1DA650BC8F",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "D948A1758BF1912B1F9B8FAE21CA81545883D83F435CF7D11B60B28E07223660",
        "case4_v2.json",
        "905D6D72370A6BA5CE99DDD67443B05EE55130E3CEF0BF871483EB49F2DB2928",
    ),
    "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V1": _variant_profile(
        "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V1",
        "AUTODRV_V1_CASE3_V1",
        "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V1",
        "PK_AUTODRV_C3_SINGLEJOB_EQ_V1",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v1_entryq",
        "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V1.pbs",
        "C3522559E5ED608F23FF8C7DE5A730000F4EB462D47BE8400F03AD94FDA30B4E",
        "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V1_MANIFEST.json",
        "906A0D55874F47912EB1606DC4A8B48FF797893C594E7FEFA199BE8C2712B329",
        "AUTODRV_C3_BUNDLE.tar.gz",
        "CF70A2715774EF5806921D1FF33BB98BEE80BF574056FAB070C399CB57748315",
        "case3_v1.json",
        "A156109789BDDB11B24FA0BA800AA8AC1BC62AE4647FB1B2FED81974D14A3100",
    ),
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V3": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V3",
        "AUTODRV_V1_CASE1_V3",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V3",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V3",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v3_pathahead_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V3.pbs",
        "82E3E6ADD1C6BCFB710FA466D570251A97E52045D4BB84406CB28D836694F8A7",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V3_MANIFEST.json",
        "EC4DFA3403A18EDFE6520756A48D9885CD1721FA46B880617EC1947CBB750759",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "CA0A562802E1198D44E8969D073EB86C36C1D79D3545DDC4A5D326D94A562A3E",
        "case1_v3.json",
        "FE8C87E886777CC81A008A044C2E6C73500378C786D67CE82F7D779309C862AA",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V3": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V3",
        "AUTODRV_V1_CASE4_V3",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V3",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V3",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v3_pathahead_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V3.pbs",
        "0BBFEBF572066A1B742237D95F5D7B845C9A80DED1A8C0903AE7F1F1AAE454FA",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V3_MANIFEST.json",
        "58B25E8E9C83F7EC9C6E05087205616A5D5142929F25BDD619B6875B259818CD",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "A45868934D9C10A78B054BA46FE2863AFDCC96186A18515F28633659248269F4",
        "case4_v3.json",
        "04AFA5E25CB8C253DB5EFA1BF165E6541990C35836D46C592007ADD45307ADBE",
    ),
    "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2": _variant_profile(
        "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2",
        "AUTODRV_V1_CASE3_V2",
        "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V2",
        "PK_AUTODRV_C3_SINGLEJOB_EQ_V2",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v2_pathahead_entryq",
        "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2.pbs",
        "76C2AE9EF4E587BC72EC952F39EF790525B192C569C642B5060D13D91DB24996",
        "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2_MANIFEST.json",
        "373C7467B02E04095B256DA79F3F718DA6B705FEEAF0919D6232DABD48885EE6",
        "AUTODRV_C3_BUNDLE.tar.gz",
        "86DC116AE1A8F2F832CFB3EDECD12C7BE490B2620475DE159C69BAEE1BDA6D9B",
        "case3_v2.json",
        "E1433D821C22EB563F74B1E28417DFA69763399CCB17F000E4D23F7B4B77CA78",
    ),
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V4": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V4",
        "AUTODRV_V1_CASE1_V4",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V4",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V4",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v4_pathahead_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V4.pbs",
        "3FB9191011AC63BA8BAD795D6C0A2D7EDA7F99588467672D9C9C76039D3D2CA9",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V4_MANIFEST.json",
        "2646B37D56D71BE8718B175CF310E6BD64966EBC54EB31156ADC83BA6363F1D4",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "724995DE836A9E04C01CE764AEACE82E671072AF91A51319A040A4DE54F5FDC2",
        "case1_v3.json",
        "D4B7238EBDED85AA8FAF4C77356792F5D3EF96F903C546135FD6E9DF82353D92",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V4": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V4",
        "AUTODRV_V1_CASE4_V4",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V4",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V4",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v4_pathahead_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V4.pbs",
        "E47D00B713CA80EED97ECD39617EE2A63581FFAF3DBD4AAC55A8A6A1E96BAF14",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V4_MANIFEST.json",
        "F7FBFE416B4DF7C8092CA1E8BB3355DF2E41F5FE64329E20E9FD8D557D2CBA31",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "ED80DBC0CA3932D005D0D88C4369AE5394F95125482D0B02E61050FAF61304A4",
        "case4_v3.json",
        "83144921F93D10F02F94E0C591A27A748B6B8D4F703E3A983319545A6112651B",
    ),
    "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V3": _variant_profile(
        "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V3",
        "AUTODRV_V1_CASE3_V3",
        "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V3",
        "PK_AUTODRV_C3_SINGLEJOB_EQ_V3",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v3_pathahead_entryq",
        "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V3.pbs",
        "12CF1C651DECC6B28FA1722CE9AD233A61EC2482DBAF91D333106076257BF1DA",
        "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MANIFEST.json",
        "1BF2F3F6490D0B12B3B4AE8043F9DF37FA3418E4332E6F126921AA286A4EB652",
        "AUTODRV_C3_BUNDLE.tar.gz",
        "0D1A2861F458D5A8F923143A85FE921B687315425CD88AFBB059345D4198DD4A",
        "case3_v2.json",
        "F1915158159A385BFB623955EC96BEB7DAFD8D97D2B90FDB1F11619F87730B05",
    ),
    "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V3_MQ36": _variant_profile(
        "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V3_MQ36",
        "AUTODRV_V1_CASE3_V3_MQ36",
        "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V3_MQ36",
        "PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MQ36",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v3_mediumq36_entryq",
        "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MQ36.pbs",
        "7BFCC0B46BAE44F48436E8D9C0375BCC9F9114059B293788057F7250062FBA1D",
        "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V3_MQ36_MANIFEST.json",
        "F63242CBE319ADBFD34FF17A67129C7079253530D5BA7965CC70AD15AF343398",
        "AUTODRV_C3_BUNDLE.tar.gz",
        "0D1A2861F458D5A8F923143A85FE921B687315425CD88AFBB059345D4198DD4A",
        "case3_v2.json",
        "99E70F657B7F2BEB4400131E279DE163295100DA2F4F20EDB23A169FB374A834",
        walltime_hours=36,
    ),
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V5": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V5",
        "AUTODRV_V1_CASE1_V5",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V5",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V5",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v5_pathahead_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V5.pbs",
        "81B898B6A5A988AF7FB4F4226B810223100E9E954CC75A104DACF18C28AB37A4",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V5_MANIFEST.json",
        "0E8F034D34B2C113EBDF60D89B34A6364079179F196ACC572D8866EF63340497",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "6B5E19FE70DF49F069DD7E1C15D01C8F8CE35297F94C5DA69C49BC86D9C3D0FC",
        "case1_v3.json",
        "D9F2C758F3B0B81D7C6C6352CBBAAB1384FA6ED918009F3172240184BA85CFB0",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V5": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V5",
        "AUTODRV_V1_CASE4_V5",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V5",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V5",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v5_pathahead_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V5.pbs",
        "4DAA4352D19DC1CFCA2C019D960E3B7C45C96D874C35DD3A0FE2B36BF9FCE9B0",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V5_MANIFEST.json",
        "62DAAAF742C80291E20E55F148F2312B133C3E493BE32927C533B7F575E1EF51",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "AF3ECE6F80BB1C18715A3821D0EB72A42F45A6C73C6112BA624B08F92B29C76B",
        "case4_v3.json",
        "417D4FB48B69930D97CC82C260C73222F2CBEDCAC672EA90CD52C1E097A75A80",
    ),
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V6": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V6",
        "AUTODRV_V1_CASE1_V6",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V6",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V6",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v6_pathahead_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V6.pbs",
        "7C9D7BB1E651BBEB8C260F14CA16B3F0D0A166CB1A78CE3A0D2451B8E4BDF20A",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V6_MANIFEST.json",
        "5BC9BA6FBFE9B9480FAC633BE58551ED0FADFCD703E096D9FEDA92DD324531EB",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "C19D1DCB75479F1E7A84B1AECDDFE7B65AF7936021E0AE3B79D4CF61377BFB13",
        "case1_v3.json",
        "B1796894190C40B8380FD10248F30450CAD6C64625986B40736FFE5604BF20C5",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V6": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V6",
        "AUTODRV_V1_CASE4_V6",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V6",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V6",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v6_pathahead_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V6.pbs",
        "7A6671AAA6EAF4921E007681D8D34B3A5F641EE731DEAF21BAC3F546D1E9908E",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V6_MANIFEST.json",
        "D5503E3A313E26C9D9B46D1D38AFB7C64713017084EF271BE2C1CC0848D3249E",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "A47C30A2B92910D6BA1EE1DBA12F83EDAF1DFDCC960D5912FA6957112FF9A628",
        "case4_v3.json",
        "BD677F7741447AF9659D15B09B4F49AE376BB14BF04C107F6798DFDBC7E6DDDE",
    ),
    "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V4_MQ36": _variant_profile(
        "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V4_MQ36",
        "AUTODRV_V1_CASE3_V4_MQ36",
        "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V4_MQ36",
        "PK_AUTODRV_C3_SINGLEJOB_EQ_V4_MQ36",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v4_mediumq36_entryq",
        "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V4_MQ36.pbs",
        "F85E6AEF40ABA3D641165FA1C5C42562780869BDA911DEF56252A4CB680E5053",
        "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V4_MQ36_MANIFEST.json",
        "AC2B4E6F681F561DE27A0C86DF7976342ECD3211CB56297DE566BA282EE53FE7",
        "AUTODRV_C3_BUNDLE.tar.gz",
        "9CB65A47520E74849D68C63099D3FE9AA03B6C06CAC6014300267D9CDA06D807",
        "case3_v2.json",
        "71184C414789DD554BA89E77D4AC3DEC340C0E09F32062DEE05FFA6449C6C81A",
        walltime_hours=36,
    ),
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V7": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V7",
        "AUTODRV_V1_CASE1_V7",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V7",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V7",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v7_pathahead_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V7.pbs",
        "96584FCE5F17A08EC4F142B27B502F74D01DA91C8D2959F9A3884408650D4047",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V7_MANIFEST.json",
        "4AEAF9931F974E9DDE64D384B6A4382F2C22F2149D22E6D1A5D1A6174421A5C3",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "11B35AFFF7E66ADF5D8C29F7C25531A11D4EE57D8C826E7EE8A0C4896FAE1AA9",
        "case1_v3.json",
        "93822883507E684F3D2D63EDEB10FEA2A0094C098BADA58AC97DC297D9689349",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V7": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V7",
        "AUTODRV_V1_CASE4_V7",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V7",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V7",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v7_pathahead_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V7.pbs",
        "CF9B24CED92107F314882F8A84543635BF17639AE7CE45ED7DD7925801D05634",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V7_MANIFEST.json",
        "31565300657A1059C38E1D52086D6E8DECDE5165628775160FA953CB2B14623F",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "44100F109BB1694729C706A3F2F5479C259633A9B8D3F28FA73C4C0406C3B149",
        "case4_v3.json",
        "A40E90CE2183BB3987634668869640ACF6761866B52807951A3E8B13DA23B553",
    ),
    "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V5_MQ64": _variant_profile(
        "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V5_MQ64",
        "AUTODRV_V1_CASE3_V5_MQ64",
        "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V5_MQ64",
        "PK_AUTODRV_C3_SINGLEJOB_EQ_V5_MQ64",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v5_mediumq64_entryq",
        "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V5_MQ64.pbs",
        "F198A1C41F73552240011940BEF6C4DF4F339AA1A746011E5607AC9379962177",
        "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V5_MQ64_MANIFEST.json",
        "2D5F3BE651A5D6ED6214239E03110319C91392F52382D3CD9BDEFA3A17517DEC",
        "AUTODRV_C3_BUNDLE.tar.gz",
        "F24C3C8C8F90A8FF8D6ABBDDE3CA5588B8ABFAC1B3CFCE67B72B315119C1AE11",
        "case3_v2.json",
        "813AD3DAFD9061F897E3DED867734D3D20828C3C6E7E82BF8A2370BFD7298A54",
        walltime_hours=36,
        memory_gb=64,
    ),
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V8": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V8",
        "AUTODRV_V1_CASE1_V8",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V8",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V8",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v8_pathahead_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V8.pbs",
        "82906EE0D2CEAC9B4014B26EB7D8534B08B06B64004EA0CBEF80B312B60418BF",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V8_MANIFEST.json",
        "8F70FA07DC1DD33C7AB40D9E2DBE99E7BD057CFA8A4512A0E32A7DBF7E52A3C5",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "0656DD6F5B3003B0E19D2FC5227E78727C809D4215FDB02E145BBDADD4D7E4C9",
        "case1_v3.json",
        "657C14A450DE6D22F2BADB9F493210BC28814E3B386C0F1DF5DE8BA8401E6A8F",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V8": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V8",
        "AUTODRV_V1_CASE4_V8",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V8",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V8",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v8_pathahead_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V8.pbs",
        "1FB61FA68506D63DDB8641661F2AD5B14F0C632750A81DAA5749D200E7265BBE",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V8_MANIFEST.json",
        "E048C9E84095EA51D6C5DB6D621E3007E43304D5F3B347D2B9566C9F56CF2BAA",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "D44FF425BAAFCB42A996190E1D2EB34B5F0FC71FB111E81177FF0CDA0C057AF8",
        "case4_v3.json",
        "EC12B9CEEEA69865306ED0C5945B1015FEAABD527513755C50EE48BA472651A3",
    ),
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V9": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V9",
        "AUTODRV_V1_CASE1_V9",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V9",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V9",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v9_pathahead_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V9.pbs",
        "1C8D16327B10398D6B6FD95B325D4F09B0DF29A5BA5F5628E7720B170458A72D",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V9_MANIFEST.json",
        "B6E87D1368ABEC7A6D5363EEBEEB34652E3B26EEB63CC2517F0449423934F5AB",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "0656DD6F5B3003B0E19D2FC5227E78727C809D4215FDB02E145BBDADD4D7E4C9",
        "case1_v3.json",
        "83BDF1799749D5A50CAA83968D762344FDB1D97F3A06FED1036AA2F37A41972E",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V9": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V9",
        "AUTODRV_V1_CASE4_V9",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V9",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V9",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v9_pathahead_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V9.pbs",
        "DC4E2DD4344FBBA27B5DCAA7728A20D9786540A7AD6E8F94EE2D83FBEC12384D",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V9_MANIFEST.json",
        "D3ACA479EA9ADE34D78DE4FE4A38CF5F9AE755231E3AF18900D559E96CFBFD02",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "D44FF425BAAFCB42A996190E1D2EB34B5F0FC71FB111E81177FF0CDA0C057AF8",
        "case4_v3.json",
        "2463F66292D2D2C1A65295AD23E660D2253259360A38E2D3FA33473FC5087213",
    ),
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V10": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V10",
        "AUTODRV_V1_CASE1_V10",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V10",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V10",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v10_pathahead_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V10.pbs",
        "E3C88ADD05D5ED3C046CCC77AA09C2E55197B5E4674736103D6711F8BE674E78",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V10_MANIFEST.json",
        "1DD0724AAB75F1B3144B78F4E34765A20C3A2F81BF7F94ABBD885A09912BF345",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "1B9861484CAAC235DDAD1ACE3AEDFADBA5CFE627A9772DCCDAFE290E4308D703",
        "case1_v3.json",
        "3976AE3DE5BC2426868DCFCA9880DC660AA5920B27D34E29392D075F66FDF9AA",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V10": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V10",
        "AUTODRV_V1_CASE4_V10",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V10",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V10",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v10_pathahead_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V10.pbs",
        "14B4E16651DB7134688D922747429D9A95F0B13A1DA482B73AE72EAEA887CB54",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V10_MANIFEST.json",
        "80CBEE170C7B61E03362342DC7995EABC659B30A2557F2FFBD4A54FB0105E399",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "21F0197690837AEBA01FBA4D9C5597FEFDEDF77B7092573D75856D4277609E25",
        "case4_v3.json",
        "FFE99084D2163D1EF3DB5FF2B13AF2CF1F4CDF84B9573C537E96E28D7E9B6536",
    ),
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V11": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V11",
        "AUTODRV_V1_CASE1_V11",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V11",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V11",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v11_pathahead_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V11.pbs",
        "B4A4B60657847E22F954959E855E149B7BAF5CCE98BBC20AA78D8B75B8824C69",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V11_MANIFEST.json",
        "D13E0959F1C2945C57BE5C817FF9770B71582BFC04F373E18D302AE30912A522",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "04418C21E020123D3E22323D946EE09E75E6587982B0C3895AC7A48C01044469",
        "case1_v3.json",
        "318DFB418C83E2BF24C18E70E321A6C03A9E7A70CACCE83745C341A894C847C2",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V11": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V11",
        "AUTODRV_V1_CASE4_V11",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V11",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V11",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v11_pathahead_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V11.pbs",
        "73F93A1730996007FED22FACA5497CFF0F8C7B866B4E8327698CDCC2C7194336",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V11_MANIFEST.json",
        "DE8875F9E847DD9D66CAC3B605D75344432040E768A262F1FC2C775E8B786C7B",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "054E8CEE67B068CEB349C24096D4F29B8DFD7D47E21ED456185AF9E7526ED8D9",
        "case4_v3.json",
        "B253978B8A14A980F80E1B92DC68B19BD0384C5FA8C1167EA7992DA0798C28E3",
    ),
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V12": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V12",
        "AUTODRV_V1_CASE1_V12",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V12",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V12",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v12_pathahead_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V12.pbs",
        "DBB6D2F756F10BCF6FDEA5417C7657D2898E2D13399DC16CF4E16560B80A4EF3",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V12_MANIFEST.json",
        "09B917A5A0C9D0C1518C4933C379DB68ABD65A5F2D2ECD2BB3CBFDA9FE7535BC",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "AEBA23ACCBF3A4A15DC73128FF506756268978D71658B0CF65C9CE26A6A0649C",
        "case1_v4.json",
        "DA9BB5B487B04FB25A77CC06991139FF7E1E3FEE551064F56C8CF34218B65E9A",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V12": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V12",
        "AUTODRV_V1_CASE4_V12",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V12",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V12",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v12_pathahead_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V12.pbs",
        "6EE15EFF135E41C67BDBF8AB9F71641AB154D6B724E7E17EA77C60B9EF3008E1",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V12_MANIFEST.json",
        "9FA4E4CEA72535657E64A0FF51AD3B17617DF0827F695C4468873E4EC6F82A3B",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "60D3F10C8CAE70C41D36248FA6EFADC862E57D4D9605DA68140AFBB793F9A770",
        "case4_v4.json",
        "A5C582EF88017F24664FA361E80A9C7195587A9605C4DA7C4DD16ACC1BEF0510",
    ),
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V13": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V13",
        "AUTODRV_V1_CASE1_V13",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V13",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V13",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v13_pathahead_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V13.pbs",
        "AA283ED28C0BDB2C5BFC7AD949C8E7CB1EE8C7B7842664B32BDA4DA91AB4ADB9",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V13_MANIFEST.json",
        "3502D662FCB2A71171137C87A397CF0F5CC6094D73222A9D8315C677465D225E",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "5962F646F900C5BEB82C45406729EE8D1F7F4B6758B27D092F23C3C1346758C7",
        "case1_v5.json",
        "4B37AAA14D6579D90B7F17C69C25DFA53E3419EE690DE3670374D142C0EBB4A8",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V13": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V13",
        "AUTODRV_V1_CASE4_V13",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V13",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V13",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v13_pathahead_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V13.pbs",
        "BAD7BD0848E43C5539FFBCA520F02461773512F38A3F81E459E4208C13319E6D",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V13_MANIFEST.json",
        "C189DDDE3D77A3F26FBE8BB4975BB0A6A59531B3B610FFD89199A8E6224B82E9",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "DAF27A62DD6FF14B286A7087D60B21FA0774EE4BEAB27C8F5D32124C0E089A65",
        "case4_v5.json",
        "B6E83D66EE4D648360CA73DED90B2F8316A9DE2CE77ED79C82A5C21B2F63FE09",
    ),
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V14": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V14",
        "AUTODRV_V1_CASE1_V14",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V14",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V14",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v14_pathahead_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V14.pbs",
        "8EB2D7AF6EEC12B5199829AE29B58DCE7E8145D4CE6138F97CFEECD1C6BBF918",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V14_MANIFEST.json",
        "D7BAA5F52117854E0D57D6CEB82704BAECEE6A020F8A9B161EAA5DB8004B2FD4",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "904F63BF5B5C76535CE1E4B984EEA96FD162502A32AC62FBCE4C9060933F870A",
        "case1_v6.json",
        "03F2FB1E78D8CF8767BEC7DE9285A2F3FFD945B86277633B4783D2E94B47B6FE",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V14": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V14",
        "AUTODRV_V1_CASE4_V14",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V14",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V14",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v14_pathahead_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V14.pbs",
        "C694DD95A7D9098BA25BC4AF65C851CBA49F043A3D62C5F888C1AA3828AFD838",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V14_MANIFEST.json",
        "832D902AA93087AFB7044827B6213849A5129F2B4B4CE3903641D7C791AB1A29",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "96C114165EEE1069285379840E3898B498FD384C19CC6E61DE3A6C94FD8608F1",
        "case4_v6.json",
        "BEF130D9F71C226E8F7B5E0E68FD1B9D65ABF338F137C20E692A1E26ADEB55F4",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V15": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V15",
        "AUTODRV_V1_CASE4_V15",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V15",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V15",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v15_pathahead_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V15.pbs",
        "BDF03852A12B3FFDD1CBF70D1CBA8C118CC9AA840C27EE0FE2B875D128720C8F",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V15_MANIFEST.json",
        "9AEBAD0D62F21775E4273B9E3C6F6FF07B4A653C7BA029D4C2BBD54FAD3C547A",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "B5C7CF8DC582A3E8ED211BA460A49099BA90BE476DCE2D252640E3D1131D6FFD",
        "case4_v7.json",
        "093D34E0754602102EDA7B02E29AB11150F66114E858E381D6112E381EB65A26",
    ),
    "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V15": _variant_profile(
        "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V15",
        "AUTODRV_V1_CASE1_V15",
        "AUTODRV_V1_CASE1_SINGLEJOB_RUN_V15",
        "PK_AUTODRV_C1_SINGLEJOB_EQ_V15",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v15_pathahead_entryq",
        "submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V15.pbs",
        "BD493FF34D8B90D91FFF98F3C29DE5D7CBDAEC396EE38D5143DF3F5D2BB27577",
        "M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V15_MANIFEST.json",
        "63807A7E42FC2BDB991849491BAA9D34F5C4A97581D611DE2EA03A8EF9897B06",
        "AUTODRV_C1_BUNDLE.tar.gz",
        "AA850F203E6F9DF104D706D966E92EED1CB56B22C976784F6802FA45401F6088",
        "case1_v7.json",
        "5D1A3E5EC4A2312F0DDA16B34C032A19EB252D2D070967B2CC5286FED902F5DC",
    ),
    "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V16": _variant_profile(
        "AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V16",
        "AUTODRV_V1_CASE4_V16",
        "AUTODRV_V1_CASE4_SINGLEJOB_RUN_V16",
        "PK_AUTODRV_C4_SINGLEJOB_EQ_V16",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_singlejob_v16_pathahead_entryq",
        "submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V16.pbs",
        "13A08DAD6EC54BFAC44DC213B616B9EC09F2BBEA1CFE8FAB090F0A5C735C08EB",
        "M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V16_MANIFEST.json",
        "3B8F2CBB76F7B9E8FDAFF06510390A028F05A380978D84EBAB4F6679364E5AB0",
        "AUTODRV_C4_BUNDLE.tar.gz",
        "68E314FB806A9288E0170834AA4667681B746A0B1A64BE3DF59C9C7594579834",
        "case4_v8.json",
        "21E773311B52160A3059EFB6401A6A1876FDFCEFC84297231B2434B5163FE464",
    ),
    "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V6_MQ64": _variant_profile(
        "AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V6_MQ64",
        "AUTODRV_V1_CASE3_V6_MQ64",
        "AUTODRV_V1_CASE3_SINGLEJOB_RUN_V6_MQ64",
        "PK_AUTODRV_C3_SINGLEJOB_EQ_V6_MQ64",
        "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v6_mediumq64_entryq",
        "submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V6_MQ64.pbs",
        "D90D03B9B745BD8981F6E9ECDE607958511B2D331364E02C5884D9666C621560",
        "M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V6_MQ64_MANIFEST.json",
        "9A0DCE8AD0A2F58D44AC52820539DBA36C7FB0293E6C6E3E2B25DE992DA24354",
        "AUTODRV_C3_BUNDLE.tar.gz",
        "09E8366572CF144AEAF5B83074157266E5419C542C8169A7374469CF4FFC9726",
        "case3_v3.json",
        "A8A5AD377B5ECCD1FBE406FBE377CB3EDE3247DC5A5B5BD5F162A1AAD373C5A9",
        walltime_hours=36,
        memory_gb=64,
    ),
}
PROFILE = V5_PROFILE
_UEL_SHA = PROFILE["uel_sha256"]
_UEL_ANCHOR = PROFILE["uel_anchor_sha256"]


def _is_hex64(value):
    s = str(value or "")
    return len(s) == 64 and all(c in "0123456789abcdefABCDEF" for c in s)


def _placeholder(value):
    return str(value or "").strip() == "TO_BE_FILLED_BY_COORDINATOR"


def _upper_eq(a, b):
    return str(a or "").strip().upper() == str(b or "").strip().upper()


def validate_adapter_manifest(batch, files, job, manifest_path=None):
    if not (isinstance(batch, dict) and isinstance(files, dict) and isinstance(job, dict)):
        raise ValueError("AUTODRV manifest structure invalid")
    if batch.get("adapter") != ADAPTER:
        raise ValueError("AUTODRV adapter identity mismatch")
    if batch.get("technical_stage") != TECHNICAL_STAGE:
        raise ValueError("AUTODRV technical stage mismatch")
    if batch.get("scientific_scope") != "MODE1":
        raise ValueError("AUTODRV scientific scope must be MODE1")
    cid = batch.get("g0_qualification_contract") or batch.get("contract_id")
    prof = PROFILES.get(cid)
    if prof is None:
        raise ValueError("AUTODRV qualification contract mismatch")
    if batch.get("campaign_id") != prof["campaign_id"]:
        raise ValueError("AUTODRV campaign identity mismatch")
    if batch.get("operation_id") != prof["operation_id"]:
        raise ValueError("AUTODRV operation identity mismatch")
    if batch.get("stage") != 1:
        raise ValueError("AUTODRV stage must be 1")
    if batch.get("stage_kind") != prof["stage_kind"]:
        raise ValueError("AUTODRV stage kind mismatch")
    if batch.get("max_submissions") != 1:
        raise ValueError("AUTODRV max_submissions must be 1")
    if batch.get("automatic_retry") is not False:
        raise ValueError("AUTODRV automatic_retry must be false")
    if batch.get("remote_run_dir") != prof["run_dir"]:
        raise ValueError("AUTODRV remote run dir mismatch")
    jobs = batch.get("jobs") or []
    if len(jobs) != 1 or jobs[0] is not job:
        # allow job identity comparison separately
        if len(jobs) != 1:
            raise ValueError("AUTODRV requires exactly one job")
    if job.get("id") != prof["job"]:
        raise ValueError("AUTODRV job identity mismatch")
    if job.get("job_kind") != prof["job_kind"]:
        raise ValueError("AUTODRV job kind mismatch")
    if job.get("execution_mode") != prof["execution_mode"]:
        raise ValueError("AUTODRV execution mode mismatch")
    for key, expected in (("cpus", prof["cpus"]), ("memory_gb", prof["memory_gb"]),
                          ("walltime_hours", prof["walltime_hours"])):
        if job.get(key) != expected:
            raise ValueError("AUTODRV resource mismatch: " + key)
    if job.get("queue") != prof["queue"]:
        raise ValueError("AUTODRV queue mismatch")
    if job.get("execution") != prof["execution"]:
        raise ValueError("AUTODRV execution mode mismatch")
    if job.get("mpi", False) is not False or job.get("smp", False) is not False:
        raise ValueError("AUTODRV must be serial only")
    if job.get("max_submissions") != 1:
        raise ValueError("AUTODRV job max_submissions must be 1")
    if job.get("depends_on"):
        raise ValueError("AUTODRV job must have no dependencies")
    if not job.get("purpose"):
        raise ValueError("AUTODRV job purpose required")
    if job.get("input") != prof["bundle_filename"]:
        raise ValueError("AUTODRV job input must be bundle filename")
    if prof["bundle_filename"] not in files:
        raise ValueError("AUTODRV bundle not staged")
    if not _placeholder(prof["bundle_sha256"]) and not _upper_eq(files.get(prof["bundle_filename"]), prof["bundle_sha256"]):
        raise ValueError("AUTODRV bundle hash mismatch")
    if prof["pbs"] not in files:
        raise ValueError("AUTODRV PBS not staged")
    if not _placeholder(prof["pbs_sha256"]) and not _upper_eq(files.get(prof["pbs"]), prof["pbs_sha256"]):
        raise ValueError("AUTODRV PBS hash mismatch")
    if prof["notification_helper_filename"] not in files:
        raise ValueError("AUTODRV notification helper not staged")
    if not _placeholder(prof["notification_helper_sha256"]) and not _upper_eq(files.get(prof["notification_helper_filename"]), prof["notification_helper_sha256"]):
        raise ValueError("AUTODRV notification helper hash mismatch")
    # command exact guarded qsub
    expected_command = prof["command"]
    if job.get("command") != expected_command:
        raise ValueError("AUTODRV command mismatch")
    if not _placeholder(prof["command_sha256"]):
        import hashlib
        if str(job.get("command_sha256") or "").lower() != str(prof["command_sha256"]).lower():
            raise ValueError("AUTODRV command sha mismatch")
    # manifest sha if provided
    if not _placeholder(prof["manifest_sha256"]) and manifest_path is not None:
        try:
            data = open(manifest_path, "rb").read()
            import hashlib as _h
            if _h.sha256(data).hexdigest().upper() != prof["manifest_sha256"].upper():
                raise ValueError("AUTODRV manifest sha mismatch")
        except OSError:
            raise ValueError("AUTODRV manifest unreadable")
    # PBS bytes directives
    if manifest_path is not None:
        pbs_path = None
        try:
            pbs_path = __import__("pathlib").Path(manifest_path).resolve().parent / str(job.get("pbs"))
        except Exception:
            pbs_path = None
        if pbs_path is not None and pbs_path.is_file():
            text = pbs_path.read_text(encoding="utf-8-sig")
            required_substrings = [
                "#PBS -q entryq",
                f"#PBS -l select=1:ncpus=1:mem={int(prof['memory_gb'])}gb",
                f"#PBS -l walltime={int(prof['walltime_hours']):02d}:00:00",
                "#PBS -m abe",
                "pr21vyci@mailserver.tu-freiberg.de",
                "#PBS -r n",
                'cd "${RUN_DIR}"',
                "notification_load_config",
                "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023",
                "module load python/gcc/11.4.0/3.11.7",
                "notification_install_terminal_trap",
                "notify_start",
                "tar -xzf",
                prof["bundle_filename"],
                "${RUN_DIR}/bundle",
                "--mode real",
                "--repo-root",
                "--config",
                prof["config_filename"],
                "--run-dir",
                "--resume",
            ]
            for token in required_substrings:
                if token not in text:
                    raise ValueError("AUTODRV PBS missing required content: " + token)
            if "qsub" in text:
                raise ValueError("AUTODRV PBS must not invoke qsub")
    return True


def validate_adapter_preflight(proof, batch, files, job):
    if not isinstance(proof, dict):
        raise ValueError("AUTODRV preflight proof invalid")
    cid = (batch.get("g0_qualification_contract") or batch.get("contract_id")) if isinstance(batch, dict) else None
    prof = PROFILES.get(cid)
    if prof is None:
        raise ValueError("AUTODRV qualification contract mismatch")
    if proof.get("passed") is not True:
        raise ValueError("AUTODRV preflight not passed")
    if proof.get("pbs_email_verified") is not True:
        raise ValueError("AUTODRV PBS email not verified")
    if proof.get("telegram_verified") is not True:
        raise ValueError("AUTODRV telegram not verified")
    if not _is_hex64(proof.get("candidate_manifest_sha256")):
        raise ValueError("AUTODRV candidate manifest sha invalid")
    if not _is_hex64(proof.get("batch_spec_sha256")):
        raise ValueError("AUTODRV batch spec sha invalid")
    if proof.get("file_hashes") != files:
        raise ValueError("AUTODRV preflight file hashes mismatch")
    dc = (proof.get("datachecks") or {}).get(job.get("id"), {})
    if not isinstance(dc, dict):
        raise ValueError("AUTODRV datacheck missing")
    if dc.get("status") != "AUTODRV_ENV_PASS":
        raise ValueError("AUTODRV datacheck status mismatch")
    if dc.get("input_sha256") != files.get(job.get("input")):
        raise ValueError("AUTODRV datacheck input hash mismatch")
    env = dc.get("python_env")
    if "PYOK" not in str(env or "").upper():
        raise ValueError("AUTODRV python_env missing PYOK")
    if not _upper_eq(proof.get("candidate_manifest_sha256"), prof["manifest_sha256"]):
        raise ValueError("AUTODRV preflight manifest sha mismatch")
    if not _is_hex64(proof.get("authorized_command_sha256")) or not _upper_eq(
            proof.get("authorized_command_sha256"), prof["command_sha256"]):
        raise ValueError("AUTODRV preflight command sha mismatch")
    # DSH check fields
    dsh_ok = (
        proof.get("dsh_check") in ("PASS", True, "OK")
        or proof.get("dsh_verified") is True
        or proof.get("dsh_status") in ("PASS", "OK")
        or dc.get("dsh_check") in ("PASS", True, "OK")
    )
    if not dsh_ok:
        raise ValueError("AUTODRV DSH check failed")
    # PBS/bash syntax
    syntax_ok = (
        proof.get("pbs_syntax") in ("PASS", True, "OK")
        or proof.get("bash_syntax") in ("PASS", True, "OK")
        or proof.get("pbs_syntax_ok") is True
        or proof.get("bash_syntax_ok") is True
        or dc.get("pbs_syntax") in ("PASS", True, "OK")
    )
    if not syntax_ok:
        raise ValueError("AUTODRV PBS/bash syntax check failed")
    # notification evidence
    notif_ok = bool(proof.get("notification_evidence") or proof.get("notification_verified")
                    or proof.get("email_evidence") or proof.get("telegram_verified") is True
                    or dc.get("notification_evidence"))
    if not notif_ok:
        raise ValueError("AUTODRV notification evidence missing")
    return True
