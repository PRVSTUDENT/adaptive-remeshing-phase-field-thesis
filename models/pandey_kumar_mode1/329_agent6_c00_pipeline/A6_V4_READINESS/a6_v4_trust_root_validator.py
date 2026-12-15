#!/usr/bin/env python
"""A6 RC-03 V4 readiness: controller-side trust-root contract + negative tests.

This module is an OFFLINE PROTOTYPE of the controller-side authentication layer
that the V4 qualification package requires.  It is deliberately written in
Python and lives outside scripts/hpc: the qualified controller entrypoint
(scripts/hpc/mode1_execution_gate.py) is READ-ONLY for this operation and
currently contains no adapter that admits the experimental V4 identity, so the
contract is specified and demonstrated here rather than implemented there.

The point of the exercise is exactly the residual declared by the V4 package:
a *fully self-consistent* bundle (descriptor + descriptor digest + attempt
authorisation + authorisation digest + a genuine predecessor snapshot/receipt
pair) satisfies every check the UEL can perform.  This module therefore defines
the checks the UEL CANNOT perform and shows, by executable negative test, that
such a bundle is refused.

Trust-root model
----------------
TRUST ROOT  = the controller's own once-only authorization ledger, whose digest
              is supplied to the validator out-of-band (by the reviewer /
              coordinator), never from the bundle under test.
Everything else (descriptor, digests, snapshot, receipt) is UNTRUSTED INPUT.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, os.pardir))
REPO = os.path.abspath(os.path.join(PKG, os.pardir, os.pardir, os.pardir))

# ----------------------------------------------------------------------------
# Reviewed, pinned identities (recomputed from disk by verify_manifest_v1.py)
# ----------------------------------------------------------------------------
UEL_SHA = "92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F"
UEL_ANCHOR = "05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA"
FROZEN_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
V3_SHA = "735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1"
V1_SHA = "C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D"
SOURCE_DECK_SHA = "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366"
HOLD_DECK_SHA = "64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E"
MESH_INVENTORY_SHA = "A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97"
CAMPAIGN = "C3_C07_HOLD_GATE_QUALIFICATION_V1"
OPERATION = "A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4"
NPHYS = 16335
SCHEMA = "A6CBSTATE_v2"
MARKER_BYTES = 4

STAGE_MANIFEST_SHA = {
    1: "92C1B3596AEBE2711DD43346B8B5CA1E055826EDD65491BEE4D35D70F7D5BB9E",
    2: "FE5788E522486CE1DEAF9DF6A8965B7CA84372C43773838F42F54B510DC4A5E6",
    3: "F4E579F8AB7AD6411E8DE9F52E11A1FE2A53CC3C39D80CBD78F843BD45440A1F",
    4: "C750EF96BACF2B9C7C6800664A577E81288AEED107FC8D38B4B549C48C0F1C3E",
}
STAGE_JOB = {
    1: "c3_c07q_a1_s1_hold_dc",
    2: "c3_c07q_a1_s2_hold_solve",
    3: "c3_c07q_a1_s3_fwd_dc",
    4: "c3_c07q_a1_s4_fwd_solve",
}
# stage -> required PASS predecessor stages (the enforceable dependency graph)
STAGE_REQUIRES = {1: [], 2: [1], 3: [2], 4: [3]}
RESTART_STAGES = (3, 4)

DESC_KEYS = ["magic", "mode", "job", "pred", "nphys", "pred_dir", "campaign",
             "operation", "uel_sha256", "uel_anchor_sha256", "deck_sha256",
             "mesh_sha256", "pred_reservation", "hold_step", "hold_inc",
             "snapshot_sha256", "receipt_sha256", "schema", "marker_bytes",
             "attempt", "auth_sha256", "auth_digest_file"]
AUTH_KEYS = ["auth_id", "attempt", "campaign", "operation", "job", "pred",
             "pred_reservation", "uel_sha256", "uel_anchor_sha256",
             "deck_sha256", "mesh_sha256", "hold_step", "hold_inc",
             "snapshot_sha256", "receipt_sha256", "schema", "mode"]
# fields that must agree between the descriptor and the attempt authorisation
CROSS_FIELDS = ["attempt", "campaign", "operation", "job", "pred",
                "pred_reservation", "uel_sha256", "uel_anchor_sha256",
                "deck_sha256", "mesh_sha256", "hold_step", "hold_inc",
                "snapshot_sha256", "receipt_sha256", "schema", "mode"]

CONTRACT_FILES = ["cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256",
                  "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256"]
PREDECESSOR_FILES = ["cb_committed_state_v2.bin", "cb_hold_receipt_v2.manifest"]
# every field the controller commits to when it issues an attempt authorization
LEDGER_BOUND_FIELDS = ["mode", "job", "pred", "pred_dir", "nphys", "campaign",
                       "operation", "uel_sha256", "uel_anchor_sha256",
                       "deck_sha256", "mesh_sha256", "pred_reservation",
                       "hold_step", "hold_inc", "snapshot_sha256",
                       "receipt_sha256", "schema", "marker_bytes", "attempt",
                       "auth_id"]


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest().upper()


def anchor_of(source_bytes):
    """Recompute the UEL content anchor from the exact V4 source bytes."""
    t = source_bytes.decode("latin-1")
    z = "0" * 32
    old = (UEL_ANCHOR[:32] + "'//\n     1                '" + UEL_ANCHOR[32:])
    new = z + "'//\n     1                '" + z
    if old not in t:
        return None
    return sha_bytes(t.replace(old, new).encode("latin-1"))


# ----------------------------------------------------------------------------
# bundle construction (mirrors the UEL contract, section A6EXECMODE v3)
# ----------------------------------------------------------------------------
def desc_lines(c):
    out = []
    for k in DESC_KEYS:
        v = c[k]
        if k == "magic":
            out.append(v)
        elif k == "auth_sha256":
            out.append("auth_sha256=%s" % (v if v else "0" * 64))
        else:
            out.append("%s=%s" % (k, v))
    return out


def auth_lines(c):
    out = ["A6ATTEMPTAUTH v1"]
    for k in AUTH_KEYS:
        out.append("%s=%s" % (k, c[k]))
    out.append("ENDOFAUTH")
    return out


def make_bundle(stage, attempt, auth_id, pred="NONE", pred_reservation="NONE",
                pred_dir="NONE", hold_step=0, hold_inc=0,
                snapshot_sha="NONE", receipt_sha="NONE",
                uel_sha=UEL_SHA, anchor=UEL_ANCHOR, deck_sha=HOLD_DECK_SHA,
                mesh_sha=MESH_INVENTORY_SHA, campaign=CAMPAIGN,
                operation=OPERATION, schema=SCHEMA, marker_bytes=MARKER_BYTES):
    mode = "RESTART" if stage in RESTART_STAGES else "FRESH"
    c = {
        "magic": "A6EXECMODE v3", "mode": mode, "job": STAGE_JOB[stage],
        "pred": pred, "nphys": NPHYS, "pred_dir": pred_dir,
        "campaign": campaign, "operation": operation,
        "uel_sha256": uel_sha, "uel_anchor_sha256": anchor,
        "deck_sha256": deck_sha, "mesh_sha256": mesh_sha,
        "pred_reservation": pred_reservation, "hold_step": hold_step,
        "hold_inc": hold_inc, "snapshot_sha256": snapshot_sha,
        "receipt_sha256": receipt_sha, "schema": schema,
        "marker_bytes": marker_bytes, "attempt": attempt,
        "auth_id": auth_id, "auth_sha256": None,
        "auth_digest_file": "cb_attempt_auth_v1.sha256",
    }
    ab = ("\n".join(auth_lines(c)) + "\n").encode("ascii")
    adig = sha_bytes(ab)
    c["auth_sha256"] = adig
    db = ("\n".join(desc_lines(c)) + "\n").encode("ascii")
    return {
        "stage": stage,
        "contract": {
            "cb_exec_mode_v3.txt": db,
            "cb_exec_mode_v3.sha256": (sha_bytes(db) + "\n").encode("ascii"),
            "cb_attempt_auth_v1.txt": ab,
            "cb_attempt_auth_v1.sha256": (adig + "\n").encode("ascii"),
        },
        "fields": c,
    }


def rehash_descriptor(bundle):
    """Recompute the descriptor so it stays self-consistent after a mutation."""
    c = bundle["fields"]
    ab = bundle["contract"]["cb_attempt_auth_v1.txt"]
    adig = sha_bytes(ab)
    c["auth_sha256"] = adig
    db = ("\n".join(desc_lines(c)) + "\n").encode("ascii")
    bundle["contract"]["cb_exec_mode_v3.txt"] = db
    bundle["contract"]["cb_exec_mode_v3.sha256"] = (
        sha_bytes(db) + "\n").encode("ascii")
    bundle["contract"]["cb_attempt_auth_v1.sha256"] = (
        adig + "\n").encode("ascii")
    return bundle


def rehash_auth(bundle):
    c = bundle["fields"]
    ab = ("\n".join(auth_lines(c)) + "\n").encode("ascii")
    bundle["contract"]["cb_attempt_auth_v1.txt"] = ab
    return rehash_descriptor(bundle)


# ----------------------------------------------------------------------------
# the controller's once-only authorization ledger (TRUST ROOT)
# ----------------------------------------------------------------------------
class ControllerLedger(object):
    """The controller's own record of what it issued.  Never derived from a
    bundle.  Its digest is handed to the validator out-of-band."""

    def __init__(self):
        self.records = []      # issued authorizations
        self.receipts = []     # recorded stage execution receipts
        self.consumed = set()  # auth_ids already used

    def issue(self, stage, attempt, auth_id, bundle):
        c = bundle["fields"]
        rec = {
            "auth_id": auth_id,
            "stage": stage,
            "attempt": attempt,
            "job": STAGE_JOB[stage],
            "manifest_sha256": STAGE_MANIFEST_SHA[stage],
            "uel_sha256": UEL_SHA,
            "uel_anchor_sha256": UEL_ANCHOR,
            "deck_sha256": HOLD_DECK_SHA,
            "mesh_sha256": MESH_INVENTORY_SHA,
            "campaign": CAMPAIGN,
            "operation": OPERATION,
            "auth_file_sha256": sha_bytes(
                bundle["contract"]["cb_attempt_auth_v1.txt"]),
            "auth_file_bytes": len(
                bundle["contract"]["cb_attempt_auth_v1.txt"]),
            "issued_once": True,
            "pbs_authorized": 0,
            # the complete binding set the controller commits to when it issues
            "bindings": {k: c[k] for k in LEDGER_BOUND_FIELDS},
        }
        self.records.append(rec)
        return rec

    def digest(self):
        payload = json.dumps({"records": self.records,
                              "receipts": self.receipts},
                             sort_keys=True, separators=(",", ":"))
        return sha_bytes(payload.encode("utf-8"))

    def record_stage_receipt(self, stage, decision, receipt_sha256,
                             snapshot_sha256=None, hold_inc=None):
        self.receipts.append({
            "stage": stage, "decision": decision,
            "receipt_sha256": receipt_sha256,
            "snapshot_sha256": snapshot_sha256, "hold_inc": hold_inc,
        })

    def stage_passed(self, stage):
        return any(r["stage"] == stage and r["decision"] == "PASS"
                   for r in self.receipts)

    def receipt_for(self, stage):
        for r in reversed(self.receipts):
            if r["stage"] == stage:
                return r
        return None


# ----------------------------------------------------------------------------
# the validator
# ----------------------------------------------------------------------------
def validate(bundle, ledger, ledger_digest_out_of_band, ledger_claimed_digest,
             predecessor=None, check_ledger_digest=True):
    """Return (ok, [reasons]).  Fail-closed: any single failure refuses."""
    reasons = []
    cf = bundle["contract"]
    c = bundle["fields"]

    # ---- 0. the trust root itself --------------------------------
    if check_ledger_digest:
        live = ledger.digest()
        if ledger_claimed_digest != ledger_digest_out_of_band:
            reasons.append("T0: controller ledger digest does not match the "
                           "out-of-band digest supplied by the reviewer")
        if live != ledger_digest_out_of_band:
            reasons.append("T0: live controller ledger was altered after the "
                           "out-of-band digest was issued")

    # ---- 1. bundle structural self-consistency (the UEL checks) ---
    for f in CONTRACT_FILES:
        if f not in cf:
            reasons.append("T1: missing contract file " + f)
    if reasons:
        return False, reasons
    db = cf["cb_exec_mode_v3.txt"]
    ab = cf["cb_attempt_auth_v1.txt"]
    if cf["cb_exec_mode_v3.sha256"].decode("ascii").strip() != sha_bytes(db):
        reasons.append("T1: descriptor digest file does not match the "
                       "descriptor bytes (UEL code 64)")
    if cf["cb_attempt_auth_v1.sha256"].decode("ascii").strip() != sha_bytes(ab):
        reasons.append("T1: authorisation digest file does not match the "
                       "authorisation bytes (UEL code 68)")
    if ("auth_sha256=" + sha_bytes(ab)) not in db.decode("ascii"):
        reasons.append("T1: descriptor auth_sha256 does not name the "
                       "authorisation bytes (UEL code 69)")
    if not db.decode("ascii").startswith("A6EXECMODE v3\n"):
        reasons.append("T1: descriptor magic is not A6EXECMODE v3")
    if not ab.decode("ascii").startswith("A6ATTEMPTAUTH v1\n") or \
            not ab.decode("ascii").rstrip("\n").endswith("ENDOFAUTH"):
        reasons.append("T1: authorisation magic/sentinel invalid")
    af = [l.split("=", 1) for l in ab.decode("ascii").splitlines()[1:-1]]
    amap = {k: v for k, v in af}
    for k in CROSS_FIELDS:
        dv = None
        for line in db.decode("ascii").splitlines():
            if line.startswith(k + "="):
                dv = line.split("=", 1)[1]
                break
        if dv is None:
            reasons.append("T1: descriptor missing field " + k)
        elif amap.get(k) != dv:
            reasons.append("T1: descriptor/authorisation disagree on " + k +
                           " (UEL code 69)")

    # ---- 2. identity binding (controller-enforced values) ---------
    if c["uel_sha256"] != UEL_SHA:
        reasons.append("T2: descriptor uel_sha256 is not the reviewed V4 "
                       "source identity")
    if c["uel_anchor_sha256"] != UEL_ANCHOR:
        reasons.append("T2: descriptor uel_anchor_sha256 is not the V4 "
                       "content anchor (UEL code 65)")
    if c["uel_sha256"] in (FROZEN_SHA, V3_SHA, V1_SHA):
        reasons.append("T2: frozen/V3/rejected identity substituted")
    if c["campaign"] != CAMPAIGN:
        reasons.append("T2: campaign identity differs")
    if c["operation"] != OPERATION:
        reasons.append("T2: operation identity differs")
    if c["deck_sha256"] != HOLD_DECK_SHA:
        reasons.append("T2: descriptor deck_sha256 is not the exact launched "
                       "hold-only deck bytes " + HOLD_DECK_SHA[:8] + "...")
    if c["mesh_sha256"] != MESH_INVENTORY_SHA:
        reasons.append("T2: descriptor mesh_sha256 is not the canonical C07 "
                       "receiver mesh inventory digest")
    try:
        if int(c["nphys"]) != NPHYS:
            reasons.append("T2: descriptor nphys is not 16335")
        if int(c["marker_bytes"]) != MARKER_BYTES:
            reasons.append("T2: marker_bytes differs from the measured build")
        if int(c["hold_step"]) not in (0, 1):
            reasons.append("T2: hold_step outside {0,1}")
        if int(c["hold_inc"]) < 0:
            reasons.append("T2: hold_inc negative")
    except Exception:
        reasons.append("T2: non-numeric nphys/marker_bytes/hold_step/hold_inc")
    if c["schema"] != SCHEMA:
        reasons.append("T2: schema is not A6CBSTATE_v2 (UEL code 67)")
    if c["job"] != STAGE_JOB[bundle["stage"]]:
        reasons.append("T2: job name does not belong to this stage")
    if c["mode"] != ("RESTART" if bundle["stage"] in RESTART_STAGES
                     else "FRESH"):
        reasons.append("T2: mode contradicts the stage kind")
    if c["auth_digest_file"] != "cb_attempt_auth_v1.sha256":
        reasons.append("T2: auth_digest_file is not the contracted name")

    # ---- 3. controller ledger membership (THE trust root) ---------
    rec = None
    for r in ledger.records:
        if r["auth_id"] == c["auth_id"]:
            rec = r
            break
    if rec is None:
        reasons.append("T3: authorization was never issued by the controller "
                       "(auth_id absent from the ledger)")
    else:
        if rec["auth_file_sha256"] != sha_bytes(ab):
            reasons.append("T3: authorisation bytes differ from the bytes the "
                           "controller issued")
        if rec["stage"] != bundle["stage"]:
            reasons.append("T3: authorization was issued for stage %s, not "
                           "stage %s (copied authorization)"
                           % (rec["stage"], bundle["stage"]))
        if rec["attempt"] != c["attempt"]:
            reasons.append("T3: authorization was issued for attempt %s, not "
                           "%s" % (rec["attempt"], c["attempt"]))
        if rec["manifest_sha256"] != STAGE_MANIFEST_SHA[bundle["stage"]]:
            reasons.append("T3: authorization is not bound to this stage "
                           "manifest sha256")
        if rec["job"] != c["job"]:
            reasons.append("T3: authorization job differs from the descriptor")
        # every field the controller committed to when it issued the
        # authorization must still equal the descriptor value
        for k in LEDGER_BOUND_FIELDS:
            if k in rec.get("bindings", {}) and \
                    str(rec["bindings"][k]) != str(c[k]):
                reasons.append(
                    "T3: descriptor %s=%s differs from the value the "
                    "controller issued (%s)"
                    % (k, c[k], rec["bindings"][k]))
        if c["auth_id"] in ledger.consumed:
            reasons.append("T3: authorization already consumed")

    # ---- 4. stage dependency gate (no premature forward propagation) ---
    for need in STAGE_REQUIRES[bundle["stage"]]:
        if not ledger.stage_passed(need):
            reasons.append("T4: stage %d has no controller-recorded PASS "
                           "receipt; stage %d may not be released"
                           % (need, bundle["stage"]))

    # ---- 5. predecessor evidence binding (restart stages only) ----
    if bundle["stage"] in RESTART_STAGES:
        if c["pred"] in ("NONE", "") or c["pred_reservation"] in ("NONE", ""):
            reasons.append("T5: restart stage without a predecessor job or "
                           "reservation")
        if c["pred_dir"] in ("NONE", ""):
            reasons.append("T5: restart stage without a resolved "
                           "predecessor directory")
        if c["snapshot_sha256"] in ("NONE", "") or \
                c["receipt_sha256"] in ("NONE", ""):
            reasons.append("T5: restart stage without bound snapshot/receipt "
                           "digests")
        if predecessor is None:
            reasons.append("T5: no predecessor pair supplied")
        else:
            if c["snapshot_sha256"] != sha_bytes(predecessor["snapshot"]):
                reasons.append("T5: descriptor snapshot_sha256 does not equal "
                               "the supplied predecessor snapshot bytes "
                               "(UEL code 70)")
            if c["receipt_sha256"] != sha_bytes(predecessor["receipt"]):
                reasons.append("T5: descriptor receipt_sha256 does not equal "
                               "the supplied predecessor receipt bytes "
                               "(UEL code 70)")
            rt = predecessor["receipt"].decode("ascii").splitlines()
            rmap = {}
            for line in rt:
                if "=" in line:
                    k, v = line.split("=", 1)
                    rmap[k.strip()] = v.strip()
            if rmap.get("hold_job") != c["pred"]:
                reasons.append("T5: predecessor receipt hold_job does not "
                               "equal descriptor pred= (UEL code 35)")
            if rmap.get("step") != str(c["hold_step"]) or \
                    rmap.get("inc") != str(c["hold_inc"]):
                reasons.append("T5: predecessor receipt step/inc do not equal "
                               "the descriptor hold_step/hold_inc (UEL code 70)")
            # the predecessor must be the controller-recorded stage-2 output
            p2 = ledger.receipt_for(2)
            if p2 is None or p2["decision"] != "PASS":
                reasons.append("T5: no controller-recorded accepted hold "
                               "publication to bind to")
            elif p2["receipt_sha256"] != sha_bytes(predecessor["receipt"]):
                reasons.append("T5: predecessor receipt is not the receipt the "
                               "controller recorded as the accepted stage-2 "
                               "output (stale receipt)")
            if not reasons and pred_dir_ok(c, predecessor):
                pass
    else:
        if c["pred"] != "NONE" or c["pred_reservation"] != "NONE" or \
                c["snapshot_sha256"] != "NONE" or c["receipt_sha256"] != "NONE":
            reasons.append("T5: a FRESH stage must not carry predecessor "
                           "bindings")
        if int(c["hold_step"]) != 0 or int(c["hold_inc"]) != 0:
            reasons.append("T5: a FRESH stage must declare hold_step=0 "
                           "hold_inc=0")

    return (len(reasons) == 0), reasons


def pred_dir_ok(c, predecessor):
    return c.get("pred_dir") not in (None, "", "NONE")


# ----------------------------------------------------------------------------
# the negative/positive test matrix
# ----------------------------------------------------------------------------
def build_ledger_and_bundles():
    expired = {}
    led = ControllerLedger()
    b1 = make_bundle(1, "A6Q-V4-ATTEMPT-0001", "A6Q-V4-AUTHORIZATION-0001")
    led.issue(1, "A6Q-V4-ATTEMPT-0001", "A6Q-V4-AUTHORIZATION-0001", b1)
    return led, b1


def run_matrix():
    results = {}

    # ---- positive: stage 1 ------------------------------------------
    led, b1 = build_ledger_and_bundles()
    d = led.digest()
    ok, why = validate(b1, led, d, d)
    results["P01_stage1_fresh_accepted"] = {
        "expect": "ACCEPT", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why, "ok": ok is True}

    # ---- negative N01: copied authorization from stage 1 reused in stage 3
    led, b1 = build_ledger_and_bundles()
    pred = make_predecessor_pair()
    led.record_stage_receipt(2, "PASS", sha_bytes(pred["receipt"]),
                             sha_bytes(pred["snapshot"]), 2)
    b3 = make_bundle(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0001",
                     pred="c3_c07q_a1_s2_hold_solve",
                     pred_reservation="A6Q-V4-RESERVATION-0002",
                     pred_dir="/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2",
                     hold_step=1, hold_inc=2,
                     snapshot_sha=sha_bytes(pred["snapshot"]),
                     receipt_sha=sha_bytes(pred["receipt"]))
    d = led.digest()
    ok, why = validate(b3, led, d, d, predecessor=pred)
    results["N01_copied_stage1_authorization_in_stage3"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why, "ok": (not ok) and any("T3:" in r for r in why)}

    # ---- negative N02: stale predecessor receipt (earlier hold job) ---
    led, b1 = build_ledger_and_bundles()
    pred = make_predecessor_pair()
    stale = make_predecessor_pair(hold_job="c3_c07q_a1_s2_hold_solve",
                                  inc=1, nonce="stale")
    b3 = make_bundle(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0003",
                     pred="c3_c07q_a1_s2_hold_solve",
                     pred_reservation="A6Q-V4-RESERVATION-0002",
                     pred_dir="/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2",
                     hold_step=1, hold_inc=2,
                     snapshot_sha=sha_bytes(stale["snapshot"]),
                     receipt_sha=sha_bytes(stale["receipt"]))
    led.issue(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0003", b3)
    led.record_stage_receipt(2, "PASS", sha_bytes(pred["receipt"]),
                             sha_bytes(pred["snapshot"]), 2)
    d = led.digest()
    ok, why = validate(b3, led, d, d, predecessor=stale)
    results["N02_stale_predecessor_receipt"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why,
        "ok": (not ok) and any("stale receipt" in r for r in why)}

    # ---- negative N03: mismatched source hash ------------------------
    led, b1 = build_ledger_and_bundles()
    b1b = make_bundle(1, "A6Q-V4-ATTEMPT-0001", "A6Q-V4-AUTHORIZATION-0001",
                      uel_sha=V3_SHA)
    d = led.digest()
    ok, why = validate(b1b, led, d, d)
    results["N03_mismatched_uel_source_hash_v3_substituted"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why, "ok": (not ok) and any("uel_sha256" in r for r in why)}

    led, b1 = build_ledger_and_bundles()
    b1c = make_bundle(1, "A6Q-V4-ATTEMPT-0001", "A6Q-V4-AUTHORIZATION-0001",
                      anchor="0" * 64)
    d = led.digest()
    ok, why = validate(b1c, led, d, d)
    results["N03b_mismatched_content_anchor"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why, "ok": (not ok) and any("anchor" in r for r in why)}

    # ---- negative N04: incorrect predecessor identity ----------------
    led, b1 = build_ledger_and_bundles()
    pred = make_predecessor_pair()
    led.record_stage_receipt(2, "PASS", sha_bytes(pred["receipt"]),
                             sha_bytes(pred["snapshot"]), 2)
    b3 = make_bundle(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0003",
                     pred="c3_c07q_a1_s2_hold_solve_WRONG",
                     pred_reservation="A6Q-V4-RESERVATION-0002",
                     pred_dir="/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2",
                     hold_step=1, hold_inc=2,
                     snapshot_sha=sha_bytes(pred["snapshot"]),
                     receipt_sha=sha_bytes(pred["receipt"]))
    led.issue(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0003", b3)
    d = led.digest()
    ok, why = validate(b3, led, d, d, predecessor=pred)
    results["N04_wrong_predecessor_job_identity"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why,
        "ok": (not ok) and any("hold_job" in r for r in why)}

    led, b1 = build_ledger_and_bundles()
    pred = make_predecessor_pair()
    led.record_stage_receipt(2, "PASS", sha_bytes(pred["receipt"]),
                             sha_bytes(pred["snapshot"]), 2)
    b3 = make_bundle(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0003",
                     pred="c3_c07q_a1_s2_hold_solve",
                     pred_reservation="A6Q-V4-RESERVATION-9999",
                     pred_dir="/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2",
                     hold_step=1, hold_inc=2,
                     snapshot_sha=sha_bytes(pred["snapshot"]),
                     receipt_sha=sha_bytes(pred["receipt"]))
    led.issue(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0003", b3)
    # the controller actually issued reservation ...-0002; the bundle was then
    # rewritten to claim ...-9999 and fully rehashed (still self-consistent)
    led.records[-1]["bindings"]["pred_reservation"] = \
        "A6Q-V4-RESERVATION-0002"
    d = led.digest()
    ok, why = validate(b3, led, d, d, predecessor=pred)
    results["N04b_wrong_pred_reservation"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why,
        "ok": (not ok) and any("pred_reservation" in r for r in why),
        "note": "refused because the controller records the reservation it "
                "issued; the UEL alone can only see the descriptor/auth "
                "agreement"}

    # ---- negative N05: incomplete publication -----------------------
    led, b1 = build_ledger_and_bundles()
    pred = make_predecessor_pair()
    led.record_stage_receipt(2, "PASS", sha_bytes(pred["receipt"]),
                             sha_bytes(pred["snapshot"]), 2)
    b3 = make_bundle(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0003",
                     pred="c3_c07q_a1_s2_hold_solve",
                     pred_reservation="A6Q-V4-RESERVATION-0002",
                     pred_dir="/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2",
                     hold_step=1, hold_inc=2,
                     snapshot_sha=sha_bytes(pred["snapshot"]),
                     receipt_sha="NONE")
    led.issue(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0003", b3)
    d = led.digest()
    ok, why = validate(b3, led, d, d, predecessor=pred)
    results["N05_incomplete_publication_no_receipt"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why, "ok": (not ok) and any("T5:" in r for r in why)}

    led, b1 = build_ledger_and_bundles()
    pred = make_predecessor_pair()
    torn = {"snapshot": pred["snapshot"],
            "receipt": pred["receipt"].rstrip(b"ENDOFRECEIPT\n")}
    led.record_stage_receipt(2, "PASS", sha_bytes(pred["receipt"]),
                             sha_bytes(pred["snapshot"]), 2)
    b3 = make_bundle(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0003",
                     pred="c3_c07q_a1_s2_hold_solve",
                     pred_reservation="A6Q-V4-RESERVATION-0002",
                     pred_dir="/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2",
                     hold_step=1, hold_inc=2,
                     snapshot_sha=sha_bytes(torn["snapshot"]),
                     receipt_sha=sha_bytes(torn["receipt"]))
    led.issue(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0003", b3)
    d = led.digest()
    ok, why = validate(b3, led, d, d, predecessor=torn)
    results["N05b_torn_predecessor_receipt"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why,
        "ok": (not ok) and any("stale receipt" in r for r in why)}

    # ---- negative N06: internally consistent but UNAUTHORIZED bundle --
    led, b1 = build_ledger_and_bundles()
    forged = make_bundle(1, "A6Q-V4-ATTEMPT-0001", "A6Q-V4-AUTHORIZATION-FORGED")
    # the forged bundle is fully self-consistent: every digest matches
    self_consistent = (
        forged["contract"]["cb_exec_mode_v3.sha256"].decode().strip()
        == sha_bytes(forged["contract"]["cb_exec_mode_v3.txt"])
        and forged["contract"]["cb_attempt_auth_v1.sha256"].decode().strip()
        == sha_bytes(forged["contract"]["cb_attempt_auth_v1.txt"]))
    d = led.digest()
    ok, why = validate(forged, led, d, d)
    results["N06_self_consistent_but_unauthorized_bundle"] = {
        "expect": "REFUSE",
        "observed": "ACCEPT" if ok else "REFUSE",
        "bundle_is_internally_self_consistent": self_consistent,
        "reasons": why,
        "ok": (not ok) and any("never issued" in r for r in why)}

    # ---- negative N07: re-used auth_id with rewritten authorisation bytes ----
    # The controller issued A6Q-V4-AUTHORIZATION-0001 bound to attempt 0001.
    # An attacker copies that auth_id into a bundle for a different attempt and
    # rehashes the whole bundle so every self-digest still matches.  The UEL
    # checks pass; the controller-side ledger comparison must refuse.
    led, b1 = build_ledger_and_bundles()
    forged = make_bundle(1, "A6Q-V4-ATTEMPT-0002", "A6Q-V4-AUTHORIZATION-0001")
    forged_self = (
        forged["contract"]["cb_exec_mode_v3.sha256"].decode().strip()
        == sha_bytes(forged["contract"]["cb_exec_mode_v3.txt"])
        and forged["contract"]["cb_attempt_auth_v1.sha256"].decode().strip()
        == sha_bytes(forged["contract"]["cb_attempt_auth_v1.txt"])
        and ("auth_sha256=" + sha_bytes(
            forged["contract"]["cb_attempt_auth_v1.txt"]))
        in forged["contract"]["cb_exec_mode_v3.txt"].decode())
    d = led.digest()
    ok, why = validate(forged, led, d, d)
    results["N07_ledger_issued_auth_id_with_rewritten_authorisation"] = {
        "expect": "REFUSE",
        "observed": "ACCEPT" if ok else "REFUSE",
        "bundle_is_internally_self_consistent": forged_self,
        "reasons": why,
        "ok": (not ok) and any("differ from the bytes the controller issued"
                               in r for r in why)}

    # ---- negative N08: premature forward propagation ----------------
    led, b1 = build_ledger_and_bundles()
    pred = make_predecessor_pair()
    b3 = make_bundle(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0003",
                     pred="c3_c07q_a1_s2_hold_solve",
                     pred_reservation="A6Q-V4-RESERVATION-0002",
                     pred_dir="/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2",
                     hold_step=1, hold_inc=2,
                     snapshot_sha=sha_bytes(pred["snapshot"]),
                     receipt_sha=sha_bytes(pred["receipt"]))
    led.issue(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0003", b3)
    # note: NO stage-2 PASS receipt recorded
    d = led.digest()
    ok, why = validate(b3, led, d, d, predecessor=pred)
    results["N08_premature_forward_stage_without_hold_pass"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why, "ok": (not ok) and any("T4:" in r for r in why)}

    # ---- negative N09: tampered controller ledger -------------------
    led, b1 = build_ledger_and_bundles()
    d_out_of_band = led.digest()
    b_extra = make_bundle(1, "A6Q-V4-ATTEMPT-0002", "A6Q-V4-AUTHORIZATION-0002")
    led.issue(1, "A6Q-V4-ATTEMPT-0002", "A6Q-V4-AUTHORIZATION-0002", b_extra)
    d_tampered = led.digest()
    ok, why = validate(b_extra, led, d_out_of_band, d_tampered)
    results["N09_tampered_controller_ledger"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why, "ok": (not ok) and any("T0:" in r for r in why)}

    # ---- negative N10: descriptor digest file edited ---------------
    led, b1 = build_ledger_and_bundles()
    b1["contract"]["cb_exec_mode_v3.txt"] += b"pred_dir=SAME\n"
    d = led.digest()
    ok, why = validate(b1, led, d, d)
    results["N10_descriptor_edited_after_digest"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why, "ok": (not ok) and any("descriptor digest file" in r
                                               for r in why)}

    # ---- negative N11: FRESH stage carrying predecessor bindings ----
    led, b1 = build_ledger_and_bundles()
    bad = make_bundle(1, "A6Q-V4-ATTEMPT-0001", "A6Q-V4-AUTHORIZATION-0001",
                      pred="c3_c07q_a1_s2_hold_solve", hold_step=1,
                      hold_inc=2, snapshot_sha="AB" * 32,
                      receipt_sha="CD" * 32)
    d = led.digest()
    ok, why = validate(bad, led, d, d)
    results["N11_fresh_stage_with_predecessor_bindings"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why, "ok": (not ok) and any("FRESH stage must not" in r
                                               for r in why)}

    # ---- negative N12: placeholder mesh identity (AB*32, driver value) ----
    led, b1 = build_ledger_and_bundles()
    bad = make_bundle(1, "A6Q-V4-ATTEMPT-0001", "A6Q-V4-AUTHORIZATION-0001",
                      mesh_sha="AB" * 32)
    d = led.digest()
    ok, why = validate(bad, led, d, d)
    results["N12_placeholder_mesh_identity_AB32"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why, "ok": (not ok) and any("mesh_sha256" in r for r in why)}

    # ---- negative N13: source C07 deck sha instead of the launched deck ----
    led, b1 = build_ledger_and_bundles()
    bad = make_bundle(1, "A6Q-V4-ATTEMPT-0001", "A6Q-V4-AUTHORIZATION-0001",
                      deck_sha=SOURCE_DECK_SHA)
    d = led.digest()
    ok, why = validate(bad, led, d, d)
    results["N13_source_C07_deck_sha_instead_of_launched_hold_deck"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why, "ok": (not ok) and any("deck_sha256" in r for r in why)}

    # ---- negative N14: replayed / already consumed authorization ----
    led, b1 = build_ledger_and_bundles()
    d = led.digest()
    led.consumed.add("A6Q-V4-AUTHORIZATION-0001")
    ok, why = validate(b1, led, d, d)
    results["N14_replayed_consumed_authorization"] = {
        "expect": "REFUSE", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why, "ok": (not ok) and any("already consumed" in r
                                               for r in why)}

    # ---- positive P02: stage 3 accepted with a genuine issued bundle ----
    led, b1 = build_ledger_and_bundles()
    pred = make_predecessor_pair()
    led.record_stage_receipt(2, "PASS", sha_bytes(pred["receipt"]),
                             sha_bytes(pred["snapshot"]), 2)
    b3 = make_bundle(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0003",
                     pred="c3_c07q_a1_s2_hold_solve",
                     pred_reservation="A6Q-V4-RESERVATION-0002",
                     pred_dir="/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2",
                     hold_step=1, hold_inc=2,
                     snapshot_sha=sha_bytes(pred["snapshot"]),
                     receipt_sha=sha_bytes(pred["receipt"]))
    led.issue(3, "A6Q-V4-ATTEMPT-0003", "A6Q-V4-AUTHORIZATION-0003", b3)
    d = led.digest()
    ok, why = validate(b3, led, d, d, predecessor=pred)
    results["P02_stage3_restart_accepted_with_genuine_bundle"] = {
        "expect": "ACCEPT", "observed": "ACCEPT" if ok else "REFUSE",
        "reasons": why, "ok": ok is True}

    return led, results


def make_predecessor_pair(hold_job="c3_c07q_a1_s2_hold_solve", inc=2,
                          nonce="current"):
    """Synthetic predecessor snapshot + receipt obeying the V4 receipt contract.

    Only the receipt text matters for the binding under test; the snapshot is a
    synthetic payload whose exact bytes are hashed.
    """
    snap = (b"A6CBSTATE_v2" + nonce.encode() + b"|" + b"0" * 64)
    lines = [
        "A6HOLD_RECEIPT v2",
        "snapshot=cb_committed_state_v2.bin",
        "hold_job=" + hold_job,
        "nrec=16335",
        "nphys_decl=16335",
        "step=1",
        "inc=%d" % inc,
        "step_time=  1.0000000000000000E+00",
        "total_time=  1.0000000000000000E+00",
        "file_bytes=1440596",
        "marker_bytes=4",
        "digest=1234567890123456789",
        "dir=/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2",
        "snapshot_path=/scratchtemp/pr21vyci/runs/mode1_a6_v4/s2/"
        "cb_committed_state_v2.bin",
        "wrote_at_lop=6",
        "manifest_digest=-123456789012345678",
        "ENDOFRECEIPT",
    ]
    rcpt = ("\n".join(lines) + "\n").encode("ascii")
    return {"snapshot": snap, "receipt": rcpt}


def main():
    led, results = run_matrix()
    n = len(results)
    failed = [k for k, v in results.items() if not v["ok"]]
    doc = {
        "record": "A6_V4_READINESS_NEGATIVE_TEST_MATRIX_V1",
        "operation_id": "A6_RC03_V4_NATIVE_QUALIFICATION_READINESS_CLOSURE_V1",
        "executor_agent": "AGENT_06",
        "scope": "OFFLINE controller-side authentication tests. No Abaqus, "
                 "no PBS, no SSH, no solver, no datacheck, no deployment.",
        "n_cases": n,
        "n_expected_pass": len([k for k in results if k.startswith("P")]),
        "n_expected_refuse": len([k for k in results if k.startswith("N")]),
        "n_failed": len(failed),
        "failed": failed,
        "cases": results,
        "verdict": "PASS" if not failed else "FAIL",
    }
    dest = os.path.join(HERE, "A6_V4_READINESS_NEGATIVE_TEST_MATRIX_V1.json")
    with open(dest, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, indent=1, sort_keys=True)
        f.write("\n")
    print("cases", n, "failed", failed, "verdict", doc["verdict"])
    for k in sorted(results):
        v = results[k]
        print("  %-58s expect=%-7s observed=%-7s %s"
              % (k, v["expect"], v["observed"], "ok" if v["ok"] else "MISMATCH"))
        if not v["ok"]:
            for r in v["reasons"]:
                print("      ", r)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
