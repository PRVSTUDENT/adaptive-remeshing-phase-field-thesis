"""Build B45K V6 non-circular artifacts and close B45KV5-BLOCK-01..03 and GAP-04..05 in isolated controller_closure_candidate/."""
from __future__ import annotations

import difflib
import hashlib
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
CAND_DIR = HERE / "controller_closure_candidate"


def sha256_bytes_upper(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def sha256_file_upper(path: Path) -> str:
    return sha256_bytes_upper(path.read_bytes())


def sha256_file_lower(path: Path) -> str:
    return sha256_file_upper(path).lower()


def build_b45k_v6_package() -> dict:
    """Emit V6 PBS, v5 verifier, V6 manifest, and V6 scientific review preserving V4/V5 untouched."""
    bdir = REPO_ROOT / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep"

    # 1. submit_C3_B45K_RIKS_SOLVE_V6.pbs preserving V5 (94E30306) & V4 (99D426C4) untouched
    v5_pbs_txt = (bdir / "submit_C3_B45K_RIKS_SOLVE_V5.pbs").read_text(encoding="utf-8")
    v6_pbs_txt = (
        v5_pbs_txt
        .replace("submit_C3_B45K_RIKS_SOLVE_V5.log", "submit_C3_B45K_RIKS_SOLVE_V6.log")
        .replace('MANIFEST_NAME="C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json"', 'MANIFEST_NAME="C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json"')
        .replace("case3_standalone_solve_binding_v4.py", "case3_standalone_solve_binding_v5.py")
    )
    assert 'MANIFEST_NAME="C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json"' in v6_pbs_txt
    assert "case3_standalone_solve_binding_v5.py" in v6_pbs_txt
    assert '--sta-path "${STAGE_DIR}/C3_B45K_RIKS_SOLVE.sta"' in v6_pbs_txt
    v6_pbs_path = bdir / "submit_C3_B45K_RIKS_SOLVE_V6.pbs"
    v6_pbs_path.write_bytes(v6_pbs_txt.encode("utf-8"))
    v6_pbs_sha = sha256_file_upper(v6_pbs_path)

    # 2. case3_standalone_solve_binding_v5.py (preserves v3 & v4 untouched)
    v4_ver_txt = (bdir / "case3_standalone_solve_binding_v4.py").read_text(encoding="utf-8")
    assert "'B45K_V4': {" in v4_ver_txt
    v5_ver_txt = (
        v4_ver_txt
        .replace("'B45K_V4': {", "'B45K_V6': {", 1)
        .replace("'pbs_file': 'submit_C3_B45K_RIKS_SOLVE_V5.pbs'", "'pbs_file': 'submit_C3_B45K_RIKS_SOLVE_V6.pbs'", 1)
        .replace(
            f"'pbs_sha256': '{sha256_file_upper(bdir / 'submit_C3_B45K_RIKS_SOLVE_V5.pbs')}'",
            f"'pbs_sha256': '{v6_pbs_sha}'",
            1,
        )
        .replace(
            "'authorization_correlation_id': 'HND-C22R-B45KV5-20261216-001'",
            "'authorization_correlation_id': 'HND-C22R-B45KV6-20261216-001'",
            1,
        )
        .replace(
            "'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-B45KV5-20261216-001.validated-response.json'",
            "'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-B45KV6-20261216-001.validated-response.json'",
            1,
        )
        .replace(
            "'authorization_schema': 'B45K_V5_SINGLE_EXECUTION_RELEASE_V1'",
            "'authorization_schema': 'B45K_V6_SINGLE_EXECUTION_RELEASE_V1'",
            1,
        )
        .replace(
            "'allowance_id': 'B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV5-20261216-001'",
            "'allowance_id': 'B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV6-20261216-001'",
            1,
        )
        .replace(
            "'verifier_file': 'case3_standalone_solve_binding_v4.py'",
            "'verifier_file': 'case3_standalone_solve_binding_v5.py'",
            1,
        )
    )
    assert "'B45K_V6': {" in v5_ver_txt
    assert "'HND-C22R-B45KV6-20261216-001'" in v5_ver_txt
    v5_ver_staged = bdir / "case3_standalone_solve_binding_v5.py"
    v5_ver_cand = CAND_DIR / "case3_standalone_solve_binding_v5.py"
    CAND_DIR.mkdir(parents=True, exist_ok=True)
    v5_ver_staged.write_bytes(v5_ver_txt.encode("utf-8"))
    v5_ver_cand.write_bytes(v5_ver_txt.encode("utf-8"))
    v5_ver_sha = sha256_file_upper(v5_ver_staged)

    # 3. C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json (preserves V5 BAFB7A25 & V4 38F6F9DD untouched)
    man = json.loads((bdir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json").read_text(encoding="utf-8"))
    v5_man_sha = sha256_file_upper(bdir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json")
    v5_man_bytes = (bdir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json").stat().st_size

    man["batch_name"] = "M1_C3_B45K_RIKS_SOLVE_BATCH_V6"
    man["manifest_revision"] = "V6"
    man["standalone_solve_contract_key"] = "B45K_V6"
    man["variant_id"] = "C3_B45K_RIKS_V6"
    man["authorization_correlation_id"] = "HND-C22R-B45KV6-20261216-001"
    man["authorization_review_relpath"] = "project_coordination/bridge_thesis_review/HND-C22R-B45KV6-20261216-001.validated-response.json"
    man["authorization_status_value"] = "PENDING_EXACT_SINGLE_JOB_RELEASE_V6"
    man["review_correlation_id"] = "HND-C22R-B45KV6-20261216-001"
    man["allowance_id"] = "B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV6-20261216-001"
    man["dependency_review_path"] = "project_coordination/standalone_solve_fixtures/B45K_V6_STANDALONE_SOLVE_SCIENTIFIC_REVIEW.json"
    man["dependency_review_status"] = "BOUND_TO_V6_MANIFEST_AND_HISTORICAL_PREDECESSOR_PROVENANCE_GAP05_CLOSED"
    man["pending_fresh_release_correlation_id"] = "HND-C22R-B45KV6-20261216-001"
    man["corrective_release_status"] = "CANDIDATE_READY_FOR_B45KV6_BLOCK01_03_CLOSURE_REVIEW"
    man["supersedes_v5_manifest"] = {
        "path": "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json",
        "sha256": v5_man_sha,
        "bytes": v5_man_bytes,
        "disposition": "PRESERVED_UNTOUCHED_REJECTED_UNDER_HND-C22R-B45KV5-20261216-001",
        "reason": "HND-C22R-B45KV5-20261216-001 REJECT required closing B45KV5-BLOCK-01..03 and GAP-04/05 with a fresh uniquely correlated candidate V6.",
    }
    man["files"].pop("case3_standalone_solve_binding_v4.py", None)
    man["files"].pop("submit_C3_B45K_RIKS_SOLVE_V5.pbs", None)
    man["files"]["case3_standalone_solve_binding_v5.py"] = v5_ver_sha.lower()
    man["files"]["submit_C3_B45K_RIKS_SOLVE_V6.pbs"] = v6_pbs_sha.lower()

    v6_cmd = 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/submit_C3_B45K_RIKS_SOLVE_V6.pbs"'
    man["jobs"][0]["pbs"] = "submit_C3_B45K_RIKS_SOLVE_V6.pbs"
    man["jobs"][0]["command"] = v6_cmd
    man["jobs"][0]["command_sha256"] = hashlib.sha256(" ".join(v6_cmd.strip().split()).encode("utf-8")).hexdigest().lower()
    man["jobs"][0]["verifier_files"] = ["case3_standalone_solve_binding_v5.py", "submit_C3_B45K_RIKS_SOLVE_V6.pbs"]
    man["jobs"][0]["purpose"] = (
        "Corrective V6 rerun of B45K fixed-mesh (45,009 el) forward RIKS solve after 1428866.mmaster02 "
        "Exit 247 watchdog STA-path mismatch (--sta-path=${STAGE_DIR}/C3_B45K_RIKS_SOLVE.sta), closing "
        "B45KV5-BLOCK-01..03 and GAP-04..05; 1 CPU, 16 GB, 8 h, 0 retries, frozen CE8D5EDC and deck B3E2494A."
    )

    v6_man_path = bdir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json"
    v6_man_path.write_bytes((json.dumps(man, indent=2) + "\n").encode("utf-8"))
    v6_man_sha_upper = sha256_file_upper(v6_man_path)

    # 4. B45K_V6_STANDALONE_SOLVE_SCIENTIFIC_REVIEW.json (closes GAP-05 cleanly while preserving V5 untouched)
    rev_v5 = json.loads(
        (REPO_ROOT / "project_coordination/standalone_solve_fixtures/B45K_V5_STANDALONE_SOLVE_SCIENTIFIC_REVIEW.json").read_text(encoding="utf-8")
    )
    rev_v5["record"] = "GENUINE_B45K_V6_PREDECESSOR_SCIENTIFIC_DEPENDENCY_REVIEW"
    rev_v5["compiled_at_utc"] = "2026-12-16T08:32:00+00:00"
    rev_v5["batch_manifest_sha256"] = v6_man_sha_upper.lower()
    rev_v5["authorization_correlation_id"] = "HND-C22R-B45KV6-20261216-001"
    rev_v5["predecessor_verification_correlation_id"] = "HND-C22R-B45KOUT-20261215-001"
    rev_v5["field_level_source_trace"]["batch_manifest_sha256"] = (
        f"Derived directly from candidate V6 manifest models/pandey_kumar_mode1/327_c3_b45k_riks_prep/"
        f"C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json (sha256 {v6_man_sha_upper.lower()}); historical V3/V4/V5 manifests preserved untouched."
    )
    rev_v5["field_level_source_trace"]["authorization_correlation_id"] = (
        "Target fresh release transaction HND-C22R-B45KV6-20261216-001 (distinct from historical predecessor datacheck acceptance "
        "HND-C22R-B45KOUT-20261215-001, which verified datacheck 1428728 only and does not authorize B45K V6 execution)."
    )
    rev_v5["field_level_source_trace"]["predecessor_verification_correlation_id"] = (
        "Historical PAD independent review HND-C22R-B45KOUT-20261215-001 (decision_B=ACCEPT on datacheck 1428728.mmaster02)."
    )
    rev_v5["review_basis_notes"] = (
        "Closes B45KV5-GAP-05: separates historical predecessor datacheck verification (1428728 via HND-C22R-B45KOUT-20261215-001) "
        "from fresh corrective V6 release request HND-C22R-B45KV6-20261216-001 without modifying historical records."
    )
    rev_v6_path = REPO_ROOT / "project_coordination/standalone_solve_fixtures/B45K_V6_STANDALONE_SOLVE_SCIENTIFIC_REVIEW.json"
    rev_v6_path.write_bytes((json.dumps(rev_v5, indent=2) + "\n").encode("utf-8"))

    return {
        "verifier_path": str(v5_ver_staged.relative_to(REPO_ROOT)).replace("\\", "/"),
        "verifier_sha256": v5_ver_sha,
        "pbs_path": str(v6_pbs_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "pbs_sha256": v6_pbs_sha,
        "manifest_path": str(v6_man_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "manifest_sha256": v6_man_sha_upper,
        "manifest_sha256_lower": v6_man_sha_upper.lower(),
        "scientific_review_path": str(rev_v6_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "scientific_review_sha256": sha256_file_upper(rev_v6_path),
        "allowance_id": "B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV6-20261216-001",
        "authorization_correlation_id": "HND-C22R-B45KV6-20261216-001",
        "predecessor_verification_correlation_id": "HND-C22R-B45KOUT-20261215-001",
        "job_id": "C3_B45K_RIKS_SOLVE_V4",
        "variant_id": "C3_B45K_RIKS_V6",
        "contract_key": "B45K_V6",
    }


def rebuild_controller_candidates(b6: dict) -> dict:
    """Update controller closure candidates from live scripts/hpc/ closing BLOCK-01..03 while preserving RC03 R3."""
    import build_coordinated_binding_closure_v5 as v5b

    hpc_dir = REPO_ROOT / "scripts/hpc"
    rc03_meta = v5b.build_rc03_r3_launch_package()
    # Reuse v5b RC03 R3 trust-root generation (writes rc03v4_stage1_trust_root.py cleanly; zero changes needed there)
    # Build controller candidates with v5b helper first, then patch B45K_V4 -> B45K_V6 + BLOCK-01..03 cleanly.
    v5_b45k_dummy = {
        "manifest_path": "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json",
        "verifier_path": "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/case3_standalone_solve_binding_v4.py",
        "manifest_sha256": sha256_file_upper(REPO_ROOT / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json"),
        "pbs_sha256": sha256_file_upper(REPO_ROOT / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/submit_C3_B45K_RIKS_SOLVE_V5.pbs"),
        "verifier_sha256": sha256_file_upper(REPO_ROOT / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/case3_standalone_solve_binding_v4.py"),
        "authorization_correlation_id": "HND-C22R-B45KV5-20261216-001",
        "predecessor_verification_correlation_id": "HND-C22R-B45KOUT-20261215-001",
        "allowance_id": "B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV5-20261216-001",
    }
    import shutil as _sh
    _sh.copy2(REPO_ROOT / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/case3_standalone_solve_binding_v4.py", CAND_DIR / "case3_standalone_solve_binding_v4.py")
    # NOTE: do not overwrite V5 files on disk! Call only build_coordinated_controller_candidates from v5b.
    v5b.build_coordinated_controller_candidates(rc03_meta, v5_b45k_dummy)

    # Now upgrade controller_closure_candidate/{mode1_execution_gate.py, preflight_package49_authorization.py, Submit-Mode1Batch.ps1}
    # from V5-draft -> B45K_V6 + strict B45KV5-BLOCK-01..03 closure.
    gate_p = CAND_DIR / "mode1_execution_gate.py"
    gate = gate_p.read_text(encoding="utf-8")

    # 1) Pin block: B45K_V4 -> B45K_V6 + canonical_manifest_relpath + manifest_sha256 + V6 artifacts
    gate = gate.replace("'B45K_V4': {", "'B45K_V6': {", 1)
    gate = gate.replace("'variant_id': 'C3_B45K_RIKS_V4',", "'variant_id': 'C3_B45K_RIKS_V6',", 1)
    gate = gate.replace("'pbs_file': 'submit_C3_B45K_RIKS_SOLVE_V5.pbs',", "'pbs_file': 'submit_C3_B45K_RIKS_SOLVE_V6.pbs',", 1)
    gate = gate.replace(f"'pbs_sha256': '{v5_b45k_dummy['pbs_sha256']}',", f"'pbs_sha256': '{b6['pbs_sha256']}',", 1)
    gate = gate.replace(
        "'authorization_correlation_id': 'HND-C22R-B45KV5-20261216-001',",
        "'authorization_correlation_id': 'HND-C22R-B45KV6-20261216-001',\n"
        f"        'canonical_manifest_relpath': '{b6['manifest_path']}',\n"
        f"        'manifest_sha256': '{b6['manifest_sha256']}',",
        1,
    )
    gate = gate.replace(
        "'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-B45KV5-20261216-001.validated-response.json',",
        "'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-B45KV6-20261216-001.validated-response.json',",
        1,
    )
    gate = gate.replace("'authorization_schema': 'B45K_V5_SINGLE_EXECUTION_RELEASE_V1',", "'authorization_schema': 'B45K_V6_SINGLE_EXECUTION_RELEASE_V1',", 1)
    gate = gate.replace(
        "'allowance_id': 'B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV5-20261216-001',",
        "'allowance_id': 'B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV6-20261216-001',",
        1,
    )
    gate = gate.replace("'verifier_file': 'case3_standalone_solve_binding_v4.py',", "'verifier_file': 'case3_standalone_solve_binding_v5.py',", 1)
    gate = gate.replace(f"'verifier_sha256': '{v5_b45k_dummy['verifier_sha256']}',", f"'verifier_sha256': '{b6['verifier_sha256']}',", 1)
    gate = gate.replace(
        "(CASE3_STANDALONE_SOLVE_VERIFIER_FILE, 'case3_standalone_solve_binding_v4.py')",
        "(CASE3_STANDALONE_SOLVE_VERIFIER_FILE, 'case3_standalone_solve_binding_v5.py')",
        1,
    )

    # 2) Close BLOCK-01, BLOCK-02, BLOCK-03 in _verify_b45k_v4_decision_a_record & verify_decision_a_record call site
    old_fn = """def _verify_b45k_v4_decision_a_record(batch, pin, root):
    review_path = (root / pin['authorization_review_relpath']).resolve()
    require(review_path.is_relative_to((root / 'project_coordination/bridge_thesis_review').resolve()),
            'B45K V4 Decision A review outside bridge_thesis_review')
    require(review_path.is_file(), 'B45K V4 authenticated release review missing')
    outer = load(review_path)
    if isinstance(outer, dict) and 'status' in outer:
        require(outer.get('status') == 'OK', 'B45K V4 bridge transport status is not OK')
        require(str(outer.get('bridge_handoff_id') or '') == pin['authorization_correlation_id'],
                'B45K V4 bridge handoff correlation mismatch')
    record = load_decision_response(review_path)
    require(str(record.get('correlation_id') or '') == pin['authorization_correlation_id'],
            'B45K V4 Decision A correlation id mismatch')
    require(record.get('decision') == 'APPROVE', 'B45K V4 Decision A review decision is not APPROVE')
    ex = record.get('execution_authorization') or {}
    require(ex.get('operation_id') == pin['authorization_operation_id'],
            'B45K V4 Decision A operation_id mismatch')
    require(int(ex.get('max_new_pbs_submissions', -1)) == 1 and int(ex.get('automatic_retries', -1)) == 0,
            'B45K V4 Decision A once-only/no-retry envelope mismatch')
    manifest_path = root / 'models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V5.json'
    live_manifest_sha = digest(manifest_path.read_bytes()).upper() if manifest_path.is_file() else ''
    approved_msha = str(ex.get('manifest_sha256') or ex.get('approved_manifest_sha256') or '').upper()
    require(bool(approved_msha) and approved_msha == live_manifest_sha,
            'B45K V4 Decision A manifest_sha256 does not bind the live V5 manifest')
    approved_pbs = str(ex.get('pbs_sha256') or '').upper()
    if approved_pbs:
        require(approved_pbs == pin['pbs_sha256'].upper(), 'B45K V4 Decision A PBS sha256 mismatch')
    approved_ver = str(ex.get('verifier_sha256') or '').upper()
    if approved_ver:
        require(approved_ver == pin['verifier_sha256'].upper(), 'B45K V4 Decision A verifier sha256 mismatch')
    return record


def verify_decision_a_record(batch, pin, root=ROOT):
    \"\"\"Decision A identity: exact authenticated review bytes + grant of the allowance.\"\"\"
    if pin.get('authorization_schema') == 'B45K_V5_SINGLE_EXECUTION_RELEASE_V1':
        return _verify_b45k_v4_decision_a_record(batch, pin, root)"""

    new_fn = """def _require_hex64_exact(val, expected_upper, label):
    require(isinstance(val, str) and bool(re.fullmatch(r'[A-Fa-f0-9]{64}', val)),
            label + ' must be a mandatory non-empty 64-character hex SHA-256')
    require(val.upper() == str(expected_upper or '').upper(),
            label + ' mismatch vs pinned identity')
    return val.upper()


def _verify_b45k_v4_decision_a_record(batch, pin, root, manifest_path=None):
    # BLOCK-03: require candidate manifest_path and bind exact candidate bytes == canonical V6 manifest.
    require(manifest_path is not None, 'B45K V6 Decision A requires explicit candidate manifest_path')
    cand_path = Path(manifest_path).resolve()
    require(cand_path.is_file(), 'B45K V6 candidate manifest file missing')
    canon_path = (root / pin['canonical_manifest_relpath']).resolve()
    require(canon_path.is_file(), 'B45K V6 canonical manifest file missing')
    cand_bytes = cand_path.read_bytes()
    canon_bytes = canon_path.read_bytes()
    cand_sha = digest(cand_bytes).upper()
    canon_sha = digest(canon_bytes).upper()
    require(cand_path == canon_path and cand_sha == canon_sha == pin['manifest_sha256'].upper(),
            'B45K V6 candidate manifest path or bytes differ from pinned canonical V6 manifest')
    require(json.loads(cand_bytes.decode('utf-8-sig')) == batch,
            'B45K V6 parsed batch differs from candidate manifest bytes')

    # BLOCK-02: require authenticated outer PAD/Tampermonkey validated-response envelope (never bare inner JSON).
    review_path = (root / pin['authorization_review_relpath']).resolve()
    require(review_path.is_relative_to((root / 'project_coordination/bridge_thesis_review').resolve()),
            'B45K V6 Decision A review outside bridge_thesis_review')
    require(review_path.name.endswith('.validated-response.json') and review_path.is_file(),
            'B45K V6 authenticated .validated-response.json missing')
    outer = load(review_path)
    require(isinstance(outer, dict) and 'status' in outer and 'bridge_handoff_id' in outer and 'response' in outer,
            'B45K V6 Decision A requires canonical outer bridge envelope (bare inner JSON rejected)')
    require(outer.get('status') == 'OK', 'B45K V6 bridge transport status is not OK')
    require(outer.get('bridge_handoff_id') == pin['authorization_correlation_id'],
            'B45K V6 bridge handoff correlation mismatch')
    copied_raw = outer.get('copied_at')
    require(isinstance(copied_raw, str) and bool(copied_raw.strip()),
            'B45K V6 outer bridge envelope missing copied_at timestamp')
    try:
        copied_dt = datetime.fromisoformat(copied_raw.strip().replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError('B45K V6 outer bridge copied_at malformed: ' + str(exc))
    require(copied_dt.tzinfo is not None and copied_dt >= datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc),
            'B45K V6 outer bridge copied_at stale or timezone-naive')
    require(isinstance(outer.get('response'), str) and bool(outer['response'].strip()),
            'B45K V6 outer bridge response payload empty')

    record = load_decision_response(review_path)
    require(not record.get('synthetic_test') and not record.get('is_synthetic_fixture'),
            'B45K V6 synthetic test fixture cannot authorize live execution')
    require(record.get('protocol') == 'INDEPENDENT_STRUCTURED_REVIEW_V1',
            'B45K V6 Decision A protocol mismatch')
    require(record.get('correlation_id') == pin['authorization_correlation_id'],
            'B45K V6 Decision A correlation id mismatch')
    require(record.get('task_id') == 'METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1'
            and record.get('goal_id') == 'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1',
            'B45K V6 Decision A task/goal identity mismatch')
    require(record.get('master_goal_status') == 'OPEN',
            'B45K V6 Decision A master_goal_status must be OPEN')
    require(record.get('decision') == 'APPROVE', 'B45K V6 Decision A review decision is not APPROVE')

    # BLOCK-01: enforce all 6 exact mandatory execution_authorization fields without optional guards or aliases.
    ex = record.get('execution_authorization')
    require(isinstance(ex, dict), 'B45K V6 Decision A execution_authorization object required')
    require(ex.get('operation_id') == pin['authorization_operation_id'],
            'B45K V6 Decision A operation_id mismatch')
    require(type(ex.get('max_new_pbs_submissions')) is int and ex['max_new_pbs_submissions'] == 1,
            'B45K V6 Decision A max_new_pbs_submissions must be integer 1')
    require(type(ex.get('automatic_retries')) is int and ex['automatic_retries'] == 0,
            'B45K V6 Decision A automatic_retries must be integer 0')
    _require_hex64_exact(ex.get('manifest_sha256'), cand_sha, 'B45K V6 Decision A manifest_sha256')
    _require_hex64_exact(ex.get('pbs_sha256'), pin['pbs_sha256'], 'B45K V6 Decision A pbs_sha256')
    _require_hex64_exact(ex.get('verifier_sha256'), pin['verifier_sha256'], 'B45K V6 Decision A verifier_sha256')
    return record


def verify_decision_a_record(batch, pin, root=ROOT, manifest_path=None):
    \"\"\"Decision A identity: exact authenticated review bytes + grant of the allowance.\"\"\"
    if pin.get('authorization_schema') == 'B45K_V6_SINGLE_EXECUTION_RELEASE_V1':
        return _verify_b45k_v4_decision_a_record(batch, pin, root, manifest_path=manifest_path)"""

    old_fn_crlf = old_fn.replace("\n", "\r\n") if "\r\n" in gate else old_fn
    new_fn_eol = new_fn.replace("\n", "\r\n") if "\r\n" in gate else new_fn
    assert old_fn_crlf in gate, "Could not locate _verify_b45k_v4_decision_a_record target"
    gate = gate.replace(old_fn_crlf, new_fn_eol, 1)

    call_old = "verify_decision_a_record(batch, standalone_pin, root)"
    call_new = "verify_decision_a_record(batch, standalone_pin, root, manifest_path=path)"
    assert call_old in gate
    gate = gate.replace(call_old, call_new, 1)
    gate_p.write_bytes(gate.encode("utf-8"))

    # 3) Update preflight_package49_authorization.py pins B45K_V4 -> B45K_V6
    pf_p = CAND_DIR / "preflight_package49_authorization.py"
    pf = pf_p.read_text(encoding="utf-8")
    pf = pf.replace("'B45K_V4': {", "'B45K_V6': {", 1)
    pf = pf.replace("'variant_id': 'C3_B45K_RIKS_V4',", "'variant_id': 'C3_B45K_RIKS_V6',", 1)
    pf = pf.replace("'pbs_file': 'submit_C3_B45K_RIKS_SOLVE_V5.pbs',", "'pbs_file': 'submit_C3_B45K_RIKS_SOLVE_V6.pbs',", 1)
    pf = pf.replace(f"'pbs_sha256': '{v5_b45k_dummy['pbs_sha256']}',", f"'pbs_sha256': '{b6['pbs_sha256']}',", 1)
    pf = pf.replace(
        "'authorization_correlation_id': 'HND-C22R-B45KV5-20261216-001',",
        "'authorization_correlation_id': 'HND-C22R-B45KV6-20261216-001',\n"
        f"        'canonical_manifest_relpath': '{b6['manifest_path']}',\n"
        f"        'manifest_sha256': '{b6['manifest_sha256']}',",
        1,
    )
    pf = pf.replace(
        "'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-B45KV5-20261216-001.validated-response.json',",
        "'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-B45KV6-20261216-001.validated-response.json',",
        1,
    )
    pf = pf.replace("'authorization_schema': 'B45K_V5_SINGLE_EXECUTION_RELEASE_V1',", "'authorization_schema': 'B45K_V6_SINGLE_EXECUTION_RELEASE_V1',", 1)
    pf = pf.replace(
        "'allowance_id': 'B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV5-20261216-001',",
        "'allowance_id': 'B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV6-20261216-001',",
        1,
    )
    pf = pf.replace("'verifier_file': 'case3_standalone_solve_binding_v4.py',", "'verifier_file': 'case3_standalone_solve_binding_v5.py',", 1)
    pf = pf.replace(f"'verifier_sha256': '{v5_b45k_dummy['verifier_sha256']}',", f"'verifier_sha256': '{b6['verifier_sha256']}',", 1)
    pf = pf.replace(
        "(CASE3_STANDALONE_SOLVE_VERIFIER_FILE, 'case3_standalone_solve_binding_v4.py')",
        "(CASE3_STANDALONE_SOLVE_VERIFIER_FILE, 'case3_standalone_solve_binding_v5.py')",
        1,
    )
    pf_corr_old = (
        "                and str(verification.get('correlation') or '')\n"
        "                == standalone_pin['authorization_correlation_id'],"
    )
    # Handle exact 24-space indentation in preflight_package49_authorization.py line 840
    pf_corr_old_24 = (
        "                        and str(verification.get('correlation') or '')\n"
        "                        == standalone_pin['authorization_correlation_id'],"
    )
    pf_corr_new_24 = (
        "                        and str(verification.get('correlation') or '')\n"
        "                        == standalone_pin.get('predecessor_verification_correlation_id', standalone_pin['authorization_correlation_id']),"
    )
    pf_norm = pf.replace("\r\n", "\n")
    assert pf_corr_old_24 in pf_norm, "Could not locate line 840 predecessor correlation check in preflight_package49_authorization.py"
    pf = pf_norm.replace(pf_corr_old_24, pf_corr_new_24, 1)
    pf_p.write_bytes(pf.encode("utf-8"))

    # 4) Update Submit-Mode1Batch.ps1 B45K_V4 -> B45K_V6 pin line cleanly
    ps1_p = CAND_DIR / "Submit-Mode1Batch.ps1"
    ps1 = ps1_p.read_text(encoding="utf-8")
    ps1 = (
        ps1
        .replace("'B45K_V4'=@{", "'B45K_V6'=@{", 1)
        .replace("pbsFile='submit_C3_B45K_RIKS_SOLVE_V5.pbs'", "pbsFile='submit_C3_B45K_RIKS_SOLVE_V6.pbs'", 1)
        .replace(f"pbsSha='{v5_b45k_dummy['pbs_sha256']}'", f"pbsSha='{b6['pbs_sha256']}'", 1)
        .replace("correlation='HND-C22R-B45KV5-20261216-001'", "correlation='HND-C22R-B45KV6-20261216-001'", 1)
        .replace(
            "allowance='B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV5-20261216-001'",
            "allowance='B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV6-20261216-001'",
            1,
        )
        .replace("verifierFile='case3_standalone_solve_binding_v4.py'", "verifierFile='case3_standalone_solve_binding_v5.py'", 1)
        .replace(f"verifierSha='{v5_b45k_dummy['verifier_sha256']}'", f"verifierSha='{b6['verifier_sha256']}'", 1)
    )
    ps1_p.write_bytes(ps1.encode("utf-8"))

    # Preserve original line endings (CRLF iff live file uses CRLF) for clean minimal patches
    for fn in ("rc03v4_stage1_trust_root.py", "mode1_execution_gate.py", "preflight_package49_authorization.py", "Submit-Mode1Batch.ps1"):
        orig_raw = (hpc_dir / fn).read_bytes()
        cand_p = CAND_DIR / fn
        cand_txt = cand_p.read_text(encoding="utf-8").replace("\r\n", "\n")
        if b"\r\n" in orig_raw:
            cand_p.write_bytes(cand_txt.replace("\n", "\r\n").encode("utf-8"))
        else:
            cand_p.write_bytes(cand_txt.encode("utf-8"))

    # 5) Regenerate all unified diffs vs live scripts/hpc/ & remove stale v4 copy from CAND_DIR if present
    stale_v4 = CAND_DIR / "case3_standalone_solve_binding_v4.py"
    if stale_v4.is_file():
        stale_v4.unlink()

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

    v3_ver_orig = REPO_ROOT / "results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3/deployable/case3_standalone_solve_binding.py"
    diffs["case3_standalone_solve_binding_v5.py"] = {
        "base_path": str(v3_ver_orig.relative_to(REPO_ROOT)).replace("\\", "/"),
        "staged_path": b6["verifier_path"],
        "candidate_path": str((CAND_DIR / "case3_standalone_solve_binding_v5.py").relative_to(REPO_ROOT)).replace("\\", "/"),
        "base_sha256": sha256_file_upper(v3_ver_orig),
        "after_sha256": b6["verifier_sha256"],
        "after_bytes": (CAND_DIR / "case3_standalone_solve_binding_v5.py").stat().st_size,
    }
    return {"rc03_v4_r3": rc03_meta, "b45k_v6": b6, "controller_files": diffs}


def main() -> None:
    b6 = build_b45k_v6_package()
    summary = rebuild_controller_candidates(b6)
    (CAND_DIR / "COORDINATED_BINDING_CLOSURE_SUMMARY.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
