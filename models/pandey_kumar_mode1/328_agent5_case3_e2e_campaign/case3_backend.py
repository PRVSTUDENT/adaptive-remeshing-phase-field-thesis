"""Agent 5 v5: concrete Case 3 backend (prepare / submit / poll / harvest).

Operation: A5_CASE3_AUTHENTIC_STATE_ABI_AND_CONCRETE_BACKEND_V5 (P1), offline.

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
import shutil
import subprocess

import campaign_engine as ce
import state_abi as abi

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

ENTRYPOINT_REL = "scripts/hpc/Invoke-Mode1Execution.ps1"
QUALIFIED_ORCH_REL = "models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py"
QUALIFIED_ORCH_SHA256 = abi.QUALIFIED_TRANSFER_CODE_SHA256
FROZEN_UEL_REL = abi.FROZEN_UEL_REL_PATH
FROZEN_UEL_SHA256 = abi.FROZEN_UEL_SHA256
A6_RESTART_EVIDENCE_REL = abi.A6_EVIDENCE_REL_PATH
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
    if verified.get(job["user_subroutine"]) != FROZEN_UEL_SHA256.lower():
        raise ManifestValidationError("MANIFEST_JOB_UEL_NOT_FROZEN_CE8D5EDC")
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
                        notes=None):
    """Build and write a manifest with exact hash map in ``manifest_dir``.

    Artifacts are copied into the manifest directory first (as the production
    pipeline stages an executed copy) and hashed AFTER copying, so the declared
    hashes are the exact bytes that would be executed (PS1 verification rule).
    """
    os.makedirs(manifest_dir, exist_ok=True)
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
    if files[uel_name] != FROZEN_UEL_SHA256.lower():
        raise ManifestValidationError("STAGED_UEL_NOT_FROZEN_CE8D5EDC: %s" % files[uel_name])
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
        "notes": notes or ("Offline bounded production-equivalent preparation. The "
                           "scheduler and Abaqus subprocess boundaries are mocked; "
                           "no HPC submission is authorized or performed."),
    }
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

    # ---- prepare ----
    def _workdir(self, cycle):
        return os.path.join(self.root, "prepared", "cycle_%02d" % int(cycle))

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

    def prepare_phase_slot(self, cycle, slot_spec, state_transfer=None, prepare_config=None):
        """Prepare ONE phase slot; fail-closed on phase feasibility and validation."""
        cfg = dict(self.prepare_config)
        cfg.update(prepare_config or {})
        phase = slot_spec["phase"]
        kind = slot_spec["kind"]
        slot = slot_spec["slot"]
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
        # Copy the frozen UEL from the verified repo identity.
        manifest = build_slot_manifest(
            manifest_dir,
            batch_name="A5_V5_%s_C%02d_%s" % (self.env["campaign_id"], int(cycle), slot),
            envelope=self.env, job_id=job_id, job_kind=kind, phase=phase, slot=slot,
            cycle=cycle, input_deck_path=hold_deck_path,
            uel_path=state_transfer["uel"]["path"], command=job_command,
            extra_files=[state_transfer["record_path"], init_block_path],
            solve_preconditions=preconditions, remote_run_dir=remote_dir,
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

    def prepare_cycle(self, cycle, donor_bundle=None, prepare_config=None):
        """Prepare the full derived phase plan for one cycle (fail-closed)."""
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


def offline_harvest_verification(rec):
    """Helper: verify a harvested terminal record carries honest boundary labels."""
    return {
        "job_id": rec.get("job_id"),
        "external_boundary_mock": rec.get("external_boundary_mock"),
        "has_hold_evidence": bool(rec.get("hold_evidence_sha256")),
        "has_terminal_identity": bool(rec.get("terminal_inp") and rec.get("terminal_npz")),
    }
