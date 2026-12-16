# -*- coding: utf-8 -*-
"""verify_d3_deliverables.py

Self-check of the D3 deliverable set: hashes, anchors, caller line ranges,
preserved identities and the recorded regression counts are all recomputed
from the files on disk and compared with D3_CORRECTION_RECORD.json.

Usage: python verify_d3_deliverables.py
"""
from __future__ import print_function

import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
REC = json.load(open(os.path.join(HERE, "D3_CORRECTION_RECORD.json"),
                    encoding="utf-8"))
BUILD = json.load(open(os.path.join(HERE, "D3_BUILD_RECORD.json"),
                       encoding="utf-8"))
EV = json.load(open(os.path.join(HERE, "regressions",
                                "D3_REGRESSION_EVIDENCE.json"),
                   encoding="utf-8"))
checks = []


def check(name, cond, detail=""):
    checks.append({"check": name, "ok": bool(cond), "detail": str(detail)})


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()


def anchor(p):
    t = open(p, "rb").read().decode("latin-1")
    m = re.search(r"A6_UEL_ANCHOR = '([0-9A-F]{32})'//\n\s+1\s+'([0-9A-F]{32})'", t)
    d = m.group(1) + m.group(2)
    z = "0" * 32
    chk = t.replace(d[:32] + "'//\n     1                '" + d[32:],
                    z + "'//\n     1                '" + z)
    return hashlib.sha256(chk.encode("latin-1")).hexdigest().upper()


PARENT = os.path.join(REPO, REC["parent_source"]["path"].replace("/", os.sep))
CAND = os.path.join(HERE, os.path.basename(REC["candidate_source"]["path"]))

check("parent_sha", sha(PARENT) == REC["parent_source"]["sha256"], sha(PARENT))
check("candidate_sha", sha(CAND) == REC["candidate_source"]["sha256"], sha(CAND))
check("candidate_sha_matches_build", sha(CAND) == BUILD["candidate_sha256"],
      BUILD["candidate_sha256"])
check("parent_anchor", anchor(PARENT) == REC["anchor"]["parent"], anchor(PARENT))
check("candidate_anchor", anchor(CAND) == REC["anchor"]["candidate"],
      anchor(CAND))

src = open(CAND, "rb").read().decode("latin-1").split("\n")
for c in REC["callers_updated"]:
    lo, hi = [int(x) for x in c["candidate_lines"].split("-")]
    block = "\n".join(src[lo - 1:hi])
    check("caller_block_" + c["caller"][:24],
          "IRCPT_ST = IRCPT_PRESENT(0)" in block, c["candidate_lines"])
check("no_eq1_only", open(CAND, "rb").read().decode("latin-1")
      .count("IRCPT_PRESENT(0) .EQ. 1") == 0)
check("two_three_way_callers",
      open(CAND, "rb").read().decode("latin-1")
      .count("IRCPT_ST = IRCPT_PRESENT(0)") == 2)
check("n_variants_one", REC["candidate_source"]["variants"] == 1)
check("regressions_all_pass",
      EV["n_tests"] == REC["regressions"]["n_tests"]
      and EV["n_passed"] == REC["regressions"]["n_passed"] == EV["n_tests"]
      and EV["n_failed"] == 0, EV["pytest_summary"])
check("retained_suite_pass",
      EV["retained_rc03_v4_suite_on_candidate"]["verdict"] == "PASS")
check("zero_pbs", all(v == 0 for v in REC["zero_pbs"].values()))
check("deployment_not_authorized",
      REC["authorization"]["deployment_authorized"] is False
      and REC["controller_trust_binding_proposal"]["applied"] is False)
frozen = os.path.join(
    REPO, "models", "pandey_kumar_mode1", "325_c22_restart_investigation",
    "prospective_prep", "f42_mixed_uel.for")
check("frozen_production_uel_unchanged",
      sha(frozen) == REC["preserved"]["frozen_production_uel_sha256"],
      sha(frozen))
expv1 = os.path.join(
    REPO, "models", "pandey_kumar_mode1", "329_agent6_c00_pipeline",
    "A6_IRR_EXP_OBSTACLE_V1", "restart_variant_rc03_v4_exp_obstacle_v1",
    "f42_mixed_uel_operative_damage_obstacle_exp_v1.for")
check("exp_v1_parent_unchanged",
      sha(expv1) == REC["preserved"]["exp_v1_parent_sha256"], sha(expv1))

bad = [c for c in checks if not c["ok"]]
out = {"record": "D3_DELIVERABLE_VERIFICATION_V1",
       "n_checks": len(checks), "n_failed": len(bad),
       "verdict": "PASS" if not bad else "FAIL", "checks": checks}
with open(os.path.join(HERE, "D3_DELIVERABLE_VERIFICATION.json"), "w",
          encoding="utf-8", newline="\n") as fh:
    json.dump(out, fh, indent=1, sort_keys=True)
for c in checks:
    print(("OK   " if c["ok"] else "FAIL ") + c["check"] + "  " + c["detail"])
print(out["verdict"], len(checks) - len(bad), "/", len(checks))
sys.exit(0 if not bad else 1)
