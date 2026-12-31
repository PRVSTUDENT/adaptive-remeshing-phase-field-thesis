$ErrorActionPreference='Stop'
$sha='69630dd67781bc7764c24d44a801138e970d1cdd'; $base="https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$sha/"
$paths=@(
 'results/validation/adaptive_increment_controller_v1/final_1432575_harvest_20261231/C2_PREDICTIVE_V2_1432575_FINAL_HARVEST_IMAGES_MANIFEST_20261231.json',
 'results/validation/adaptive_increment_controller_v1/final_1432575_harvest_20261231/C2_PREDICTIVE_V2_1432575_FINAL_HARVEST_2x2_COMPOSITE_20261231.png',
 'results/validation/adaptive_increment_controller_v1/final_1432575_harvest_20261231/C2_PREDICTIVE_V2_1432575_FINAL_CYCLE09_ATT02_ACCEPTED_mesh_only.png',
 'results/validation/adaptive_increment_controller_v1/final_1432575_harvest_20261231/C2_PREDICTIVE_V2_1432575_FINAL_CYCLE09_ATT02_ACCEPTED_damage_only.png',
 'results/validation/adaptive_increment_controller_v1/final_1432575_harvest_20261231/C2_PREDICTIVE_V2_1432575_FINAL_RF_u_VS_FIXED_OVERLAY_20261231.png',
 'results/validation/adaptive_increment_controller_v1/final_1432575_harvest_20261231/C2_PREDICTIVE_V2_1432575_FINAL_RF_u_VS_FIXED_FROM_ZERO_20261231.csv',
 'results/validation/adaptive_increment_controller_v1/final_1432575_harvest_20261231/C2_PREDICTIVE_V2_1432575_FINAL_RF_u_VS_FIXED_METRICS_20261231.json',
 'results/validation/adaptive_increment_controller_v1/HARVEST_1432575_REPORT_20261231.json',
 'results/validation/adaptive_increment_controller_v1/CASE3_DOCUMENTED_SNAP_DIAGNOSIS_FIX_20261231.json',
 'results/validation/adaptive_increment_controller_v1/CASE3_C9CONT_SUBMISSION_RECEIPT_20261231.json',
 'results/validation/adaptive_increment_controller_v1/CASE3_C9CONT_CONFIG_PACKAGE_BUILD_20261231.json',
 'results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_consolidated_v2_d030_reduced_fresh_r1_c9cont_c1.json',
 'results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case3_consolidated_v2_d030_lpc_c4_c9cont_c1.json',
 'results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v3_r1.json',
 'results/validation/adaptive_increment_controller_v1/C2_PREDICTIVE_V3_OFFLINE_20261231/PREDICTIVE_V3_OFFLINE_REPLAY_20261231.json',
 'results/validation/adaptive_increment_controller_v1/C2_PREDICTIVE_V3_OFFLINE_20261231/STEP0_HASH_VERIFY_20261231.json',
 'results/validation/adaptive_increment_controller_v1/C2_PREDICTIVE_V3_R1_SUBMISSION_RECEIPT_20261231.json',
 'results/validation/adaptive_increment_controller_v1/C2_PREDICTIVE_V3_R1_PACKAGE_BUILD_20261231.json',
 'results/validation/adaptive_increment_controller_v1/tests/test_predictive_v3_20261231.py',
 'results/validation/adaptive_increment_controller_v1/tests/test_documented_snap_case3_stop_chains_v1.py'
)
$results=@(); foreach($p in $paths){$code=(& curl.exe -s -L -o NUL -w '%{http_code}' ($base+$p)); $results+=[pscustomobject]@{path=$p;url=$base+$p;http_status=[int]$code}; Write-Output ($code+' '+$p)}
$all=@($results | Where-Object {$_.http_status -eq 200}).Count -eq $results.Count
[pscustomobject]@{schema='FINAL_HARVEST_LINK_VERIFICATION_20261231';commit=$sha;all_http_200=$all;count=$results.Count;checked=$results} | ConvertTo-Json -Depth 6 | Set-Content 'results\validation\adaptive_increment_controller_v1\FINAL_HARVEST_LINK_VERIFICATION_20261231.json' -Encoding UTF8
Write-Output ('ALL_HTTP_200 '+$all+' COUNT '+$results.Count)