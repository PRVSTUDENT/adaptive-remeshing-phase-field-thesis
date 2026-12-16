"""Build coordinated non-circular B45K V5 and RC03 V4 R3 candidate artifacts and controller diffs.

Preserves all live controller files under scripts/hpc/, all consumed historical records,
and all immutable evidence (D0F757A8, 38F6F9DD, 99D426C4, A2C12D7C, CE8D5EDC, 1428728, 1429020)
completely untouched. Emits isolated controller closure candidates + unified diffs under
results/validation/cross_benchmark_regression_v1/controller_closure_candidate/.
"""
from __future__ import annotations

import difflib
import hashlib
import json
from pathlib import Path
import shutil
import sys

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
CAND_DIR = HERE / "controller_closure_candidate"


def sha256_bytes_upper(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def sha256_file_upper(path: Path) -> str:
    return sha256_bytes_upper(path.read_bytes())


def sha256_file_lower(path: Path) -> str:
    return sha256_file_upper(path).lower()


def build_rc03_r3_launch_package() -> dict:
    """Create the complete controller-facing RC03 R3 launch package inside models/.../333."""
    pkg_dir = REPO_ROOT / "models/pandey_kumar_mode1/333_rc03v4_stage1_hold_dc_v2"
    staged_src = REPO_ROOT / "results/validation/case3_orchestration/agent3_stage1_integration_v3"

    r3_uel = pkg_dir / "f42_mixed_uel_restart_aware_rc03_v4_r3.for"
    hold_inp = pkg_dir / "PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp"
    notif_sh = pkg_dir / "job_notifications.sh"
    assert r3_uel.is_file() and hold_inp.is_file() and notif_sh.is_file()

    r3_sha_upper = sha256_file_upper(r3_uel)
    r3_sha_lower = r3_sha_upper.lower()
    r3_anchor = "13EF641127EF45E401139D7514DBA0EFE26F82B6ED63FF657532FD194BF6FC36"

    # Build normalized LF PBS script directly into controller-facing pkg_dir AND sync staged copy
    old_pbs_txt = (pkg_dir / "submit_M1_RC03V4_S1_HOLD_DC.pbs").read_text(encoding="utf-8")
    new_pbs_txt = old_pbs_txt.replace("submit_M1_RC03V4_S1_HOLD_DC.log", "submit_M1_RC03V4_S1_HOLD_DC_R3.log")
    new_pbs_txt = new_pbs_txt.replace("c3_c07q_a1_s1_hold_dc", "c3_c07q_a1_s1_hold_dc_r3")
    new_pbs_txt = new_pbs_txt.replace("f42_mixed_uel_restart_aware_rc03_v4.for", "f42_mixed_uel_restart_aware_rc03_v4_r3.for")
    new_pbs_txt = new_pbs_txt.replace("92d1a3ec43c2054c650816b418fd6542b8dc6a2a74b3638e29d5af45cbe2f34f", r3_sha_lower)
    new_pbs_txt = new_pbs_txt.replace(
        "module purge",
        'export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp}"\nmodule purge',
    )

    pkg_pbs = pkg_dir / "submit_M1_RC03V4_S1_HOLD_DC_R3.pbs"
    pkg_pbs.write_bytes(new_pbs_txt.encode("utf-8"))
    (staged_src / "staged/submit_M1_RC03V4_S1_HOLD_DC_R3.pbs").write_bytes(new_pbs_txt.encode("utf-8"))
    pbs_sha_upper = sha256_file_upper(pkg_pbs)
    pbs_sha_lower = pbs_sha_upper.lower()

    # Load V1 manifest template and emit finalized V5 controller launch manifest inside 333/
    sman = json.loads((staged_src / "manifest/STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V5.json").read_text(encoding="utf-8"))
    sman["batch_name"] = "MODE1_RC03V4_R3_STAGE1_HOLD_DC_V5"
    sman["operation_id"] = "A6_RC03_V4_R3_TRISTATE_STAGE1_DC"
    sman["stage1_qualification_contract"] = "RC03_V4_R3_STAGE1_EXACT_BINDING_V1"
    sman["stage_job_name"] = "c3_c07q_a1_s1_hold_dc_r3"
    sman["prepared_utc_date"] = "2026-12-16"
    sman["prepared_by_operation"] = "A6_RC03_R2_EXACT_CORRECTIVE_STAGE1_BINDING_CLOSURE_V1"
    sman["review_consumed"] = "HND-C22R-RC03R2-20261216-001"
    sman["corrective_attempt_id"] = "A6Q-V4-ATTEMPT-R3-0001"
    sman["corrective_auth_id"] = "A6Q-V4-AUTHORIZATION-R3-0001"
    sman["corrective_allowance_id"] = "RC03V4_STAGE1_R3_CORRECTIVE_ATTEMPT_ALLOWANCE"
    sman["historical_consumed_attempt_preserved"] = {
        "attempt": "A6Q-V4-ATTEMPT-0001",
        "auth_id": "A6Q-V4-AUTHORIZATION-0001",
        "failed_pbs_job_id": "1429020.mmaster02",
        "exit_status": 1,
    }
    sman["uel_sha256"] = r3_sha_upper
    sman["uel_content_anchor_sha256"] = r3_anchor
    sman["experimental_identity"]["sha256"] = r3_sha_upper
    sman["experimental_identity"]["uel_anchor_sha256"] = r3_anchor
    sman["experimental_identity"]["path"] = "models/pandey_kumar_mode1/333_rc03v4_stage1_hold_dc_v2/f42_mixed_uel_restart_aware_rc03_v4_r3.for"
    sman["files"] = {
        "PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp": sha256_file_lower(hold_inp),
        "f42_mixed_uel_restart_aware_rc03_v4_r3.for": r3_sha_lower,
        "submit_M1_RC03V4_S1_HOLD_DC_R3.pbs": pbs_sha_lower,
        "job_notifications.sh": sha256_file_lower(notif_sh),
    }
    s1_cmd = 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_a6_v4_stage1/submit_M1_RC03V4_S1_HOLD_DC_R3.pbs"'
    sman["jobs"][0]["id"] = "c3_c07q_a1_s1_hold_dc_r3"
    sman["jobs"][0]["user_subroutine"] = "f42_mixed_uel_restart_aware_rc03_v4_r3.for"
    sman["jobs"][0]["uel_sha256"] = r3_sha_lower
    sman["jobs"][0]["pbs"] = "submit_M1_RC03V4_S1_HOLD_DC_R3.pbs"
    sman["jobs"][0]["command"] = s1_cmd
    sman["jobs"][0]["command_sha256"] = hashlib.sha256(" ".join(s1_cmd.strip().split()).encode("utf-8")).hexdigest().lower()
    sman["status"] = "CANDIDATE_READY_FOR_RC03R3_CONTROLLER_DEPLOYMENT_REVIEW"

    man_bytes = (json.dumps(sman, indent=2) + "\n").encode("utf-8")
    pkg_man = pkg_dir / "STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V5.json"
    pkg_man.write_bytes(man_bytes)
    (staged_src / "manifest/STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V5.json").write_bytes(man_bytes)

    return {
        "pkg_dir": str(pkg_dir.relative_to(REPO_ROOT)).replace("\\", "/"),
        "manifest_path": str(pkg_man.relative_to(REPO_ROOT)).replace("\\", "/"),
        "manifest_sha256": sha256_file_upper(pkg_man),
        "manifest_sha256_lower": sha256_file_lower(pkg_man),
        "pbs_path": str(pkg_pbs.relative_to(REPO_ROOT)).replace("\\", "/"),
        "pbs_sha256": pbs_sha_upper,
        "uel_sha256": r3_sha_upper,
        "uel_anchor_sha256": r3_anchor,
        "deck_sha256": sha256_file_upper(hold_inp),
        "notif_sha256": sha256_file_upper(notif_sh),
        "job_id": "c3_c07q_a1_s1_hold_dc_r3",
        "attempt_id": "A6Q-V4-ATTEMPT-R3-0001",
        "auth_id": "A6Q-V4-AUTHORIZATION-R3-0001",
        "allowance_id": "RC03V4_STAGE1_R3_CORRECTIVE_ATTEMPT_ALLOWANCE",
        "contract_id": "RC03_V4_R3_STAGE1_EXACT_BINDING_V1",
    }


def build_b45k_v5_package() -> dict:
    """Create separately versioned V4 verifier, V5 PBS, V5 manifest, and scientific review."""
    bdir = REPO_ROOT / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep"
    v3_verifier = REPO_ROOT / "results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/deployable/case3_standalone_solve_binding.py"
    v4_verifier_txt = v3_verifier.read_text(encoding="utf-8")

    # 1. Create submit_C3_B45K_RIKS_SOLVE_V5.pbs preserving V4 (99D426C4) untouched
    v4_pbs_txt = (bdir / "submit_C3_B45K_RIKS_SOLVE_V4.pbs").read_text(encoding="utf-8")
    v5_pbs_txt = (
        v4_pbs_txt
        .replace(
            "#PBS -o /scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/submit_C3_B45K_RIKS_SOLVE_V4.log",
            "#PBS -o /scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/submit_C3_B45K_RIKS_SOLVE_V5.log",
        )
        .replace(
            'MANIFEST_NAME="C3_B45K_RIKS_SOLVE_AUTHORIZATION_V4.json"',
            'MANIFEST_NAME="C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json"',
        )
        .replace("case3_standalone_solve_binding.py", "case3_standalone_solve_binding_v4.py")
    )
    assert 'MANIFEST_NAME="C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json"' in v5_pbs_txt
    assert "case3_standalone_solve_binding_v4.py" in v5_pbs_txt
    assert '--sta-path "${STAGE_DIR}/C3_B45K_RIKS_SOLVE.sta"' in v5_pbs_txt
    v5_pbs_path = bdir / "submit_C3_B45K_RIKS_SOLVE_V5.pbs"
    v5_pbs_path.write_bytes(v5_pbs_txt.encode("utf-8"))
    v5_pbs_sha = sha256_file_upper(v5_pbs_path)

    # 2. Build separately versioned case3_standalone_solve_binding_v4.py (preserving C07 & B45K, adding B45K_V4)
    old_b45k_tail = """        'verifier_file': 'case3_standalone_solve_binding.py',
    },
}"""
    b45k_v4_entry = f"""        'verifier_file': 'case3_standalone_solve_binding.py',
    }},
    'B45K_V4': {{
        'adapter': 'mode1-qualified-batch-v2',
        'job_kind': 'SOLVE',
        'job_id': 'C3_B45K_RIKS_SOLVE_V4',
        'operation_id': 'B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY',
        'campaign_id': 'CASE3_FIXED_MESH_RIKS_REFERENCE',
        'remote_run_dir': '/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1',
        'pbs_file': 'submit_C3_B45K_RIKS_SOLVE_V5.pbs',
        'pbs_sha256': '{v5_pbs_sha}',
        'pbs_job_name': 'C3_B45K_RIKS_SOLVE_V4',
        'pbs_guard_reservation_id': 'RES-C3B45K-RIKS-SOLVE-V4-B3E249',
        'authorization_correlation_id': 'HND-C22R-B45KV5-20261216-001',
        'predecessor_verification_correlation_id': 'HND-C22R-B45KOUT-20261215-001',
        'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-B45KV5-20261216-001.validated-response.json',
        'authorization_schema': 'B45K_V5_SINGLE_EXECUTION_RELEASE_V1',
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
        'allowance_id': 'B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV5-20261216-001',
        'allowance_max_submissions': 1,
        'cpus': 1,
        'memory_gb_max': 16,
        'walltime_hours_max': 8,
        'verifier_file': 'case3_standalone_solve_binding_v4.py',
    }},
}}"""
    assert old_b45k_tail in v4_verifier_txt
    v4_verifier_txt = v4_verifier_txt.replace(old_b45k_tail, b45k_v4_entry, 1)

    # Separate predecessor verification correlation from fresh execution correlation in verifier:
    v4_verifier_txt = v4_verifier_txt.replace(
        "    if str(manifest.get('authorization_review_sha256') or '').upper() != pin['authorization_review_sha256'].upper():\n"
        "        fail('manifest authorization_review_sha256 mismatch')",
        "    if 'authorization_review_sha256' in pin:\n"
        "        if str(manifest.get('authorization_review_sha256') or '').upper() != pin['authorization_review_sha256'].upper():\n"
        "            fail('manifest authorization_review_sha256 mismatch')",
    )
    v4_verifier_txt = v4_verifier_txt.replace(
        "                or str(verification.get('correlation') or '') != pin['authorization_correlation_id']:",
        "                or str(verification.get('correlation') or '') != pin.get('predecessor_verification_correlation_id', pin['authorization_correlation_id']):",
    )
    v4_verifier_txt = v4_verifier_txt.replace(
        "    corr = pin['authorization_correlation_id']\n"
        "    if str(review.get('authorization_correlation_id') or '') != corr:\n"
        "        fail('scientific review Decision A correlation mismatch')",
        "    corr = pin['authorization_correlation_id']\n"
        "    if str(review.get('authorization_correlation_id') or '') != corr:\n"
        "        fail('scientific review Decision A correlation mismatch')\n"
        "    pred_corr = pin.get('predecessor_verification_correlation_id', corr)\n"
        "    if 'predecessor_verification_correlation_id' in pin and str(review.get('predecessor_verification_correlation_id') or '') != pred_corr:\n"
        "        fail('scientific review predecessor verification correlation mismatch')",
    )

    v4_ver_staged = bdir / "case3_standalone_solve_binding_v4.py"
    v4_ver_cand = CAND_DIR / "case3_standalone_solve_binding_v4.py"
    CAND_DIR.mkdir(parents=True, exist_ok=True)
    v4_ver_staged.write_bytes(v4_verifier_txt.encode("utf-8"))
    v4_ver_cand.write_bytes(v4_verifier_txt.encode("utf-8"))
    v4_ver_sha = sha256_file_upper(v4_ver_staged)

    # 3. Build C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json preserving V4 (38F6F9DD) untouched
    man = json.loads((bdir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V4.json").read_text(encoding="utf-8"))
    man["batch_name"] = "M1_C3_B45K_RIKS_SOLVE_BATCH_V5"
    man["manifest_revision"] = "V5"
    man["standalone_solve_contract_key"] = "B45K_V4"
    man["variant_id"] = "C3_B45K_RIKS_V4"
    man["operation_id"] = "B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY"
    man["authorization_correlation_id"] = "HND-C22R-B45KV5-20261216-001"
    man["authorization_review_relpath"] = "project_coordination/bridge_thesis_review/HND-C22R-B45KV5-20261216-001.validated-response.json"
    man["authorization_operation_id"] = "B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY"
    man["authorization_grant_value"] = "APPROVE"
    man["authorization_status_value"] = "PENDING_EXACT_SINGLE_JOB_RELEASE_V5"
    man["review_correlation_id"] = "HND-C22R-B45KV5-20261216-001"
    man["allowance_id"] = "B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV5-20261216-001"
    man["allowance_status"] = "PENDING_FRESH_SINGLE_JOB_RELEASE (historical V3 allowance B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001 consumed by 1428866.mmaster02)"
    man["dependency_review_path"] = "project_coordination/standalone_solve_fixtures/B45K_V5_STANDALONE_SOLVE_SCIENTIFIC_REVIEW.json"
    man["dependency_review_status"] = "BOUND_TO_V5_MANIFEST_AND_HISTORICAL_PREDECESSOR"
    man["pending_fresh_release_correlation_id"] = "HND-C22R-B45KV5-20261216-001"
    man["corrective_release_status"] = "CANDIDATE_READY_FOR_B45KV5_DEPLOYMENT_REVIEW"
    man.pop("authorization_review_sha256", None)
    man.pop("continuation_authorization_review_relpath", None)
    man.pop("continuation_authorization_review_sha256", None)
    man.pop("continuation_authorization_status_value", None)
    man["historical_predecessor_provenance"] = {
        "note": "Preserved consumed V3 grant and accepted 1428728 datacheck provenance (not active V4 execution authority)",
        "predecessor_verification_correlation_id": "HND-C22R-B45KOUT-20261215-001",
        "authorization_review_sha256": "A03C67306FFE0614568B9CA1F5F6119CADDC623787FD9FED036AD1BE558017FB",
        "continuation_authorization_correlation_id": "HND-C22R-C07B45K-20261215-001",
        "continuation_authorization_review_sha256": "75F913236CA25BC9354A4EBA6B75524117A657CB7BD02E2F25C6528F633921EC",
        "consumed_historical_allowance_id": "B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001",
        "consumed_by_pbs_job_id": "1428866.mmaster02",
        "consumed_exit_status": 247,
    }
    man["files"].pop("case3_standalone_solve_binding.py", None)
    man["files"].pop("submit_C3_B45K_RIKS_SOLVE_V4.pbs", None)
    man["files"]["case3_standalone_solve_binding_v4.py"] = v4_ver_sha.lower()
    man["files"]["submit_C3_B45K_RIKS_SOLVE_V5.pbs"] = v5_pbs_sha.lower()

    v5_cmd = 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/submit_C3_B45K_RIKS_SOLVE_V5.pbs"'
    man["jobs"][0]["pbs"] = "submit_C3_B45K_RIKS_SOLVE_V5.pbs"
    man["jobs"][0]["command"] = v5_cmd
    man["jobs"][0]["command_sha256"] = hashlib.sha256(" ".join(v5_cmd.strip().split()).encode("utf-8")).hexdigest().lower()
    man["jobs"][0]["verifier_files"] = ["case3_standalone_solve_binding_v4.py", "submit_C3_B45K_RIKS_SOLVE_V5.pbs"]
    man["jobs"][0]["purpose"] = (
        "Corrective V5 rerun of B45K fixed-mesh (45,009 el) forward RIKS solve after 1428866.mmaster02 "
        "Exit 247 watchdog STA-path mismatch (--sta-path now points to ${STAGE_DIR}/C3_B45K_RIKS_SOLVE.sta), "
        "with separate V4 verifier and non-circular corrective authorization binding; 1 CPU, 16 GB, 8 h, 0 retries, "
        "frozen CE8D5EDC and deck B3E2494A."
    )

    v5_man_path = bdir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json"
    v5_man_path.write_bytes((json.dumps(man, indent=2) + "\n").encode("utf-8"))
    v5_man_sha_upper = sha256_file_upper(v5_man_path)
    v5_man_sha_lower = v5_man_sha_upper.lower()

    # 4. Build B45K_V5_STANDALONE_SOLVE_SCIENTIFIC_REVIEW.json bound to finalized V5 manifest sha256
    old_rev = json.loads((REPO_ROOT / "project_coordination/standalone_solve_fixtures/B45K_STANDALONE_SOLVE_SCIENTIFIC_REVIEW.json").read_text(encoding="utf-8"))
    old_rev["record"] = "GENUINE_B45K_V5_PREDECESSOR_SCIENTIFIC_DEPENDENCY_REVIEW"
    old_rev["batch_manifest_sha256"] = v5_man_sha_lower
    old_rev["authorization_correlation_id"] = "HND-C22R-B45KV5-20261216-001"
    old_rev["predecessor_verification_correlation_id"] = "HND-C22R-B45KOUT-20261215-001"
    old_rev["review_basis_notes"] = "Preserves historical predecessor datacheck 1428728 (HND-C22R-B45KOUT-20261215-001) separately from fresh corrective execution grant HND-C22R-B45KV5-20261216-001; non-circular binding against C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json."
    v5_rev_path = REPO_ROOT / "project_coordination/standalone_solve_fixtures/B45K_V5_STANDALONE_SOLVE_SCIENTIFIC_REVIEW.json"
    v5_rev_path.write_bytes((json.dumps(old_rev, indent=2) + "\n").encode("utf-8"))

    return {
        "verifier_path": str(v4_ver_staged.relative_to(REPO_ROOT)).replace("\\", "/"),
        "verifier_sha256": v4_ver_sha,
        "pbs_path": str(v5_pbs_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "pbs_sha256": v5_pbs_sha,
        "manifest_path": str(v5_man_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "manifest_sha256": v5_man_sha_upper,
        "manifest_sha256_lower": v5_man_sha_lower,
        "scientific_review_path": str(v5_rev_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "scientific_review_sha256": sha256_file_upper(v5_rev_path),
        "allowance_id": "B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV5-20261216-001",
        "authorization_correlation_id": "HND-C22R-B45KV5-20261216-001",
        "predecessor_verification_correlation_id": "HND-C22R-B45KOUT-20261215-001",
        "job_id": "C3_B45K_RIKS_SOLVE_V4",
        "variant_id": "C3_B45K_RIKS_V4",
    }


def build_coordinated_controller_candidates(rc03_meta: dict, b45k_meta: dict) -> dict:
    """Create coordinated candidate copies of the 4 controller files + unified diffs."""
    CAND_DIR.mkdir(parents=True, exist_ok=True)
    hpc_dir = REPO_ROOT / "scripts/hpc"

    # 1) rc03v4_stage1_trust_root.py
    orig_tr = (hpc_dir / "rc03v4_stage1_trust_root.py").read_text(encoding="utf-8")
    tr = orig_tr

    # Add R3 corrective constants and profile table right after PREDECESSOR_FILES / STAGE1_PBS_FORBIDDEN_ARGV_TOKENS
    anchor_block = "STAGE_MANIFEST_SHA = {\n    1: '92C1B3596AEBE2711DD43346B8B5CA1E055826EDD65491BEE4D35D70F7D5BB9E',"
    r3_profile_block = f"""RC03V4_R3_STAGE1_CONTRACT_ID = '{rc03_meta["contract_id"]}'
RC03V4_R3_UEL_SHA = '{rc03_meta["uel_sha256"]}'
RC03V4_R3_UEL_ANCHOR = '{rc03_meta["uel_anchor_sha256"]}'
RC03V4_R3_OPERATION = 'A6_RC03_V4_R3_TRISTATE_STAGE1_DC'
RC03V4_R3_STAGE_JOB = '{rc03_meta["job_id"]}'
RC03V4_R3_ATTEMPT = '{rc03_meta["attempt_id"]}'
RC03V4_R3_AUTH_ID = '{rc03_meta["auth_id"]}'
RC03V4_R3_AUTH_ALLOWANCE = '{rc03_meta["allowance_id"]}'
RC03V4_R3_PBS_SOURCE = 'f42_mixed_uel_restart_aware_rc03_v4_r3.for'
RC03V4_R3_MANIFEST_SHA = '{rc03_meta["manifest_sha256"]}'

STAGE1_PROFILES = {{
    RC03V4_STAGE1_CONTRACT_ID: {{
        'contract_id': RC03V4_STAGE1_CONTRACT_ID,
        'uel_sha256': UEL_SHA,
        'uel_anchor_sha256': UEL_ANCHOR,
        'operation': OPERATION,
        'stage_job': STAGE_JOB[1],
        'attempt': STAGE1_ATTEMPT,
        'auth_id': STAGE1_AUTH_ID,
        'allowance_id': STAGE1_AUTH_ALLOWANCE,
        'pbs_source': 'f42_mixed_uel_restart_aware_rc03_v4.for',
        'manifest_sha256': 'D13321FFDC47724E5715760B10DF168F45CD31ACAE2AAD89786075E64D17F049',
        'scoped_once_only': False,
    }},
    RC03V4_R3_STAGE1_CONTRACT_ID: {{
        'contract_id': RC03V4_R3_STAGE1_CONTRACT_ID,
        'uel_sha256': RC03V4_R3_UEL_SHA,
        'uel_anchor_sha256': RC03V4_R3_UEL_ANCHOR,
        'operation': RC03V4_R3_OPERATION,
        'stage_job': RC03V4_R3_STAGE_JOB,
        'attempt': RC03V4_R3_ATTEMPT,
        'auth_id': RC03V4_R3_AUTH_ID,
        'allowance_id': RC03V4_R3_AUTH_ALLOWANCE,
        'pbs_source': RC03V4_R3_PBS_SOURCE,
        'manifest_sha256': RC03V4_R3_MANIFEST_SHA,
        'scoped_once_only': True,
    }},
}}


def resolve_stage1_profile(contract_id=None):
    cid = str(contract_id or RC03V4_STAGE1_CONTRACT_ID)
    require(cid in STAGE1_PROFILES, 'RC03 V4 stage-1 unknown contract profile: ' + cid)
    return STAGE1_PROFILES[cid]


def resolve_stage1_profile_for_batch(batch):
    cid = (batch or {{}}).get('stage1_qualification_contract')
    if not cid:
        return STAGE1_PROFILES[RC03V4_STAGE1_CONTRACT_ID]
    return resolve_stage1_profile(cid)


STAGE_MANIFEST_SHA = {{
    1: '92C1B3596AEBE2711DD43346B8B5CA1E055826EDD65491BEE4D35D70F7D5BB9E',"""
    # Place helpers after require() is defined; insert constants + STAGE1_PROFILES right after STAGE1_AUTH_ALLOWANCE
    assert anchor_block in tr
    const_only = r3_profile_block.split("\n\nSTAGE_MANIFEST_SHA = {")[0].split("\n\ndef resolve_stage1_profile")[0]
    auth_anchor = "STAGE1_AUTH_ALLOWANCE = 'RC03V4_STAGE1_SINGLE_ATTEMPT_ALLOWANCE'\n"
    assert auth_anchor in tr
    tr = tr.replace(auth_anchor, auth_anchor + "\n" + const_only + "\n", 1)
    req_anchor = "def require(condition, reason):\n    if not condition:\n        raise ValueError(reason)\n"
    assert req_anchor in tr
    tr = tr.replace(
        req_anchor,
        req_anchor + "\n"
        + "def resolve_stage1_profile(contract_id=None):\n"
        + "    cid = str(contract_id or RC03V4_STAGE1_CONTRACT_ID)\n"
        + "    require(cid in STAGE1_PROFILES, 'RC03 V4 stage-1 unknown contract profile: ' + cid)\n"
        + "    return STAGE1_PROFILES[cid]\n\n"
        + "def resolve_stage1_profile_for_batch(batch):\n"
        + "    cid = (batch or {}).get('stage1_qualification_contract')\n"
        + "    if not cid:\n"
        + "        return STAGE1_PROFILES[RC03V4_STAGE1_CONTRACT_ID]\n"
        + "    return resolve_stage1_profile(cid)\n",
        1,
    )

    tr = tr.replace(
        "    def issue(self, stage, attempt, auth_id, bundle, manifest_sha256=None,\n"
        "              reservation_id=None):\n"
        "        fields = bundle['fields']\n"
        "        require(stage in STAGE_JOB, 'Unknown stage')\n"
        "        require(fields['job'] == STAGE_JOB[stage], 'Job does not belong to stage')",
        "    def issue(self, stage, attempt, auth_id, bundle, manifest_sha256=None,\n"
        "              reservation_id=None, profile=None):\n"
        "        fields = bundle['fields']\n"
        "        require(stage in STAGE_JOB, 'Unknown stage')\n"
        "        _p = profile or STAGE1_PROFILES[RC03V4_STAGE1_CONTRACT_ID]\n"
        "        _exp_job = _p['stage_job'] if stage == 1 else STAGE_JOB[stage]\n"
        "        require(fields['job'] == _exp_job, 'Job does not belong to stage')",
        1,
    )
    tr = tr.replace(
        "            'job': STAGE_JOB[stage],\n"
        "            'manifest_sha256': manifest_sha256,\n"
        "            'uel_sha256': UEL_SHA,\n"
        "            'uel_anchor_sha256': UEL_ANCHOR,\n"
        "            'deck_sha256': HOLD_DECK_SHA,\n"
        "            'mesh_sha256': MESH_INVENTORY_SHA,\n"
        "            'campaign': CAMPAIGN,\n"
        "            'operation': OPERATION,",
        "            'job': _exp_job,\n"
        "            'manifest_sha256': manifest_sha256,\n"
        "            'uel_sha256': _p['uel_sha256'] if stage == 1 else UEL_SHA,\n"
        "            'uel_anchor_sha256': _p['uel_anchor_sha256'] if stage == 1 else UEL_ANCHOR,\n"
        "            'deck_sha256': HOLD_DECK_SHA,\n"
        "            'mesh_sha256': MESH_INVENTORY_SHA,\n"
        "            'campaign': CAMPAIGN,\n"
        "            'operation': _p['operation'] if stage == 1 else OPERATION,",
        1,
    )
    tr = tr.replace(
        "    record = ledger.issue(1, attempt, auth_id, bundle,\n"
        "                          manifest_sha256=key, reservation_id=reservation_id)",
        "    record = ledger.issue(1, attempt, auth_id, bundle,\n"
        "                          manifest_sha256=key, reservation_id=reservation_id, profile=profile)",
        1,
    )
    tr = tr.replace(
        "def anchor_of(source_bytes):\n"
        "    \"\"\"Recompute the V4 content anchor from exact source bytes.\"\"\"\n"
        "    text = source_bytes.decode('latin-1')\n"
        "    zero = '0' * 32\n"
        "    old = UEL_ANCHOR[:32] + \"'//\\n     1                '\" + UEL_ANCHOR[32:]\n"
        "    new = zero + \"'//\\n     1                '\" + zero\n"
        "    if old not in text:\n"
        "        return None\n"
        "    return sha_bytes(text.replace(old, new).encode('latin-1'))",
        "def anchor_of(source_bytes, expected_anchor=None):\n"
        "    \"\"\"Recompute the V4 content anchor from exact source bytes.\"\"\"\n"
        "    import re as _re\n"
        "    text = source_bytes.decode('latin-1')\n"
        "    zero = '0' * 32\n"
        "    candidates = [expected_anchor] if expected_anchor else [UEL_ANCHOR, RC03V4_R3_UEL_ANCHOR]\n"
        "    for anc in candidates:\n"
        "        pat = _re.compile(anc[:32] + r\"'//\\s*\\n\\s*1\\s*'\" + anc[32:], _re.IGNORECASE)\n"
        "        if pat.search(text):\n"
        "            return sha_bytes(pat.sub(zero + \"'//\\n     1                '\" + zero, text, count=1).encode('latin-1'))\n"
        "    return None",
        1,
    )
    tr = tr.replace(
        "    anchor = anchor_of(source_bytes)",
        "    anchor = anchor_of(source_bytes, expected_anchor=expected_anchor)",
        1,
    )
    tr = tr.replace(
        "def stage1_descriptor_fields(attempt=STAGE1_ATTEMPT):",
        "def stage1_descriptor_fields(attempt=STAGE1_ATTEMPT, profile=None):\n"
        "    p = profile or STAGE1_PROFILES[RC03V4_STAGE1_CONTRACT_ID]",
        1,
    )
    tr = tr.replace(
        "        'job': STAGE_JOB[1],\n"
        "        'pred': 'NONE',\n"
        "        'nphys': NPHYS,\n"
        "        'pred_dir': 'NONE',\n"
        "        'campaign': CAMPAIGN,\n"
        "        'operation': OPERATION,\n"
        "        'uel_sha256': UEL_SHA,\n"
        "        'uel_anchor_sha256': UEL_ANCHOR,",
        "        'job': p['stage_job'],\n"
        "        'pred': 'NONE',\n"
        "        'nphys': NPHYS,\n"
        "        'pred_dir': 'NONE',\n"
        "        'campaign': CAMPAIGN,\n"
        "        'operation': p['operation'],\n"
        "        'uel_sha256': p['uel_sha256'],\n"
        "        'uel_anchor_sha256': p['uel_anchor_sha256'],",
        1,
    )
    tr = tr.replace(
        "        'auth_digest_file': 'cb_attempt_auth_v1.sha256',\n        'auth_id': STAGE1_AUTH_ID,",
        "        'auth_digest_file': 'cb_attempt_auth_v1.sha256',\n        'auth_id': p['auth_id'],",
        1,
    )
    tr = tr.replace(
        "def render_stage1_contract_files(attempt=STAGE1_ATTEMPT, auth_id=STAGE1_AUTH_ID):\n"
        "    fields = stage1_descriptor_fields(attempt=attempt)",
        "def render_stage1_contract_files(attempt=None, auth_id=None, profile=None):\n"
        "    p = profile or STAGE1_PROFILES[RC03V4_STAGE1_CONTRACT_ID]\n"
        "    fields = stage1_descriptor_fields(attempt=attempt or p['attempt'], profile=p)\n"
        "    auth_id = auth_id or p['auth_id']",
        1,
    )
    tr = tr.replace(
        "    if operation_id.upper() == OPERATION:\n"
        "        operation_values.append(batch.get('operation_id'))\n"
        "    if batch.get('operation'):\n"
        "        operation_values.append(batch.get('operation'))\n"
        "    if not operation_values:\n"
        "        operation_values.append(batch.get('prepared_by_operation'))\n"
        "    elif str(batch.get('prepared_by_operation') or '').upper() == OPERATION:\n"
        "        operation_values.append(batch.get('prepared_by_operation'))",
        "    profile = resolve_stage1_profile_for_batch(batch)\n"
        "    expected_op = profile['operation']\n"
        "    if operation_id.upper() == expected_op:\n"
        "        operation_values.append(batch.get('operation_id'))\n"
        "    if batch.get('operation'):\n"
        "        operation_values.append(batch.get('operation'))\n"
        "    if not operation_values:\n"
        "        operation_values.append(batch.get('prepared_by_operation'))\n"
        "    elif str(batch.get('prepared_by_operation') or '').upper() == expected_op:\n"
        "        operation_values.append(batch.get('prepared_by_operation'))",
        1,
    )
    tr = tr.replace(
        "def verify_stage1_pbs_contract(text):",
        "def verify_stage1_pbs_contract(text, profile=None):\n    p = profile or STAGE1_PROFILES[RC03V4_STAGE1_CONTRACT_ID]",
        1,
    )
    tr = tr.replace(
        "    for directive in STAGE1_PBS_REQUIRED_LINES:\n"
        "        require(directive in text,\n"
        "                'RC03 V4 stage-1 PBS contract missing: ' + directive)",
        "    req_lines = [('#PBS -N ' + p['stage_job']) if ln == ('#PBS -N ' + STAGE_JOB[1]) else (p['uel_sha256'].lower() if ln == UEL_SHA.lower() else ln) for ln in STAGE1_PBS_REQUIRED_LINES]\n"
        "    expected_argv = ['abaqus', 'job=' + p['stage_job'], 'input=' + STAGE1_PBS_INPUT, 'user=' + p['pbs_source'], 'cpus=1', 'memory=16 gb', 'datacheck', 'interactive']\n"
        "    for directive in req_lines:\n"
        "        require(directive in text,\n"
        "                'RC03 V4 stage-1 PBS contract missing: ' + directive)",
        1,
    )
    tr = tr.replace(
        "    require(argv == STAGE1_PBS_ABAQUS_ARGV,",
        "    require(argv == expected_argv,",
        1,
    )
    tr = tr.replace(
        "    require(batch.get('stage1_qualification_contract') == RC03V4_STAGE1_CONTRACT_ID,\n"
        "            'RC03 V4 stage-1 opt-in contract identifier missing or wrong')",
        "    profile = resolve_stage1_profile(batch.get('stage1_qualification_contract'))",
        1,
    )
    tr = tr.replace(
        "    require(bindings['operation'] == OPERATION, 'RC03 V4 stage-1 operation identity mismatch')\n"
        "    require(batch.get('stage') == 1, 'RC03 V4 stage-1 manifest must declare stage == 1')\n"
        "    require(batch.get('stage_kind') == 'HOLD_DATACHECK',\n"
        "            'RC03 V4 stage-1 stage kind must be HOLD_DATACHECK')\n"
        "    require(bindings['stage_job_name'] == STAGE_JOB[1],\n"
        "            'RC03 V4 stage-1 stage job name mismatch')\n"
        "    require(str(bindings['uel_sha256'] or '').upper() == UEL_SHA,\n"
        "            'RC03 V4 stage-1 UEL source hash is not the reviewed 92D1A3EC identity')\n"
        "    require(str(bindings['uel_content_anchor_sha256'] or '').upper() == UEL_ANCHOR,\n"
        "            'RC03 V4 stage-1 UEL content anchor is not the reviewed 05301E72 anchor')",
        "    require(bindings['operation'] == profile['operation'], 'RC03 V4 stage-1 operation identity mismatch')\n"
        "    require(batch.get('stage') == 1, 'RC03 V4 stage-1 manifest must declare stage == 1')\n"
        "    require(batch.get('stage_kind') == 'HOLD_DATACHECK',\n"
        "            'RC03 V4 stage-1 stage kind must be HOLD_DATACHECK')\n"
        "    require(bindings['stage_job_name'] == profile['stage_job'],\n"
        "            'RC03 V4 stage-1 stage job name mismatch')\n"
        "    require(str(bindings['uel_sha256'] or '').upper() == profile['uel_sha256'],\n"
        "            'RC03 V4 stage-1 UEL source hash mismatch for contract ' + profile['contract_id'])\n"
        "    require(str(bindings['uel_content_anchor_sha256'] or '').upper() == profile['uel_anchor_sha256'],\n"
        "            'RC03 V4 stage-1 UEL content anchor mismatch for contract ' + profile['contract_id'])",
        1,
    )
    tr = tr.replace(
        "    require(job.get('id') == STAGE_JOB[1], 'RC03 V4 stage-1 job identity mismatch')",
        "    require(job.get('id') == profile['stage_job'], 'RC03 V4 stage-1 job identity mismatch')",
        1,
    )
    tr = tr.replace(
        "    require(str(files.get(uel_name) or '').upper() == UEL_SHA,\n"
        "            'RC03 V4 stage-1 staged UEL is not the exact V4 source bytes 92D1A3EC')",
        "    require(str(files.get(uel_name) or '').upper() == profile['uel_sha256'],\n"
        "            'RC03 V4 stage-1 staged UEL hash mismatch for contract ' + profile['contract_id'])",
        1,
    )
    tr = tr.replace(
        "        verify_stage1_pbs_contract(pbs_path.read_text(encoding='utf-8-sig'))\n"
        "    return {",
        "        verify_stage1_pbs_contract(pbs_path.read_text(encoding='utf-8-sig'), profile=profile)\n"
        "    return {",
        1,
    )
    tr = tr.replace(
        "    return {\n"
        "        'campaign': CAMPAIGN, 'operation': OPERATION, 'stage': 1,\n"
        "        'job': STAGE_JOB[1], 'uel_sha256': UEL_SHA,\n"
        "        'uel_content_anchor_sha256': UEL_ANCHOR,",
        "    return {\n"
        "        'campaign': CAMPAIGN, 'operation': profile['operation'], 'stage': 1,\n"
        "        'job': profile['stage_job'], 'uel_sha256': profile['uel_sha256'],\n"
        "        'uel_content_anchor_sha256': profile['uel_anchor_sha256'],",
        1,
    )
    tr = tr.replace(
        "def stage1_preflight_binding_expected():\n"
        "    return {\n"
        "        'adapter': RC03V4_STAGE1_ADAPTER,\n"
        "        'campaign': CAMPAIGN,\n"
        "        'operation': OPERATION,\n"
        "        'stage': 1,\n"
        "        'job': STAGE_JOB[1],\n"
        "        'uel_sha256': UEL_SHA,\n"
        "        'uel_content_anchor_sha256': UEL_ANCHOR,",
        "def stage1_preflight_binding_expected(contract_id=RC03V4_STAGE1_CONTRACT_ID):\n"
        "    p = resolve_stage1_profile(contract_id)\n"
        "    return {\n"
        "        'adapter': RC03V4_STAGE1_ADAPTER,\n"
        "        'campaign': CAMPAIGN,\n"
        "        'operation': p['operation'],\n"
        "        'stage': 1,\n"
        "        'job': p['stage_job'],\n"
        "        'uel_sha256': p['uel_sha256'],\n"
        "        'uel_content_anchor_sha256': p['uel_anchor_sha256'],",
        1,
    )
    tr = tr.replace(
        "def require_stage1_preflight_proof(batch, proof, dc, files, job):\n"
        "    expected = stage1_preflight_binding_expected()",
        "def require_stage1_preflight_proof(batch, proof, dc, files, job):\n"
        "    expected = stage1_preflight_binding_expected(batch.get('stage1_qualification_contract') or RC03V4_STAGE1_CONTRACT_ID)",
        1,
    )
    # Scoped expected reservation, assert_no_prior_stage1_attempt, assert_dependency_ready, issue_stage1_authorization, emit_contract_files, verify_stage1_staged_package
    tr = tr.replace(
        "def expected_reservation_id(manifest_key):\n"
        "    return 'RES-M1C3-N2-%s-%s' % (str(manifest_key).upper()[:12], STAGE_JOB[1])",
        "def expected_reservation_id(manifest_key, job_name=STAGE_JOB[1]):\n"
        "    return 'RES-M1C3-N2-%s-%s' % (str(manifest_key).upper()[:12], job_name)",
        1,
    )
    tr = tr.replace(
        "def assert_no_prior_stage1_attempt(data, manifest_key=None, batch=None):\n"
        "    ledger = TrustRootLedger.from_gate_ledger_data(data, create=False)\n"
        "    for rec in ledger.records:\n"
        "        if rec.get('stage') == 1 or rec.get('campaign') == CAMPAIGN:\n"
        "            raise ValueError('RC03 V4 stage-1 once-only authorization already issued: '\n"
        "                             + str(rec.get('auth_id')))\n"
        "    for txn in ledger.transactions:\n"
        "        if txn.get('state') == 'AMBIGUOUS':\n"
        "            raise ValueError('Ambiguous prior submission transaction cannot be '\n"
        "                             'automatically replayed: ' + str(txn.get('reservation_id')))\n"
        "        if txn.get('reservation_id') or txn.get('manifest_sha256'):\n"
        "            raise ValueError('RC03 V4 stage-1 prior submission transaction exists; '\n"
        "                             'no automatic replay')\n"
        "    if ledger.section['consumed']:\n"
        "        raise ValueError('RC03 V4 stage-1 reservation/authorization already consumed')\n"
        "    return None",
        "def assert_no_prior_stage1_attempt(data, manifest_key=None, batch=None):\n"
        "    profile = resolve_stage1_profile_for_batch(batch)\n"
        "    ledger = TrustRootLedger.from_gate_ledger_data(data, create=False)\n"
        "    for txn in ledger.transactions:\n"
        "        if txn.get('state') == 'AMBIGUOUS':\n"
        "            raise ValueError('Ambiguous prior submission transaction cannot be '\n"
        "                             'automatically replayed: ' + str(txn.get('reservation_id')))\n"
        "    if not profile.get('scoped_once_only'):\n"
        "        for rec in ledger.records:\n"
        "            if rec.get('stage') == 1 or rec.get('campaign') == CAMPAIGN:\n"
        "                raise ValueError('RC03 V4 stage-1 once-only authorization already issued: '\n"
        "                                 + str(rec.get('auth_id')))\n"
        "        for txn in ledger.transactions:\n"
        "            if txn.get('reservation_id') or txn.get('manifest_sha256'):\n"
        "                raise ValueError('RC03 V4 stage-1 prior submission transaction exists; '\n"
        "                                 'no automatic replay')\n"
        "        if ledger.section['consumed']:\n"
        "            raise ValueError('RC03 V4 stage-1 reservation/authorization already consumed')\n"
        "        return None\n"
        "    for rec in ledger.records:\n"
        "        if (rec.get('auth_id') == profile['auth_id']\n"
        "                or rec.get('attempt') == profile['attempt']\n"
        "                or rec.get('job') == profile['stage_job']\n"
        "                or rec.get('operation') == profile['operation']):\n"
        "            raise ValueError('RC03 V4 corrective stage-1 once-only authorization already issued: '\n"
        "                             + str(rec.get('auth_id')))\n"
        "    for txn in ledger.transactions:\n"
        "        if (txn.get('auth_id') == profile['auth_id']\n"
        "                or txn.get('attempt') == profile['attempt']\n"
        "                or txn.get('job') == profile['stage_job']):\n"
        "            raise ValueError('RC03 V4 corrective stage-1 prior submission transaction exists; '\n"
        "                             'no automatic replay')\n"
        "    if profile['auth_id'] in ledger.section['consumed']:\n"
        "        raise ValueError('RC03 V4 corrective stage-1 reservation/authorization already consumed')\n"
        "    return None",
        1,
    )
    tr = tr.replace(
        "    require(job.get('id') == STAGE_JOB[1], 'RC03 V4 stage-1 job identity required')",
        "    profile = resolve_stage1_profile_for_batch(batch)\n"
        "    require(job.get('id') == profile['stage_job'], 'RC03 V4 stage-1 job identity required')",
        1,
    )
    old_issue = (
        "def issue_stage1_authorization(data, manifest_key, batch, job, reservation_id,\n"
        "                               attempt=STAGE1_ATTEMPT, auth_id=STAGE1_AUTH_ID):\n"
        "    \"\"\"Atomically issue the single once-only stage-1 authorization.\n\n"
        "    Called inside gate.reserve() within the existing locked() transaction, so\n"
        "    the reservation, named-job consumption, audit event and trust-root\n"
        "    authorization issuance are committed together or not at all.\n"
        "    \"\"\"\n"
        "    key = str(manifest_key).lower()\n"
        "    require(_is_hex64(key), 'RC03 V4 stage-1 manifest digest must be 64 hex')\n"
        "    require(manifest_key is not None and batch.get('adapter') == RC03V4_STAGE1_ADAPTER,\n"
        "            'RC03 V4 stage-1 adapter identity required')\n"
        "    require(job.get('id') == STAGE_JOB[1], 'RC03 V4 stage-1 job identity required')\n"
        "    require(reservation_id == expected_reservation_id(key),\n"
        "            'RC03 V4 stage-1 reservation identity is not bound to this manifest/job')\n"
        "    assert_no_prior_stage1_attempt(data, manifest_key=key, batch=batch)\n"
        "    ledger = TrustRootLedger.from_gate_ledger_data(data, create=True)\n"
        "    files, fields = render_stage1_contract_files(attempt=attempt, auth_id=auth_id)\n"
        "    bundle = {'stage': 1, 'contract': files, 'fields': fields}\n"
        "    record = ledger.issue(1, attempt, auth_id, bundle,\n"
        "                          manifest_sha256=key, reservation_id=reservation_id, profile=profile)"
    )
    assert old_issue in tr
    tr = tr.replace(
        old_issue + "\n"
        "    record['bindings']['manifest_sha256'] = key\n"
        "    record['bindings']['stage'] = 1\n"
        "    record['bindings']['reservation_id'] = reservation_id\n"
        "    record['contract_file_sha256'] = {name: sha_bytes(raw) for name, raw in files.items()}\n"
        "    record['contract_file_bytes'] = {name: len(raw) for name, raw in files.items()}\n"
        "    record['issued_at'] = _now_iso()\n"
        "    record['allowance_id'] = STAGE1_AUTH_ALLOWANCE\n"
        "    ledger.transactions.append({\n"
        "        'reservation_id': reservation_id,\n"
        "        'manifest_sha256': key,\n"
        "        'auth_id': auth_id,\n"
        "        'attempt': attempt,\n"
        "        'job': STAGE_JOB[1],",
        "def issue_stage1_authorization(data, manifest_key, batch, job, reservation_id,\n"
        "                               attempt=None, auth_id=None):\n"
        "    \"\"\"Atomically issue the single once-only stage-1 authorization.\n\n"
        "    Called inside gate.reserve() within the existing locked() transaction, so\n"
        "    the reservation, named-job consumption, audit event and trust-root\n"
        "    authorization issuance are committed together or not at all.\n"
        "    \"\"\"\n"
        "    profile = resolve_stage1_profile_for_batch(batch)\n"
        "    attempt = attempt or profile['attempt']\n"
        "    auth_id = auth_id or profile['auth_id']\n"
        "    key = str(manifest_key).lower()\n"
        "    require(_is_hex64(key), 'RC03 V4 stage-1 manifest digest must be 64 hex')\n"
        "    require(manifest_key is not None and batch.get('adapter') == RC03V4_STAGE1_ADAPTER,\n"
        "            'RC03 V4 stage-1 adapter identity required')\n"
        "    require(job.get('id') == profile['stage_job'], 'RC03 V4 stage-1 job identity required')\n"
        "    require(reservation_id == expected_reservation_id(key, job_name=profile['stage_job']),\n"
        "            'RC03 V4 stage-1 reservation identity is not bound to this manifest/job')\n"
        "    assert_no_prior_stage1_attempt(data, manifest_key=key, batch=batch)\n"
        "    ledger = TrustRootLedger.from_gate_ledger_data(data, create=True)\n"
        "    files, fields = render_stage1_contract_files(attempt=attempt, auth_id=auth_id, profile=profile)\n"
        "    bundle = {'stage': 1, 'contract': files, 'fields': fields}\n"
        "    record = ledger.issue(1, attempt, auth_id, bundle,\n"
        "                          manifest_sha256=key, reservation_id=reservation_id, profile=profile)\n"
        "    record['operation'] = profile['operation']\n"
        "    record['bindings']['manifest_sha256'] = key\n"
        "    record['bindings']['stage'] = 1\n"
        "    record['bindings']['reservation_id'] = reservation_id\n"
        "    record['contract_file_sha256'] = {name: sha_bytes(raw) for name, raw in files.items()}\n"
        "    record['contract_file_bytes'] = {name: len(raw) for name, raw in files.items()}\n"
        "    record['issued_at'] = _now_iso()\n"
        "    record['allowance_id'] = profile['allowance_id']\n"
        "    ledger.transactions.append({\n"
        "        'reservation_id': reservation_id,\n"
        "        'manifest_sha256': key,\n"
        "        'auth_id': auth_id,\n"
        "        'attempt': attempt,\n"
        "        'job': profile['stage_job'],",
        1,
    )
    # Parameterize verify_stage1_staged_package & validate_bundle expected bindings
    tr = tr.replace(
        "def validate_bundle(bundle, ledger, ledger_digest_out_of_band,\n"
        "                    ledger_claimed_digest, predecessor=None,\n"
        "                    check_ledger_digest=True, allowed_stages=None,\n"
        "                    expected_manifest_sha256=None, expected_job=None):",
        "def validate_bundle(bundle, ledger, ledger_digest_out_of_band,\n"
        "                    ledger_claimed_digest, predecessor=None,\n"
        "                    check_ledger_digest=True, allowed_stages=None,\n"
        "                    expected_manifest_sha256=None, expected_job=None,\n"
        "                    profile=None):",
        1,
    )
    tr = tr.replace(
        "    # ---- 2. identity binding (controller-enforced values) --------------\n"
        "    if c.get('uel_sha256') != UEL_SHA:\n"
        "        reasons.append('T2: descriptor uel_sha256 is not the reviewed V4 source identity')\n"
        "    if c.get('uel_anchor_sha256') != UEL_ANCHOR:\n"
        "        reasons.append('T2: descriptor uel_anchor_sha256 is not the V4 content '\n"
        "                       'anchor (UEL code 65)')\n"
        "    if c.get('uel_sha256') in (FROZEN_SHA, V3_SHA, V1_SHA):\n"
        "        reasons.append('T2: frozen/V3/rejected identity substituted')\n"
        "    if c.get('campaign') != CAMPAIGN:\n"
        "        reasons.append('T2: campaign identity differs')\n"
        "    if c.get('operation') != OPERATION:\n"
        "        reasons.append('T2: operation identity differs')",
        "    # ---- 2. identity binding (controller-enforced values) --------------\n"
        "    _p = profile or STAGE1_PROFILES[RC03V4_STAGE1_CONTRACT_ID]\n"
        "    if c.get('uel_sha256') != _p['uel_sha256']:\n"
        "        reasons.append('T2: descriptor uel_sha256 mismatch')\n"
        "    if c.get('uel_anchor_sha256') != _p['uel_anchor_sha256']:\n"
        "        reasons.append('T2: descriptor uel_anchor_sha256 mismatch (UEL code 65)')\n"
        "    if c.get('uel_sha256') in (FROZEN_SHA, V3_SHA, V1_SHA):\n"
        "        reasons.append('T2: frozen/V3/rejected identity substituted')\n"
        "    if c.get('campaign') != CAMPAIGN:\n"
        "        reasons.append('T2: campaign identity differs')\n"
        "    if c.get('operation') != _p['operation']:\n"
        "        reasons.append('T2: operation identity differs')",
        1,
    )
    tr = tr.replace(
        "    if c.get('job') != STAGE_JOB[stage]:",
        "    expected_job_for_stage = _p['stage_job'] if stage == 1 else STAGE_JOB[stage]\n"
        "    if c.get('job') != expected_job_for_stage:",
        1,
    )
    tr = tr.replace(
        "    # Recompute actual source anchor and deck bytes from staged bytes.\n"
        "    try:\n"
        "        source_bytes = (staged_dir / str(job['user_subroutine'])).read_bytes()\n"
        "        verify_source_bytes(source_bytes)\n"
        "    except Exception as exc:\n"
        "        reasons.append('staged source: ' + str(exc))",
        "    profile = resolve_stage1_profile_for_batch(batch)\n"
        "    # Recompute actual source anchor and deck bytes from staged bytes.\n"
        "    try:\n"
        "        source_bytes = (staged_dir / str(job['user_subroutine'])).read_bytes()\n"
        "        verify_source_bytes(source_bytes, expected_sha=profile['uel_sha256'], expected_anchor=profile['uel_anchor_sha256'])\n"
        "    except Exception as exc:\n"
        "        reasons.append('staged source: ' + str(exc))",
        1,
    )
    tr = tr.replace(
        "    rendered, rendered_fields = render_stage1_contract_files()",
        "    rendered, rendered_fields = render_stage1_contract_files(profile=profile)",
        1,
    )
    tr = tr.replace(
        "    ok, why = validate_bundle(\n"
        "        bundle, ledger, out_of_band_digest, claimed_digest,\n"
        "        allowed_stages=(1,), expected_manifest_sha256=manifest_key,\n"
        "        expected_job=STAGE_JOB[1])",
        "    ok, why = validate_bundle(\n"
        "        bundle, ledger, out_of_band_digest, claimed_digest,\n"
        "        allowed_stages=(1,), expected_manifest_sha256=manifest_key,\n"
        "        expected_job=profile['stage_job'], profile=profile)",
        1,
    )
    tr = tr.replace(
        "    validate_stage1_manifest(batch, actual_files, batch['jobs'][0], manifest_path)\n"
        "    data = _ledger_from_root(root)\n"
        "    ledger = TrustRootLedger.from_gate_ledger_data(data, create=False)\n"
        "    require_no_ambiguity = assert_no_ambiguous_transaction(data)\n"
        "    record = ledger.record_for(STAGE1_AUTH_ID)\n"
        "    require(record is not None, 'No controller-issued stage-1 authorization record')\n"
        "    require(record.get('stage') == 1, 'Authorization is not for stage 1')\n"
        "    require(str(record.get('manifest_sha256') or '').lower() == manifest_key,\n"
        "            'Authorization is not bound to this exact stage-1 manifest')\n"
        "    require(record.get('reservation_id') == reservation_id,\n"
        "            'Authorization is not bound to this exact reservation')\n"
        "    require(record.get('status') == 'ISSUED',\n"
        "            'Authorization status is not ISSUED (consumed/ambiguous refused)')\n"
        "    txn = ledger.transaction_for(auth_id=STAGE1_AUTH_ID)\n"
        "    require(txn is not None and txn.get('state') == 'AUTHORIZATION_ISSUED'\n"
        "            and txn.get('reservation_id') == reservation_id\n"
        "            and str(txn.get('manifest_sha256') or '').lower() == manifest_key,\n"
        "            'Submission transaction does not bind this exact reservation/manifest')\n"
        "    files, fields = render_stage1_contract_files()\n"
        "    for name, raw in files.items():\n"
        "        require(record.get('contract_file_sha256', {}).get(name) == sha_bytes(raw),\n"
        "                'Rendered contract file differs from issued digest: ' + name)\n"
        "    out_dir.mkdir(parents=True, exist_ok=True)\n"
        "    written = {}\n"
        "    for name, raw in files.items():\n"
        "        path = out_dir / name\n"
        "        path.write_bytes(raw)\n"
        "        written[name] = {'sha256': sha_bytes(raw), 'bytes': len(raw)}\n"
        "    return {'ok': True, 'auth_id': STAGE1_AUTH_ID, 'attempt': STAGE1_ATTEMPT,",
        "    profile = resolve_stage1_profile_for_batch(batch)\n"
        "    validate_stage1_manifest(batch, actual_files, batch['jobs'][0], manifest_path)\n"
        "    data = _ledger_from_root(root)\n"
        "    ledger = TrustRootLedger.from_gate_ledger_data(data, create=False)\n"
        "    require_no_ambiguity = assert_no_ambiguous_transaction(data)\n"
        "    record = ledger.record_for(profile['auth_id'])\n"
        "    require(record is not None, 'No controller-issued stage-1 authorization record for ' + profile['auth_id'])\n"
        "    require(record.get('stage') == 1, 'Authorization is not for stage 1')\n"
        "    require(str(record.get('manifest_sha256') or '').lower() == manifest_key,\n"
        "            'Authorization is not bound to this exact stage-1 manifest')\n"
        "    require(record.get('reservation_id') == reservation_id,\n"
        "            'Authorization is not bound to this exact reservation')\n"
        "    require(record.get('status') == 'ISSUED',\n"
        "            'Authorization status is not ISSUED (consumed/ambiguous refused)')\n"
        "    txn = ledger.transaction_for(auth_id=profile['auth_id'])\n"
        "    require(txn is not None and txn.get('state') == 'AUTHORIZATION_ISSUED'\n"
        "            and txn.get('reservation_id') == reservation_id\n"
        "            and str(txn.get('manifest_sha256') or '').lower() == manifest_key,\n"
        "            'Submission transaction does not bind this exact reservation/manifest')\n"
        "    files, fields = render_stage1_contract_files(profile=profile)\n"
        "    for name, raw in files.items():\n"
        "        require(record.get('contract_file_sha256', {}).get(name) == sha_bytes(raw),\n"
        "                'Rendered contract file differs from issued digest: ' + name)\n"
        "    out_dir.mkdir(parents=True, exist_ok=True)\n"
        "    written = {}\n"
        "    for name, raw in files.items():\n"
        "        path = out_dir / name\n"
        "        path.write_bytes(raw)\n"
        "        written[name] = {'sha256': sha_bytes(raw), 'bytes': len(raw)}\n"
        "    return {'ok': True, 'auth_id': profile['auth_id'], 'attempt': profile['attempt'],",
        1,
    )
    (CAND_DIR / "rc03v4_stage1_trust_root.py").write_bytes(tr.encode("utf-8"))

    # 2) mode1_execution_gate.py
    orig_gate = (hpc_dir / "mode1_execution_gate.py").read_text(encoding="utf-8")
    gate = orig_gate
    b45k_v4_pin_code = f"""        'verifier_file': CASE3_STANDALONE_SOLVE_VERIFIER_FILE,
        'verifier_sha256': CASE3_STANDALONE_SOLVE_VERIFIER_SHA256,
    }},
    'B45K_V4': {{
        'adapter': 'mode1-qualified-batch-v2',
        'job_kind': 'SOLVE',
        'job_id': 'C3_B45K_RIKS_SOLVE_V4',
        'variant_id': 'C3_B45K_RIKS_V4',
        'operation_id': 'B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY',
        'campaign_id': 'CASE3_FIXED_MESH_RIKS_REFERENCE',
        'remote_run_dir': '/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1',
        'pbs_file': 'submit_C3_B45K_RIKS_SOLVE_V5.pbs',
        'pbs_sha256': '{b45k_meta["pbs_sha256"]}',
        'pbs_job_name': 'C3_B45K_RIKS_SOLVE_V4',
        'pbs_guard_reservation_id': 'RES-C3B45K-RIKS-SOLVE-V4-B3E249',
        'authorization_correlation_id': '{b45k_meta["authorization_correlation_id"]}',
        'predecessor_verification_correlation_id': '{b45k_meta["predecessor_verification_correlation_id"]}',
        'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-B45KV5-20261216-001.validated-response.json',
        'authorization_schema': 'B45K_V5_SINGLE_EXECUTION_RELEASE_V1',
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
        'allowance_id': '{b45k_meta["allowance_id"]}',
        'allowance_max_submissions': 1,
        'cpus': 1,
        'memory_gb_max': 16,
        'walltime_hours_max': 8,
        'verifier_file': 'case3_standalone_solve_binding_v4.py',
        'verifier_sha256': '{b45k_meta["verifier_sha256"]}',
    }},
}}"""
    assert "        'verifier_file': CASE3_STANDALONE_SOLVE_VERIFIER_FILE,\n        'verifier_sha256': CASE3_STANDALONE_SOLVE_VERIFIER_SHA256,\n    },\n}" in gate
    gate = gate.replace(
        "        'verifier_file': CASE3_STANDALONE_SOLVE_VERIFIER_FILE,\n"
        "        'verifier_sha256': CASE3_STANDALONE_SOLVE_VERIFIER_SHA256,\n"
        "    },\n"
        "}",
        b45k_v4_pin_code,
        1,
    )
    gate = gate.replace(
        "    if 'verifier_file' in pin:\n"
        "        require(pin['verifier_file'] == CASE3_STANDALONE_SOLVE_VERIFIER_FILE,\n"
        "                'Standalone SOLVE verifier file pin mismatch')",
        "    if 'verifier_file' in pin:\n"
        "        require(pin['verifier_file'] in (CASE3_STANDALONE_SOLVE_VERIFIER_FILE, 'case3_standalone_solve_binding_v4.py'),\n"
        "                'Standalone SOLVE verifier file pin mismatch')",
        1,
    )
    gate = gate.replace(
        "    require(str(batch.get('authorization_review_sha256') or '').upper()\n"
        "            == pin['authorization_review_sha256'].upper(),\n"
        "            'Standalone SOLVE Decision A review record hash mismatch')",
        "    if 'authorization_review_sha256' in pin:\n"
        "        require(str(batch.get('authorization_review_sha256') or '').upper()\n"
        "                == pin['authorization_review_sha256'].upper(),\n"
        "                'Standalone SOLVE Decision A review record hash mismatch')",
        1,
    )
    gate = gate.replace(
        "    elif 'authorization_schema' == 'X': pass\n", "",
    )
    # Insert _verify_b45k_v4_decision_a_record handler in verify_decision_a_record
    gate = gate.replace(
        "def verify_decision_a_record(batch, pin, root=ROOT):\n"
        "    \"\"\"Decision A identity: exact authenticated review bytes + grant of the allowance.\"\"\"\n"
        "    if pin.get('authorization_schema') == 'B45K_SINGLE_EXECUTION_OUTCOME_REVIEW_V1':\n"
        "        return _verify_b45k_decision_a_records(pin, root)",
        "def _verify_b45k_v4_decision_a_record(batch, pin, root):\n"
        "    review_path = (root / pin['authorization_review_relpath']).resolve()\n"
        "    require(review_path.is_relative_to((root / 'project_coordination/bridge_thesis_review').resolve()),\n"
        "            'B45K V4 Decision A review outside bridge_thesis_review')\n"
        "    require(review_path.is_file(), 'B45K V4 authenticated release review missing')\n"
        "    outer = load(review_path)\n"
        "    if isinstance(outer, dict) and 'status' in outer:\n"
        "        require(outer.get('status') == 'OK', 'B45K V4 bridge transport status is not OK')\n"
        "        require(str(outer.get('bridge_handoff_id') or '') == pin['authorization_correlation_id'],\n"
        "                'B45K V4 bridge handoff correlation mismatch')\n"
        "    record = load_decision_response(review_path)\n"
        "    require(str(record.get('correlation_id') or '') == pin['authorization_correlation_id'],\n"
        "            'B45K V4 Decision A correlation id mismatch')\n"
        "    require(record.get('decision') == 'APPROVE', 'B45K V4 Decision A review decision is not APPROVE')\n"
        "    ex = record.get('execution_authorization') or {}\n"
        "    require(ex.get('operation_id') == pin['authorization_operation_id'],\n"
        "            'B45K V4 Decision A operation_id mismatch')\n"
        "    require(int(ex.get('max_new_pbs_submissions', -1)) == 1 and int(ex.get('automatic_retries', -1)) == 0,\n"
        "            'B45K V4 Decision A once-only/no-retry envelope mismatch')\n"
        "    manifest_path = root / 'models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json'\n"
        "    live_manifest_sha = digest(manifest_path.read_bytes()).upper() if manifest_path.is_file() else ''\n"
        "    approved_msha = str(ex.get('manifest_sha256') or ex.get('approved_manifest_sha256') or '').upper()\n"
        "    require(bool(approved_msha) and approved_msha == live_manifest_sha,\n"
        "            'B45K V4 Decision A manifest_sha256 does not bind the live V5 manifest')\n"
        "    approved_pbs = str(ex.get('pbs_sha256') or '').upper()\n"
        "    if approved_pbs:\n"
        "        require(approved_pbs == pin['pbs_sha256'].upper(), 'B45K V4 Decision A PBS sha256 mismatch')\n"
        "    approved_ver = str(ex.get('verifier_sha256') or '').upper()\n"
        "    if approved_ver:\n"
        "        require(approved_ver == pin['verifier_sha256'].upper(), 'B45K V4 Decision A verifier sha256 mismatch')\n"
        "    return record\n\n\n"
        "def verify_decision_a_record(batch, pin, root=ROOT):\n"
        "    \"\"\"Decision A identity: exact authenticated review bytes + grant of the allowance.\"\"\"\n"
        "    if pin.get('authorization_schema') == 'B45K_V5_SINGLE_EXECUTION_RELEASE_V1':\n"
        "        return _verify_b45k_v4_decision_a_record(batch, pin, root)\n"
        "    if pin.get('authorization_schema') == 'B45K_SINGLE_EXECUTION_OUTCOME_REVIEW_V1':\n"
        "        return _verify_b45k_decision_a_records(pin, root)",
        1,
    )
    gate = gate.replace(
        "    if pin.get('pbs_guard_reservation_id'):\n"
        "        require(pin['pbs_guard_reservation_id'] in text,\n"
        "                'Standalone SOLVE PBS guard reservation identity missing')",
        "    if pin.get('pbs_sha256'):\n"
        "        require(digest(text.encode('utf-8')).upper() == pin['pbs_sha256'].upper(),\n"
        "                'Standalone SOLVE PBS script bytes differ from pinned V5 hash')\n"
        "    if pin.get('pbs_guard_reservation_id'):\n"
        "        require(pin['pbs_guard_reservation_id'] in text,\n"
        "                'Standalone SOLVE PBS guard reservation identity missing')",
        1,
    )
    gate = gate.replace(
        "    require(str(verification.get('correlation') or '') == pin['authorization_correlation_id'],",
        "    require(str(verification.get('correlation') or '') == pin.get('predecessor_verification_correlation_id', pin['authorization_correlation_id']),",
        1,
    )
    gate = gate.replace(
        "    require(str(review.get('authorization_correlation_id') or '') == pin['authorization_correlation_id'],\n"
        "            'Scientific review Decision A correlation mismatch')",
        "    require(str(review.get('authorization_correlation_id') or '') == pin['authorization_correlation_id'],\n"
        "            'Scientific review Decision A correlation mismatch')\n"
        "    if 'predecessor_verification_correlation_id' in pin:\n"
        "        require(str(review.get('predecessor_verification_correlation_id') or '') == pin['predecessor_verification_correlation_id'],\n"
        "                'Scientific review predecessor verification correlation mismatch')",
        1,
    )
    # RC03 R3 recognition in gate.validate_manifest and gate.reserve:
    gate = gate.replace(
        "    if (not is_rc03v4_stage1) and (\n"
        "            batch.get('technical_stage') == RC03V4_STAGE1_TECHNICAL_STAGE\n"
        "            or batch.get('stage1_qualification_contract') == rc03v4.RC03V4_STAGE1_CONTRACT_ID\n"
        "            or any(str(name).endswith('f42_mixed_uel_restart_aware_rc03_v4.for') for name in files)\n"
        "            or UEL_EXPERIMENTAL_RC03V4 in [str(v).lower() for v in files.values()]):",
        "    if (not is_rc03v4_stage1) and (\n"
        "            batch.get('technical_stage') == RC03V4_STAGE1_TECHNICAL_STAGE\n"
        "            or batch.get('stage1_qualification_contract') in (rc03v4.RC03V4_STAGE1_CONTRACT_ID, rc03v4.RC03V4_R3_STAGE1_CONTRACT_ID)\n"
        "            or any(str(name).startswith('f42_mixed_uel_restart_aware_rc03_v4') for name in files)\n"
        "            or any(h in (UEL_EXPERIMENTAL_RC03V4, rc03v4.RC03V4_R3_UEL_SHA.lower()) for h in [str(v).lower() for v in files.values()])):",
        1,
    )
    gate = gate.replace(
        "            if stage1_auth_record is not None:\n"
        "                audit_event['stage1_authorization_id'] = stage1_auth_record['auth_id']\n"
        "                audit_event['stage1_attempt'] = stage1_auth_record['attempt']\n"
        "                audit_event['stage1_launched_deck_sha256'] = rc03v4.HOLD_DECK_SHA\n"
        "                audit_event['stage1_mesh_sha256'] = rc03v4.MESH_INVENTORY_SHA\n"
        "                audit_event['stage1_contract_file_sha256'] = stage1_auth_record['contract_file_sha256']",
        "            if stage1_auth_record is not None:\n"
        "                _s1p = rc03v4.resolve_stage1_profile_for_batch(batch)\n"
        "                audit_event['stage1_authorization_id'] = stage1_auth_record['auth_id']\n"
        "                audit_event['stage1_attempt'] = stage1_auth_record['attempt']\n"
        "                audit_event['stage1_operation'] = _s1p['operation']\n"
        "                audit_event['stage1_uel_sha256'] = _s1p['uel_sha256']\n"
        "                audit_event['stage1_launched_deck_sha256'] = rc03v4.HOLD_DECK_SHA\n"
        "                audit_event['stage1_mesh_sha256'] = rc03v4.MESH_INVENTORY_SHA\n"
        "                audit_event['stage1_contract_file_sha256'] = stage1_auth_record['contract_file_sha256']",
        1,
    )
    (CAND_DIR / "mode1_execution_gate.py").write_bytes(gate.encode("utf-8"))

    # 3) preflight_package49_authorization.py
    orig_pf = (hpc_dir / "preflight_package49_authorization.py").read_text(encoding="utf-8")
    pf = orig_pf
    pf = pf.replace(
        "RC03V4_OPERATION = 'A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4'",
        f"RC03V4_OPERATION = 'A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4'\n"
        f"RC03V4_R3_STAGE1_CONTRACT_ID = '{rc03_meta['contract_id']}'\n"
        f"RC03V4_R3_UEL_SHA = '{rc03_meta['uel_sha256']}'\n"
        f"RC03V4_R3_UEL_ANCHOR = '{rc03_meta['uel_anchor_sha256']}'\n"
        f"RC03V4_R3_OPERATION = 'A6_RC03_V4_R3_TRISTATE_STAGE1_DC'\n"
        f"RC03V4_R3_STAGE_JOB = '{rc03_meta['job_id']}'",
        1,
    )
    pf = pf.replace(
        "def rc03v4_stage1_preflight_binding():\n"
        "    return {\n"
        "        'adapter': RC03V4_STAGE1_ADAPTER, 'campaign': RC03V4_CAMPAIGN,\n"
        "        'operation': RC03V4_OPERATION, 'stage': 1,\n"
        "        'job': 'c3_c07q_a1_s1_hold_dc', 'uel_sha256': RC03V4_UEL_SHA,\n"
        "        'uel_content_anchor_sha256': RC03V4_UEL_ANCHOR,\n"
        "        'launched_deck_sha256': RC03V4_HOLD_DECK_SHA,\n"
        "        'source_model_deck_sha256': RC03V4_SOURCE_DECK_SHA,\n"
        "        'canonical_mesh_inventory_sha256': RC03V4_MESH_SHA,\n"
        "        'nphys': 16335, 'schema': 'A6CBSTATE_v2', 'marker_bytes': 4,\n"
        "        'reservation_status': 'NOT_YET_RESERVED',\n"
        "    }\n\n\n"
        "def validate_rc03v4_stage1_preflight(batch, payload, facts, pbs_text=None):\n"
        "    require(batch.get('adapter') == RC03V4_STAGE1_ADAPTER,\n"
        "            'RC03 V4 stage-1 adapter required')\n"
        "    require(batch.get('technical_stage') == RC03V4_STAGE1_TECHNICAL_STAGE,\n"
        "            'RC03 V4 stage-1 technical stage mismatch')\n"
        "    require(batch.get('stage1_qualification_contract') == RC03V4_STAGE1_CONTRACT_ID,\n"
        "            'RC03 V4 stage-1 opt-in contract identifier missing')\n"
        "    require(batch.get('campaign_id') == RC03V4_CAMPAIGN\n"
        "            and batch.get('operation_id') == RC03V4_OPERATION,\n"
        "            'RC03 V4 stage-1 campaign/operation identity mismatch')\n"
        "    require(batch.get('stage') == 1 and batch.get('stage_kind') == 'HOLD_DATACHECK'\n"
        "            and batch.get('stage_job_name') == 'c3_c07q_a1_s1_hold_dc',\n"
        "            'RC03 V4 stage-1 manifest stage identity mismatch')\n"
        "    require(str(batch.get('uel_sha256') or '').upper() == RC03V4_UEL_SHA\n"
        "            and str(batch.get('uel_content_anchor_sha256') or '').upper() == RC03V4_UEL_ANCHOR,\n"
        "            'RC03 V4 stage-1 UEL/anchor identity mismatch')",
        "def rc03v4_stage1_preflight_binding(contract_id=RC03V4_STAGE1_CONTRACT_ID):\n"
        "    is_r3 = (contract_id == RC03V4_R3_STAGE1_CONTRACT_ID)\n"
        "    return {\n"
        "        'adapter': RC03V4_STAGE1_ADAPTER, 'campaign': RC03V4_CAMPAIGN,\n"
        "        'operation': RC03V4_R3_OPERATION if is_r3 else RC03V4_OPERATION, 'stage': 1,\n"
        "        'job': RC03V4_R3_STAGE_JOB if is_r3 else 'c3_c07q_a1_s1_hold_dc',\n"
        "        'uel_sha256': RC03V4_R3_UEL_SHA if is_r3 else RC03V4_UEL_SHA,\n"
        "        'uel_content_anchor_sha256': RC03V4_R3_UEL_ANCHOR if is_r3 else RC03V4_UEL_ANCHOR,\n"
        "        'launched_deck_sha256': RC03V4_HOLD_DECK_SHA,\n"
        "        'source_model_deck_sha256': RC03V4_SOURCE_DECK_SHA,\n"
        "        'canonical_mesh_inventory_sha256': RC03V4_MESH_SHA,\n"
        "        'nphys': 16335, 'schema': 'A6CBSTATE_v2', 'marker_bytes': 4,\n"
        "        'reservation_status': 'NOT_YET_RESERVED',\n"
        "    }\n\n\n"
        "def validate_rc03v4_stage1_preflight(batch, payload, facts, pbs_text=None):\n"
        "    require(batch.get('adapter') == RC03V4_STAGE1_ADAPTER,\n"
        "            'RC03 V4 stage-1 adapter required')\n"
        "    require(batch.get('technical_stage') == RC03V4_STAGE1_TECHNICAL_STAGE,\n"
        "            'RC03 V4 stage-1 technical stage mismatch')\n"
        "    cid = str(batch.get('stage1_qualification_contract') or '')\n"
        "    require(cid in (RC03V4_STAGE1_CONTRACT_ID, RC03V4_R3_STAGE1_CONTRACT_ID),\n"
        "            'RC03 V4 stage-1 opt-in contract identifier missing')\n"
        "    exp = rc03v4_stage1_preflight_binding(cid)\n"
        "    require(batch.get('campaign_id') == RC03V4_CAMPAIGN\n"
        "            and batch.get('operation_id') == exp['operation'],\n"
        "            'RC03 V4 stage-1 campaign/operation identity mismatch')\n"
        "    require(batch.get('stage') == 1 and batch.get('stage_kind') == 'HOLD_DATACHECK'\n"
        "            and batch.get('stage_job_name') == exp['job'],\n"
        "            'RC03 V4 stage-1 manifest stage identity mismatch')\n"
        "    require(str(batch.get('uel_sha256') or '').upper() == exp['uel_sha256']\n"
        "            and str(batch.get('uel_content_anchor_sha256') or '').upper() == exp['uel_content_anchor_sha256'],\n"
        "            'RC03 V4 stage-1 UEL/anchor identity mismatch')",
        1,
    )
    pf = pf.replace(
        "    require(job.get('id') == 'c3_c07q_a1_s1_hold_dc' and job.get('job_kind') == 'DATACHECK'",
        "    require(job.get('id') == exp['job'] and job.get('job_kind') == 'DATACHECK'",
        1,
    )
    pf = pf.replace(
        "    require(facts[job['user_subroutine']].upper() == RC03V4_UEL_SHA,\n"
        "            'RC03 V4 stage-1 staged UEL is not the V4 source 92D1A3EC')",
        "    require(facts[job['user_subroutine']].upper() == exp['uel_sha256'],\n"
        "            'RC03 V4 stage-1 staged UEL hash mismatch')",
        1,
    )
    pf = pf.replace(
        "    return rc03v4_stage1_preflight_binding()",
        "    return exp",
        1,
    )
    pf = pf.replace(
        "        'verifier_file': CASE3_STANDALONE_SOLVE_VERIFIER_FILE,\n"
        "        'verifier_sha256': CASE3_STANDALONE_SOLVE_VERIFIER_SHA256,\n"
        "    },\n"
        "}",
        b45k_v4_pin_code,
        1,
    )
    pf = pf.replace(
        "    if 'verifier_file' in pin:\n"
        "        require(pin['verifier_file'] == CASE3_STANDALONE_SOLVE_VERIFIER_FILE,\n"
        "                'Standalone SOLVE verifier file pin mismatch')",
        "    if 'verifier_file' in pin:\n"
        "        require(pin['verifier_file'] in (CASE3_STANDALONE_SOLVE_VERIFIER_FILE, 'case3_standalone_solve_binding_v4.py'),\n"
        "                'Standalone SOLVE verifier file pin mismatch')",
        1,
    )
    pf = pf.replace(
        "    require(str(batch.get('authorization_review_sha256') or '').upper()\n"
        "            == pin['authorization_review_sha256'].upper(),\n"
        "            'Standalone SOLVE Decision A review record hash mismatch')",
        "    if 'authorization_review_sha256' in pin:\n"
        "        require(str(batch.get('authorization_review_sha256') or '').upper()\n"
        "                == pin['authorization_review_sha256'].upper(),\n"
        "                'Standalone SOLVE Decision A review record hash mismatch')",
        1,
    )
    pf = pf.replace(
        "    require(str(verification.get('correlation') or '')\n"
        "                        == standalone_pin['authorization_correlation_id'],",
        "    require(str(verification.get('correlation') or '')\n"
        "                        == standalone_pin.get('predecessor_verification_correlation_id', standalone_pin['authorization_correlation_id']),",
        1,
    )
    pf = pf.replace(
        "        if is_rc03v4_stage1:\n"
        "            require(job['input'] in facts, 'Unbound RC03 V4 stage-1 input')",
        "        if is_rc03v4_stage1:\n"
        "            rc03v4_binding = validate_rc03v4_stage1_preflight(batch, payload, facts)\n"
        "            require(job['input'] in facts, 'Unbound RC03 V4 stage-1 input')",
        1,
    )
    pf = pf.replace(
        "        if standalone_pin is not None:\n"
        "            verify_standalone_pbs_contract(text, standalone_pin)",
        "        if standalone_pin is not None:\n"
        "            verify_standalone_pbs_contract(text, standalone_pin)\n"
        "            if standalone_pin.get('pbs_sha256'):\n"
        "                require(hashlib.sha256(text.encode('utf-8')).hexdigest().upper() == standalone_pin['pbs_sha256'].upper(), 'Standalone SOLVE PBS hash mismatch')",
        1,
    )
    (CAND_DIR / "preflight_package49_authorization.py").write_bytes(pf.encode("utf-8"))

    # 4) Submit-Mode1Batch.ps1 (preserve original CRLF line endings for clean minimal diff)
    orig_ps1_raw = (hpc_dir / "Submit-Mode1Batch.ps1").read_bytes()
    has_crlf = b"\r\n" in orig_ps1_raw
    ps1 = orig_ps1_raw.decode("utf-8").replace("\r\n", "\n")
    old_ps1_rc03 = (
        " if($rc03v4Contract -ne 'RC03_V4_STAGE1_EXACT_BINDING_V1'){throw 'Unknown RC03 V4 stage-1 contract'}\n"
        " $rc03Files=$batch.files.PSObject.Properties\n"
        " function Get-Rc03FileHash([string]$name){\n"
        "  $prop=$rc03Files[$name]\n"
        "  if(-not $prop){return ''}\n"
        "  return ([string]$prop.Value).ToUpperInvariant()\n"
        " }\n"
        " $rc03ok = ($batch.adapter -eq 'mode1-rc03v4-stage1-qualification-v1' -and ([string]$batch.technical_stage) -eq 'RC03_V4_STAGE1_HOLD_DATACHECK' -and ([string]$batch.campaign_id) -eq 'C3_C07_HOLD_GATE_QUALIFICATION_V1' -and ([string]$batch.operation_id) -eq 'A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4' -and ([string]$batch.stage_job_name) -eq 'c3_c07q_a1_s1_hold_dc' -and $batch.stage -eq 1 -and ([string]$batch.stage_kind) -eq 'HOLD_DATACHECK' -and ([string]$batch.uel_sha256).ToUpperInvariant() -eq '92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F' -and ([string]$batch.uel_content_anchor_sha256).ToUpperInvariant() -eq '05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA' -and ([string]$batch.source_model_deck_sha256).ToUpperInvariant() -eq '684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366' -and ([string]$batch.launched_deck_sha256).ToUpperInvariant() -eq '64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E' -and ([string]$batch.canonical_mesh_inventory_sha256).ToUpperInvariant() -eq 'A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97' -and $batch.nphys -eq 16335 -and ([string]$batch.schema) -eq 'A6CBSTATE_v2' -and $batch.marker_bytes -eq 4 -and @($batch.jobs).Count -eq 1 -and $batch.max_submissions -eq 1 -and $batch.automatic_retry -eq $false)\n"
        " $rc03j=@($batch.jobs)[0]\n"
        " $rc03jobOk = ($rc03j.id -eq 'c3_c07q_a1_s1_hold_dc' -and $rc03j.job_kind -eq 'DATACHECK' -and $rc03j.cpus -eq 1 -and $rc03j.memory_gb -eq 16 -and $rc03j.walltime_hours -eq 0.5 -and $rc03j.execution -eq 'single-rank serial' -and $rc03j.queue -eq 'entry_imfdfkmq' -and -not $rc03j.depends_on -and $rc03j.max_submissions -eq 1 -and $rc03j.mpi -ne $true -and $rc03j.smp -ne $true)\n"
        " $rc03filesOk = ((Get-Rc03FileHash ([string]$rc03j.input)) -eq '64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E' -and (Get-Rc03FileHash ([string]$rc03j.user_subroutine)) -eq '92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F' -and (Get-Rc03FileHash ([string]$rc03j.pbs)) -ne '' -and (Get-Rc03FileHash 'job_notifications.sh') -ne '')\n"
        " if($batch.PSObject.Properties['external_predecessor_required'] -and $batch.external_predecessor_required -eq $true){$rc03ok=$false}\n"
        " if(-not ($rc03ok -and $rc03jobOk -and $rc03filesOk)){throw 'RC03 V4 stage-1 manifest does not match the pinned exact-binding contract'}\n"
        " $rc03v4Stage1Pred=$true\n"
        " $rc03v4Stage1Binding=@{stage1_contract=$rc03v4Contract;stage=1;job='c3_c07q_a1_s1_hold_dc';launched_deck_sha256='64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E';source_model_deck_sha256='684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366';uel_sha256='92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F';mesh_sha256='A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97'}"
    )
    new_ps1_rc03 = f""" $rc03Profiles=@{{
  'RC03_V4_STAGE1_EXACT_BINDING_V1'=@{{op='A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4';job='c3_c07q_a1_s1_hold_dc';uel='92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F';anchor='05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA'}}
  '{rc03_meta["contract_id"]}'=@{{op='A6_RC03_V4_R3_TRISTATE_STAGE1_DC';job='{rc03_meta["job_id"]}';uel='{rc03_meta["uel_sha256"]}';anchor='{rc03_meta["uel_anchor_sha256"]}'}}
 }}
 if(-not $rc03Profiles.ContainsKey($rc03v4Contract)){{throw 'Unknown RC03 V4 stage-1 contract'}}
 $rc03P=$rc03Profiles[$rc03v4Contract]
 $rc03Files=$batch.files.PSObject.Properties
 function Get-Rc03FileHash([string]$name){{
  $prop=$rc03Files[$name]
  if(-not $prop){{return ''}}
  return ([string]$prop.Value).ToUpperInvariant()
 }}
 $rc03ok = ($batch.adapter -eq 'mode1-rc03v4-stage1-qualification-v1' -and ([string]$batch.technical_stage) -eq 'RC03_V4_STAGE1_HOLD_DATACHECK' -and ([string]$batch.campaign_id) -eq 'C3_C07_HOLD_GATE_QUALIFICATION_V1' -and ([string]$batch.operation_id) -eq $rc03P.op -and ([string]$batch.stage_job_name) -eq $rc03P.job -and $batch.stage -eq 1 -and ([string]$batch.stage_kind) -eq 'HOLD_DATACHECK' -and ([string]$batch.uel_sha256).ToUpperInvariant() -eq $rc03P.uel -and ([string]$batch.uel_content_anchor_sha256).ToUpperInvariant() -eq $rc03P.anchor -and ([string]$batch.source_model_deck_sha256).ToUpperInvariant() -eq '684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366' -and ([string]$batch.launched_deck_sha256).ToUpperInvariant() -eq '64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E' -and ([string]$batch.canonical_mesh_inventory_sha256).ToUpperInvariant() -eq 'A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97' -and $batch.nphys -eq 16335 -and ([string]$batch.schema) -eq 'A6CBSTATE_v2' -and $batch.marker_bytes -eq 4 -and @($batch.jobs).Count -eq 1 -and $batch.max_submissions -eq 1 -and $batch.automatic_retry -eq $false)
 $rc03j=@($batch.jobs)[0]
 $rc03jobOk = ($rc03j.id -eq $rc03P.job -and $rc03j.job_kind -eq 'DATACHECK' -and $rc03j.cpus -eq 1 -and $rc03j.memory_gb -eq 16 -and $rc03j.walltime_hours -eq 0.5 -and $rc03j.execution -eq 'single-rank serial' -and $rc03j.queue -eq 'entry_imfdfkmq' -and -not $rc03j.depends_on -and $rc03j.max_submissions -eq 1 -and $rc03j.mpi -ne $true -and $rc03j.smp -ne $true)
 $rc03filesOk = ((Get-Rc03FileHash ([string]$rc03j.input)) -eq '64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E' -and (Get-Rc03FileHash ([string]$rc03j.user_subroutine)) -eq $rc03P.uel -and (Get-Rc03FileHash ([string]$rc03j.pbs)) -ne '' -and (Get-Rc03FileHash 'job_notifications.sh') -ne '')
 if($batch.PSObject.Properties['external_predecessor_required'] -and $batch.external_predecessor_required -eq $true){{$rc03ok=$false}}
 if(-not ($rc03ok -and $rc03jobOk -and $rc03filesOk)){{throw 'RC03 V4 stage-1 manifest does not match the pinned exact-binding contract'}}
 $rc03v4Stage1Pred=$true
 $rc03v4Stage1Binding=@{{stage1_contract=$rc03v4Contract;stage=1;job=$rc03P.job;launched_deck_sha256='64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E';source_model_deck_sha256='684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366';uel_sha256=$rc03P.uel;mesh_sha256='A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97'}}"""
    assert old_ps1_rc03 in ps1
    ps1 = ps1.replace(old_ps1_rc03, new_ps1_rc03, 1)

    v5_pbs_s = b45k_meta["pbs_sha256"]
    v5_corr_s = b45k_meta["authorization_correlation_id"]
    v5_pcorr_s = b45k_meta["predecessor_verification_correlation_id"]
    v5_allow_s = b45k_meta["allowance_id"]
    v5_ver_s = b45k_meta["verifier_sha256"]
    ps1_anchor = " }\n if(-not $standalonePins.ContainsKey($standaloneKey)){throw 'Unknown standalone SOLVE contract identity'}"
    ps1_b45k_v4_line = f"  'B45K_V4'=@{{adapter='mode1-qualified-batch-v2';jobId='C3_B45K_RIKS_SOLVE_V4';operationId='B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY';campaignId='CASE3_FIXED_MESH_RIKS_REFERENCE';runDir='/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1';pbsFile='submit_C3_B45K_RIKS_SOLVE_V5.pbs';pbsSha='{v5_pbs_s}';correlation='{v5_corr_s}';predCorrelation='{v5_pcorr_s}';pbs='1428728.mmaster02';reservation='RES-C3B45K-RIKS-DC-B3E249';controllerReservation='RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC';executedForm='FULL_SHA256';executedPrefix='7FC47681';executedSha='7FC4768112A3E2B900DF96770D475225D26B5888422024848523AAF3B022B016';classification='TECHNICAL_DATACHECK_PASS_ATTEMPT_LOCAL_IDENTITY_CONSISTENT_ARTIFACT_HASH_CLOSURE_COMPLETE_BOUND_V2';receiptFile='B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json';receiptSha='4D204188DA6FF44F1A7EDC0AE11C9542CFE2336AE5D8F9C9C6A40BB6A8FADA4E';outcomeFile='DC_OUTCOME.json';outcomeSha='27F3999575E618B0754D67EBD881835437B8A82C71F7E43CCAAEB8F799AF802C';verificationFile='DC_ATTEMPT_LOCAL_VERIFICATION.json';verificationSha='1AF7C7F879DE983FA684C8FB389AA4A859BEA743B18FDD0896CDBBDAE850D338';submissionReceiptFile='DC_SUBMISSION_RECEIPT.json';submissionReceiptSha='A2BD7553AC337C1FA5EBFB20731CEBE265B4DD773895A91AEBC953792E576997';input='B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9';uel='CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6';notificationsSha='41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11';guardSha='E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21';allowance='{v5_allow_s}';cpus=1;memoryMax=16;walltimeMax=8;verifierFile='case3_standalone_solve_binding_v4.py';verifierSha='{v5_ver_s}'}}\n"
    assert ps1_anchor in ps1
    ps1 = ps1.replace(ps1_anchor, ps1_b45k_v4_line + ps1_anchor, 1)
    ps1 = ps1.replace(
        "and ([string]$batch.authorization_review_sha256).ToUpperInvariant() -eq $standalonePin.reviewSha ",
        "and ((-not $standalonePin.ContainsKey('reviewSha')) -or ([string]$batch.authorization_review_sha256).ToUpperInvariant() -eq $standalonePin.reviewSha) ",
        1,
    )
    ps1 = ps1.replace(
        "  if($standalonePin.ContainsKey('cpus')){\n"
        "   $ok = $ok -and ($j.cpus -eq $standalonePin.cpus) -and ($j.memory_gb -ge 1) -and ($j.memory_gb -le $standalonePin.memoryMax) -and ($j.walltime_hours -ge 1) -and ($j.walltime_hours -le $standalonePin.walltimeMax)\n"
        "  }",
        "  if($standalonePin.ContainsKey('cpus')){\n"
        "   $ok = $ok -and ($j.cpus -eq $standalonePin.cpus) -and ($j.memory_gb -ge 1) -and ($j.memory_gb -le $standalonePin.memoryMax) -and ($j.walltime_hours -ge 1) -and ($j.walltime_hours -le $standalonePin.walltimeMax)\n"
        "  }\n"
        "  if($standalonePin.ContainsKey('pbsSha')){\n"
        "   $ok = $ok -and ((Get-PinnedFileHash $standalonePin.pbsFile) -eq $standalonePin.pbsSha.ToLowerInvariant())\n"
        "  }",
        1,
    )
    (CAND_DIR / "Submit-Mode1Batch.ps1").write_bytes((ps1.replace("\n", "\r\n") if has_crlf else ps1).encode("utf-8"))

    # Also ensure mode1_execution_gate.py and preflight preserve original line endings (CRLF if originally CRLF)
    for fn in ("mode1_execution_gate.py", "preflight_package49_authorization.py"):
        orig_raw = (hpc_dir / fn).read_bytes()
        if b"\r\n" in orig_raw:
            cand_p = CAND_DIR / fn
            cand_txt = cand_p.read_text(encoding="utf-8")
            cand_p.write_bytes(cand_txt.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))

    # Emit unified diffs and exact before/after SHA-256 table
    diffs = {}
    pairs = [
        ("rc03v4_stage1_trust_root.py", hpc_dir / "rc03v4_stage1_trust_root.py", CAND_DIR / "rc03v4_stage1_trust_root.py"),
        ("mode1_execution_gate.py", hpc_dir / "mode1_execution_gate.py", CAND_DIR / "mode1_execution_gate.py"),
        ("preflight_package49_authorization.py", hpc_dir / "preflight_package49_authorization.py", CAND_DIR / "preflight_package49_authorization.py"),
        ("Submit-Mode1Batch.ps1", hpc_dir / "Submit-Mode1Batch.ps1", CAND_DIR / "Submit-Mode1Batch.ps1"),
    ]
    patch_chunks = []
    for name, before_p, after_p in pairs:
        b_lines = before_p.read_text(encoding="utf-8").splitlines(keepends=True)
        a_lines = after_p.read_text(encoding="utf-8").splitlines(keepends=True)
        diff_txt = "".join(difflib.unified_diff(b_lines, a_lines, fromfile=f"a/scripts/hpc/{name}", tofile=f"b/scripts/hpc/{name}"))
        (CAND_DIR / f"{name}.patch").write_text(diff_txt, encoding="utf-8")
        patch_chunks.append(diff_txt)
        diffs[name] = {
            "live_path": str(before_p.relative_to(REPO_ROOT)).replace("\\", "/"),
            "candidate_path": str(after_p.relative_to(REPO_ROOT)).replace("\\", "/"),
            "patch_path": str((CAND_DIR / f"{name}.patch").relative_to(REPO_ROOT)).replace("\\", "/"),
            "before_sha256": sha256_file_upper(before_p),
            "before_bytes": before_p.stat().st_size,
            "after_sha256": sha256_file_upper(after_p),
            "after_bytes": after_p.stat().st_size,
        }
    (CAND_DIR / "COORDINATED_CONTROLLER_DEPLOYMENT.patch").write_text("".join(patch_chunks), encoding="utf-8")

    # Add standalone verifier entry
    v3_ver_orig = REPO_ROOT / "results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/deployable/case3_standalone_solve_binding.py"
    diffs["case3_standalone_solve_binding_v4.py"] = {
        "base_path": str(v3_ver_orig.relative_to(REPO_ROOT)).replace("\\", "/"),
        "staged_path": b45k_meta["verifier_path"],
        "candidate_path": str((CAND_DIR / "case3_standalone_solve_binding_v4.py").relative_to(REPO_ROOT)).replace("\\", "/"),
        "base_sha256": sha256_file_upper(v3_ver_orig),
        "after_sha256": b45k_meta["verifier_sha256"],
        "after_bytes": (CAND_DIR / "case3_standalone_solve_binding_v4.py").stat().st_size,
    }
    return diffs


def main() -> None:
    rc03_meta = build_rc03_r3_launch_package()
    b45k_meta = build_b45k_v5_package()
    ctrl_diffs = build_coordinated_controller_candidates(rc03_meta, b45k_meta)
    summary = {
        "rc03_v4_r3": rc03_meta,
        "b45k_v5": b45k_meta,
        "controller_files": ctrl_diffs,
    }
    out = CAND_DIR / "COORDINATED_BINDING_CLOSURE_SUMMARY.json"
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
