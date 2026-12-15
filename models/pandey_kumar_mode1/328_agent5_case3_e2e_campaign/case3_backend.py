"""Agent 5 v5/v6/v7: concrete Case 3 backend (prepare / submit / poll / harvest).

Operations:
  * A5_CASE3_AUTHENTIC_STATE_ABI_AND_CONCRETE_BACKEND_V5 (v5, unchanged below)
  * A5_CASE3_STAGED_BACKEND_INTEGRATION_V6: the staged workflow
        HOLD_DATACHECK -> HOLD_SOLVE -> TERMINAL_HOLD_GATE (accepted hold receipt)
        -> FORWARD_RESTART_DATACHECK -> FORWARD_RESTART_SOLVE
    is integrated as an explicit fail-closed phase state machine
    (``staged_phase_machine``), with the production frozen UEL CE8D5EDC for the
    hold phases and the RC-03 hardened experimental restart-aware UEL (735722C8,
    superseding C1364CE1) for the experimental route, oldjob/restart linkage,
    and an authenticated hold-acceptance receipt that is required before ANY
    forward preparation or submission (ORCH47-A5-04).
  * A5_CASE3_RC03_V3_STAGED_CONTRACT_INTEGRATION_V7 (HND-C22R-ORCH51-20261215-001
    ORCH51-A5-01, OFFLINE ONLY): extends the staged backend to recognize the
    RC-03 hardened experimental identity (735722C8) and its contracts:
      - the explicit authenticated per-stage mode descriptor
        ``cb_exec_mode_v2.txt`` (magic ``A6EXECMODE v2``; FRESH for S1/S2,
        RESTART with pred=c3_c07q_a1_s2_hold_solve for S3/S4); missing /
        malformed / contradictory descriptors fail closed;
      - the snapshot-v2 / receipt-v2 publication contract
        (``cb_committed_state_v2.bin`` + ``cb_hold_receipt_v2.manifest``,
        token-based publication with a finalised, self-digested,
        ENDOFRECEIPT-terminated receipt written LAST); the controller binds BOTH
        external sha256 values;
      - the four pinned Agent 6 V3 ALT-A1 stage manifests (index sha 7FE3A0B6);
      - the superseded C1364CE1 identity and the frozen CE8D5EDC identity are
        rejected for the experimental restart route;
      - every record keeps ``physical_release_authorized=false``.
    See ``StagedCase3Backend`` at the end of this module.


This module replaces whole-cycle success mocks with the production-equivalent
execution interfaces required by ORCH44-A5-14:

  * ``prepare``  - authenticates the donor terminal-state artifact against the
                   committed C07 preparation manifest hash, extracts the terminal
                   state through the safe companion-UMAT STATEV channel, calls
                   the qualified Case 3 state-transfer functions
                   (``case3_single_job_orchestrator.transfer_nodal_fields`` /
                   ``transfer_gp_history``, generator code sha256 18491F56...),
                   builds the 18-value *INITIAL CONDITIONS records through the
                   state ABI (triangle asymmetry handled), writes the derived
                   hold-only deck, and writes a manifest whose ``files`` hash map
                   is verified by the same rules as Invoke-Mode1Execution.ps1.
  * ``submit``   - validates the manifest (scope, exact artifact hashes,
                   authorization identity, frozen UEL identity, command hash,
                   SOLVE preconditions) and invokes the sole live entrypoint
                   ``scripts/hpc/Invoke-Mode1Execution.ps1 -ManifestPath ...``.
  * ``poll``     - scheduler boundary (mocked in the bounded offline scenario).
  * ``harvest``  - ODB/state extraction boundary (mocked in the bounded offline
                   scenario), with exact artifact hash verification.

Architecture feasibility is enforced before any cycle preparation:
under frozen CE8D5EDC the separate hold/restart architecture is NOT admissible
(Agent 6 BLK-A6-01 / A6R-01..A6R-04: COMMON state is zeroed at LOP=0 and the
SVARS reload is gated KSTEP==1, so a Step-2 *RESTART, READ loses H). The
combined architecture requires a qualified pre-Step-2 enforcement predicate
that does not exist. Therefore the concrete backend refuses full-cycle
preparation; only the hold-only phase (A6R-05, feasible with frozen CE8D5EDC)
can be prepared and is demonstrated in the bounded offline scenario.

Stdlib only. Nothing here consumes PBS or writes outside an explicit campaign
root.
"""
from __future__ import division, print_function

import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess

import campaign_engine as ce
import staged_phase_machine as spm
import state_abi as abi

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

ENTRYPOINT_REL = "scripts/hpc/Invoke-Mode1Execution.ps1"
QUALIFIED_ORCH_REL = "models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py"
QUALIFIED_ORCH_SHA256 = abi.QUALIFIED_TRANSFER_CODE_SHA256
FROZEN_UEL_REL = abi.FROZEN_UEL_REL_PATH
FROZEN_UEL_SHA256 = abi.FROZEN_UEL_SHA256
A6_RESTART_EVIDENCE_REL = abi.A6_EVIDENCE_REL_PATH

# --- v6/v7 staged backend: RC-03 experimental UEL + restart contracts ---
EXPERIMENTAL_RESTART_UEL_REL = spm.EXPERIMENTAL_RESTART_UEL_REL
EXPERIMENTAL_RESTART_UEL_SHA256 = spm.EXPERIMENTAL_RESTART_UEL_SHA256
SUPERSEDED_EXPERIMENTAL_RESTART_UEL_REL = spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_REL
SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256 = (
    spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256
)
COMMITTED_SNAPSHOT_FILENAME = spm.SNAPSHOT_FILENAME
HOLD_RECEIPT_MANIFEST_FILENAME = spm.HOLD_RECEIPT_V2_FILENAME
MODE_DESCRIPTOR_FILENAME = spm.MODE_DESCRIPTOR_FILENAME
PHYSICAL_RELEASE_AUTHORIZED = spm.PHYSICAL_RELEASE_AUTHORIZED
#: Agent 6 A6_ARCHITECTURE_DECISION_AND_QUALIFICATION_V1 recorded preview of the
#: C07 forward-restart input (reproduced byte-exactly by build_forward_restart_deck).
C07_FORWARD_RESTART_PREVIEW_SHA256 = (
    "36E368EB27D68DDEB47BF33EE010DB0A43B12F0F8D598112F957A6AF6004CC21"
)
#: Agent 6 v2 (A6_QUAL_V1_STAGE_MANIFESTS_V2[_ALT_A1] STAGE3/STAGE4) pins the
#: materialised forward-restart input to this exact identity (474 B, 20 lines).
#: Agent 5's deterministic transform reproduces it byte-for-byte with the
#: recorded title line, so both agents pin the same forward input bytes.
A6_V2_FORWARD_RESTART_TITLE = (
    "C3_C07_HOLD_GATE_QUALIFICATION_V1 forward restart continuation "
    "(proposed; NOT AUTHORIZED)"
)
A6_V2_FORWARD_RESTART_INPUT_SHA256 = (
    "818103B3CBC9FA436AB1656C34011CB607D68D267EDC1EA27C9CDDE2F174D224"
)
#: Agent 6 v2 findings that stay OPEN as release preconditions. The staged
#: backend records them in every forward authorization; it never treats them as
#: satisfied (ORCH47-A6-03 / Agent 6 A6-C07-RC-03/04/05/07).
STAGED_OPEN_RELEASE_PRECONDITIONS = (
    "PRECOND-1: RC-03 v3 experimental identity 735722C8 supersedes C1364CE1 "
    "(must-not-run, byte-preserved); any further source change requires an "
    "EXPLICIT VERSIONED SUPERSESSION record -- changed bytes are never silently "
    "accepted",
    "PRECOND-2 / A6-C07-RC-03: closed at SOURCE LEVEL by the RC-03 hardened "
    "identity (authenticated FRESH/RESTART mode descriptor); native confirmation "
    "of the stage-4 build behaviour is still outstanding",
    "PRECOND-3 / A6-C07-RC-05: identical Abaqus release, precision and "
    "user-subroutine compiler environment for hold and forward (restart-file stamp "
    "and sequential-unformatted snapshot ABI; measured record-marker size bound)",
    "PRECOND-4: new finite once-only authorization bound to each stage manifest "
    "sha256 (V3 index 7FE3A0B6); existing allowances are not reused; zero retries",
    "PRECOND-5 / ORCH47-C07-01: independent Agent 1 common-coordinate irreversibility "
    "closure remains a prerequisite to physical C07 qualification",
    "A6-C07-RC-04: the committed-state snapshot is not part of the Abaqus restart "
    "file set - cb_committed_state_v2.bin and cb_hold_receipt_v2.manifest must be "
    "staged byte-identically, re-hashed and BOTH external sha256 values bound",
    "A6-C07-RC-07: a datacheck is not evidence of committed-state restoration; "
    "restoration evidence is only the forward SOLVE A6-RESTORE line",
)
#: Agent 6 recorded preview of the C07 hold-only input (v5 already reproduces it).
#: Agent 6 A6_HOLD_FORWARD_DECOMPOSITION_PROPOSAL preview = FREQUENCY=0 form,
#: Agent 6 hold_only_deck/ final artifact = FREQUENCY=1 form.
C07_HOLD_ONLY_PROPOSAL_PREVIEW_SHA256 = (
    "7CB9E80DDBAE1BB0D732D0AACD7E0825E5E91F02386A2E1EC08EA664986F7C12"
)
C07_HOLD_ONLY_FINAL_ARTIFACT_SHA256 = (
    "64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E"
)
C07_HOLD_ONLY_PREVIEW_SHA256 = C07_HOLD_ONLY_PROPOSAL_PREVIEW_SHA256
C07_PREPARATION_MANIFEST_REL = (
    "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/"
    "C3_PROSP_C07_PREPARATION_MANIFEST.json"
)
C07_GENERATION_RECORD_REL = (
    "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/"
    "PROSPECTIVE_C07_GENERATION_RECORD.json"
)
HOLD_ONLY_PREVIEW_SHA256 = "7CB9E80DDBAE1BB0D732D0AACD7E0825E5E91F02386A2E1EC08EA664986F7C12"

MODE1_SCOPE_REL = os.path.join("models", "pandey_kumar_mode1")
QUALIFIED_ADAPTER = "mode1-qualified-batch-v2"


class ManifestValidationError(ValueError):
    """Fail-closed manifest / artifact validation failure."""


# ---------------------------------------------------------------------------
# Hashing / JSON helpers
# ---------------------------------------------------------------------------
def file_sha256(path):
    return ce.file_sha256(path)


def _json_load(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _write_json_atomic(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _canon_key(k):
    if isinstance(k, tuple):
        return "%d_%d" % (int(k[0]), int(k[1]))
    return str(k)


def digest_sorted_mapping(mapping):
    """Deterministic sha256 over a mapping of scalar / 2-vector values."""
    h = hashlib.sha256()
    items = sorted(((_canon_key(k), v) for k, v in mapping.items()), key=lambda kv: kv[0])
    for k, v in items:
        if isinstance(v, (list, tuple)):
            v = [float(x) for x in v]
        else:
            v = float(v)
        h.update(("%s\t%s\n" % (k, json.dumps(v, sort_keys=True, ensure_ascii=True))).encode("utf-8"))
    return h.hexdigest().upper()


def _valid_sha(v):
    return (isinstance(v, str) and len(v) == 64
            and all(c in "0123456789abcdefABCDEF" for c in v)
            and len(set(v.upper())) > 1)


# ---------------------------------------------------------------------------
# Architecture feasibility (explicit gate in addition to accounting)
# ---------------------------------------------------------------------------
def phase_feasible_under_frozen_uel(phase):
    """Return (ok, detail) for one phase under frozen CE8D5EDC.

    Agent 6 A6_C07_RESTART_FEASIBILITY_EVIDENCE.json:
      * A6R-05: the hold-only phase (fresh Step-1 job) is fully supported by the
        frozen UEL.
      * A6R-01..A6R-04 / BLK-A6-01: the forward *RESTART, READ continuation is
        NOT history-preserving (LOP=0 zeroes COMMON, LRESTART unused, reload
        gated KSTEP==1), so FORWARD is not admissible.
    """
    if phase == ce.PHASE_HOLD:
        return True, "HOLD-only fresh Step-1 job is feasible with frozen CE8D5EDC (A6R-05)"
    if phase in (ce.PHASE_FORWARD, ce.PHASE_COMBINED):
        return False, (
            "Phase %s is NOT admissible under frozen CE8D5EDC: Agent 6 BLK-A6-01 / "
            "A6R-01..A6R-04 - UEXTERNALDB(LOP=0) zeroes COMMON /CB_STATE_TRANS/ and the "
            "only SVARS reload is gated KSTEP==1 & KINC<=1 (false in a Step-2 "
            "*RESTART, READ). A post-run inspection is not hold enforcement." % phase)
    return False, "UNREGISTERED_PHASE: %r" % (phase,)


# ---------------------------------------------------------------------------
# Frozen-UEL and qualified-transfer-code authentication
# ---------------------------------------------------------------------------
def verify_frozen_uel_identity(repo_root=None):
    root = repo_root or REPO_ROOT
    path = os.path.join(root, FROZEN_UEL_REL)
    if not os.path.isfile(path):
        raise ManifestValidationError("FROZEN_UEL_MISSING: %s" % path)
    sha = file_sha256(path)
    if sha != FROZEN_UEL_SHA256:
        raise ManifestValidationError(
            "FROZEN_UEL_IDENTITY_MISMATCH: %s != CE8D5EDC..." % sha)
    return {"path": path, "sha256": sha, "bytes": os.path.getsize(path)}


def verify_experimental_restart_uel_identity(repo_root=None):
    """Authenticate the CURRENT RC-03 hardened experimental restart-aware UEL.

    Identity 735722C8 (Agent 6 RC-03 freeze V3, record sha 9043A8F3) supersedes
    C1364CE1.  The superseded identity is byte-preserved MUST-NOT-RUN history:
    an attempt to use those bytes is refused explicitly.  Changed/unknown bytes
    are never silently accepted -- an explicit versioned supersession record is
    required.  It is never a production replacement
    (``production_uel_replacement_authorized`` is false,
    ``physical_release_authorized`` is false) and it never authorizes PBS.
    """
    root = repo_root or REPO_ROOT
    path = os.path.join(root, EXPERIMENTAL_RESTART_UEL_REL)
    if not os.path.isfile(path):
        raise ManifestValidationError("EXPERIMENTAL_RESTART_UEL_MISSING: %s" % path)
    actual = file_sha256(path)
    cls = spm.classify_experimental_identity(actual)
    if cls == "SUPERSEDED_HISTORY_MUST_NOT_RUN":
        raise ManifestValidationError(
            "SUPERSEDED_EXPERIMENTAL_RESTART_UEL_MUST_NOT_RUN: %s carries the "
            "superseded C1364CE1 bytes; explicit versioned supersession by the "
            "RC-03 identity %s is required"
            % (path, EXPERIMENTAL_RESTART_UEL_SHA256))
    if actual != EXPERIMENTAL_RESTART_UEL_SHA256:
        raise ManifestValidationError(
            "EXPERIMENTAL_RESTART_UEL_IDENTITY_MISMATCH: %s != 735722C8...; "
            "changed source bytes require an EXPLICIT VERSIONED SUPERSESSION "
            "record and are never silently accepted" % actual)
    src = spm.verify_restart_variant_source(path)
    if not src["verified"]:
        raise ManifestValidationError(
            "EXPERIMENTAL_RESTART_UEL_SOURCE_CONTRACT_FAILED: %s" % src["failed_checks"])
    return {
        "path": path,
        "sha256": src["sha256"],
        "bytes": src["bytes"],
        "identity_class": "EXPERIMENTAL_NOT_PRODUCTION",
        "identity_version": spm.EXPERIMENTAL_IDENTITY_VERSION,
        "supersedes": spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256,
        "qualification_status": spm.EXPERIMENTAL_IDENTITY_QUALIFICATION_STATUS,
        "production_replacement_authorized": False,
        "physical_release_authorized": False,
        "source_verification": src,
    }


def stage_uel_identity(stage, configuration=spm.CONFIG_FROZEN_HOLD, repo_root=None):
    """Resolve and authenticate the UEL identity a staged phase must use."""
    sha, identity_class = spm.uel_identity_for_stage(stage, configuration)
    if sha is None:
        return {"stage": stage, "sha256": None, "identity_class": None, "path": None}
    if sha == FROZEN_UEL_SHA256:
        info = verify_frozen_uel_identity(repo_root)
    else:
        info = verify_experimental_restart_uel_identity(repo_root)
    if str(info["sha256"]).upper() != str(sha).upper():
        raise ManifestValidationError(
            "STAGE_UEL_IDENTITY_MISMATCH: stage=%s %s != %s" % (stage, info["sha256"], sha))
    out = dict(info)
    out["stage"] = stage
    out["identity_class"] = identity_class
    return out


# ---------------------------------------------------------------------------
# RC-03 v3 stage naming + execution-mode descriptor helpers (offline model)
# ---------------------------------------------------------------------------
def stage_job_name(campaign_id, cycle, stage):
    """Deterministic staged job name (the descriptor ``job=``/``pred=`` value)."""
    spec = spm.STAGE_SPEC.get(stage)
    if not spec or spec.get("slot") is None:
        raise ManifestValidationError("STAGE_JOB_NAME_UNDEFINED: %r" % (stage,))
    return "%s-C%02d-%s" % (str(campaign_id), int(cycle), spec["slot"])


def stage_mode_descriptor_required(stage, configuration):
    """Every RC-03 experimental-identity stage requires cb_exec_mode_v2.txt."""
    try:
        sha, _cls = spm.uel_identity_for_stage(stage, configuration)
    except spm.StagedPhaseError:
        return False
    return sha == EXPERIMENTAL_RESTART_UEL_SHA256


def stage_predecessor_job_name(campaign_id, cycle):
    """The RC-03 RESTART predecessor job name (stage-2 hold SOLVE job)."""
    return stage_job_name(campaign_id, cycle, spm.STAGE_HOLD_SOLVE)


def build_stage_mode_descriptor(cycle, stage, configuration, cfg=None):
    """Resolve the exact cb_exec_mode_v2.txt content contract for one stage.

    FRESH stages (S1/S2): mode=FRESH, pred=NONE, pred_dir=NONE.
    RESTART stages (S3/S4): mode=RESTART, pred=<stage-2 hold job name>,
    pred_dir=SAME or an absolute predecessor directory.
    """
    cfg = dict(cfg or {})
    campaign_id = cfg.get("campaign_id") or "UNSET_CAMPAIGN"
    nphys = int(cfg.get("expected_record_count",
                        spm.REGISTERED_PHYSICAL_ELEMENT_COUNT))
    job = stage_job_name(campaign_id, cycle, stage)
    mode = spm.stage_exec_mode(stage)
    if mode == spm.EXEC_MODE_FRESH:
        pred = spm.MODE_DESCRIPTOR_NONE
        pred_dir = spm.MODE_DESCRIPTOR_NONE
    else:
        pred = cfg.get("predecessor_job_name") or stage_predecessor_job_name(
            campaign_id, cycle)
        pred_dir = cfg.get("pred_dir", spm.MODE_DESCRIPTOR_PRED_DIR_SAME)
    return {
        "stage": stage,
        "mode": mode,
        "job": job,
        "pred": pred,
        "pred_dir": pred_dir,
        "nphys": nphys,
        "text": spm.build_exec_mode_descriptor_text(
            mode=mode, job_name=job, pred=pred, nphys=nphys, pred_dir=pred_dir),
    }


def validate_stage_mode_descriptor_file(path, cycle, stage, configuration, cfg=None):
    """Fail-closed validation of the on-disk descriptor for one stage."""
    cfg = dict(cfg or {})
    campaign_id = cfg.get("campaign_id") or "UNSET_CAMPAIGN"
    contract = build_stage_mode_descriptor(cycle, stage, configuration, cfg)
    expected_nphys = contract["nphys"]
    expected_pred = contract["pred"]
    expected_pred_dir = contract["pred_dir"]
    if spm.stage_exec_mode(stage) == spm.EXEC_MODE_FRESH:
        expected_pred = spm.MODE_DESCRIPTOR_NONE
        expected_pred_dir = spm.MODE_DESCRIPTOR_NONE
    return spm.validate_exec_mode_descriptor_file(
        path, stage=stage, expected_job=contract["job"],
        expected_pred=expected_pred, expected_pred_dir=expected_pred_dir,
        expected_nphys=expected_nphys, expected_mode=contract["mode"])


def architecture_decision_record():
    """ORCH47/ORCH51-consistent Case 3 architecture decision (evidence only)."""
    return {
        "record": "A5_STAGED_ARCHITECTURE_DECISION_V1",
        "operation_id": "A5_CASE3_RC03_V3_STAGED_CONTRACT_INTEGRATION_V7",
        "review_basis": ("HND-C22R-ORCH47-20261215-001; "
                         "HND-C22R-ORCH51-20261215-001"),
        "preferred_route": ce.HOLD_ARCH_SEPARATE,
        "preferred_staged_configuration": spm.CONFIG_FROZEN_HOLD,
        "preferred_staged_configuration_note": (
            "separated frozen-UEL hold, authenticated acceptance gate and "
            "authenticated restart (ORCH47 review_summary, Agent 6 candidate B). "
            "Its forward stages remain blocked until the restart-compatibility "
            "boundary (ORCH47-A6-05) is established: the frozen hold cannot write "
            "%s (only the RC-03 experimental identity %s contains IWRITE_SNAPSHOT)."
            % (COMMITTED_SNAPSHOT_FILENAME, EXPERIMENTAL_RESTART_UEL_SHA256)),
        "isolated_alternative_configuration": spm.CONFIG_EXPERIMENTAL_HOLD,
        "isolated_alternative_note": (
            "ALT-A1 V3: the RC-03 hardened experimental identity 735722C8 runs all "
            "four stages (FRESH S1/S2, RESTART S3/S4) so it is itself the snapshot "
            "producer and the consumer; mode descriptor and snapshot-v2/receipt-v2 "
            "contracts enforced; physical release is NOT authorized"),
        "experimental_identity_sha256": EXPERIMENTAL_RESTART_UEL_SHA256,
        "superseded_experimental_identity_sha256":
            SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256,
        "combined_in_process_gate": "NOT_GOVERNING (ORCH47-A6-01)",
        "frozen_uel_restart_compatibility": "NOT_ASSUMED; blocked on ORCH47-A6-05",
        "production_uel_replacement_authorized": False,
        "physical_release_authorized": PHYSICAL_RELEASE_AUTHORIZED,
        "deployment_authorized": False,
        "pbs_authorized": 0,
        "pbs_consumed": 0,
    }


def build_forward_restart_deck(source_deck_path, out_path, restart_read_step=1,
                               title=None, expected_sha256=None):
    """Deterministic forward-restart input derivative (Agent 6 forward_restart_deck_spec).

    Takes the source C07 deck, keeps its Step-2-Advance block verbatim except
    for the forbidden recovered-stress error indicators (MISESERI / MISESAVG are
    not permitted in a restart analysis), drops the whole model data + Step-1
    block, and prepends ``*HEADING`` + title + ``*RESTART, READ, STEP=n``.

    On the committed C07 deck this reproduces Agent 6's recorded preview sha256
    36E368EB... byte for byte. Line ending and trailing terminator of the
    source are preserved.
    """
    if not spm._is_int(restart_read_step) or restart_read_step < 1:
        raise ManifestValidationError(
            "FORWARD_DECK_INVALID_RESTART_STEP: %r" % (restart_read_step,))
    with open(source_deck_path, "rb") as f:
        raw = f.read()
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    lines = raw.split(newline)
    if lines and lines[-1] == b"":
        lines = lines[:-1]
    if title is None:
        stem = os.path.splitext(os.path.basename(source_deck_path))[0]
        m = re.search(r"CYCLE(\d+)", stem, re.IGNORECASE)
        tag = ("C%02d" % int(m.group(1))) if m else stem
        title = ("%s_FORWARD_RESTART (%s forward restart continuation from accepted "
                 "hold state)" % (stem, tag))
    step2_idx = None
    for i, l in enumerate(lines):
        u = l.strip().upper()
        if u.startswith(b"*STEP") and (b"STEP-2" in u or b"ADVANCE" in u):
            step2_idx = i
            break
    if step2_idx is None:
        raise ManifestValidationError(
            "FORWARD_DECK_TRANSFORM_NO_STEP2_BLOCK: %s" % source_deck_path)
    end_idx = None
    for i in range(step2_idx, len(lines)):
        if lines[i].strip().upper() == b"*END STEP":
            end_idx = i + 1
            break
    if end_idx is None:
        raise ManifestValidationError(
            "FORWARD_DECK_TRANSFORM_NO_STEP2_END_STEP: %s" % source_deck_path)
    block = []
    stripped_tokens = []
    for l in lines[step2_idx:end_idx]:
        s = l.strip()
        if not s or s.startswith(b"*"):
            block.append(l)
            continue
        parts = [p.strip() for p in s.split(b",")]
        kept = [p for p in parts if p.upper() not in (b"MISESERI", b"MISESAVG")]
        if len(kept) != len(parts):
            stripped_tokens.append(s.decode("ascii", errors="replace"))
        block.append(b", ".join(kept))
    new_lines = [b"*HEADING", title.encode("ascii"), b"*RESTART, READ, STEP=%d" % int(restart_read_step)]
    new_lines.extend(block)
    out = newline.join(new_lines) + newline
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(out)
    sha = hashlib.sha256(out).hexdigest().upper()
    info = {
        "path": os.path.abspath(out_path),
        "sha256": sha,
        "bytes": len(out),
        "lines": len(new_lines),
        "source_deck": os.path.abspath(source_deck_path),
        "source_sha256": hashlib.sha256(raw).hexdigest().upper(),
        "restart_read_step": int(restart_read_step),
        "stripped_recovered_stress_indicators": stripped_tokens,
        "transform": ("keep the Step-2 block verbatim minus MISESERI/MISESAVG; "
                      "prepend *HEADING + title + *RESTART, READ, STEP=%d; drop model "
                      "data and Step-1 (Agent 6 forward_restart_deck_spec)"
                      % int(restart_read_step)),
    }
    if expected_sha256 and sha != str(expected_sha256).upper():
        raise ManifestValidationError(
            "FORWARD_DECK_HASH_MISMATCH: %s != %s" % (sha, expected_sha256))
    return info


_FWD_MODEL_DATA_KEYWORDS = (
    b"*NODE", b"*ELEMENT", b"*INITIAL CONDITIONS", b"*MATERIAL", b"*USER MATERIAL",
    b"*AMPLITUDE", b"*SOLID SECTION", b"*USER ELEMENT", b"*UEL PROPERTY",
    b"*NSET", b"*ELSET", b"*EQUATION",
)


def parse_forward_restart_deck(deck_path):
    """Parse a forward-restart input for the restart identity the backend pins."""
    with open(deck_path, "rb") as f:
        raw = f.read()
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    lines = [l.strip() for l in raw.split(newline)]
    restart_read = []
    inc_max = None
    step_name = None
    model_data_lines = []
    seen_step = False
    for l in lines:
        if not l:
            continue
        u = l.upper()
        if u.startswith(b"*STEP"):
            seen_step = True
            if step_name is None:
                for tok in u.split(b","):
                    if tok.strip().startswith(b"NAME="):
                        step_name = tok.split(b"=", 1)[1].strip().decode("ascii", "replace")
                    if tok.strip().startswith(b"INC="):
                        inc_max = int(tok.split(b"=", 1)[1])
        if u.startswith(b"*RESTART") and b"READ" in u:
            step = None
            for tok in u.split(b","):
                t = tok.strip()
                if t.startswith(b"STEP="):
                    step = int(t.split(b"=", 1)[1])
            restart_read.append(step)
        if not seen_step:
            for kw in _FWD_MODEL_DATA_KEYWORDS:
                if u.startswith(kw):
                    model_data_lines.append(l.decode("ascii", errors="replace"))
    return {
        "deck_path": os.path.abspath(deck_path),
        "deck_sha256": hashlib.sha256(raw).hexdigest().upper(),
        "restart_read_steps": restart_read,
        "restart_read_step": restart_read[0] if len(restart_read) == 1 else None,
        "step_name": step_name,
        "inc_max": inc_max,
        "model_data_lines_before_step": model_data_lines,
        "has_model_data": bool(model_data_lines),
        "miseseri_present": (b"MISESERI" in raw.upper() or b"MISESAVG" in raw.upper()),
    }


def load_qualified_transfer_module(repo_root=None):
    """Load the Case 3 state-transfer code only if its bytes match the recorded
    generator identity (18491F56..., PROSPECTIVE_C07_GENERATION_RECORD)."""
    root = repo_root or REPO_ROOT
    path = os.path.join(root, QUALIFIED_ORCH_REL)
    if not os.path.isfile(path):
        raise ManifestValidationError("QUALIFIED_TRANSFER_CODE_MISSING: %s" % path)
    sha = file_sha256(path)
    if sha != QUALIFIED_ORCH_SHA256:
        raise ManifestValidationError(
            "QUALIFIED_TRANSFER_CODE_IDENTITY_MISMATCH: %s != 18491F56..." % sha)
    spec = importlib.util.spec_from_file_location("a5_case3_qualified_orchestrator", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, {"path": path, "sha256": sha}


# ---------------------------------------------------------------------------
# Terminal state authentication and C06 -> C07 initialization mapping
# ---------------------------------------------------------------------------
def authenticate_donor_terminal_state(donor_state_path, expected_sha256=None,
                                      preparation_manifest_path=None,
                                      repo_root=None):
    """Authenticate the donor terminal-state artifact against committed records.

    The committed C3_PROSP_C07_PREPARATION_MANIFEST records
    ``donor_terminal_state_sha256``. The artifact is accepted only if its exact
    bytes hash to that recorded value.
    """
    if not os.path.isfile(donor_state_path):
        raise ManifestValidationError("DONOR_TERMINAL_STATE_MISSING: %s" % donor_state_path)
    sha = file_sha256(donor_state_path)
    expected = (expected_sha256 or "").upper() or None
    manifest_ref = None
    if preparation_manifest_path and os.path.isfile(preparation_manifest_path):
        pm = _json_load(preparation_manifest_path)
        recorded = str(pm.get("donor_terminal_state_sha256", "")).upper()
        manifest_ref = {
            "path": preparation_manifest_path,
            "sha256": file_sha256(preparation_manifest_path),
            "recorded_donor_terminal_state_sha256": recorded,
        }
        if expected is None:
            expected = recorded or None
        elif recorded and recorded != expected:
            raise ManifestValidationError(
                "DONOR_STATE_EXPECTATION_CONFLICT: arg %s vs manifest %s" % (expected, recorded))
    if expected is None:
        raise ManifestValidationError("DONOR_TERMINAL_STATE_NOT_AUTHENTICATED: no recorded sha256")
    if sha != expected:
        raise ManifestValidationError(
            "DONOR_TERMINAL_STATE_HASH_MISMATCH: %s != %s" % (sha, expected))
    data = _json_load(donor_state_path)
    for key in ("u_nodal", "d_nodal", "h_gp"):
        if key not in data or not isinstance(data[key], dict) or not data[key]:
            raise ManifestValidationError("DONOR_TERMINAL_STATE_MISSING_FIELD: %s" % key)
    # finite / range validation (fail closed on corrupt extraction)
    dmin, dmax = None, None
    for k, v in data["d_nodal"].items():
        f = float(v)
        if math.isnan(f) or math.isinf(f):
            raise ManifestValidationError("DONOR_TERMINAL_D_NONFINITE: %s" % k)
        if f < -1e-9 or f > 1.0 + 1e-9:
            raise ManifestValidationError("DONOR_TERMINAL_D_OUT_OF_RANGE: %s=%r" % (k, v))
        dmin = f if dmin is None else min(dmin, f)
        dmax = f if dmax is None else max(dmax, f)
    hmin = hmax = None
    for k, v in data["h_gp"].items():
        f = float(v)
        if math.isnan(f) or math.isinf(f) or f < 0.0:
            raise ManifestValidationError("DONOR_TERMINAL_H_INVALID: %s=%r" % (k, v))
        hmin = f if hmin is None else min(hmin, f)
        hmax = f if hmax is None else max(hmax, f)
    for k, v in data["u_nodal"].items():
        for c in v:
            f = float(c)
            if math.isnan(f) or math.isinf(f):
                raise ManifestValidationError("DONOR_TERMINAL_U_NONFINITE: %s" % k)
    return {
        "path": os.path.abspath(donor_state_path),
        "sha256": sha,
        "expected_sha256": expected,
        "preparation_manifest": manifest_ref,
        "extraction_channel": "companion UMAT STATEV (SDV1=d, SDV2=H) via ODB extraction; "
                              "uniform for all element types, no SVARS(7) triangle asymmetry",
        "meta": {
            "source_odb": data.get("source_odb"),
            "step_name": data.get("step_name"),
            "frame_idx": data.get("frame_idx"),
            "step_time": data.get("step_time"),
            "terminal_u2": data.get("terminal_u2"),
            "tip_x": data.get("tip_x"),
            "tip_y": data.get("tip_y"),
            "num_nodes": data.get("num_nodes"),
            "max_damage": data.get("max_damage"),
            "max_history_MPa": data.get("max_history_MPa"),
        },
        "field_counts": {
            "nodes_u": len(data["u_nodal"]), "nodes_d": len(data["d_nodal"]),
            "history_entries": len(data["h_gp"]),
            "d_min": dmin, "d_max": dmax, "h_min": hmin, "h_max": hmax,
        },
        "_data": data,
    }


def build_receiver_init_records(receiver_mesh, recip_d, recip_h_gp, k_res=abi.DEFAULT_K_RES):
    """Map transferred receiver fields to 18-value *INITIAL CONDITIONS records.

    This is the concrete C06-terminal -> C07-initialization mapping:
      * quad  : d_avg = mean(nodal d over 4 nodes), H GP1..4 -> init slots 9..12
      * tri   : d_avg = mean(nodal d over 3 nodes), H (GP1)  -> init slots 7,8,9
    (triangle H is written into slots 7..9, never the terminal-SVARS D_AVG slot 7).
    """
    nodes = receiver_mesh["nodes"]
    records = {}
    quad_count = tri_count = 0
    for eid, conn in receiver_mesh.get("quads", {}).items():
        d_avg = sum(float(recip_d[n]) for n in conn) / float(len(conn))
        h_gp = [float(recip_h_gp[(eid, g)]) for g in (1, 2, 3, 4)]
        records[eid] = abi.build_init_record(abi.JTYPE_PHASE_QUAD, d_avg, h_gp, k_res=k_res)
        quad_count += 1
    for eid, conn in receiver_mesh.get("tris", {}).items():
        d_avg = sum(float(recip_d[n]) for n in conn) / float(len(conn))
        h = float(recip_h_gp[(eid, 1)])
        records[eid] = abi.build_init_record(abi.JTYPE_PHASE_TRI, d_avg, [h], k_res=k_res)
        tri_count += 1
    return records, {"quad_records": quad_count, "tri_records": tri_count,
                     "total_records": quad_count + tri_count}


def prepare_state_transfer(donor_terminal, donor_mesh, receiver_mesh,
                           transfer_module=None, k_res=abi.DEFAULT_K_RES,
                           repo_root=None):
    """Run the qualified state transfer and build receiver initialization fields.

    Calls the existing qualified components directly:
      transfer_nodal_fields(donor_mesh, u_nodal, d_nodal, receiver_mesh)
      transfer_gp_history(donor_mesh, h_gp, receiver_mesh, limiter_mode="convex_clamp")
    No numeric data is invented: values come from the authenticated terminal
    artifact and the qualified transfer functions only.
    """
    if transfer_module is None:
        transfer_module, code_ref = load_qualified_transfer_module(repo_root)
    else:
        code_ref = {"path": getattr(transfer_module, "__file__", None),
                    "sha256": file_sha256(transfer_module.__file__)
                    if getattr(transfer_module, "__file__", None) else None}
    data = donor_terminal.get("_data") if "_data" in donor_terminal else donor_terminal
    u_nodal = data["u_nodal"]
    d_nodal = data["d_nodal"]
    h_gp = data["h_gp"]
    recip_u, recip_d = transfer_module.transfer_nodal_fields(
        donor_mesh, u_nodal, d_nodal, receiver_mesh)
    recip_h = transfer_module.transfer_gp_history(
        donor_mesh, h_gp, receiver_mesh, limiter_mode="convex_clamp")
    init_records, counts = build_receiver_init_records(
        receiver_mesh, recip_d, recip_h, k_res=k_res)
    # triangle asymmetry quantification on the real receiver fields
    tri_stats = quantify_triangle_asymmetry(receiver_mesh, recip_d, recip_h, init_records)
    return {
        "recip_u": recip_u,
        "recip_d": recip_d,
        "recip_h_gp": recip_h,
        "init_records": init_records,
        "counts": counts,
        "k_res": k_res,
        "transfer_code": code_ref,
        "triangle_asymmetry": tri_stats,
        "digests": {
            "recip_u": digest_sorted_mapping(recip_u),
            "recip_d": digest_sorted_mapping(recip_d),
            "recip_h_gp": digest_sorted_mapping(recip_h),
            "init_records": digest_init_records(init_records),
        },
        "coverage": {
            "receiver_nodes": len(recip_d),
            "recip_d_max": max(float(v) for v in recip_d.values()),
            "recip_d_min": min(float(v) for v in recip_d.values()),
            "recip_h_max": max(float(v) for v in recip_h.values()),
            "recip_h_min": min(float(v) for v in recip_h.values()),
        },
    }


def quantify_triangle_asymmetry(receiver_mesh, recip_d, recip_h_gp, init_records=None):
    """Measure what a naive terminal-SVARS copy would do to triangles.

    For each receiver triangle: the correct init history is H = recip_h_gp[(eid,1)]
    (written to init slots 7,8,9). A direct copy of a terminal UEL SVARS vector
    would put D_AVG at slot 7 (frozen write layout), so the frozen init read
    (SVARS 7..9) would consume d_avg as H. Reported on the real receiver fields.
    """
    nodes = receiver_mesh["nodes"]
    tris = receiver_mesh.get("tris", {})
    if not tris:
        return {"triangles": 0}
    abs_err = []
    n_wrong = 0
    max_err = 0.0
    argmax = None
    for eid, conn in tris.items():
        d_avg = sum(float(recip_d[n]) for n in conn) / float(len(conn))
        h = float(recip_h_gp[(eid, 1)])
        err = abs(d_avg - h)
        abs_err.append(err)
        if err > max_err:
            max_err = err
            argmax = {"element": eid, "d_avg": d_avg, "h": h}
        # "wrong" = naive slot-7 value (d_avg) differs from the true H by more
        # than the deck print tolerance used for init records.
        if err > 1.0e-4:
            n_wrong += 1
    abs_err.sort()
    n = len(abs_err)
    return {
        "triangles": n,
        "naive_copy_effective_h_slot7_is_d_avg": True,
        "correct_h_slots_1based": [8, 9, 16],
        "abs_error_d_avg_vs_H": {
            "min": abs_err[0], "median": abs_err[n // 2], "max": max_err,
            "n_above_1e-4": n_wrong, "fraction_above_1e-4": n_wrong / float(n),
            "max_case": argmax,
        },
    }


def digest_init_records(records):
    h = hashlib.sha256()
    for eid in sorted(records.keys()):
        h.update(("%d\t%s\n" % (int(eid), json.dumps(
            ["%.12e" % float(v) for v in records[eid]], ensure_ascii=True))).encode("utf-8"))
    return h.hexdigest().upper()


def compare_init_records_to_deck(init_records, deck_path, atol=1.0e-4):
    """Compare generated init records against the committed C07 deck IC block."""
    meta, deck_records = abi.parse_c07_initial_conditions(deck_path)
    max_diff_per_slot = [0.0] * abi.INIT_RECORD_WIDTH
    within = 0
    mismatched = []
    missing = []
    for eid in sorted(deck_records.keys()):
        gen = init_records.get(eid)
        if gen is None:
            missing.append(eid)
            continue
        rec = deck_records[eid]
        if len(rec) != abi.INIT_RECORD_WIDTH:
            mismatched.append({"element": eid, "reason": "deck_width"})
            continue
        ok = True
        for j in range(abi.INIT_RECORD_WIDTH):
            d = abs(float(gen[j]) - float(rec[j]))
            if d > max_diff_per_slot[j]:
                max_diff_per_slot[j] = d
            if d > max(atol, 1.0e-6 * max(abs(rec[j]), 1.0)):
                ok = False
        if ok:
            within += 1
        elif len(mismatched) < 20:
            mismatched.append({"element": eid})
    return {
        "deck_path": deck_path,
        "deck_sha256": file_sha256(deck_path),
        "deck_records": len(deck_records),
        "generated_records": len(init_records),
        "matching_within_tolerance": within,
        "missing_in_generated": len(missing),
        "mismatched_count": len(mismatched),
        "mismatched_sample": mismatched[:10],
        "max_abs_diff_per_slot_1based": {
            str(j + 1): max_diff_per_slot[j] for j in range(abi.INIT_RECORD_WIDTH)
        },
        "atol": atol,
        "all_within_tolerance": within == len(deck_records) and not missing,
    }


# ---------------------------------------------------------------------------
# Deck derivatives (Agent 6 review-consumed deterministic transforms)
# ---------------------------------------------------------------------------
def build_hold_only_deck(deck_path, out_path, restart_line="*RESTART, WRITE, FREQUENCY=0"):
    """Deterministic hold-only derivative per Agent 6 A6_HOLD_FORWARD_DECOMPOSITION_PROPOSAL.

    Keep the model data and Step-1 verbatim, insert the restart-write history
    option immediately before Step-1 *END STEP, delete the entire Step-2 block.
    Preserves the source line ending. On the committed C07 deck this reproduces
    Agent 6's recorded preview sha256 7CB9E80D...
    """
    with open(deck_path, "rb") as f:
        raw = f.read()
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    lines = raw.split(newline)
    had_trailing = bool(lines) and lines[-1] == b""
    if had_trailing:
        lines = lines[:-1]
    step2_idx = None
    for i, l in enumerate(lines):
        u = l.strip().upper()
        if u.startswith(b"*STEP") and (b"STEP-2" in u or b"ADVANCE" in u):
            step2_idx = i
            break
    if step2_idx is None:
        raise ValueError("HOLD_ONLY_TRANSFORM_NO_STEP2_BLOCK: %s" % deck_path)
    end_step_idx = None
    for i in range(step2_idx - 1, -1, -1):
        if lines[i].strip().upper() == b"*END STEP":
            end_step_idx = i
            break
    if end_step_idx is None:
        raise ValueError("HOLD_ONLY_TRANSFORM_NO_STEP1_END_STEP: %s" % deck_path)
    new_lines = lines[:end_step_idx] + [restart_line.encode("ascii")] + lines[end_step_idx:step2_idx]
    out = newline.join(new_lines) + newline
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(out)
    return {
        "path": os.path.abspath(out_path),
        "sha256": hashlib.sha256(out).hexdigest().upper(),
        "bytes": len(out),
        "lines": len(new_lines),
        "source_deck": os.path.abspath(deck_path),
        "source_sha256": hashlib.sha256(raw).hexdigest().upper(),
        "transform": "keep model data + Step-1 verbatim; insert %r before Step-1 *END STEP; "
                     "delete the Step-2 block" % restart_line,
    }


def write_init_block(path, init_records):
    """Write generated init records in the C07 *INITIAL CONDITIONS card format."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
        for eid in sorted(init_records.keys()):
            sv = init_records[eid]
            card1 = "%8d, " % int(eid) + ", ".join("%14.7e" % float(v) for v in sv[:7])
            card2 = "  " + ", ".join("%14.7e" % float(v) for v in sv[7:15])
            card3 = "  " + ", ".join("%14.7e" % float(v) for v in sv[15:18])
            f.write(card1 + "\n" + card2 + "\n" + card3 + "\n")
    return {"path": os.path.abspath(path), "sha256": file_sha256(path)}


# ---------------------------------------------------------------------------
# Manifest construction / validation (same contract as Invoke-Mode1Execution.ps1)
# ---------------------------------------------------------------------------
def manifest_self_sha256(batch):
    """Production manifest self-hash policy (verified against C07_AUTHORIZATION_R2)."""
    copy = dict(batch)
    copy["manifest_self_sha256"] = ""
    canon = json.dumps(copy, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest().upper()


def command_sha256(command):
    return hashlib.sha256(command.encode("utf-8")).hexdigest().lower()


def execution_entrypoint_argv(manifest_path, repo_root=None):
    """Exact production entrypoint invocation (Invoke-Mode1Execution.ps1 is the
    sole live route; never a direct qsub)."""
    root = repo_root or REPO_ROOT
    return [
        "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
        os.path.join(root, "scripts", "hpc", "Invoke-Mode1Execution.ps1"),
        "-ManifestPath", os.path.abspath(manifest_path),
    ]


def execution_entrypoint_display(manifest_path, repo_root=None):
    return subprocess.list2cmdline(execution_entrypoint_argv(manifest_path, repo_root))


def validate_manifest(manifest_path, envelope, repo_root=None, check_files=True):
    """Fail-closed production-equivalent manifest validation.

    Reproduces the rules enforced by Invoke-Mode1Execution.ps1 plus the Agent 5
    authorization / UEL / command / precondition bindings:
      * manifest inside <repo>/models/pandey_kumar_mode1/
      * every files entry is a bare filename whose actual bytes hash to the
        declared sha256 (PS1 lines 10-15)
      * adapter, entrypoint, frozen UEL identity, Decision A identity
      * per-job command hash, cpus == 1, max_submissions == 1, no retry
      * forward jobs require restart linkage + hold receipt (fail closed)
    """
    root = os.path.abspath(repo_root or REPO_ROOT)
    mp = os.path.abspath(manifest_path)
    scope = os.path.join(root, MODE1_SCOPE_REL)
    if not (mp.lower().startswith(scope.lower() + os.sep) and os.path.isfile(mp)):
        raise ManifestValidationError("MANIFEST_OUTSIDE_ACTIVE_MODE1_SCOPE: %s" % mp)
    try:
        batch = _json_load(mp)
    except Exception as exc:
        raise ManifestValidationError("MANIFEST_NOT_JSON: %s" % exc)
    if not isinstance(batch, dict):
        raise ManifestValidationError("MANIFEST_NOT_AN_OBJECT")
    for key in ("batch_name", "campaign_id", "adapter", "execution_entrypoint",
                "files", "jobs", "max_submissions", "automatic_retry",
                "authorization_sha256", "frozen_uel_sha256"):
        if key not in batch:
            raise ManifestValidationError("MANIFEST_FIELD_MISSING: %s" % key)
    if batch["adapter"] != QUALIFIED_ADAPTER:
        raise ManifestValidationError("MANIFEST_ADAPTER_UNQUALIFIED: %r" % (batch["adapter"],))
    if batch["execution_entrypoint"] != ENTRYPOINT_REL:
        raise ManifestValidationError("MANIFEST_ENTRYPOINT_UNQUALIFIED: %r"
                                      % (batch["execution_entrypoint"],))
    if batch["automatic_retry"] is not False:
        raise ManifestValidationError("MANIFEST_AUTOMATIC_RETRY_FORBIDDEN")
    if batch["max_submissions"] != 1:
        raise ManifestValidationError("MANIFEST_MAX_SUBMISSIONS_MUST_BE_1")
    # Decision A / authorization identity equals the live envelope identity.
    env_auth = envelope.require_live_authorization()
    if str(batch["authorization_sha256"]).upper() != env_auth:
        raise ManifestValidationError("MANIFEST_AUTHORIZATION_IDENTITY_MISMATCH")
    # Frozen UEL identity pinned in the manifest and equal to the envelope.
    if str(batch["frozen_uel_sha256"]).upper() != FROZEN_UEL_SHA256:
        raise ManifestValidationError("MANIFEST_FROZEN_UEL_IDENTITY_INVALID")
    if str(envelope["frozen_uel_sha256"]).upper() != FROZEN_UEL_SHA256:
        raise ManifestValidationError("ENVELOPE_FROZEN_UEL_IDENTITY_INVALID")
    # Exact artifact hash verification (same rule as Invoke-Mode1Execution.ps1).
    files = batch["files"]
    if not isinstance(files, dict) or not files:
        raise ManifestValidationError("MANIFEST_FILES_EMPTY")
    manifest_dir = os.path.dirname(mp)
    verified = {}
    if check_files:
        for name, declared in files.items():
            if not isinstance(name, str) or os.path.basename(name) != name or name in ("", ".", ".."):
                raise ManifestValidationError("MANIFEST_UNSAFE_FILENAME: %r" % (name,))
            if not _valid_sha(declared):
                raise ManifestValidationError("MANIFEST_HASH_MALFORMED: %s" % name)
            fpath = os.path.join(manifest_dir, name)
            if not os.path.isfile(fpath):
                raise ManifestValidationError("MANIFEST_ARTIFACT_MISSING: %s" % name)
            actual = file_sha256(fpath).lower()
            if actual != str(declared).lower():
                raise ManifestValidationError(
                    "MANIFEST_ARTIFACT_HASH_MISMATCH: %s actual=%s declared=%s"
                    % (name, actual, declared))
            verified[name] = actual.lower()
    jobs = batch["jobs"]
    if not isinstance(jobs, list) or not jobs:
        raise ManifestValidationError("MANIFEST_JOBS_EMPTY")
    job = jobs[0]
    for key in ("id", "job_kind", "phase", "input", "user_subroutine",
                "command", "command_sha256", "cpus", "memory_gb", "walltime_hours",
                "max_submissions", "depends_on"):
        if key not in job:
            raise ManifestValidationError("MANIFEST_JOB_FIELD_MISSING: %s" % key)
    if job["job_kind"] not in ("DATACHECK", "DATACHECK_BOOTSTRAP", "SOLVE"):
        raise ManifestValidationError("MANIFEST_JOB_KIND_UNREGISTERED: %r" % (job["job_kind"],))
    if job["phase"] not in ce.SOLVE_PHASES:
        raise ManifestValidationError("MANIFEST_JOB_PHASE_UNREGISTERED: %r" % (job["phase"],))
    if job["max_submissions"] != 1 or job["depends_on"] != []:
        raise ManifestValidationError("MANIFEST_JOB_RETRY_OR_DEPENDENCY_FORBIDDEN")
    if job["cpus"] != 1:
        raise ManifestValidationError("MANIFEST_JOB_CPU_MUST_BE_1_SERIAL_FROZEN_UEL")
    if job["input"] not in files:
        raise ManifestValidationError("MANIFEST_JOB_INPUT_NOT_HASHED: %s" % job["input"])
    if job["user_subroutine"] not in files:
        raise ManifestValidationError("MANIFEST_JOB_UEL_NOT_HASHED")
    job_uel_sha = str(verified.get(job["user_subroutine"]) or "").upper()
    exp_declared = batch.get("experimental_uel_sha256")
    if job_uel_sha in spm.SUPERSEDED_EXPERIMENTAL_IDENTITIES:
        raise ManifestValidationError(
            "MANIFEST_EXPERIMENTAL_UEL_SUPERSEDED_MUST_NOT_RUN: job UEL %s is the "
            "superseded C1364CE1 identity; the RC-03 identity %s is required"
            % (job_uel_sha, EXPERIMENTAL_RESTART_UEL_SHA256))
    if job_uel_sha == FROZEN_UEL_SHA256:
        # Legacy frozen path: only a HOLD (or COMBINED) phase may run the frozen
        # UEL; the forward restart phases require the experimental identity to be
        # authorized by the staged state machine (see StagedCase3Backend).
        pass
    elif exp_declared:
        if (str(exp_declared).upper()
                in spm.SUPERSEDED_EXPERIMENTAL_IDENTITIES):
            raise ManifestValidationError(
                "MANIFEST_EXPERIMENTAL_UEL_SUPERSEDED_MUST_NOT_RUN: %r is the "
                "superseded C1364CE1 identity; an explicit versioned supersession "
                "to %s is required" % (exp_declared, EXPERIMENTAL_RESTART_UEL_SHA256))
        if (not _valid_sha(exp_declared)
                or str(exp_declared).upper() != EXPERIMENTAL_RESTART_UEL_SHA256):
            raise ManifestValidationError(
                "MANIFEST_EXPERIMENTAL_UEL_IDENTITY_NOT_REGISTERED: %r (changed "
                "identity requires an explicit versioned supersession record)"
                % (exp_declared,))
        if job_uel_sha != str(exp_declared).upper():
            raise ManifestValidationError(
                "MANIFEST_EXPERIMENTAL_UEL_IDENTITY_MISMATCH: job=%s declared=%s"
                % (job_uel_sha, exp_declared))
        if job["phase"] != ce.PHASE_FORWARD:
            # The isolated alternative configuration (ORCH47-A6-05) runs the same
            # candidate identity for the hold step so that it is itself the
            # snapshot producer. It must be explicitly declared and must never
            # claim production replacement authorization.
            if not (job["phase"] == ce.PHASE_HOLD
                    and batch.get("staged_configuration") == spm.CONFIG_EXPERIMENTAL_HOLD):
                raise ManifestValidationError(
                    "MANIFEST_EXPERIMENTAL_UEL_FORBIDDEN_FOR_PHASE: %r" % (job["phase"],))
        if batch.get("uel_identity_class") != "EXPERIMENTAL_NOT_PRODUCTION":
            raise ManifestValidationError("MANIFEST_EXPERIMENTAL_UEL_IDENTITY_CLASS_MISSING")
        if batch.get("production_uel_replacement_authorized") is not False:
            raise ManifestValidationError(
                "MANIFEST_EXPERIMENTAL_UEL_MUST_NOT_AUTHORIZE_PRODUCTION_REPLACEMENT")
        if batch.get("physical_release_authorized") is not False:
            raise ManifestValidationError(
                "MANIFEST_PHYSICAL_RELEASE_AUTHORIZATION_MUST_BE_FALSE")
        # RC-03 v3: every experimental-route manifest binds the authenticated
        # per-stage mode descriptor cb_exec_mode_v2.txt by exact sha256.
        desc_sha = batch.get("mode_descriptor_sha256")
        if not _valid_sha(desc_sha):
            raise ManifestValidationError(
                "MANIFEST_MODE_DESCRIPTOR_SHA256_MISSING: RC-03 requires the "
                "cb_exec_mode_v2.txt descriptor sha256 in every experimental manifest")
        if MODE_DESCRIPTOR_FILENAME not in files:
            raise ManifestValidationError(
                "MANIFEST_MODE_DESCRIPTOR_NOT_HASHED: %s is not in the manifest "
                "files map" % MODE_DESCRIPTOR_FILENAME)
        if str(files.get(MODE_DESCRIPTOR_FILENAME)).upper() != str(desc_sha).upper():
            raise ManifestValidationError(
                "MANIFEST_MODE_DESCRIPTOR_SHA256_MISMATCH: files[%s]=%s != %s"
                % (MODE_DESCRIPTOR_FILENAME, files.get(MODE_DESCRIPTOR_FILENAME),
                   desc_sha))
    else:
        raise ManifestValidationError("MANIFEST_JOB_UEL_NOT_FROZEN_CE8D5EDC")
    if batch.get("physical_release_authorized") is True:
        raise ManifestValidationError(
            "MANIFEST_PHYSICAL_RELEASE_AUTHORIZATION_MUST_BE_FALSE")
    if command_sha256(job["command"]) != str(job["command_sha256"]).lower():
        raise ManifestValidationError("MANIFEST_COMMAND_SHA256_MISMATCH")
    if job["phase"] == ce.PHASE_FORWARD:
        rl = job.get("restart_linkage")
        if not isinstance(rl, dict):
            raise ManifestValidationError("MANIFEST_FORWARD_RESTART_LINKAGE_MISSING")
        for k in ("oldjob_pbs_job_id", "predecessor_receipt_sha256",
                  "hold_acceptance_receipt_sha256"):
            if not isinstance(rl.get(k), str) or not rl.get(k).strip():
                raise ManifestValidationError("MANIFEST_FORWARD_RESTART_LINKAGE_INCOMPLETE: %s" % k)
        for k in ("predecessor_receipt_sha256", "hold_acceptance_receipt_sha256"):
            if not _valid_sha(rl.get(k)):
                raise ManifestValidationError("MANIFEST_FORWARD_RESTART_HASH_INVALID: %s" % k)
    # Self-hash integrity if the manifest declares it.
    if "manifest_self_sha256" in batch and batch["manifest_self_sha256"]:
        if manifest_self_sha256(batch) != str(batch["manifest_self_sha256"]).upper():
            raise ManifestValidationError("MANIFEST_SELF_HASH_MISMATCH")
    return {
        "manifest_path": mp,
        "manifest_sha256": file_sha256(mp),
        "manifest": batch,
        "job": job,
        "verified_files": verified,
    }


def build_slot_manifest(manifest_dir, batch_name, envelope, job_id, job_kind, phase,
                        slot, cycle, input_deck_path, uel_path, command, extra_files=None,
                        solve_preconditions=None, remote_run_dir="OFFLINE_BOUNDED_NO_HPC",
                        notes=None, expected_uel_sha256=None, restart_linkage=None,
                        extra_job_fields=None, extra_batch_fields=None):
    """Build and write a manifest with exact hash map in ``manifest_dir``.

    Artifacts are copied into the manifest directory first (as the production
    pipeline stages an executed copy) and hashed AFTER copying, so the declared
    hashes are the exact bytes that would be executed (PS1 verification rule).

    v6/v7: ``expected_uel_sha256`` pins the UEL identity per stage (frozen
    CE8D5EDC for the hold stages, the RC-03 hardened experimental identity
    735722C8 for the experimental route; the superseded C1364CE1 is never
    accepted); ``restart_linkage`` carries the oldjob identity and the
    hold-acceptance receipt binding.  RC-03 experimental manifests must include
    the staged ``cb_exec_mode_v2.txt`` descriptor (hashed in ``files``) and
    ``mode_descriptor_sha256``; ``physical_release_authorized`` stays False.
    """
    os.makedirs(manifest_dir, exist_ok=True)
    expected_uel = str(expected_uel_sha256 or FROZEN_UEL_SHA256).upper()
    to_stage = [(os.path.basename(input_deck_path), input_deck_path),
                (os.path.basename(uel_path), uel_path)]
    for p in (extra_files or []):
        to_stage.append((os.path.basename(p), p))
    files = {}
    staged = {}
    for name, src in to_stage:
        dst = os.path.join(manifest_dir, name)
        if os.path.abspath(src) != os.path.abspath(dst):
            shutil.copyfile(src, dst)
        actual = file_sha256(dst).lower()
        if name in files and files[name] != actual:
            raise ManifestValidationError("STAGED_FILENAME_COLLISION: %s" % name)
        files[name] = actual
        staged[name] = dst
    input_name = os.path.basename(input_deck_path)
    uel_name = os.path.basename(uel_path)
    if files[uel_name] != expected_uel.lower():
        if expected_uel == FROZEN_UEL_SHA256:
            raise ManifestValidationError(
                "STAGED_UEL_NOT_FROZEN_CE8D5EDC: %s" % files[uel_name])
        raise ManifestValidationError(
            "STAGED_UEL_IDENTITY_MISMATCH: %s != %s" % (files[uel_name], expected_uel))
    job = {
        "id": job_id,
        "job_kind": job_kind,
        "phase": phase,
        "slot": slot,
        "cycle": int(cycle),
        "purpose": "A5 v5 bounded offline production-equivalent preparation; 0 PBS; "
                   "not a production submission",
        "input": input_name,
        "user_subroutine": uel_name,
        "cpus": 1,
        "memory_gb": int(envelope["per_job_memory_gb"]),
        "walltime_hours": int(envelope["per_job_walltime_hours"]),
        "execution": "single-rank serial",
        "max_submissions": 1,
        "depends_on": [],
        "queue": "OFFLINE_BOUNDED_NOT_A_QUEUE",
        "command": command,
        "command_sha256": command_sha256(command),
        "reservation_source": "A5_V5_OFFLINE_BOUNDED_SYNTHETIC_RESERVATION",
    }
    if solve_preconditions is not None:
        job["solve_preconditions"] = solve_preconditions
    if restart_linkage is not None:
        job["restart_linkage"] = restart_linkage
    job["uel_identity_class"] = (
        "EXPERIMENTAL_NOT_PRODUCTION" if expected_uel == EXPERIMENTAL_RESTART_UEL_SHA256
        else "FROZEN_PRODUCTION")
    if extra_job_fields:
        job.update(extra_job_fields)
    batch = {
        "batch_name": batch_name,
        "campaign_id": envelope["campaign_id"],
        "adapter": QUALIFIED_ADAPTER,
        "execution_entrypoint": ENTRYPOINT_REL,
        "scientific_scope": "MODE1",
        "technical_stage": "CASE3_METHOD_C_A5_V5_OFFLINE_BOUNDED",
        "execution_boundary_classification": "OFFLINE_BOUNDED_NO_HPC_SUBMISSION",
        "automatic_retry": False,
        "max_submissions": 1,
        "remote_run_dir": remote_run_dir,
        "files": files,
        "jobs": [job],
        "authorization_sha256": envelope.require_live_authorization(),
        "frozen_uel_sha256": FROZEN_UEL_SHA256,
        "cycle": int(cycle),
        "slot": slot,
        "submission_authorized": False,
        "datacheck_authorized": False,
        "solve_authorized": False,
        "offline_bounded": True,
        "physical_release_authorized": False,
        "notes": notes or ("Offline bounded production-equivalent preparation. The "
                           "scheduler and Abaqus subprocess boundaries are mocked; "
                           "no HPC submission is authorized or performed."),
    }
    if expected_uel == EXPERIMENTAL_RESTART_UEL_SHA256:
        batch["experimental_uel_sha256"] = EXPERIMENTAL_RESTART_UEL_SHA256
        batch["experimental_uel_identity_version"] = spm.EXPERIMENTAL_IDENTITY_VERSION
        batch["uel_identity_class"] = "EXPERIMENTAL_NOT_PRODUCTION"
        batch["production_uel_replacement_authorized"] = False
        batch["physical_release_authorized"] = False
        batch["snapshot_contract_version"] = spm.SNAPSHOT_VERSION
        batch["technical_stage"] = (
            "CASE3_METHOD_C_A5_V7_STAGED_RC03_V3_EXPERIMENTAL_RESTART")
    else:
        batch["uel_identity_class"] = "FROZEN_PRODUCTION"
    if extra_batch_fields:
        batch.update(extra_batch_fields)
    batch["manifest_self_sha256"] = manifest_self_sha256(batch)
    manifest_path = os.path.join(manifest_dir, "A5_V5_%s_C%02d_%s_MANIFEST.json"
                                 % (envelope["campaign_id"].replace("-", "_"), int(cycle), slot))
    _write_json_atomic(manifest_path, batch)
    return {
        "manifest_path": manifest_path,
        "manifest_sha256": file_sha256(manifest_path),
        "files": files,
        "staged": staged,
    }


# ---------------------------------------------------------------------------
# Concrete backend
# ---------------------------------------------------------------------------
class Case3ProductionBackend(ce.ExecutionBackend):
    """Concrete prepare/submit/poll/harvest backend for Case 3.

    External boundaries (injected, mocked ONLY in the bounded offline scenario):
      runner(argv)              - executes Invoke-Mode1Execution.ps1 (subprocess)
      poller(job_id)            - scheduler state query (guarded ssh)
      harvester(job_id)         - Abaqus ODB/state extraction (subprocess)

    Internal components are the real ones: manifest validation, exact artifact
    hash verification, state-transfer calls to the qualified orchestrator module
    and the frozen-UEL ABI mapping.
    """

    PRODUCTION_EQUIVALENT_BACKEND = True

    def __init__(self, envelope, campaign_root, runner=None, poller=None, harvester=None,
                 repo_root=None, prepare_config=None, boundary_labels=None):
        self.env = envelope if isinstance(envelope, ce.CampaignEnvelope) else ce.CampaignEnvelope(envelope)
        self.root = os.path.abspath(campaign_root)
        self.repo_root = os.path.abspath(repo_root or REPO_ROOT)
        self.runner = runner
        self.poller = poller
        self.harvester = harvester
        self.prepare_config = dict(prepare_config or {})
        self.boundary_labels = dict(boundary_labels or {})
        self.submissions = []
        self.polls = []
        self.harvests = []
        os.makedirs(self.root, exist_ok=True)

    # ---- Agent 5 IRR-T12 shared operative-irreversibility dependency -----
    def evaluate_operative_irreversibility_dependency(self):
        return ce.operative_dependency_for_env(
            self.env, repo_root=self.repo_root)

    def _operative_refusal(self):
        dep = self.evaluate_operative_irreversibility_dependency()
        return None if dep.get("qualified") else dep

    # ---- prepare ----
    def _workdir(self, cycle):
        return os.path.join(self.root, "prepared", "cycle_%02d" % int(cycle))

    # ---- RC-03 v3 execution-mode descriptor (cb_exec_mode_v2.txt) --------
    def _mode_descriptor_path(self, cycle, stage):
        """Offline model of GETOUTDIR/cb_exec_mode_v2.txt for one stage."""
        return os.path.join(self._workdir(cycle), "stage_%s" % stage,
                            MODE_DESCRIPTOR_FILENAME)

    def _ensure_stage_mode_descriptor(self, cycle, stage, cfg, configuration):
        """Write + authenticate the stage mode descriptor, or return None.

        Only stages that run the RC-03 experimental identity require a
        descriptor; frozen-CE8D5EDC hold stages have no mode contract.  Any
        failure raises (fail closed); a missing/malformed/contradictory
        descriptor leaves the lifecycle unauthenticated (no UEL evaluation).
        """
        if not stage_mode_descriptor_required(stage, configuration):
            return None
        cfg = dict(cfg or {})
        cfg.setdefault("campaign_id", self.env["campaign_id"])
        contract = build_stage_mode_descriptor(cycle, stage, configuration, cfg)
        path = self._mode_descriptor_path(cycle, stage)
        info = spm.write_exec_mode_descriptor_file(
            path, mode=contract["mode"], job_name=contract["job"],
            pred=contract["pred"], nphys=contract["nphys"],
            pred_dir=contract["pred_dir"])
        issues = validate_stage_mode_descriptor_file(
            path, cycle, stage, configuration, cfg)
        if issues:
            raise ManifestValidationError(
                "STAGE_MODE_DESCRIPTOR_INVALID: %s: %s"
                % (issues[0]["category"], issues[0]["detail"]))
        info["stage"] = stage
        return info

    def prepare_state_transfer_for_cycle(self, cycle, prepare_config=None):
        cfg = dict(self.prepare_config)
        cfg.update(prepare_config or {})
        workdir = self._workdir(cycle)
        os.makedirs(workdir, exist_ok=True)
        uel = verify_frozen_uel_identity(self.repo_root)
        pm_path = cfg.get("preparation_manifest_path")
        if pm_path is None:
            cand = os.path.join(self.repo_root, C07_PREPARATION_MANIFEST_REL)
            pm_path = cand if os.path.isfile(cand) else None
        terminal = authenticate_donor_terminal_state(
            cfg["donor_state_path"],
            expected_sha256=cfg.get("donor_state_expected_sha256"),
            preparation_manifest_path=pm_path,
            repo_root=self.repo_root)
        donor_mesh_path = cfg.get("donor_mesh_path")
        receiver_phys_path = cfg.get("receiver_phys_path")
        if not donor_mesh_path or not os.path.isfile(donor_mesh_path):
            raise ManifestValidationError("DONOR_MESH_MISSING")
        if not receiver_phys_path or not os.path.isfile(receiver_phys_path):
            raise ManifestValidationError("RECEIVER_MESH_MISSING")
        exp_phys = cfg.get("receiver_phys_expected_sha256")
        actual_phys = file_sha256(receiver_phys_path)
        if exp_phys and actual_phys != exp_phys.upper():
            raise ManifestValidationError("RECEIVER_MESH_HASH_MISMATCH: %s != %s"
                                          % (actual_phys, exp_phys))
        if cfg.get("donor_mesh_expected_sha256"):
            actual_dm = file_sha256(donor_mesh_path)
            if actual_dm != cfg["donor_mesh_expected_sha256"].upper():
                raise ManifestValidationError("DONOR_MESH_HASH_MISMATCH: %s" % actual_dm)
        transfer_mod, code_ref = load_qualified_transfer_module(self.repo_root)
        donor_mesh = transfer_mod.parse_physical_inp(donor_mesh_path)
        receiver_mesh = transfer_mod.parse_physical_inp(receiver_phys_path)
        st = prepare_state_transfer(
            terminal, donor_mesh, receiver_mesh, transfer_module=transfer_mod,
            k_res=float(cfg.get("k_res", abi.DEFAULT_K_RES)), repo_root=self.repo_root)

        record = {
            "record": "A5_V5_STATE_TRANSFER_PREPARATION_V1",
            "operation_id": "A5_CASE3_AUTHENTIC_STATE_ABI_AND_CONCRETE_BACKEND_V5",
            "cycle": int(cycle),
            "uel": uel,
            "terminal_state": {k: v for k, v in terminal.items() if k != "_data"},
            "donor_mesh": {"path": donor_mesh_path, "sha256": file_sha256(donor_mesh_path),
                           "nodes": len(donor_mesh["nodes"]),
                           "quads": len(donor_mesh.get("quads", {})),
                           "tris": len(donor_mesh.get("tris", {}))},
            "receiver_mesh": {"path": receiver_phys_path, "sha256": actual_phys,
                              "nodes": len(receiver_mesh["nodes"]),
                              "quads": len(receiver_mesh.get("quads", {})),
                              "tris": len(receiver_mesh.get("tris", {}))},
            "transfer_code": code_ref,
            "abi_version": abi.STATE_ABI_VERSION,
            "counts": st["counts"],
            "coverage": st["coverage"],
            "digests": st["digests"],
            "triangle_asymmetry": st["triangle_asymmetry"],
            "k_res": st["k_res"],
        }
        # If a receiver deck is configured, authenticate its IC block against
        # the regenerated init records AND against the frozen init ABI.
        deck_path = cfg.get("receiver_deck_path")
        if deck_path and os.path.isfile(deck_path):
            exp_deck = cfg.get("receiver_deck_expected_sha256")
            actual_deck = file_sha256(deck_path)
            if exp_deck and actual_deck != exp_deck.upper():
                raise ManifestValidationError("RECEIVER_DECK_HASH_MISMATCH: %s != %s"
                                              % (actual_deck, exp_deck))
            record["receiver_deck"] = {
                "path": deck_path, "sha256": actual_deck,
                "ic_layout_verification": abi.verify_c07_initial_conditions(deck_path),
                "generated_vs_deck": compare_init_records_to_deck(st["init_records"], deck_path),
            }
        record_path = os.path.join(workdir, "STATE_TRANSFER_C%02d.json" % int(cycle))
        _write_json_atomic(record_path, record)
        st["record_path"] = record_path
        st["record_sha256"] = file_sha256(record_path)
        st["receiver_mesh"] = receiver_mesh
        st["donor_mesh"] = donor_mesh
        st["terminal"] = terminal
        st["uel"] = uel
        st["record"] = record
        return st

    def prepare_phase_slot(self, cycle, slot_spec, state_transfer=None, prepare_config=None,
                           forward_authorization=None):
        """Prepare ONE phase slot; fail-closed on phase feasibility and validation.

        v6: a FORWARD slot is refused outright under the frozen architecture
        (unchanged v5 behaviour) unless an authenticated forward authorization
        derived from an ACCEPTED terminal hold receipt is supplied
        (ORCH47-A5-04). COMBINED is always refused: the in-process gate is not
        the governing mechanism (ORCH47-A6-01).
        """
        cfg = dict(self.prepare_config)
        cfg.update(prepare_config or {})
        refusal = self._operative_refusal()
        if refusal is not None:
            return {"ok": False, "issues": refusal.get("issues", [])}
        phase = slot_spec["phase"]
        kind = slot_spec["kind"]
        slot = slot_spec["slot"]
        if phase in (ce.PHASE_FORWARD, ce.PHASE_COMBINED) and forward_authorization is not None:
            return self._prepare_authorized_forward_slot(
                cycle, slot_spec, forward_authorization, cfg)
        ok, why = phase_feasible_under_frozen_uel(phase)
        if not ok:
            return {"ok": False,
                    "issues": [{"category": "ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL",
                                "detail": why}]}
        if kind not in ("DATACHECK", "SOLVE"):
            return {"ok": False, "issues": [{"category": "MISSING_EXECUTION_EVIDENCE",
                                             "detail": "unregistered kind %r" % (kind,)}]}
        # State transfer must be authenticated before any deck is produced.
        if state_transfer is None:
            state_transfer = self.prepare_state_transfer_for_cycle(cycle, cfg)
        workdir = self._workdir(cycle)
        deck_template = cfg.get("receiver_deck_path")
        if not deck_template or not os.path.isfile(deck_template):
            return {"ok": False, "issues": [{"category": "MISSING_EXECUTION_EVIDENCE",
                                             "detail": "receiver_deck_path missing for preparation"}]}
        hold_deck_path = os.path.join(workdir, "HOLD_ONLY_C%02d.inp" % int(cycle))
        if not os.path.isfile(hold_deck_path):
            hold_info = build_hold_only_deck(deck_template, hold_deck_path)
            if cfg.get("expected_hold_only_sha256"):
                if hold_info["sha256"] != cfg["expected_hold_only_sha256"].upper():
                    return {"ok": False, "issues": [{
                        "category": "UEL_OR_INPUT_IDENTITY",
                        "detail": "hold-only deck hash %s != expected %s"
                                  % (hold_info["sha256"], cfg["expected_hold_only_sha256"])}]}
        hold_sha = file_sha256(hold_deck_path)
        init_block_path = os.path.join(workdir, "INIT_BLOCK_C%02d.txt" % int(cycle))
        init_block = write_init_block(init_block_path, state_transfer["init_records"])
        job_id = "%s-C%02d-%s" % (self.env["campaign_id"], int(cycle), slot)
        remote_dir = "/scratchtemp/pr21vyci/runs/a5_v5_offline_bounded"
        pbs_name = "submit_%s.pbs" % job_id
        # Production-shaped job command (never executed in the offline scenario).
        day = cfg.get("queue", "entry_imfdfkmq")
        job_command = (
            "powershell -NoProfile -ExecutionPolicy Bypass -File "
            ".\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "
            "\"qsub -q %s %s/%s\"" % (day, remote_dir, pbs_name))
        preconditions = None
        if kind == "SOLVE":
            preconditions = self._build_hold_solve_preconditions(
                cycle, state_transfer, hold_sha, cfg)
            issues = ce.evaluate_solve_preconditions(preconditions, self.env, phase)
            if issues:
                return {"ok": False, "issues": issues}
        manifest_dir = os.path.join(workdir, "manifest_" + slot)
        os.makedirs(manifest_dir, exist_ok=True)
        # v6: under the isolated experimental-hold configuration the hold stage
        # itself runs the RC-03 experimental identity (it is then the snapshot
        # producer); the superseded C1364CE1 is never used.
        staged_conf = cfg.get("staged_configuration") or spm.CONFIG_FROZEN_HOLD
        hold_uel_path = state_transfer["uel"]["path"]
        hold_uel_expected = FROZEN_UEL_SHA256
        extra_batch = None
        if (staged_conf == spm.CONFIG_EXPERIMENTAL_HOLD and phase == ce.PHASE_HOLD):
            hold_uel_path = verify_experimental_restart_uel_identity(self.repo_root)["path"]
            hold_uel_expected = EXPERIMENTAL_RESTART_UEL_SHA256
            extra_batch = {"staged_configuration": spm.CONFIG_EXPERIMENTAL_HOLD}
        elif staged_conf:
            extra_batch = {"staged_configuration": staged_conf}
        # RC-03 v3: every stage that runs the experimental identity requires the
        # explicit authenticated mode descriptor cb_exec_mode_v2.txt (fail closed).
        extra_files = [state_transfer["record_path"], init_block_path]
        desc_info = None
        desc_stage = spm.STAGE_FOR_SLOT.get(slot)
        if desc_stage is not None and stage_mode_descriptor_required(desc_stage, staged_conf):
            desc_cfg = dict(cfg)
            desc_cfg.setdefault("campaign_id", self.env["campaign_id"])
            try:
                desc_info = self._ensure_stage_mode_descriptor(
                    cycle, desc_stage, desc_cfg, staged_conf)
            except spm.StagedPhaseError as exc:
                return {"ok": False, "issues": [{"category": exc.category,
                                                 "detail": exc.detail}]}
            except ManifestValidationError as exc:
                return {"ok": False, "issues": [{
                    "category": spm.CAT_MODE_DESCRIPTOR_MALFORMED,
                    "detail": str(exc)}]}
            extra_files.append(desc_info["path"])
            extra_batch = dict(extra_batch or {})
            extra_batch.update({
                "mode_descriptor_sha256": desc_info["sha256"],
                "mode_descriptor_mode": desc_info["mode"],
                "mode_descriptor_job": desc_info["job"],
                "rc03_exec_mode_contract": 2,
                "physical_release_authorized": False,
            })
        # Copy the verified UEL identity for this stage.
        manifest = build_slot_manifest(
            manifest_dir,
            batch_name="A5_V5_%s_C%02d_%s" % (self.env["campaign_id"], int(cycle), slot),
            envelope=self.env, job_id=job_id, job_kind=kind, phase=phase, slot=slot,
            cycle=cycle, input_deck_path=hold_deck_path,
            uel_path=hold_uel_path, command=job_command,
            extra_files=extra_files,
            solve_preconditions=preconditions, remote_run_dir=remote_dir,
            expected_uel_sha256=hold_uel_expected,
            extra_batch_fields=extra_batch,
            notes=("Bounded offline production-equivalent preparation for %s/%s. "
                   "Scheduler and Abaqus boundaries are mocked; no HPC submission "
                   "is authorized or performed." % (slot, phase)))
        # Validate what we just wrote with the production rules.
        v = validate_manifest(manifest["manifest_path"], self.env, repo_root=self.repo_root)
        return {
            "ok": True,
            "slot": slot,
            "kind": kind,
            "phase": phase,
            "manifest_path": manifest["manifest_path"],
            "manifest_sha256": v["manifest_sha256"],
            "job_id": job_id,
            "input_deck_path": hold_deck_path,
            "input_deck_sha256": hold_sha,
            "init_block_path": init_block_path,
            "init_block_sha256": init_block["sha256"],
            "state_transfer_record": state_transfer["record_path"],
            "state_transfer_sha256": state_transfer["record_sha256"],
            "solve_preconditions": preconditions,
            "uel_sha256": str(v["verified_files"].get(
                os.path.basename(hold_uel_path), "")).upper(),
            "uel_identity_class": ("EXPERIMENTAL_NOT_PRODUCTION"
                                   if hold_uel_expected == EXPERIMENTAL_RESTART_UEL_SHA256
                                   else "FROZEN_PRODUCTION"),
            "mode_descriptor": desc_info,
            "mode_descriptor_sha256": (desc_info["sha256"] if desc_info else None),
            "physical_release_authorized": False,
            "verified_files": v["verified_files"],
            "files": manifest["files"],
        }

    def _build_hold_solve_preconditions(self, cycle, state_transfer, hold_sha, cfg):
        """Contract-shaped SOLVE preconditions.

        Decision A identity and the external-predecessor fields are bound to the
        actual offline artifacts produced here (manifest / input deck hashes).
        In production the predecessor receipt must come from Agent 3's qualified
        standalone SOLVE controller; in this offline scenario it is explicitly
        labelled as an offline fixture and no PBS job id is asserted.
        """
        pred_meta = dict(cfg.get("external_predecessor", {}))
        return {
            "decision_a_sha256": self.env.require_live_authorization(),
            "external_predecessor": {
                "adapter": ce.QUALIFIED_STANDALONE_SOLVE_ADAPTER,
                "job_count": 1,
                "job_kind": "SOLVE",
                "depends_on": [],
                "external_predecessor_required": True,
                "pbs_job_id": pred_meta.get("pbs_job_id", "OFFLINE_BOUNDED_NO_PBS_JOB"),
                "reservation": pred_meta.get("reservation",
                                            "A5_V5_OFFLINE_BOUNDED_SYNTHETIC_RESERVATION"),
                "executed_manifest": pred_meta.get("executed_manifest",
                                                   "OFFLINE_BOUNDED_NOT_EXECUTED"),
                "compliance_classification": pred_meta.get(
                    "compliance_classification",
                    "OFFLINE_BOUNDED_SYNTHETIC_PREDECESSOR_FIXTURE_NOT_HPC_EVIDENCE"),
                "receipt_sha256": pred_meta.get("receipt_sha256", state_transfer["record_sha256"]),
                "input_sha256": pred_meta.get("input_sha256", hold_sha),
                "uel_sha256": state_transfer["uel"]["sha256"],
                "max_submissions": 1,
                "retry": False,
            },
        }

    def _machine_hold_dc_job_id(self):
        mach = getattr(self, "machine", None)
        if mach is None:
            return None
        return mach.pbs_job_ids.get(spm.STAGE_HOLD_DC)

    def _prepare_authorized_forward_slot(self, cycle, slot_spec, forward_authorization, cfg):
        """Prepare ONE forward-restart slot under an authenticated authorization.

        Fail-closed chain (ORCH47-A5-04 + ORCH51-A5-01):
          forward authorization (bound to an ACCEPTED hold receipt)
            -> deterministic forward-restart deck (+ parsed restart identity)
            -> RC-03 experimental UEL identity 735722C8 (never the frozen
               CE8D5EDC and never the superseded C1364CE1)
            -> RESTART mode descriptor cb_exec_mode_v2.txt (pred=hold job name)
            -> oldjob / restart-file / increment linkage
            -> forward SOLVE preconditions carrying the accepted hold evidence
            -> manifest written + validated with the production rules.
        """
        phase = slot_spec["phase"]
        kind = slot_spec["kind"]
        slot = slot_spec["slot"]

        def fail(issues):
            return {"ok": False, "slot": slot, "phase": phase, "issues": list(issues)}

        if phase == ce.PHASE_COMBINED:
            return fail([{"category": spm.CAT_COMBINED_NOT_GOVERNING,
                          "detail": "COMBINED phase refused: the in-process hold gate is not "
                                    "the governing mechanism (ORCH47-A6-01)"}])
        if phase != ce.PHASE_FORWARD:
            return fail([{"category": spm.CAT_UNREGISTERED_STAGE,
                          "detail": "authorized forward preparation only covers FORWARD slots"}])
        if kind not in ("DATACHECK", "SOLVE"):
            return fail([{"category": "MISSING_EXECUTION_EVIDENCE",
                          "detail": "unregistered kind %r" % (kind,)}])
        if not isinstance(forward_authorization, dict) or not forward_authorization:
            return fail([{"category": spm.CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
                          "detail": "forward preparation requires an authenticated "
                                    "hold-acceptance authorization"}])
        stage = spm.STAGE_FORWARD_SOLVE if kind == "SOLVE" else spm.STAGE_FORWARD_DC
        workdir = self._workdir(cycle)
        os.makedirs(workdir, exist_ok=True)
        # --- deterministic forward-restart input ---------------------------
        deck = cfg.get("forward_deck_path")
        if not deck or not os.path.isfile(deck):
            src = cfg.get("receiver_deck_path")
            if not src or not os.path.isfile(src):
                return fail([{"category": "MISSING_EXECUTION_EVIDENCE",
                              "detail": "forward_restart deck source missing"}])
            deck = os.path.join(workdir, "FORWARD_RESTART_C%02d.inp" % int(cycle))
            if not os.path.isfile(deck):
                try:
                    build_forward_restart_deck(
                        src, deck,
                        restart_read_step=int(cfg.get("restart_read_step", 1)),
                        expected_sha256=cfg.get("expected_forward_restart_sha256"))
                except ManifestValidationError as exc:
                    return fail([{"category": spm.CAT_INVALID_RESTART_INCREMENT,
                                  "detail": str(exc)}])
        parsed = parse_forward_restart_deck(deck)
        deck_issues = []
        if parsed["has_model_data"]:
            deck_issues.append({"category": spm.CAT_MISSING_COMMITTED_HISTORY,
                                "detail": "restart input contains model data before *STEP: %s"
                                          % parsed["model_data_lines_before_step"][:3]})
        if parsed["miseseri_present"]:
            deck_issues.append({"category": spm.CAT_MISSING_COMMITTED_HISTORY,
                                "detail": "restart input requests recovered-stress error "
                                          "indicators (forbidden in a restart analysis)"})
        if parsed["restart_read_step"] is None:
            deck_issues.append({"category": spm.CAT_INVALID_RESTART_INCREMENT,
                                "detail": "restart input has %d *RESTART, READ cards "
                                          "(exactly one is required)"
                                          % len(parsed["restart_read_steps"])})
        if deck_issues:
            return fail(deck_issues)
        # --- experimental UEL identity -------------------------------------
        try:
            uel = verify_experimental_restart_uel_identity(self.repo_root)
        except ManifestValidationError as exc:
            return fail([{"category": spm.CAT_MISMATCHED_EXPERIMENTAL_UEL,
                          "detail": str(exc)}])
        # --- RC-03 v3 RESTART mode descriptor (fail closed) ----------------
        fwd_cfg = dict(cfg)
        fwd_cfg.setdefault("campaign_id", self.env["campaign_id"])
        try:
            desc_info = self._ensure_stage_mode_descriptor(
                cycle, stage, fwd_cfg,
                cfg.get("staged_configuration") or spm.CONFIG_FROZEN_HOLD)
        except spm.StagedPhaseError as exc:
            return fail([{"category": exc.category, "detail": exc.detail}])
        except ManifestValidationError as exc:
            return fail([{"category": spm.CAT_MODE_DESCRIPTOR_MALFORMED,
                          "detail": str(exc)}])
        if desc_info is None:
            return fail([{"category": spm.CAT_MODE_DESCRIPTOR_MISSING,
                          "detail": "forward stage %s requires cb_exec_mode_v2.txt" % stage}])
        # --- authorization + increment identity ----------------------------
        auth_issues = spm.validate_forward_authorization(
            forward_authorization, stage, forward_input_sha256=parsed["deck_sha256"],
            forward_uel_sha256=uel["sha256"],
            restart_read_step=parsed["restart_read_step"],
            forward_step_inc_max=parsed["inc_max"],
            allow_offline_fixture=bool(cfg.get("allow_offline_fixture")),
            expected_record_count=cfg.get("expected_record_count",
                                          spm.REGISTERED_COMMITTED_RECORD_COUNT),
            expected_hold_uel_sha256=spm.uel_identity_for_stage(
                spm.STAGE_HOLD_SOLVE, cfg.get("staged_configuration")
                or spm.CONFIG_FROZEN_HOLD)[0],
            expected_mode_descriptor_sha256=desc_info["sha256"],
            expected_snapshot_sha256=cfg.get("expected_snapshot_sha256"),
            expected_hold_receipt_manifest_sha256=cfg.get(
                "expected_hold_receipt_manifest_sha256"))
        inc_issues = spm.validate_restart_increment(
            forward_authorization.get("hold_terminal_step"),
            forward_authorization.get("hold_terminal_increment"),
            parsed["restart_read_step"],
            forward_step_inc_max=parsed["inc_max"],
            snapshot_step=(forward_authorization.get("restart_snapshot") or {}).get("step"),
            snapshot_increment=(forward_authorization.get("restart_snapshot") or {}).get("increment"),
            observed_first_forward_increment=cfg.get("observed_first_forward_increment"))
        auth_issues.extend(inc_issues)
        if auth_issues:
            return fail(auth_issues)
        # --- oldjob / restart linkage --------------------------------------
        snap_id = forward_authorization.get("restart_snapshot") or {}
        linkage = {
            "oldjob_pbs_job_id": forward_authorization.get("oldjob_pbs_job_id"),
            # RC-03-H: the descriptor supplies the expected oldjob NAME (pred=)
            "oldjob_job_name": desc_info["pred"],
            "predecessor_receipt_sha256":
                forward_authorization.get("hold_acceptance_receipt_sha256"),
            "hold_acceptance_receipt_sha256":
                forward_authorization.get("hold_acceptance_receipt_sha256"),
            "restart_files": cfg.get("restart_files") or {},
            # A6-C07-RC-04: the snapshot is not part of the Abaqus restart set
            "snapshot_file_sha256": snap_id.get("file_sha256"),
            "hold_receipt_manifest_sha256": snap_id.get("hold_receipt_manifest_sha256"),
            "snapshot_contract_version": snap_id.get("snapshot_contract_version"),
            "marker_bytes": snap_id.get("marker_bytes"),
            "mode_descriptor_sha256": desc_info["sha256"],
            "restart_read_step": parsed["restart_read_step"],
            "forward_step_inc_max": parsed["inc_max"],
            "hold_terminal_step": forward_authorization.get("hold_terminal_step"),
            "hold_terminal_increment": forward_authorization.get("hold_terminal_increment"),
            "expected_first_forward_increment":
                forward_authorization.get("expected_first_forward_increment"),
            "forward_uel_sha256": uel["sha256"],
            "forward_uel_identity_class": uel["identity_class"],
        }
        # authoritative expected oldjob: the staged machine's recorded hold SOLVE
        # job identity (a caller-supplied value is only a fallback).
        expected_oldjob = cfg.get("expected_hold_pbs_job_id")
        if expected_oldjob is None:
            mach = getattr(self, "machine", None)
            if mach is not None:
                expected_oldjob = mach.pbs_job_ids.get(spm.STAGE_HOLD_SOLVE)
        link_issues = spm.validate_restart_linkage(
            linkage,
            hold_solve_pbs_job_id=expected_oldjob or forward_authorization.get("oldjob_pbs_job_id"),
            hold_datacheck_pbs_job_id=(cfg.get("hold_datacheck_pbs_job_id")
                                       or self._machine_hold_dc_job_id()),
            hold_acceptance_receipt_sha256=forward_authorization.get(
                "hold_acceptance_receipt_sha256"),
            expected_oldjob_job_name=desc_info["pred"])
        if link_issues:
            return fail(link_issues)
        # --- manifest ------------------------------------------------------
        extra_files = [desc_info["path"]]
        receipt_path = cfg.get("hold_acceptance_receipt_path")
        if receipt_path and os.path.isfile(receipt_path):
            extra_files.append(receipt_path)
        receipt_manifest_path = cfg.get("hold_receipt_manifest_path")
        if receipt_manifest_path and os.path.isfile(receipt_manifest_path):
            extra_files.append(receipt_manifest_path)
        job_id = "%s-C%02d-%s" % (self.env["campaign_id"], int(cycle), slot)
        remote_dir = "/scratchtemp/pr21vyci/runs/a5_v5_offline_bounded"
        pbs_name = "submit_%s.pbs" % job_id
        day = cfg.get("queue", "entry_imfdfkmq")
        job_command = (
            "powershell -NoProfile -ExecutionPolicy Bypass -File "
            ".\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "
            "\"qsub -q %s %s/%s\"" % (day, remote_dir, pbs_name))
        preconditions = None
        if kind == "SOLVE":
            preconditions = self._build_forward_solve_preconditions(
                forward_authorization, cfg)
            pre_issues = ce.evaluate_solve_preconditions(preconditions, self.env, phase)
            if pre_issues:
                return fail(pre_issues)
        manifest_dir = os.path.join(workdir, "manifest_" + slot)
        os.makedirs(manifest_dir, exist_ok=True)
        manifest = build_slot_manifest(
            manifest_dir,
            batch_name="A5_V6_%s_C%02d_%s" % (self.env["campaign_id"], int(cycle), slot),
            envelope=self.env, job_id=job_id, job_kind=kind, phase=phase, slot=slot,
            cycle=cycle, input_deck_path=deck, uel_path=uel["path"], command=job_command,
            extra_files=extra_files, solve_preconditions=preconditions,
            remote_run_dir=remote_dir,
            expected_uel_sha256=EXPERIMENTAL_RESTART_UEL_SHA256,
            restart_linkage=linkage,
            extra_batch_fields={
                "staged_stage": stage,
                "staged_configuration": cfg.get("staged_configuration"),
                "forward_authorization_sha256": forward_authorization.get("authorization_sha256"),
                "hold_acceptance_receipt_sha256":
                    forward_authorization.get("hold_acceptance_receipt_sha256"),
                "restart_compatibility_status":
                    (forward_authorization.get("restart_compatibility") or {}).get("status"),
                "mode_descriptor_sha256": desc_info["sha256"],
                "mode_descriptor_mode": desc_info["mode"],
                "mode_descriptor_job": desc_info["job"],
                "mode_descriptor_pred": desc_info["pred"],
                "rc03_exec_mode_contract": 2,
                "physical_release_authorized": False,
            },
            notes=("Staged forward-restart preparation under an authenticated hold "
                   "acceptance receipt. RC-03 experimental UEL identity 735722C8 is "
                   "pinned with a RESTART cb_exec_mode_v2.txt descriptor; production "
                   "UEL replacement is NOT authorized; physical release is NOT "
                   "authorized. 0 PBS."))
        v = validate_manifest(manifest["manifest_path"], self.env, repo_root=self.repo_root)
        return {
            "ok": True,
            "slot": slot,
            "kind": kind,
            "phase": phase,
            "staged_stage": stage,
            "manifest_path": manifest["manifest_path"],
            "manifest_sha256": v["manifest_sha256"],
            "job_id": job_id,
            "input_deck_path": deck,
            "input_deck_sha256": parsed["deck_sha256"],
            "restart_identity": {
                "restart_read_step": parsed["restart_read_step"],
                "inc_max": parsed["inc_max"],
                "step_name": parsed["step_name"],
            },
            "forward_uel": uel["sha256"],
            "forward_uel_identity_class": uel["identity_class"],
            "uel_identity_class": uel["identity_class"],
            "mode_descriptor": desc_info,
            "mode_descriptor_sha256": desc_info["sha256"],
            "physical_release_authorized": False,
            "restart_linkage": linkage,
            "solve_preconditions": preconditions,
            "verified_files": v["verified_files"],
            "files": manifest["files"],
        }

    def _build_forward_solve_preconditions(self, forward_authorization, cfg):
        """FORWARD SOLVE preconditions bound to the ACCEPTED hold receipt.

        The authenticated external predecessor of the forward SOLVE is the hold
        SOLVE job (a standalone SOLVE running the frozen production UEL); the
        forward datacheck of the same input is not a SOLVE launch.
        """
        snap = forward_authorization.get("restart_snapshot") or {}
        receipt_sha = forward_authorization.get("hold_acceptance_receipt_sha256")
        receipt = cfg.get("hold_acceptance_receipt") or {}
        hold_evidence = {
            "hold_accepted": True,
            "hold_evidence_sha256": (cfg.get("hold_evidence_sha256")
                                     or receipt.get("hold_evidence_sha256")
                                     or forward_authorization.get("hold_evidence_sha256")),
            "hold_donor_state_sha256": (cfg.get("hold_donor_state_sha256")
                                        or receipt.get("hold_donor_state_sha256")
                                        or forward_authorization.get("hold_donor_state_sha256")),
            "hold_receiver_state_sha256": (cfg.get("hold_receiver_state_sha256")
                                           or receipt.get("hold_receiver_state_sha256")
                                           or forward_authorization.get("hold_receiver_state_sha256")),
        }
        return {
            "decision_a_sha256": self.env.require_live_authorization(),
            "hold_acceptance": hold_evidence,
            "staged_forward_linkage": {
                "hold_acceptance_receipt_sha256": receipt_sha,
                "oldjob_pbs_job_id": forward_authorization.get("oldjob_pbs_job_id"),
                "restart_read_step": forward_authorization.get("restart_read_step"),
                "hold_terminal_step": forward_authorization.get("hold_terminal_step"),
                "hold_terminal_increment": forward_authorization.get("hold_terminal_increment"),
                "expected_first_forward_increment":
                    forward_authorization.get("expected_first_forward_increment"),
                "snapshot_file_sha256": snap.get("file_sha256"),
                "snapshot_sha256": snap.get("snapshot_sha256") or snap.get("file_sha256"),
                "hold_receipt_manifest_sha256": snap.get("hold_receipt_manifest_sha256"),
                "snapshot_contract_version": snap.get("snapshot_contract_version"),
                "snapshot_digest_hex": snap.get("digest_hex"),
                "snapshot_marker_bytes": snap.get("marker_bytes"),
                "snapshot_hold_job": snap.get("hold_job"),
                "snapshot_producer_uel_sha256": snap.get("producer_uel_sha256"),
                "mode_descriptor_sha256": forward_authorization.get("mode_descriptor_sha256"),
            },
            "external_predecessor": {
                "adapter": ce.QUALIFIED_STANDALONE_SOLVE_ADAPTER,
                "job_count": 1,
                "job_kind": "SOLVE",
                "depends_on": [],
                "external_predecessor_required": True,
                "pbs_job_id": forward_authorization.get("oldjob_pbs_job_id"),
                "reservation": cfg.get("hold_reservation",
                                       "A5_V6_OFFLINE_BOUNDED_STAGED_RESERVATION"),
                "executed_manifest": cfg.get("hold_manifest_sha256",
                                             "OFFLINE_BOUNDED_NOT_EXECUTED"),
                "compliance_classification": cfg.get(
                    "compliance_classification",
                    "OFFLINE_BOUNDED_SYNTHETIC_PREDECESSOR_FIXTURE_NOT_HPC_EVIDENCE"),
                "receipt_sha256": receipt_sha,
                "input_sha256": cfg.get("hold_input_sha256", receipt_sha),
                "uel_sha256": FROZEN_UEL_SHA256,
                "max_submissions": 1,
                "retry": False,
            },
        }

    def prepare_cycle(self, cycle, donor_bundle=None, prepare_config=None):
        """Prepare the full derived phase plan for one cycle (fail-closed)."""
        # 0. Shared operative-irreversibility dependency gate (ORCH57/IRR-T12).
        refusal = self._operative_refusal()
        if refusal is not None:
            issues = refusal.get("issues", [])
            return {"ok": False,
                    "reason": issues[0]["detail"] if issues else
                              "OPERATIVE_IRREVERSIBILITY_DEPENDENCY_UNQUALIFIED",
                    "issues": issues}
        # 1. Explicit architecture feasibility gate (in addition to accounting).
        feas = ce.evaluate_architecture_feasibility(self.env)
        if feas:
            return {"ok": False, "reason": feas[0]["detail"], "issues": feas}
        # 2. Only reachable if a future, separately qualified architecture/UEL
        #    identity is registered in the envelope. Under frozen CE8D5EDC this
        #    branch is unreachable; it is kept so no code path silently approves.
        plan = self.env.cycle_job_plan()
        state_transfer = self.prepare_state_transfer_for_cycle(cycle, prepare_config)
        prepared = {}
        jobs = {}
        solve_pre = {}
        for spec in plan["jobs"]:
            res = self.prepare_phase_slot(cycle, spec, state_transfer=state_transfer,
                                          prepare_config=prepare_config)
            if not res.get("ok"):
                return res
            prepared[spec["slot"]] = res
            jobs[spec["slot"]] = {"manifest": res["manifest_path"]}
            if res.get("solve_preconditions"):
                solve_pre[spec["slot"]] = res["solve_preconditions"]
        return {"ok": True, "jobs": jobs, "solve_preconditions": solve_pre,
                "prepared": prepared, "state_transfer_sha256": state_transfer["record_sha256"]}

    def prepare(self, cycle, donor_inp=None, donor_npz=None):
        """campaign_engine.ExecutionBackend interface."""
        return self.prepare_cycle(cycle)

    def prepare_hold_only_demo(self, cycle, prepare_config=None, state_transfer=None):
        """Bounded offline scenario: prepare the HOLD phase only.

        HOLD-only is the one phase that IS feasible with frozen CE8D5EDC
        (Agent 6 A6R-05). Forward phase preparation is refused by
        prepare_phase_slot / prepare_cycle under the architecture gate.
        """
        st = state_transfer
        if st is None:
            st = self.prepare_state_transfer_for_cycle(cycle, prepare_config)
        out = {}
        for spec in (
            {"slot": ce.SLOT_HOLD_DC, "kind": "DATACHECK", "phase": ce.PHASE_HOLD},
            {"slot": ce.SLOT_HOLD_SOLVE, "kind": "SOLVE", "phase": ce.PHASE_HOLD},
        ):
            res = self.prepare_phase_slot(cycle, spec, state_transfer=st,
                                          prepare_config=prepare_config)
            out[spec["slot"]] = res
            if not res.get("ok"):
                return {"ok": False, "slot": spec["slot"], "issues": res.get("issues")}
        return {"ok": True, "slots": out, "state_transfer": st["record_sha256"]}

    # ---- submit ----
    def submit(self, manifest_path, reservation_key, job_kind):
        refusal = self._operative_refusal()
        if refusal is not None:
            issues = refusal.get("issues", [])
            cats = ", ".join(sorted({i.get("category", "UNKNOWN")
                                     for i in issues}))
            raise ManifestValidationError(
                "OPERATIVE_IRREVERSIBILITY_DEPENDENCY_UNQUALIFIED: %s"
                % (cats or "shared operative interface unqualified"))
        v = validate_manifest(manifest_path, self.env, repo_root=self.repo_root)
        job = v["job"]
        if job["job_kind"] != job_kind and not (
                job_kind == "SOLVE" and job["job_kind"] == "SOLVE"):
            raise ManifestValidationError(
                "MANIFEST_JOB_KIND_MISMATCH: manifest=%s caller=%s"
                % (job["job_kind"], job_kind))
        if job_kind == "SOLVE":
            pre = job.get("solve_preconditions")
            if not isinstance(pre, dict):
                raise ManifestValidationError("MANIFEST_SOLVE_PRECONDITIONS_MISSING")
            issues = ce.evaluate_solve_preconditions(pre, self.env, job["phase"])
            if issues:
                raise ManifestValidationError("SOLVE_PRECONDITIONS_FAILED: %s"
                                              % issues[0]["detail"])
        argv = execution_entrypoint_argv(manifest_path, self.repo_root)
        if self.runner is None:
            raise RuntimeError("SUBMISSION_RUNNER_BOUNDARY_NOT_WIRED")
        out = self.runner(argv)
        if not isinstance(out, dict):
            raise RuntimeError("SUBMISSION_RECEIPT_AMBIGUOUS: runner returned %r" % (out,))
        job_id = out.get("pbs_job_id")
        if not job_id or str(job_id).upper() == "UNKNOWN":
            raise RuntimeError("SUBMISSION_RECEIPT_AMBIGUOUS: no authentic PBS id")
        rec = {
            "pbs_job_id": str(job_id),
            "command": argv,
            "command_display": subprocess.list2cmdline(argv),
            "manifest_path": v["manifest_path"],
            "manifest_sha256": v["manifest_sha256"],
            "job_id": job["id"],
            "job_kind": job["job_kind"],
            "phase": job["phase"],
            "slot": job.get("slot"),
            "reservation_key": reservation_key,
            "external_boundary_mock": bool(self.boundary_labels.get("runner_is_mock")),
            "runner_output": out,
        }
        self.submissions.append(rec)
        return rec

    # ---- poll ----
    def poll(self, job_id):
        if self.poller is None:
            raise RuntimeError("SCHEDULER_POLL_BOUNDARY_NOT_WIRED")
        out = self.poller(job_id)
        if not isinstance(out, dict):
            raise RuntimeError("SCHEDULER_POLL_MALFORMED: %r" % (out,))
        if str(out.get("job_id", job_id)) != str(job_id):
            raise RuntimeError("SCHEDULER_POLL_IDENTITY_MISMATCH: %s vs %s"
                               % (out.get("job_id"), job_id))
        if out.get("job_state") in (None, "UNKNOWN", "U"):
            raise RuntimeError("SCHEDULER_POLL_STATE_UNKNOWN: %s" % job_id)
        rec = dict(out)
        rec["job_id"] = str(job_id)
        rec["external_boundary_mock"] = bool(self.boundary_labels.get("poller_is_mock"))
        self.polls.append(rec)
        return rec

    # ---- harvest ----
    def harvest(self, job_id):
        if self.harvester is None:
            raise RuntimeError("HARVEST_BOUNDARY_NOT_WIRED")
        out = self.harvester(job_id)
        if not isinstance(out, dict):
            raise RuntimeError("HARVEST_OUTPUT_MALFORMED")
        # exact artifact hash verification for every harvested file declared
        art = out.get("artifact_hashes") or {}
        verified = {}
        for name, declared in art.items():
            if not _valid_sha(declared):
                raise RuntimeError("HARVEST_HASH_MALFORMED: %s" % name)
            p = out.get("artifact_paths", {}).get(name)
            if not p or not os.path.isfile(p):
                raise RuntimeError("HARVEST_ARTIFACT_PATH_MISSING: %s" % name)
            actual = file_sha256(p)
            if actual != str(declared).upper():
                raise RuntimeError("HARVEST_ARTIFACT_HASH_MISMATCH: %s %s != %s"
                                   % (name, actual, declared))
            verified[name] = actual
        rec = dict(out)
        rec["job_id"] = str(job_id)
        rec["verified_artifacts"] = verified
        rec["external_boundary_mock"] = bool(self.boundary_labels.get("harvester_is_mock"))
        self.harvests.append(rec)
        return rec


class StagedCase3Backend(Case3ProductionBackend):
    """v7 staged backend: the fail-closed five-transition Case 3 workflow.

        HOLD_DATACHECK -> HOLD_SOLVE -> TERMINAL_HOLD_GATE (accepted receipt)
            -> FORWARD_RESTART_DATACHECK -> FORWARD_RESTART_SOLVE

    * Hold stages: production frozen UEL CE8D5EDC in the separated configuration,
      or the RC-03 hardened experimental identity in the isolated ALT-A1
      configuration.
    * Experimental route stages: the CURRENT RC-03 experimental restart-aware
      UEL 735722C8 only; the superseded C1364CE1 and the frozen CE8D5EDC are
      rejected on the experimental restart route.
    * Every RC-03 stage carries an authenticated ``cb_exec_mode_v2.txt``
      descriptor (FRESH S1/S2, RESTART S3/S4 with pred=hold job name).
    * The accepted hold state is the v2 snapshot pair
      (``cb_committed_state_v2.bin`` + ``cb_hold_receipt_v2.manifest``); the
      controller binds BOTH external sha256 values.
    * Every record keeps ``physical_release_authorized=false``.
    * Forward preparation/submission is impossible without an authenticated,
      fresh, PASSING hold-acceptance receipt bound to the exact hold job id and
      the exact forward input hash (ORCH47-A5-04).
    * Every PBS stage is attempted at most once per cycle (no resubmission after
      an ambiguous or failed submission).
    * Combined single-solve architecture is refused: the in-process gate is not
      the governing mechanism (ORCH47-A6-01).

    The scheduler/subprocess boundaries stay injected and mocked in the bounded
    offline scenario; nothing here consumes PBS.
    """

    PRODUCTION_EQUIVALENT_BACKEND = True

    def __init__(self, envelope, campaign_root, runner=None, poller=None, harvester=None,
                 repo_root=None, prepare_config=None, boundary_labels=None,
                 staged_configuration=spm.CONFIG_FROZEN_HOLD):
        Case3ProductionBackend.__init__(
            self, envelope, campaign_root, runner=runner, poller=poller,
            harvester=harvester, repo_root=repo_root, prepare_config=prepare_config,
            boundary_labels=boundary_labels)
        if staged_configuration not in spm.STAGED_CONFIGURATIONS:
            raise ManifestValidationError(
                "UNREGISTERED_STAGED_CONFIGURATION: %r" % (staged_configuration,))
        self.staged_configuration = staged_configuration
        self.machine = None
        self.forward_authorizations = {}
        self.stage_records = {}

    # ---- helpers ---------------------------------------------------------
    def _staged_workdir(self, cycle):
        return os.path.join(self.root, "staged", "cycle_%02d" % int(cycle))

    def _staged_cfg(self, prepare_config=None):
        cfg = dict(self.prepare_config)
        cfg.update(prepare_config or {})
        cfg["staged_configuration"] = self.staged_configuration
        return cfg

    def _stage_key(self, cycle, stage):
        return "%s-C%02d-%s" % (self.env["campaign_id"], int(cycle), stage)

    def _machine(self, cycle=None):
        if self.machine is None:
            if cycle is None:
                raise spm.StagedPhaseError(spm.CAT_UNREGISTERED_STAGE,
                                           "no staged cycle bound yet")
            self.machine = spm.StagedCycleMachine(
                self.env["campaign_id"], cycle, self.staged_configuration)
        elif cycle is not None and int(self.machine.cycle) != int(cycle):
            raise spm.StagedPhaseError(
                spm.CAT_UNREGISTERED_STAGE,
                "staged machine bound to cycle %d, got %d" % (self.machine.cycle, cycle))
        return self.machine

    def _stage_receipt(self, cycle, stage, status, detail=None, manifest_path=None,
                       pbs_job_id=None, extra=None):
        path = os.path.join(self._staged_workdir(cycle),
                            "STAGE_%s_C%02d.json" % (stage, int(cycle)))
        rec = {
            "record": spm.RECORD_STAGE_RECEIPT,
            "campaign_id": self.env["campaign_id"],
            "cycle": int(cycle),
            "stage": stage,
            "status": status,
            "detail": detail,
            "manifest_path": manifest_path,
            "manifest_sha256": (file_sha256(manifest_path)
                                if manifest_path and os.path.isfile(manifest_path) else None),
            "pbs_job_id": pbs_job_id,
            "uel_identity_class": spm.uel_identity_for_stage(
                stage, self.staged_configuration)[1],
            "uel_sha256": spm.uel_identity_for_stage(stage, self.staged_configuration)[0],
            "boundary_labels": dict(self.boundary_labels),
            "pbs_authorized": 0,
            "pbs_consumed": 0,
            "physical_release_authorized": PHYSICAL_RELEASE_AUTHORIZED,
            "production_uel_replacement_authorized": False,
            "snapshot_contract_version": spm.SNAPSHOT_VERSION,
            "receipt_path": path,
            "at_utc": spm.utc_now(),
        }
        if extra:
            rec.update(extra)
        rec = spm.finalize(rec)
        _write_json_atomic(path, rec)
        return rec

    # ---- preparation -----------------------------------------------------
    def prepare_staged_hold_stages(self, cycle, prepare_config=None, state_transfer=None):
        """Prepare the two HOLD stages (frozen UEL) and the forward-restart input.

        The forward input is derived deterministically here (it depends only on
        the committed C07 deck), so the hold-acceptance receipt can be bound to
        its exact hash at gate time.
        """
        cfg = dict(self.prepare_config)
        cfg.update(prepare_config or {})
        cfg["staged_configuration"] = self.staged_configuration
        refusal = self._operative_refusal()
        if refusal is not None:
            return {"ok": False, "issues": refusal.get("issues", [])}
        machine = self._machine(cycle)
        out = {"slots": {}}
        st = state_transfer or self.prepare_state_transfer_for_cycle(cycle, cfg)
        out["state_transfer_sha256"] = st["record_sha256"]
        for stage, kind, slot in (
                (spm.STAGE_HOLD_DC, "DATACHECK", ce.SLOT_HOLD_DC),
                (spm.STAGE_HOLD_SOLVE, "SOLVE", ce.SLOT_HOLD_SOLVE)):
            res = self.prepare_phase_slot(
                cycle, {"slot": slot, "kind": kind, "phase": ce.PHASE_HOLD},
                state_transfer=st, prepare_config=cfg)
            if not res.get("ok"):
                return {"ok": False, "stage": stage, "issues": res.get("issues")}
            machine.transition(stage, spm.STAGE_STATE_PREPARED,
                               {"manifest": res["manifest_path"]})
            out["slots"][stage] = res
        # deterministic forward-restart input (Agent 6 forward_restart_deck_spec)
        deck_src = cfg.get("receiver_deck_path")
        fwd_deck = cfg.get("forward_deck_path")
        if not fwd_deck:
            if not deck_src or not os.path.isfile(deck_src):
                return {"ok": False, "issues": [{"category": "MISSING_EXECUTION_EVIDENCE",
                                                 "detail": "receiver_deck_path missing: cannot "
                                                           "derive the forward-restart input"}]}
            fwd_deck = os.path.join(self._staged_workdir(cycle),
                                    "FORWARD_RESTART_C%02d.inp" % int(cycle))
            if not os.path.isfile(fwd_deck):
                try:
                    build_forward_restart_deck(
                        deck_src, fwd_deck,
                        restart_read_step=int(cfg.get("restart_read_step", 1)),
                        expected_sha256=cfg.get("expected_forward_restart_sha256"))
                except ManifestValidationError as exc:
                    return {"ok": False, "issues": [{"category": spm.CAT_INVALID_RESTART_INCREMENT,
                                                     "detail": str(exc)}]}
        parsed = parse_forward_restart_deck(fwd_deck)
        out["forward_deck"] = parsed
        out["ok"] = True
        return out

    # ---- terminal hold gate ----------------------------------------------
    def evaluate_terminal_hold_gate(self, cycle, hold_record, hold_pbs_job_id,
                                    hold_manifest_path, hold_input_sha256,
                                    forward_deck_path, cfg=None, issued_at_utc=None):
        """Grade the completed hold and issue the authenticated acceptance receipt.

        The snapshot producer identity is DERIVED from the authenticated hold
        manifest (never asserted by the caller): a frozen-UEL hold therefore
        cannot claim a committed-state snapshot, which is exactly the
        ORCH47-A6-05 blocking incompatibility, and the gate fails closed.
        """
        cfg = self._staged_cfg(cfg)
        machine = self._machine(cycle)
        workdir = self._staged_workdir(cycle)
        os.makedirs(workdir, exist_ok=True)
        issues = []
        if machine.state[spm.STAGE_HOLD_SOLVE] not in (spm.STAGE_STATE_COMPLETED,
                                                       spm.STAGE_STATE_ACCEPTED):
            return {"ok": False,
                    "issues": [{"category": spm.CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
                                "detail": "hold SOLVE stage is %s: the terminal hold gate "
                                          "cannot be evaluated"
                                          % machine.state[spm.STAGE_HOLD_SOLVE]}]}
        # --- authenticated identities of the hold job ----------------------
        hold_uel_sha = None
        try:
            v = validate_manifest(hold_manifest_path, self.env, repo_root=self.repo_root)
            job = v["job"]
            hold_uel_sha = str(v["verified_files"].get(job["user_subroutine"], "")).upper()
        except Exception as exc:
            issues.append({"category": "MISSING_EXECUTION_EVIDENCE",
                           "detail": "hold manifest could not be authenticated: %s" % exc})
        expected_hold_uel = spm.uel_identity_for_stage(
            spm.STAGE_HOLD_SOLVE, self.staged_configuration)[0]
        if hold_uel_sha and hold_uel_sha != expected_hold_uel:
            issues.append({"category": spm.CAT_MISMATCHED_EXPERIMENTAL_UEL,
                           "detail": "hold job UEL identity %s != identity required for "
                                     "stage HOLD_SOLVE under %s (%s)"
                                     % (hold_uel_sha, self.staged_configuration,
                                        expected_hold_uel)})
        # --- graded hold acceptance (registered gates) ---------------------
        issues.extend(ce.evaluate_hold_acceptance(hold_record, self.env))
        # --- RC-03 v3 hold stage mode descriptor (authenticated, fail closed)
        mode_descriptor_info = None
        mode_descriptor_sha = None
        if expected_hold_uel == EXPERIMENTAL_RESTART_UEL_SHA256:
            desc_path = cfg.get("mode_descriptor_path") or self._mode_descriptor_path(
                cycle, spm.STAGE_HOLD_SOLVE)
            desc_cfg = dict(cfg)
            desc_cfg.setdefault("campaign_id", self.env["campaign_id"])
            desc_issues = validate_stage_mode_descriptor_file(
                desc_path, cycle, spm.STAGE_HOLD_SOLVE, self.staged_configuration, desc_cfg)
            issues.extend(desc_issues)
            if not desc_issues:
                mode_descriptor_info = spm.read_exec_mode_descriptor_file(desc_path)
                mode_descriptor_sha = mode_descriptor_info["sha256"]
                if cfg.get("expected_mode_descriptor_sha256") is not None and (
                        str(mode_descriptor_sha).upper()
                        != str(cfg["expected_mode_descriptor_sha256"]).upper()):
                    issues.append({
                        "category": spm.CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                        "detail": "stage HOLD_SOLVE descriptor sha256 %s != pinned %s"
                                  % (mode_descriptor_sha,
                                     cfg["expected_mode_descriptor_sha256"])})
        # --- committed-state snapshot v2 + finalised receipt v2 ------------
        snapshot = None
        if not issues:
            snap_path = cfg.get("restart_snapshot_path")
            snap_declared = cfg.get("restart_snapshot")
            try:
                if snap_path:
                    # RC-03 v2 publication pair; the controller binds BOTH external
                    # sha256 values (payload and publication-token manifest).
                    identity = spm.snapshot_v2_identity_from_files(
                        snap_path,
                        receipt_manifest_path=cfg.get("hold_receipt_manifest_path"),
                        expected_record_count=cfg.get(
                            "expected_record_count",
                            spm.REGISTERED_COMMITTED_RECORD_COUNT),
                        expected_nphys=cfg.get("expected_record_count",
                                               spm.REGISTERED_COMMITTED_RECORD_COUNT),
                        expected_marker_bytes=cfg.get("expected_marker_bytes"),
                        expected_hold_job=(cfg.get("expected_hold_job_name")
                                           or stage_predecessor_job_name(
                                               self.env["campaign_id"], cycle)),
                        expected_step=hold_record.get("hold_terminal_step",
                                                      hold_record.get("terminal_step")),
                        expected_increment=hold_record.get(
                            "hold_terminal_increment",
                            hold_record.get("terminal_increment")),
                        expected_snapshot_sha256=cfg.get("expected_snapshot_sha256"),
                        expected_hold_receipt_manifest_sha256=cfg.get(
                            "expected_hold_receipt_manifest_sha256"))
                    # DERIVED: the identity that actually ran the hold job, unless
                    # an explicitly declared authenticated conversion step is named
                    # (then a compatibility record is required).
                    identity["producer_uel_sha256"] = (
                        cfg.get("snapshot_producer_uel_sha256") or hold_uel_sha)
                    identity["producer_uel_source"] = (
                        "declared_conversion_step"
                        if cfg.get("snapshot_producer_uel_sha256")
                        else "derived_from_hold_manifest_uel")
                    snapshot = identity
                elif snap_declared:
                    snapshot = dict(snap_declared)
            except spm.StagedPhaseError as exc:
                issues.append({"category": exc.category, "detail": exc.detail})
            if snapshot is None and not issues:
                issues.append({"category": spm.CAT_MISSING_COMMITTED_HISTORY,
                               "detail": "no accepted committed-state snapshot was produced by "
                                         "the hold job (%s absent)"
                                         % COMMITTED_SNAPSHOT_FILENAME})
            if snapshot is not None and not issues:
                # the gate itself refuses an unusable snapshot identity: a frozen-UEL
                # hold cannot produce the committed-state state the RC-03 identity
                # requires (ORCH47-A6-05), and compatibility is never inferred.
                issues.extend(spm.validate_restart_snapshot(
                    snapshot,
                    hold_uel_sha256=hold_uel_sha,
                    expected_record_count=cfg.get("expected_record_count",
                                                  spm.REGISTERED_COMMITTED_RECORD_COUNT),
                    expected_step=hold_record.get("hold_terminal_step",
                                                  hold_record.get("terminal_step")),
                    expected_increment=hold_record.get("hold_terminal_increment",
                                                       hold_record.get("terminal_increment")),
                    restart_compatibility=cfg.get("restart_compatibility"),
                    allow_offline_fixture=bool(cfg.get("allow_offline_fixture")),
                    expected_snapshot_sha256=cfg.get("expected_snapshot_sha256"),
                    expected_hold_receipt_manifest_sha256=cfg.get(
                        "expected_hold_receipt_manifest_sha256")))
        forward_sha = file_sha256(forward_deck_path) if forward_deck_path and os.path.isfile(
            forward_deck_path) else None
        gate_ok = not issues
        receipt = spm.build_hold_acceptance_receipt(
            campaign_id=self.env["campaign_id"], cycle=cycle,
            hold_stage=spm.STAGE_HOLD_SOLVE,
            hold_pbs_job_id=hold_pbs_job_id,
            hold_manifest_sha256=file_sha256(hold_manifest_path),
            hold_input_sha256=hold_input_sha256,
            hold_uel_sha256=hold_uel_sha or "",
            hold_evidence_sha256=str(hold_record.get("hold_evidence_sha256", "")).upper(),
            hold_donor_state_sha256=str(hold_record.get("hold_donor_state_sha256", "")).upper(),
            hold_receiver_state_sha256=str(
                hold_record.get("hold_receiver_state_sha256", "")).upper(),
            hold_terminal_step=hold_record.get("hold_terminal_step",
                                               hold_record.get("terminal_step")),
            hold_terminal_increment=hold_record.get("hold_terminal_increment",
                                                    hold_record.get("terminal_increment")),
            forward_input_sha256=forward_sha or "",
            gate_status="PASS" if gate_ok else "FAIL",
            gate_issues=issues,
            restart_snapshot=snapshot,
            evidence_class=cfg.get("evidence_class", spm.EVIDENCE_CLASS_OFFLINE_FIXTURE),
            boundary_labels=self.boundary_labels,
            restart_compatibility=cfg.get("restart_compatibility"),
            issued_at_utc=issued_at_utc,
            hold_terminal_time=hold_record.get("hold_terminal_time"),
            extra={
                "open_release_preconditions": list(STAGED_OPEN_RELEASE_PRECONDITIONS),
                "rc03_mode_descriptor_sha256": mode_descriptor_sha,
                "rc03_mode_descriptor": (mode_descriptor_info if mode_descriptor_info else None),
                "snapshot_contract_version": spm.SNAPSHOT_VERSION,
                "hold_expected_job_name": (cfg.get("expected_hold_job_name")
                                           or stage_predecessor_job_name(
                                               self.env["campaign_id"], cycle)),
                "physical_release_authorized": PHYSICAL_RELEASE_AUTHORIZED,
            },
        )
        receipt_path = os.path.join(workdir, "HOLD_ACCEPTANCE_RECEIPT_C%02d.json" % int(cycle))
        _write_json_atomic(receipt_path, receipt)
        out = {"ok": gate_ok, "receipt": receipt, "receipt_path": receipt_path,
               "receipt_sha256": receipt["receipt_sha256"], "issues": issues}
        if not gate_ok:
            if machine.state[spm.STAGE_HOLD_GATE] == spm.STAGE_STATE_NOT_STARTED:
                machine.transition(spm.STAGE_HOLD_GATE, spm.STAGE_STATE_REFUSED,
                                   {"issues": issues[:3]})
            return out
        if machine.state[spm.STAGE_HOLD_SOLVE] == spm.STAGE_STATE_COMPLETED:
            machine.transition(spm.STAGE_HOLD_SOLVE, spm.STAGE_STATE_ACCEPTED,
                               {"gate_receipt": receipt["receipt_sha256"]})
        try:
            machine.accept_hold_receipt(receipt)
        except spm.StagedPhaseError as exc:
            return {"ok": False, "receipt": receipt, "receipt_path": receipt_path,
                    "issues": [{"category": exc.category, "detail": exc.detail}]}
        return out

    # ---- forward authorization / preparation -----------------------------
    def authorize_forward_stage(self, cycle, stage, receipt=None, forward_deck_path=None,
                                cfg=None):
        """Authorize ONE forward-restart stage from the accepted hold receipt."""
        cfg = self._staged_cfg(cfg)
        machine = self._machine(cycle)
        receipt = receipt or machine.hold_acceptance_receipt
        issues = []
        if receipt is None:
            return {"ok": False, "issues": [{"category": spm.CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
                                             "detail": "no hold-acceptance receipt bound to "
                                                       "this cycle"}]}
        if forward_deck_path is None or not os.path.isfile(forward_deck_path):
            return {"ok": False, "issues": [{"category": spm.CAT_INVALID_RESTART_INCREMENT,
                                             "detail": "forward-restart input missing"}]}
        parsed = parse_forward_restart_deck(forward_deck_path)
        if parsed["restart_read_step"] is None or parsed["inc_max"] is None:
            return {"ok": False, "issues": [{"category": spm.CAT_INVALID_RESTART_INCREMENT,
                                             "detail": "forward-restart input has no unique "
                                                       "*RESTART, READ, STEP=n or INC=n"}]}
        if stage not in (spm.STAGE_FORWARD_DC, spm.STAGE_FORWARD_SOLVE):
            return {"ok": False, "issues": [{"category": spm.CAT_UNREGISTERED_STAGE,
                                             "detail": "%r is not a forward stage" % (stage,)}]}
        expected_hold_uel = spm.uel_identity_for_stage(
            spm.STAGE_HOLD_SOLVE, self.staged_configuration)[0]
        # --- RC-03 v3 RESTART mode descriptor for this forward stage --------
        desc_cfg = dict(cfg)
        desc_cfg.setdefault("campaign_id", self.env["campaign_id"])
        try:
            desc_info = self._ensure_stage_mode_descriptor(
                cycle, stage, desc_cfg, self.staged_configuration)
        except spm.StagedPhaseError as exc:
            return {"ok": False, "issues": [{"category": exc.category,
                                             "detail": exc.detail}]}
        except ManifestValidationError as exc:
            return {"ok": False, "issues": [{
                "category": spm.CAT_MODE_DESCRIPTOR_MALFORMED, "detail": str(exc)}]}
        if desc_info is None:
            return {"ok": False, "issues": [{
                "category": spm.CAT_MODE_DESCRIPTOR_MISSING,
                "detail": "forward stage %s requires cb_exec_mode_v2.txt" % stage}]}
        issues.extend(spm.validate_hold_acceptance_receipt(
            receipt,
            campaign_id=self.env["campaign_id"], cycle=cycle,
            hold_pbs_job_id=cfg.get("expected_hold_pbs_job_id"),
            forward_input_sha256=parsed["deck_sha256"],
            max_age_s=cfg.get("hold_receipt_max_age_s", spm.DEFAULT_HOLD_RECEIPT_MAX_AGE_S),
            now_utc=cfg.get("now_utc"),
            superseded_receipt_sha256s=cfg.get("superseded_receipt_sha256s", ()),
            expected_record_count=cfg.get("expected_record_count",
                                          spm.REGISTERED_COMMITTED_RECORD_COUNT),
            allow_offline_fixture=bool(cfg.get("allow_offline_fixture")),
            expected_hold_uel_sha256=expected_hold_uel,
            expected_snapshot_sha256=cfg.get("expected_snapshot_sha256"),
            expected_hold_receipt_manifest_sha256=cfg.get(
                "expected_hold_receipt_manifest_sha256")))
        issues.extend(spm.validate_restart_increment(
            receipt.get("hold_terminal_step"), receipt.get("hold_terminal_increment"),
            parsed["restart_read_step"], forward_step_inc_max=parsed["inc_max"],
            snapshot_step=(receipt.get("restart_snapshot") or {}).get("step"),
            snapshot_increment=(receipt.get("restart_snapshot") or {}).get("increment"),
            observed_first_forward_increment=cfg.get("observed_first_forward_increment")))
        key = (int(cycle), stage)
        if key in self.forward_authorizations:
            issues.append({"category": spm.CAT_DUPLICATE_EXECUTION_ATTEMPT,
                           "detail": "stage %s was already authorized for cycle %d"
                                     % (stage, int(cycle))})
        if issues:
            return {"ok": False, "issues": issues}
        auth = spm.build_forward_authorization(
            receipt, stage, parsed["deck_sha256"], parsed["inc_max"],
            parsed["restart_read_step"],
            evidence_class=cfg.get("evidence_class", spm.EVIDENCE_CLASS_OFFLINE_FIXTURE),
            boundary_labels=self.boundary_labels,
            extra={"open_release_preconditions": list(STAGED_OPEN_RELEASE_PRECONDITIONS),
                   "physical_release_authorized": PHYSICAL_RELEASE_AUTHORIZED,
                   "rc03_exec_mode_contract": 2,
                   "mode_descriptor_mode": desc_info["mode"],
                   "mode_descriptor_job": desc_info["job"],
                   "mode_descriptor_pred": desc_info["pred"]},
            mode_descriptor_sha256=desc_info["sha256"])
        auth_issues = spm.validate_forward_authorization(
            auth, stage, forward_input_sha256=parsed["deck_sha256"],
            forward_uel_sha256=spm.EXPERIMENTAL_RESTART_UEL_SHA256, receipt=receipt,
            restart_read_step=parsed["restart_read_step"],
            forward_step_inc_max=parsed["inc_max"],
            allow_offline_fixture=bool(cfg.get("allow_offline_fixture")),
            expected_record_count=cfg.get("expected_record_count",
                                          spm.REGISTERED_COMMITTED_RECORD_COUNT),
            expected_hold_uel_sha256=expected_hold_uel,
            expected_mode_descriptor_sha256=desc_info["sha256"],
            expected_snapshot_sha256=cfg.get("expected_snapshot_sha256"),
            expected_hold_receipt_manifest_sha256=cfg.get(
                "expected_hold_receipt_manifest_sha256"))
        if auth_issues:
            return {"ok": False, "issues": auth_issues}
        self.forward_authorizations[key] = auth["authorization_sha256"]
        path = os.path.join(self._staged_workdir(cycle),
                            "FORWARD_AUTHORIZATION_%s_C%02d.json" % (stage, int(cycle)))
        _write_json_atomic(path, auth)
        return {"ok": True, "authorization": auth, "authorization_path": path,
                "mode_descriptor": desc_info,
                "mode_descriptor_sha256": desc_info["sha256"],
                "authorization_sha256": auth["authorization_sha256"]}

    def prepare_forward_stage(self, cycle, stage, authorization, cfg=None):
        """Prepare ONE authorized forward-restart manifest (experimental UEL)."""
        cfg = self._staged_cfg(cfg)
        refusal = self._operative_refusal()
        if refusal is not None:
            return {"ok": False, "stage": stage,
                    "issues": refusal.get("issues", [])}
        machine = self._machine(cycle)
        if stage not in (spm.STAGE_FORWARD_DC, spm.STAGE_FORWARD_SOLVE):
            return {"ok": False, "issues": [{"category": spm.CAT_UNREGISTERED_STAGE,
                                             "detail": "%r is not a forward stage" % (stage,)}]}
        kind = spm.STAGE_SPEC[stage]["job_kind"]
        slot = spm.STAGE_SPEC[stage]["slot"]
        if not isinstance(authorization, dict) or not authorization:
            return {"ok": False, "stage": stage, "slot": slot,
                    "issues": [{"category": spm.CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
                                "detail": "forward stage %s requires an authenticated "
                                          "authorization derived from an ACCEPTED terminal "
                                          "hold receipt" % stage}]}
        prepared_cfg = dict(cfg)
        if "hold_acceptance_receipt" not in prepared_cfg:
            prepared_cfg["hold_acceptance_receipt"] = machine.hold_acceptance_receipt
        res = self.prepare_phase_slot(
            cycle, {"slot": slot, "kind": kind, "phase": ce.PHASE_FORWARD},
            prepare_config=prepared_cfg, forward_authorization=authorization)
        if not res.get("ok"):
            return {"ok": False, "issues": res.get("issues"),
                    "stage": stage, "slot": slot}
        machine.transition(stage, spm.STAGE_STATE_PREPARED,
                           {"manifest": res["manifest_path"]})
        return res

    # ---- submission / harvest -------------------------------------------
    def submit_staged_stage(self, cycle, stage, manifest_path):
        """Submit ONE staged PBS stage exactly once (fail-closed)."""
        refusal = self._operative_refusal()
        if refusal is not None:
            issues = refusal.get("issues", [])
            cats = ", ".join(sorted({i.get("category", "UNKNOWN")
                                     for i in issues}))
            raise ManifestValidationError(
                "OPERATIVE_IRREVERSIBILITY_DEPENDENCY_UNQUALIFIED: %s"
                % (cats or "shared operative interface unqualified"))
        machine = self._machine(cycle)
        spec = spm.STAGE_SPEC.get(stage)
        if not spec or not spec["launch"]:
            raise spm.StagedPhaseError(spm.CAT_UNREGISTERED_STAGE,
                                       "stage %r is not a PBS launch stage" % (stage,))
        if machine.attempts[stage] >= 1:
            raise spm.StagedPhaseError(
                spm.CAT_DUPLICATE_EXECUTION_ATTEMPT,
                "duplicate execution attempt refused for stage %s (attempts=%d, "
                "state=%s); reconcile the existing job, never resubmit"
                % (stage, machine.attempts[stage], machine.state[stage]))
        if machine.state[stage] != spm.STAGE_STATE_PREPARED:
            raise spm.StagedPhaseError(
                spm.CAT_UNREGISTERED_STAGE,
                "stage %s is %s: only a PREPARED stage may be submitted"
                % (stage, machine.state[stage]))
        if spec["requires_hold_acceptance"] and not machine.forward_authorized_state():
            raise spm.StagedPhaseError(
                spm.CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
                "forward stage %s refused: no ACCEPTED terminal hold receipt" % stage)
        machine.record_attempt(stage)  # duplicate execution attempts refused here
        rec = self.submit(manifest_path, self._stage_key(cycle, stage), spec["job_kind"])
        job_id = spm.validate_submission_receipt(rec, stage=stage)
        machine.transition(stage, spm.STAGE_STATE_SUBMITTED, {"pbs_job_id": job_id})
        machine.pbs_job_ids[stage] = job_id
        return rec

    def harvest_staged_stage(self, cycle, stage, pbs_job_id):
        machine = self._machine(cycle)
        rec = self.harvest(pbs_job_id)
        if machine.state[stage] != spm.STAGE_STATE_SUBMITTED:
            raise spm.StagedPhaseError(spm.CAT_UNREGISTERED_STAGE,
                                       "stage %s is not SUBMITTED" % stage)
        machine.transition(stage, spm.STAGE_STATE_COMPLETED, {"harvest": True})
        return rec

    def _await_stage(self, pbs_job_id):
        rec = self.poll(pbs_job_id)
        if rec.get("job_state") not in ("F", "COMPLETED"):
            raise RuntimeError("STAGED_STAGE_NOT_COMPLETED: %s -> %r"
                               % (pbs_job_id, rec.get("job_state")))
        return rec

    # ---- full staged cycle ----------------------------------------------
    def run_staged_cycle(self, cycle, prepare_config=None):
        """Drive HOLD_DC -> HOLD_SOLVE -> gate -> FWD_DC -> FWD_SOLVE, fail-closed."""
        cfg = dict(self.prepare_config)
        cfg.update(prepare_config or {})
        result = {
            "record": spm.RECORD_STAGED_CYCLE,
            "operation_id": "A5_CASE3_STAGED_BACKEND_INTEGRATION_V6",
            "campaign_id": self.env["campaign_id"],
            "cycle": int(cycle),
            "configuration": self.staged_configuration,
            "ok": False,
            "stages": {},
            "issues": [],
            "boundary_labels": dict(self.boundary_labels),
            "evidence_class": cfg.get("evidence_class", spm.EVIDENCE_CLASS_OFFLINE_FIXTURE),
            "pbs_authorized": 0,
            "pbs_consumed": 0,
            "physical_release_authorized": False,
            "production_uel_replacement_authorized": False,
            "experimental_uel_sha256": EXPERIMENTAL_RESTART_UEL_SHA256,
            "experimental_uel_identity_version": spm.EXPERIMENTAL_IDENTITY_VERSION,
            "superseded_experimental_uel_sha256":
                SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256,
            "mode_descriptor_contract": 2,
            "snapshot_contract_version": spm.SNAPSHOT_VERSION,
            "snapshot_filename": COMMITTED_SNAPSHOT_FILENAME,
            "hold_receipt_manifest_filename": HOLD_RECEIPT_MANIFEST_FILENAME,
        }

        def finish():
            if self.machine is not None:
                result["machine"] = self.machine.to_dict()
            path = os.path.join(self._staged_workdir(cycle),
                                "STAGED_CYCLE_C%02d.json" % int(cycle))
            _write_json_atomic(path, result)
            result["record_path"] = path
            result["record_sha256"] = file_sha256(path)
            return result

        try:
            spm.refuse_combined_architecture(self.env["hold_architecture"])
            machine = self._machine(cycle)
            prep = self.prepare_staged_hold_stages(cycle, cfg)
            if not prep.get("ok"):
                result["issues"] = prep.get("issues") or []
                return finish()
            fwd_deck = prep["forward_deck"]["deck_path"]
            result["forward_deck"] = prep["forward_deck"]
            # --- stage 1/2: hold datacheck + hold solve --------------------
            for stage in (spm.STAGE_HOLD_DC, spm.STAGE_HOLD_SOLVE):
                sres = prep["slots"][stage]
                sub = self.submit_staged_stage(cycle, stage, sres["manifest_path"])
                self._await_stage(sub["pbs_job_id"])
                harv = self.harvest_staged_stage(cycle, stage, sub["pbs_job_id"])
                ok_key = "datacheck_passed" if stage == spm.STAGE_HOLD_DC else "solve_completed"
                rec = self._stage_receipt(cycle, stage,
                                          "PASSED" if harv.get(ok_key) else "FAILED",
                                          manifest_path=sres["manifest_path"],
                                          pbs_job_id=sub["pbs_job_id"])
                self.stage_records[stage] = rec
                result["stages"][stage] = rec
                if not harv.get(ok_key):
                    result["issues"] = [{"category": "MISSING_EXECUTION_EVIDENCE",
                                         "detail": "%s did not pass: %s"
                                                   % (stage, harv.get("reason"))}]
                    machine.transition(stage, spm.STAGE_STATE_REFUSED, {"reason": "failed"})
                    return finish()
                if stage == spm.STAGE_HOLD_SOLVE:
                    result["hold_record"] = {k: v for k, v in harv.items()
                                             if k != "artifact_paths"}
                else:
                    machine.transition(stage, spm.STAGE_STATE_ACCEPTED, {"datacheck": "PASS"})
            # --- stage 3: terminal hold gate -------------------------------
            gate = self.evaluate_terminal_hold_gate(
                cycle, result["hold_record"],
                hold_pbs_job_id=self.machine.pbs_job_ids[spm.STAGE_HOLD_SOLVE],
                hold_manifest_path=prep["slots"][spm.STAGE_HOLD_SOLVE]["manifest_path"],
                hold_input_sha256=prep["slots"][spm.STAGE_HOLD_SOLVE]["input_deck_sha256"],
                forward_deck_path=fwd_deck, cfg=cfg,
                issued_at_utc=cfg.get("gate_issued_at_utc"))
            result["stages"][spm.STAGE_HOLD_GATE] = {
                "receipt_sha256": gate["receipt_sha256"],
                "receipt_path": gate.get("receipt_path"),
                "status": "PASS" if gate["ok"] else "FAIL",
            }
            if not gate["ok"]:
                result["issues"] = gate["issues"]
                result["hold_acceptance_receipt"] = gate["receipt"]
                return finish()
            result["hold_acceptance_receipt_sha256"] = gate["receipt_sha256"]
            # --- stage 4/5: authorized forward restart ---------------------
            for stage, ok_key in ((spm.STAGE_FORWARD_DC, "datacheck_passed"),
                                  (spm.STAGE_FORWARD_SOLVE, "solve_completed")):
                auth = self.authorize_forward_stage(
                    cycle, stage, receipt=gate["receipt"], forward_deck_path=fwd_deck, cfg=cfg)
                if not auth.get("ok"):
                    result["issues"] = auth["issues"]
                    return finish()
                fres = self.prepare_forward_stage(cycle, stage, auth["authorization"], cfg)
                if not fres.get("ok"):
                    result["issues"] = fres.get("issues") or []
                    return finish()
                sub = self.submit_staged_stage(cycle, stage, fres["manifest_path"])
                self._await_stage(sub["pbs_job_id"])
                harv = self.harvest_staged_stage(cycle, stage, sub["pbs_job_id"])
                if cfg.get("require_restore_contract", True):
                    line = str(harv.get("a6_restore_line", ""))
                    restored = ("A6-RESTORE: accepted committed snapshot authenticated" in line)
                    # Agent 6 A6-C07-RC-07: a datacheck may not invoke UEXTERNALDB at
                    # all, so it is never restoration evidence; the forward SOLVE log
                    # is the definitive restoration evidence.
                    not_invoked_ok = (stage == spm.STAGE_FORWARD_DC
                                      and harv.get("uexternaldb_not_invoked_in_datacheck")
                                      is True and harv.get("a6_fatal") is not True)
                    if (not restored and not not_invoked_ok) or harv.get("a6_fatal") is True:
                        result["issues"] = [{
                            "category": spm.CAT_MISSING_COMMITTED_HISTORY,
                            "detail": "forward stage %s produced no authenticated restore "
                                      "contract evidence (A6-RESTORE line absent or "
                                      "A6-FATAL reported)" % stage}]
                        machine.transition(stage, spm.STAGE_STATE_REFUSED,
                                           {"reason": "restore_contract_missing"})
                        return finish()
                    if not_invoked_ok and not restored:
                        hev = self._stage_receipt(cycle, stage, "EVIDENCE_BOUNDARY",
                                                 manifest_path=fres["manifest_path"],
                                                 pbs_job_id=sub["pbs_job_id"])
                        result.setdefault("evidence_boundaries", []).append({
                            "stage": stage,
                            "boundary": "UEXTERNALDB_NOT_INVOKED_IN_DATACHECK",
                            "note": "datacheck receipt is not restoration evidence "
                                    "(A6-C07-RC-07)",
                            "receipt_sha256": hev["receipt_sha256"],
                        })
                rec = self._stage_receipt(cycle, stage,
                                          "PASSED" if harv.get(ok_key) else "FAILED",
                                          manifest_path=fres["manifest_path"],
                                          pbs_job_id=sub["pbs_job_id"],
                                          extra={
                                              "forward_authorization_sha256":
                                                  auth["authorization_sha256"],
                                              "forward_uel_sha256": fres["forward_uel"],
                                              "hold_acceptance_receipt_sha256":
                                                  gate["receipt_sha256"],
                                          })
                self.stage_records[stage] = rec
                result["stages"][stage] = rec
                if not harv.get(ok_key):
                    result["issues"] = [{"category": "SOLVER_DIVERGENCE",
                                         "detail": "%s did not pass: %s"
                                                   % (stage, harv.get("reason"))}]
                    machine.transition(stage, spm.STAGE_STATE_REFUSED, {"reason": "failed"})
                    return finish()
                machine.transition(stage, spm.STAGE_STATE_ACCEPTED, {"stage": "PASS"})
                if stage == spm.STAGE_FORWARD_SOLVE:
                    result["terminal_forward_record"] = {k: v for k, v in harv.items()
                                                         if k != "artifact_paths"}
            result["ok"] = True
            result["staged_cycle_accepted"] = True
            return finish()
        except spm.StagedPhaseError as exc:
            result["issues"] = [{"category": exc.category, "detail": exc.detail}]
            return finish()
        except (RuntimeError, ManifestValidationError, ValueError) as exc:
            text = str(exc)
            cat = spm.CAT_AMBIGUOUS_SUBMISSION_RECEIPT
            if "SUBMISSION_RECEIPT_AMBIGUOUS" in text:
                cat = spm.CAT_AMBIGUOUS_SUBMISSION_RECEIPT
            elif "DUPLICATE" in text:
                cat = spm.CAT_DUPLICATE_EXECUTION_ATTEMPT
            elif "EXPERIMENTAL_RESTART_UEL" in text or "UEL_IDENTITY" in text:
                cat = spm.CAT_MISMATCHED_EXPERIMENTAL_UEL
            elif "FORWARD_DECK" in text:
                cat = spm.CAT_INVALID_RESTART_INCREMENT
            elif "MANIFEST_ARTIFACT" in text or "HASH_MISMATCH" in text or "MANIFEST_" in text:
                cat = "MISSING_EXECUTION_EVIDENCE"
            result["issues"] = [{"category": cat, "detail": text}]
            return finish()


def offline_harvest_verification(rec):
    """Helper: verify a harvested terminal record carries honest boundary labels."""
    return {
        "job_id": rec.get("job_id"),
        "external_boundary_mock": rec.get("external_boundary_mock"),
        "has_hold_evidence": bool(rec.get("hold_evidence_sha256")),
        "has_terminal_identity": bool(rec.get("terminal_inp") and rec.get("terminal_npz")),
    }
