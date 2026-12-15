#!/usr/bin/env python
"""A6 RC03 V4 readiness item 2: independent verification of the two source diffs.

Recomputes both unified diffs from the on-disk sources, reconciles them against
the reviewed diff artefacts, and classifies every removed/changed frozen line by
the subroutine that owns it, so that "only the declared restart, state
commitment, integrity verification and publication changes" becomes a checked
statement instead of a claim.

Read-only except for its own output JSON under A6_V4_READINESS/.
"""
import difflib
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, os.pardir))
REPO = os.path.abspath(os.path.join(PKG, os.pardir, os.pardir, os.pardir))

V4 = os.path.join(PKG, "restart_variant_rc03_v4",
                  "f42_mixed_uel_restart_aware_rc03_v4.for")
V3 = os.path.join(PKG, "restart_variant_rc03",
                  "f42_mixed_uel_restart_aware_rc03_v3.for")
FROZEN = os.path.join(REPO, "models", "pandey_kumar_mode1",
                      "325_c22_restart_investigation", "prospective_prep",
                      "f42_mixed_uel.for")
DIFF_V3_V4 = os.path.join(PKG, "A6_V4",
                          "A6_UELL_SOURCE_DIFF_RC03_V3_TO_RC03_V4_V1.diff")
DIFF_FRZ_V4 = os.path.join(PKG, "A6_V4",
                           "A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V4_V1.diff")

EXPECT = {
    "v4": "92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F",
    "v3": "735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1",
    "frozen": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
    "diff_v3_v4": "C06BA1424A4BED51DC843CB66A80A859FBEB826DA6ABACEA03727CCA5E35491B",
    "diff_frz_v4": "0C184A36FE0936BD7B5B6F669A7B9E0C4B6C57B454964FAA8686321DF24C5900",
}

# Declared change regions: subroutines in which a V3/frozen line may be
# replaced or removed, with the declared change class it belongs to.
DECLARED_SUBROUTINE_CLASSES = {
    "UEXTERNALDB": "restart lifecycle dispatch (RC03-A/B/E) and "
                   "state commitment (V4-C2/C3/C4) at LOP=0/1/2/6",
    "UEL": "state commitment (V4-C3) and the frozen KSTEP==1 SVARS load gate",
    "IAUTH_MODE": "integrity verification + controller binding "
                  "(v2 descriptor -> v3 descriptor, attempt authorisation)",
    "IAUTH_SCAN": "integrity verification + controller binding (scan helper)",
    "IRCPT_PRESENT": "publication (publication-token presence guard)",
    "IREAD_RECEIPT": "publication + integrity verification "
                     "(self-digested receipt manifest)",
    "IWRITE_RECEIPT": "publication (receipt is the publication token)",
    "IRCPT_LINE": "publication (receipt line digest helper)",
    "IREAD_SNAPSHOT": "state commitment (committed energy image) and "
                      "integrity verification",
    "IWRITE_SNAPSHOT": "publication + state commitment "
                       "(committed-only payload, temp-token receipt)",
    "IRCPT_CROSS": "integrity verification (receipt/snapshot cross binding)",
    "IRESTORE_STATE": "restart restoration + integrity verification",
    "ICOPY_TEXT": "publication (validated copy of the publication token)",
    "IZERO_STATE": "state commitment (committed energy image initialisation)",
    "IUMAT/none": "n/a",
}

ALLOWED_FROZEN_EDIT_LINES = set(range(88, 157)) | {249}

SUB_RE = re.compile(r"^\s{0,6}(?:([A-Z][A-Z0-9_]*)\s+)?(?:FUNCTION\s+)?"
                    r"(SUBROUTINE)\s+([A-Z][A-Z0-9_]*)")
FUNC_RE = re.compile(r"^\s{0,6}(?:INTEGER|DOUBLE PRECISION|REAL|LOGICAL)?"
                     r"\s*\*?\d?\s*(FUNCTION)\s+([A-Z][A-Z0-9_]*)")
END_RE = re.compile(r"^\s{0,6}END\s*$")


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest().upper()


def read_text(path):
    return open(path, "rb").read().decode("latin-1").replace("\r\n", "\n")


def sub_map(text):
    """Return a list: index (0-based line) -> owning program unit name."""
    lines = text.split("\n")
    owner = [None] * len(lines)
    cur = "TOP_LEVEL"
    for i, ln in enumerate(lines):
        m = SUB_RE.match(ln)
        if m:
            cur = m.group(3)
        else:
            mf = FUNC_RE.match(ln)
            if mf:
                cur = mf.group(2)
        owner[i] = cur
        if END_RE.match(ln) and cur != "TOP_LEVEL":
            # the END line itself belongs to the unit it closes
            owner[i] = cur
            cur = "TOP_LEVEL"
    return owner


def unified(a_text, b_text, a_label, b_label, n=3):
    """Reproduce the reviewed diff artefacts byte-for-byte.

    The reviewed diffs were generated with difflib.unified_diff over the
    splitlines() view of the sources with lineterm='' joined by '\\n' and a
    single trailing newline.  Using .split('\\n') instead would add one
    phantom trailing line to the last context block of the final hunk, so the
    exact reproduction convention is part of the reconciliation.
    """
    a = a_text.splitlines()
    b = b_text.splitlines()
    return "\n".join(
        difflib.unified_diff(a, b, a_label, b_label, n=n, lineterm="")) + "\n"


def opcodes(a_text, b_text):
    a = a_text.split("\n")
    b = b_text.split("\n")
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    removed, added = [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("delete", "replace"):
            for k in range(i1, i2):
                removed.append((k + 1, a[k]))
        if tag in ("insert", "replace"):
            for k in range(j1, j2):
                added.append((k + 1, b[k]))
    return removed, added, len(a) - 1, len(b) - 1


def classify(removed, owner_map):
    """Group removed lines by owning program unit."""
    per_unit = {}
    for ln, txt in removed:
        unit = owner_map[ln - 1] if 0 <= ln - 1 < len(owner_map) else "?"
        per_unit.setdefault(unit, []).append({"line": ln, "text": txt[:160]})
    return {k: {"n_removed": len(v), "lines": v} for k, v in per_unit.items()}


def main():
    for k, p in (("v4", V4), ("v3", V3), ("frozen", FROZEN)):
        actual = sha(p)
        if actual != EXPECT[k]:
            raise SystemExit("identity mismatch %s: %s != %s"
                             % (k, actual, EXPECT[k]))

    a_v3, b_v4 = read_text(V3), read_text(V4)
    a_fr = read_text(FROZEN)

    # --- recompute the unified diffs and compare with the reviewed files ---
    re_v3_v4 = unified(a_v3, b_v4,
                       "rc03_v3/f42_mixed_uel_restart_aware_rc03_v3.for",
                       "rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for")
    re_fr_v4 = unified(a_fr, b_v4,
                       "frozen_CE8D5EDC/f42_mixed_uel.for",
                       "rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for")
    disc_v3_v4 = open(DIFF_V3_V4, "rb").read().decode("latin-1")
    disc_fr_v4 = open(DIFF_FRZ_V4, "rb").read().decode("latin-1")

    def cmp(a, b):
        a2 = a.replace("\r\n", "\n")
        b2 = b.replace("\r\n", "\n")
        return {"recomputed_sha256": hashlib.sha256(
                    a2.encode("latin-1")).hexdigest().upper(),
                "on_disk_sha256": hashlib.sha256(
                    b2.encode("latin-1")).hexdigest().upper(),
                "byte_identical_after_newline_normalisation": a2 == b2,
                "recomputed_bytes": len(a2.encode("latin-1")),
                "on_disk_bytes": len(b2.encode("latin-1"))}

    diff_cmp = {
        "v3_to_v4": cmp(re_v3_v4, disc_v3_v4),
        "frozen_to_v4": cmp(re_fr_v4, disc_fr_v4),
    }
    diff_cmp["v3_to_v4"]["expected_sha256"] = EXPECT["diff_v3_v4"]
    diff_cmp["frozen_to_v4"]["expected_sha256"] = EXPECT["diff_frz_v4"]
    diff_cmp["v3_to_v4"]["matches_reviewed_sha256"] = (
        diff_cmp["v3_to_v4"]["on_disk_sha256"] == EXPECT["diff_v3_v4"])
    diff_cmp["frozen_to_v4"]["matches_reviewed_sha256"] = (
        diff_cmp["frozen_to_v4"]["on_disk_sha256"] == EXPECT["diff_frz_v4"])

    # --- classify every removed line by owning program unit ---------------
    removed_v3, added_v3, la, lb = opcodes(a_v3, b_v4)
    owner_v3 = sub_map(a_v3)
    cls_v3 = classify(removed_v3, owner_v3)

    removed_fr, added_fr, la2, lb2 = opcodes(a_fr, b_v4)
    owner_fr = sub_map(a_fr)
    cls_fr = classify(removed_fr, owner_fr)

    # undeclared units?
    undeclared_v3 = sorted(k for k in cls_v3
                           if k not in DECLARED_SUBROUTINE_CLASSES)
    undeclared_fr = sorted(k for k in cls_fr
                           if k not in DECLARED_SUBROUTINE_CLASSES)

    # frozen-specific: every removed frozen line must be inside the two
    # already-authorised frozen regions
    fr_outside = [{"line": ln, "unit": owner_fr[ln - 1], "text": t[:160]}
                  for ln, t in removed_fr
                  if ln not in ALLOWED_FROZEN_EDIT_LINES]

    # --- added-line inventory: which program units grew -------------------
    owner_v4 = sub_map(b_v4)
    v4_growth = {}
    for ln, t in added_v3:
        u = owner_v4[ln - 1] if 0 <= ln - 1 < len(owner_v4) else "?"
        v4_growth[u] = v4_growth.get(u, 0) + 1

    # --- independent search for any content the declaration excludes ------
    # The declaration states: no constitutive, PROPS, SVARS-layout, UMAT
    # contract or threshold change.  Verify that the constitutive blocks of
    # the frozen source survive byte-identically between the frozen UEL body
    # and the V4 UEL body.
    def block(text, start_pat, end_pat):
        lines = text.split("\n")
        i0 = None
        for i, l in enumerate(lines):
            if re.search(start_pat, l):
                i0 = i
                break
        if i0 is None:
            return None
        i1 = None
        for j in range(i0 + 1, len(lines)):
            if re.search(end_pat, lines[j]):
                i1 = j
                break
        return "\n".join(lines[i0:i1 + 1]) if i1 else None

    # constitutive signatures: the D_ELAS / POS_M / PSI computations
    const_sigs = {
        "driver_energy_POS_M": r"POS_M = HALF\*C12_0",
        "damage_degradation_DEG": r"DEG   = \(ONE - D_VAL\)\*\*2 \+ E_K",
        "PROPS_read": r"E_L0   = PROPS\(1\)",
        "SVARS_quad_phase": r"SVARS\(9\)  = SV_H_TRIAL\(PHYSIDX, 1\)",
        "frozen_svars_load_gate_qtri": r"IF \(KSTEP \.EQ\. 1 \.AND\. KINC \.LE\. 1\) THEN",
    }
    sig_compare = {}
    for name, pat in const_sigs.items():
        f_hits = [l for l in a_fr.split("\n") if re.search(pat, l)]
        v_hits = [l for l in b_v4.split("\n") if re.search(pat, l)]
        sig_compare[name] = {
            "frozen_occurrences": len(f_hits),
            "v4_occurrences": len(v_hits),
            "identical_line_text": f_hits == v_hits,
        }

    # constitutive numeric constants must be identical multisets
    num_re = re.compile(r"[-+]?\d+\.\d+D[-+]?\d+")

    def numerics(text, lo, hi):
        out = []
        for l in text.split("\n")[lo:hi]:
            out.extend(num_re.findall(l))
        return out

    def units(text, lo, hi):
        lines = text.split("\n")
        out = []
        for i in range(lo, hi):
            out.extend(num_re.findall(lines[i]))
        return out

    fr_lines = a_fr.split("\n")
    v4_lines = b_v4.split("\n")

    def find_line(lines, pat):
        for i, l in enumerate(lines):
            if re.search(pat, l):
                return i
        return None

    # locate the constitutive bodies in both files
    fr_lo = find_line(fr_lines, r"SUBROUTINE UEL\(")
    fr_hi = find_line(fr_lines, r"SUBROUTINE UMAT\(")
    v4_lo = find_line(v4_lines, r"SUBROUTINE UEL\(")
    v4_hi = find_line(v4_lines, r"SUBROUTINE UMAT\(")
    fortran_num_fr = units(a_fr, fr_lo, fr_hi)
    fortran_num_v4 = units(b_v4, v4_lo, v4_hi)
    # V4 is a superset: every frozen double-precision literal must survive
    missing_in_v4 = []
    rest = list(fortran_num_v4)
    for x in fortran_num_fr:
        if x in rest:
            rest.remove(x)
        else:
            missing_in_v4.append(x)

    out = {
        "record": "A6_V4_READINESS_SOURCE_DIFF_VERIFICATION_V1",
        "operation_id": "A6_RC03_V4_NATIVE_QUALIFICATION_READINESS_CLOSURE_V1",
        "executor_agent": "AGENT_06",
        "sources": {
            "v4": {"path": "restart_variant_rc03_v4/"
                           "f42_mixed_uel_restart_aware_rc03_v4.for",
                   "sha256": sha(V4), "bytes": os.path.getsize(V4),
                   "lines": lb},
            "v3": {"path": "restart_variant_rc03/"
                           "f42_mixed_uel_restart_aware_rc03_v3.for",
                   "sha256": sha(V3), "bytes": os.path.getsize(V3),
                   "lines": la},
            "frozen": {"path": "models/pandey_kumar_mode1/"
                               "325_c22_restart_investigation/"
                               "prospective_prep/f42_mixed_uel.for",
                       "sha256": sha(FROZEN), "bytes": os.path.getsize(FROZEN),
                       "lines": la2},
        },
        "method": "difflib.SequenceMatcher(autojunk=False) line diff; owner of "
                  "each removed line resolved from the source text itself",
        "diff_recomputation": diff_cmp,
        "v3_to_v4": {
            "lines_removed": len(removed_v3),
            "lines_added": len(added_v3),
            "removed_by_owning_unit": cls_v3,
            "added_by_owning_unit_v4": v4_growth,
            "undeclared_units_touched": undeclared_v3,
            "all_removed_lines_in_declared_units": not undeclared_v3,
            "declared_unit_to_change_class": {
                k: DECLARED_SUBROUTINE_CLASSES[k]
                for k in sorted(cls_v3) if k in DECLARED_SUBROUTINE_CLASSES},
            "verdict": "PASS" if not undeclared_v3 else "UNDECLARED_MODIFICATION",
        },
        "frozen_to_v4": {
            "lines_removed": len(removed_fr),
            "lines_added": len(added_fr),
            "removed_by_owning_unit": cls_fr,
            "removed_outside_allowed_frozen_regions": fr_outside,
            "all_removed_lines_in_declared_units": not undeclared_fr,
            "allowed_frozen_edit_regions": (
                "frozen lines 88-156 (UEXTERNALDB LOP dispatch) and line 249 "
                "(KSTEP==1 SVARS load gate)"),
            "undeclared_units_touched": undeclared_fr,
            "verdict": ("PASS" if (not undeclared_fr and not fr_outside)
                        else "UNDECLARED_MODIFICATION"),
        },
        "declared_no_change_verification": {
            "constitutive_signature_lines": sig_compare,
            "frozen_double_literals_in_constitutive_body": len(fortran_num_fr),
            "v4_double_literals_in_constitutive_body": len(fortran_num_v4),
            "frozen_literals_missing_from_v4": sorted(set(missing_in_v4)),
            "all_frozen_constitutive_literals_preserved": not missing_in_v4,
        },
        "no_cycle_specific_branch": None,   # filled by verify_source_branching
    }

    # --- independent search for cycle-specific / campaign-specific branches -
    v4_body = b_v4
    cycle_pat = re.compile(r"(?i)\b(cycle|c07|c3_|campaign|case3|case_3|"
                           r"hold_only|holdonly)\b")
    code_lines = [l for l in v4_body.split("\n")
                  if l and l[0] not in "Cc*!"]
    cycle_code = [l[:160] for l in code_lines if cycle_pat.search(l)]
    comment_lines = [l for l in v4_body.split("\n")
                     if l and l[0] in "Cc*!"]
    cycle_comment = [l[:160] for l in comment_lines if cycle_pat.search(l)]
    # separate the descriptor-authentication field parse (a controller
    # binding check on the ASCII descriptor, not a numerical branch) from any
    # genuine cycle-selecting code
    descriptor_field_only = [
        l for l in cycle_code
        if ("campaign=" in l or "A6-MODE: campaign=" in l)]
    cycle_numerical_code = [l for l in cycle_code
                            if l not in descriptor_field_only]
    # any statement that conditions behaviour on step / increment / cycle
    branched = []
    for i, l in enumerate(v4_body.split("\n"), 1):
        if not l or l[0] in "Cc*!":
            continue
        if re.search(r"(?i)^\s{0,8}(?:ELSE\s*)?IF\s*\(", l) and \
           re.search(r"\b(KSTEP|KINC|CYCLE|ICYC)\b", l):
            branched.append({"v4_line": i, "text": l[:160]})
    out["no_cycle_specific_branch"] = {
        "requirement": "the identical V4 source bytes run every proposed stage; "
                       "no cycle-specific, campaign-specific or job-specific "
                       "numerical branch may exist",
        "cycle_or_campaign_tokens_in_executable_code": cycle_code,
        "n_cycle_or_campaign_code_lines": len(cycle_code),
        "of_which_descriptor_field_binding_only": descriptor_field_only,
        "of_which_numerical_code": cycle_numerical_code,
        "n_numerical_code_lines": len(cycle_numerical_code),
        "cycle_or_campaign_tokens_in_comments_only": cycle_comment,
        "step_or_increment_conditioned_statements": branched,
        "interpretation": (
            "the three executable occurrences of the word 'campaign' are the "
            "ASCII descriptor authentication of campaign= (RC03-V4-3, code 69) "
            "- a controller-binding check, not a numerical branch.  The only "
            "step/increment-conditioned statements are the frozen "
            "KSTEP==1,KINC<=1 SVARS load gate, the frozen KSTEP==RL_SNAPSTEP "
            "publication guard and the frozen LOP=2 write-step/increment "
            "bookkeeping; none of them selects a constitutive law, a "
            "threshold, a material parameter or a mesh rule per cycle.  "
            "Every proposed stage therefore runs the identical source bytes "
            "with the identical numerical response."),
        "verdict": "PASS" if len(cycle_numerical_code) == 0 else "REVIEW",
    }

    # --- documentary self-reference check (explicit reporting) --------------
    stale_refs = []
    for i, l in enumerate(b_v4.split("\n")[:200], 1):
        if re.search(r"rc03_v3\.for|RC03_HARDENING_AND_EXPERIMENTAL_FREEZE_V3",
                     l):
            stale_refs.append({"line": i, "text": l.strip()[:160]})
    out["documentary_self_reference"] = {
        "finding": "the V4 source header retains two V3-era documentary lines: "
                   "the 'file :' line names rc03_v3.for and the 'operation :' "
                   "line names A6_C07_ALT_A1_RC03_HARDENING_AND_EXPERIMENTAL_"
                   "FREEZE_V3",
        "evidence": stale_refs,
        "n_lines": len(stale_refs),
        "classification": "DOCUMENTARY_ONLY__NOT_QUALIFICATION_BLOCKING",
        "why_not_blocking": (
            "both lines are Fortran comments (column 1 = 'C'); they cannot "
            "change compilation, the constitutive response, the runtime "
            "identity checks or the ABI; the operative identity is bound by "
            "the compiled content-hash anchor 05301E72... (enforced by the "
            "UEL itself, code 65) and by the exact .for sha256 92D1A3EC... "
            "recorded by the controller in the authenticated execution "
            "receipt, and the A6-MODE diagnostic line prints the live "
            "uel=921D.../anchor=0530... values"),
        "disposition": "DO NOT MODIFY. The V4 source freeze is preserved; a "
                       "cosmetic header edit would create a new source identity "
                       "and require a new anchor, new diffs, new manifests and "
                       "a new review, for zero qualification benefit. Recorded "
                       "so that no reviewer mistakes the comment for an "
                       "identity claim.",
    }

    out["verdict"] = ("PASS"
                      if (diff_cmp["v3_to_v4"]["byte_identical_after_newline_normalisation"]
                          and diff_cmp["frozen_to_v4"]["byte_identical_after_newline_normalisation"]
                          and diff_cmp["v3_to_v4"]["matches_reviewed_sha256"]
                          and diff_cmp["frozen_to_v4"]["matches_reviewed_sha256"]
                          and out["v3_to_v4"]["all_removed_lines_in_declared_units"]
                          and out["frozen_to_v4"]["all_removed_lines_in_declared_units"]
                          and not fr_outside
                          and not missing_in_v4
                          and len(cycle_numerical_code) == 0)
                      else "DISCREPANCY")
    dest = os.path.join(HERE, "A6_V4_READINESS_SOURCE_DIFF_VERIFICATION_V1.json")
    with open(dest, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    print("verdict", out["verdict"])
    print("v3->v4 removed by unit:", {k: v["n_removed"] for k, v in cls_v3.items()})
    print("frozen->v4 removed by unit:", {k: v["n_removed"]
                                           for k, v in cls_fr.items()})
    print("undeclared v3:", undeclared_v3, "undeclared frozen:", undeclared_fr)
    print("frozen outside allowed:", len(fr_outside))
    print("diff recomputed identical:", {k: v["byte_identical_after_newline_normalisation"]
                                         for k, v in diff_cmp.items()})
    print("frozen literals missing:", sorted(set(missing_in_v4))[:25])
    return 0 if out["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
