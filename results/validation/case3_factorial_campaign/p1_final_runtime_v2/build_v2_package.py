#!/usr/bin/env python3
"""Build V2 superseding manifest/PBS (FACT34 closure). Zero PBS/SSH.
Preserves B0E0B33F byte-for-byte; writes only final_runtime_v2/ + p1_final_runtime_v2/.
Template hash -> manifest files{}; substituted hash recorded as evidence (never in files{}).
"""
import hashlib, json, pathlib, shutil, subprocess

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
OLD_JOB = REPO / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11/final_runtime"
NEW_JOB = REPO / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11/final_runtime_v2"
V2DIR = REPO / "results/validation/case3_factorial_campaign/p1_final_runtime_v2"
PREP = REPO / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11"
EVID = PREP / "dc_evidence_1428701"

def sha(p): return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest().upper()
def sha_text(s): return hashlib.sha256(s.encode("utf-8")).hexdigest().upper()

def main():
    NEW_JOB.mkdir(parents=True, exist_ok=True)
    old_man = json.loads((OLD_JOB / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json").read_text(encoding="utf-8"))
    man = json.loads(json.dumps(old_man))  # deep copy
    # --- file copies (byte-identical) ---
    for n in ["PK_METHOD_C_CASE3_P1_F11.inp", "f42_mixed_uel.for", "job_notifications.sh", "n2_execution_guard.py"]:
        shutil.copyfile(OLD_JOB / n, NEW_JOB / n)
    shutil.copyfile(PREP / "N2_DATACHECK_RECEIPT_P1_F11.json", NEW_JOB / "N2_DATACHECK_RECEIPT_P1_F11.json")
    shutil.copyfile(EVID / "P1_F11_DC.dat", NEW_JOB / "P1_F11_DC.dat")
    # --- PBS: template -> substituted (manifest hash application is two-pass) ---
    tmpl_text = (V2DIR / "submit_P1_F11_SOLVE_V2_TEMPLATE.pbs").read_text(encoding="utf-8", newline="")
    assert tmpl_text.count("__FINAL_MANIFEST_SHA256__") == 1
    tmpl_sha = sha_text(tmpl_text)
    # pass 1: manifest with template hash, V2 identity fields (hash computed below)
    man["batch_name"] = "M1_C3_P1_F11_SOLVE_FINAL_V2_BATCH"
    man["execution_boundary_classification"] = "BOUNDED_P1_F11_SOLVE_FINAL_V2"
    man["files"]["submit_P1_F11_SOLVE.pbs"] = tmpl_sha.lower()
    man["activation"] = ("V2 immutable P1_F11 SOLVE manifest regenerated under FACT34 zero-PBS correction "
        "P1_F11_FINAL_RUNTIME_STAGING_CLOSURE_V2 (HND-C22R-FACT34-20261214-001 REJECT closure, B01-B05). "
        "Supersedes B0E0B33F (preserved byte-for-byte, never submitted). Bound to genuine PASS datacheck "
        "1428701.mmaster02 (V3 5D83B37B; deck 13750172; UEL CE8D5EDC; receipt 50047BAD). Submission requires "
        "fresh Decision A; do NOT submit under FACT33/FACT34. Once-only; 0 retries; detector OBSERVATION_ONLY.")
    man["review_correlation_id"] = "HND-C22R-FACT34-20261214-001"
    man["supersedes_manifest_sha256"] = "b0e0b33fa7289c105eb46418db51822a6cb42f574c8fd6830e003dfb459433c3"
    man["supersession"] = {
        "reason": "FACT34 B01-B05: B0E0B33F staging/derivation/integration defects. V2 adds PBS-side guard+notifications verification (old PBS sourced before checking), two-branch stage-verify, prerequisite staging, real-entrypoint integration. Deck/UEL/DC/thresholds unchanged.",
        "predecessor_manifest": "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11/final_runtime/P1_F11_SOLVE_AUTHORIZATION_FINAL.json",
        "predecessor_manifest_sha256": "B0E0B33FA7289C105EB46418DB51822A6CB42F574C8FD6830E003DFB459433C3",
        "old_guard_sha256": "C2365186F9B4BC5957778B31AEB92BB5A15760AE2C19DF29603499FAFB6E47BC",
        "final_guard_sha256": "C2365186F9B4BC5957778B31AEB92BB5A15760AE2C19DF29603499FAFB6E47BC",
        "old_pbs_sha256": "79592F4470DEC5980BC30E968E996A7723AA5AE571D95D8A1F17E8C8B7421838",
        "old_pbs_template_sha256": "D5C22412A7B3A246BB308A668A3E219A6F53C368C0C1C36F6CAADC08C0F473D4",
        "v2_pbs_template_sha256": tmpl_sha,
        "preserved_untouched": ["B0E0B33F manifest + 79592F44 PBS (final_runtime/)", "5F0B4429 manifest", "V1/V2/V3 DC authorizations",
                                "prep guard E862C18E", "deck 13750172", "UEL CE8D5EDC", "receipt 50047BAD", "DC 1428701 evidence"],
    }
    man["pbs_manifest_anchor_convention"] = {
        "problem": "mutual hash pinning (manifest pins PBS sha; PBS pins manifest sha) has no fixed point in general",
        "v2_convention": "manifest files{} pins the PBS TEMPLATE sha (placeholder __FINAL_MANIFEST_SHA256__ unsubstituted); staged FINAL PBS carries the V2 manifest sha substituted. Gate validate_manifest passes on template-form jobdir PBS and FAILS on substituted PBS by design; stage-verify Branch S checks template->substituted derivation explicitly (FACT34-B01/B02).",
        "gate_note": "validate_manifest PASS on template-form PBS only; substituted mismatch EXPECTED, never 'fixed' in files{}",
    }
    man["staging_isolation"] = dict(man.get("staging_isolation", {}))
    man["staging_isolation"]["v2_transaction"] = (
        "P1_V2_STAGE_VERIFY.ps1.proposed: B03 prerequisites (V2 manifest, receipt, private DAT) staged first; "
        "Branch T validates non-PBS files{}; Branch S executes template->substituted derivation (exactly one placeholder, "
        "remote derivation assert) then atomically stages substituted PBS. Fused into Invoke-Mode1Execution.ps1 V2 hook "
        "before Submit-Mode1Batch qsub (FACT34-B05); see p1_final_runtime_v2 integration record.")
    # command (unchanged private-root qsub; recompute sha)
    man["runtime_binding"]["producer"] = ("Submit-Mode1Batch.ps1 V2 generic-v2 SOLVE branch gated on "
        "final_runtime_package_v2=true reading predecessor_datacheck (PROPOSED insert in p1_final_runtime_v2/; NOT deployed); "
        "binding to P1_F11_SOLVE_BINDING.json atomically pre-qsub AFTER stage-verify transaction")
    man["staging_prerequisites"] = [
        "Stage byte-identical into PRIVATE root /scratchtemp/pr21vyci/runs/mode1_325_prosp/p1_final_runtime/ via P1_V2_STAGE_VERIFY transaction: V2 manifest, receipt, private P1_F11_DC.dat, all non-PBS files{} (Branch T), template + substituted PBS (Branch S derivation)",
        "DC attempt artifacts READ from shared-root attempts/p1_f11_dc_1428701.mmaster02/ for guard rehash; FINAL writes nothing under shared root",
        "Producer patch deployed (V2 SOLVE binding) AFTER successful stage-verify, immediately before qsub; PBS launch checks guard+notifications hashes before source/execute (FACT34-B04)",
        "Never stage P1 FINAL V2 and C06/Agent1 concurrently into shared root; private-root staging unaffected",
    ]
    # final_runtime_package_v2 marker (new key; superseding manifest)
    man["final_runtime_package"] = False
    man["final_runtime_package_v2"] = True
    # NOTE: the substituted-PBS hash must NOT be stored inside manifest bytes (same
    # mutual-pinning trap as FACT34-B01: manifest sha changes -> substituted changes).
    # It is carried as package evidence (P1_V2_PACKAGE_IDENTITIES.json) and passed to
    # the stage-verify transaction as an authenticated parameter at deployment.
    man.pop("v2_substituted_pbs_sha256", None)
    out_man = NEW_JOB / "P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json"
    out_man.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
    man_sha = sha(out_man)
    sub_text = tmpl_text.replace("__FINAL_MANIFEST_SHA256__", man_sha)
    sub_sha = sha_text(sub_text)
    (NEW_JOB / "submit_P1_F11_SOLVE.pbs").write_text(sub_text, encoding="utf-8", newline="")
    assert sha(NEW_JOB / "submit_P1_F11_SOLVE.pbs") == sub_sha
    assert sha(NEW_JOB / "P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json") == man_sha
    # verify preserved predecessor untouched
    assert sha(OLD_JOB / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json") == "B0E0B33FA7289C105EB46418DB51822A6CB42F574C8FD6830E003DFB459433C3"
    assert sha(OLD_JOB / "submit_P1_F11_SOLVE.pbs") == "79592F4470DEC5980BC30E968E996A7723AA5AE571D95D8A1F17E8C8B7421838"
    # command sha check (manifest command unchanged from FINAL)
    cmd = man["jobs"][0]["command"]
    cmd_sha = hashlib.sha256(cmd.encode("utf-8")).hexdigest().upper()
    rec = {"record": "P1_V2_PACKAGE_BUILD", "v2_manifest_sha256": man_sha,
           "v2_reservation": "RES-M1C3-N2-%s-P1_F11_SOLVE" % man_sha[:12],
           "v2_pbs_template_sha256": tmpl_sha, "v2_pbs_substituted_sha256": sub_sha,
           "command_sha256_recomputed": cmd_sha, "command_sha256_in_manifest": man["jobs"][0]["command_sha256"].upper(),
           "command_sha_matches": cmd_sha == man["jobs"][0]["command_sha256"].upper(),
           "b0e0_preserved_sha256": sha(OLD_JOB / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json"),
           "files": {n: sha(NEW_JOB / n) for n in sorted(p.name for p in NEW_JOB.iterdir() if p.is_file())}}
    (V2DIR / "P1_V2_PACKAGE_IDENTITIES.json").write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(rec, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
