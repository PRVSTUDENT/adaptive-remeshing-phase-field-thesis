#!/usr/bin/env python3
"""Build the iter33 FINAL P1 runtime package (ZERO PBS, deterministic).

Writes ONLY:
  * models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11/final_runtime/
      P1_F11_SOLVE_AUTHORIZATION_FINAL.json   (new FINAL solve manifest)
      submit_P1_F11_SOLVE.pbs                 (final PBS, pinned manifest hash)
  * results/validation/case3_factorial_campaign/p1_final_runtime/
      P1_FINAL_DEPLOYMENT.diff                (exact deployment diffs)
Deterministic: identical inputs -> identical bytes/hashes (no timestamps in
the manifest; timestamps live only in the package record written by the test
harness). Never edits production scripts/hpc, prospective_prep, or any
existing prep_p1_f11 file (V1/V2/V3 + 5F0B4429 manifest untouched).
"""
import difflib, hashlib, json, pathlib

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
PREP = REPO / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11"
JOBDIR = PREP / "final_runtime"
CAMP = REPO / "results/validation/case3_factorial_campaign"
FINAL = CAMP / "p1_final_runtime"
PROP = CAMP / "p1_binding_fix_proposal"

RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_325_prosp/p1_final_runtime"
DECK_SHA = "13750172c8c811d71170b68ab70ef5ec72cc2b3f869f01ee4a6d5eb6d5a60b18"
UEL_SHA = "ce8d5edcd2911dcb018bb15275271f874e7ea62b8fb48cf4a8297469a83acdd6"
NOTIF_SHA = "41a1d403b0356b55efa3bb1e67b4dd678e74664d501d838d9c01952c0c641f11"


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def main():
    guard_sha = sha(FINAL / "n2_execution_guard.py")
    assert guard_sha.upper() == "C2365186F9B4BC5957778B31AEB92BB5A15760AE2C19DF29603499FAFB6E47BC", guard_sha
    assert sha(JOBDIR / "n2_execution_guard.py") == guard_sha
    assert sha(JOBDIR / "PK_METHOD_C_CASE3_P1_F11.inp") == DECK_SHA
    assert sha(JOBDIR / "f42_mixed_uel.for") == UEL_SHA
    assert sha(JOBDIR / "job_notifications.sh") == NOTIF_SHA
    # pinned predecessors (recomputed, never trusted from prior records)
    assert sha(PREP / "n2_execution_guard.py").upper() == "E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21"
    assert sha(PROP / "n2_execution_guard.py").upper() == "3E4F17188B485C0F4B290D05992CAAF2F88CA3D72426B291B388ADBB61EC694F"
    assert sha(PREP / "P1_F11_SOLVE_AUTHORIZATION.json").upper() == "5F0B4429B789B67BC08867D4EF9678FA0114D9A3B159598DAA3CB82E7263EF51"
    assert sha(PREP / "N2_DATACHECK_RECEIPT_P1_F11.json").upper() == "50047BADC5C4740D4E960F30FD82550D0EA0911DB3995FE855EB1184CAAA02D6"
    assert sha(PREP / "P1_F11_DC_AUTHORIZATION_V3.json").upper() == "5D83B37BE6C01C883A425064619E50CD9EF7D8DDFEE578C3718E59A4DA840E14"

    pbs_template = (FINAL / "submit_P1_F11_SOLVE_FINAL.pbs").read_text(encoding="utf-8")
    assert "__FINAL_MANIFEST_SHA256__" in pbs_template
    pbs_placeholder_sha = sha(FINAL / "submit_P1_F11_SOLVE_FINAL.pbs")

    command = ('powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
               '-RemoteCommand "qsub -q entry_imfdfkmq %s/submit_P1_F11_SOLVE.pbs"' % RUN_DIR)
    canonical = " ".join(command.strip().split())
    command_sha = hashlib.sha256(canonical.encode()).hexdigest()

    # --- iterate to the manifest<->PBS fixed point (manifest pins PBS hash;
    #     PBS pins manifest hash). Converges in <=3 passes because each pass
    #     only rewrites fixed-width 64-hex fields. ---
    man = json.loads((PREP / "P1_F11_SOLVE_AUTHORIZATION.json").read_text(encoding="utf-8"))
    man["batch_name"] = "M1_C3_P1_F11_SOLVE_FINAL_BATCH"
    man["execution_boundary_classification"] = "BOUNDED_P1_F11_SOLVE_FINAL"
    man["remote_run_dir"] = RUN_DIR
    man["final_runtime_package"] = True
    man["supersedes_manifest_sha256"] = "5f0b4429b789b67bc08867d4ef9678fa0114d9a3b159598daa3cb82e7263ef51"
    man["supersession"] = {
        "reason": "iter33 FACT33-B01: 5F0B4429 manifest pinned deployed guard E862C18E while deployment replaces it; FINAL regenerates all affected hashes with guard C2365186 (hardened 3E4F1718). Deck 13750172 + UEL CE8D5EDC unchanged.",
        "predecessor_manifest": "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11/P1_F11_SOLVE_AUTHORIZATION.json",
        "predecessor_manifest_sha256": "5F0B4429B789B67BC08867D4EF9678FA0114D9A3B159598DAA3CB82E7263EF51",
        "old_guard_sha256": "E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21",
        "proposal_guard_sha256": "3E4F17188B485C0F4B290D05992CAAF2F88CA3D72426B291B388ADBB61EC694F",
        "final_guard_sha256": "C2365186F9B4BC5957778B31AEB92BB5A15760AE2C19DF29603499FAFB6E47BC",
        "old_pbs_sha256": "093341c8160b7174acce96aa3e1b03aadff83b72d2422015901129f5daddbf89",
        "preserved_untouched": ["P1_F11_DC_AUTHORIZATION*.json (V1/V2/V3)", "P1_F11_SOLVE_AUTHORIZATION.json (5F0B4429)", "prep_p1_f11/n2_execution_guard.py (E862C18E)", "prep_p1_f11/submit_P1_F11_DC.pbs", "prep_p1_f11/submit_P1_F11_SOLVE.pbs (093341C8)", "deck 13750172", "UEL CE8D5EDC", "reconstructed receipt 50047BAD"],
    }
    man["files"] = {
        "PK_METHOD_C_CASE3_P1_F11.inp": DECK_SHA,
        "f42_mixed_uel.for": UEL_SHA,
        "job_notifications.sh": NOTIF_SHA,
        "n2_execution_guard.py": guard_sha,
        # Circularity break (same convention as the deployed 5F0B4429 manifest,
        # whose PBS pinned a manifest hash while the manifest pinned the PBS
        # hash): the FINAL manifest pins the PBS TEMPLATE hash (pre-substitution,
        # placeholder __FINAL_MANIFEST_SHA256__), and the FINAL PBS pins the
        # FINAL manifest hash. The gate verifies files{} against disk at
        # qualification time; the PBS anchor verifies staged manifest bytes at
        # launch time. Both directions are therefore checkable, and the pair
        # (manifest_sha, pbs_template_sha) is recorded in the package record.
        "submit_P1_F11_SOLVE.pbs": pbs_placeholder_sha,
    }
    job = man["jobs"][0]
    job["command"] = command
    job["command_sha256"] = command_sha
    man["runtime_binding"] = {
        "binding_file": "P1_F11_SOLVE_BINDING.json (per-operation unique filename in remote_run_dir /scratchtemp/pr21vyci/runs/mode1_325_prosp/p1_final_runtime; deployed by entrypoint producer)",
        "producer": "Submit-Mode1Batch.ps1 FINAL generic-v2 SOLVE branch gated on final_runtime_package=true reading predecessor_datacheck (PROPOSED Submit-Mode1Batch_FINAL.ps1.proposed; NOT deployed at finalization)",
        "consumer": "submit_P1_F11_SOLVE.pbs (FINAL): (0) authenticated anchor - staged manifest bytes must hash to EXPECTED_SOLVE_MANIFEST_SHA256 pinned in PBS (exit 46 else); expected solve reservation derived from PINNED hash; (1) inline binding asserts; (2) DC receipt pin + guard verify-solve-precondition; (3) guard run-watchdog --mandatory-binding (unconditional pre-launch verification, rc45 fail-closed) before solver. Any failure aborts before Abaqus.",
        "solve_reservation_derivation": "RES-M1C3-N2-<first12 of FINAL solve manifest SHA256 upper>-P1_F11_SOLVE (gate reserve formula)",
        "mandatory_verification": "run-watchdog --mandatory-binding: verification executes even with zero binding arguments; every expected identity + both attempt copies mandatory inside guard (missing -> reject). Not flag-gated optional in PBS: PBS always passes full trusted identity set.",
    }
    man["staging_isolation"] = {
        "remote_run_dir": RUN_DIR,
        "shared_root": "/scratchtemp/pr21vyci/runs/mode1_325_prosp (Agent1/C06 territory; P1 FINAL writes NOTHING there)",
        "policy": [
            "P1-private staging subdir p1_final_runtime/ created on demand (mkdir -p) by entrypoint/PBS; all FINAL inputs, binding, logs, attempts confined there",
            "atomic stage-verify before qsub: executor uploads to staging tmp names, SHA-256-verifies every staged byte against FINAL manifest files{}, renames into place, re-verifies, THEN qsub (see P1_FINAL_STAGE_VERIFY.ps1 pattern in package record)",
            "unique binding filename P1_F11_SOLVE_BINDING.json (never generic M1_MC_C3_SOLVE_BINDING.json); binding deployed atomically by producer immediately before qsub",
            "attempt dirs attempts/p1_f11_solve_<pbsjobid> inside private root (job-id scoped, immutable once created)",
            "preflight generic PASS branch reads RUN-root P1_F11_DC.dat: REQUIRED file staged ONLY inside private root at submission (copy of harvested dat, hash pinned in predecessor block); shared-root RUN P1_F11_DC.dat is never read or written by FINAL",
            "C06/Agent1 write only to shared root + their own attempts; they cannot overwrite private-root bytes except by deliberate same-user path targeting (residual risk)",
        ],
        "preflight_dat_prerequisite": "Stage harvested P1_F11_DC.dat (12358124...) as ${RUN_DIR}/P1_F11_DC.dat inside private root only (hash-verified at stage-verify). Generic preflight PASS branch (preflight L247-L252) then reads the private copy.",
        "dc_artifact_paths_note": "Reconstructed receipt carries shared-root remote execution paths (attempts/p1_f11_dc_1428701.mmaster02/* under mode1_325_prosp). Those DC attempt artifacts are READ-ONLY for FINAL (never written); verify-solve-precondition rehashes them in place. FINAL never writes to the shared root.",
    }
    man["pbs_manifest_anchor_convention"] = {
        "problem": "mutual hash pinning (manifest pins PBS sha; PBS pins manifest sha) has no fixed point in general",
        "final_convention": "manifest files{} pins the PBS TEMPLATE sha (placeholder __FINAL_MANIFEST_SHA256__ unsubstituted); staged FINAL PBS carries the FINAL manifest sha substituted. Gate validate_manifest therefore passes on the template-form jobdir PBS and FAILS on the substituted PBS by design; the package record must state this explicitly and the executor must stage the substituted PBS + template-hash manifest pair (stage-verify checks template->substituted derivation, not naive equality)",
        "gate_note": "validate_manifest PASS on template-form PBS (see test gate section); substituted-PBS candidate-hash mismatch is EXPECTED and must not be 'fixed' by editing files{}",
    }
    man["staging_prerequisites"] = [
        "Stage byte-identical into PRIVATE root %s/: P1_F11_SOLVE_AUTHORIZATION_FINAL.json, N2_DATACHECK_RECEIPT_P1_F11.json, PK_METHOD_C_CASE3_P1_F11.inp, f42_mixed_uel.for, job_notifications.sh, n2_execution_guard.py, submit_P1_F11_SOLVE.pbs (atomic stage-verify: upload tmp -> SHA-256 vs manifest files{} -> rename -> re-verify -> qsub)" % RUN_DIR,
        "Stage harvested P1_F11_DC.dat (12358124CC622A31C478F813B77F091153448D1D1538CC741CED2E6DE6FD1C00) as ${RUN_DIR}/P1_F11_DC.dat inside private root only (generic preflight PASS prerequisite)",
        "DC attempt artifacts READ from shared-root attempts/p1_f11_dc_1428701.mmaster02/ (dat/msg/stdout/exec_record/inp/uel) for guard receipt rehash; FINAL writes nothing under shared root",
        "Producer patch deployed (FINAL generic-v2 SOLVE binding to P1_F11_SOLVE_BINDING.json) OR binding file deployed by qualified equivalent before qsub; FINAL PBS fails closed (rc45/46) if absent/tampered",
        "Never stage P1 FINAL and C06/Agent1 operations concurrently into the shared root; private-root staging is unaffected by shared-root activity",
    ]
    man["submission_authorized"] = False
    man["solve_authorized"] = False
    man["activation"] = ("FINAL immutable P1_F11 SOLVE manifest regenerated under bridge iter33 zero-PBS "
                        "finalization P1_F11_FINAL_RUNTIME_PACKAGE_V1 (HND-C22R-FACT33-20261214-001), resolving "
                        "FACT33-B01 guard-hash conflict (supersedes 5F0B4429; guard C2365186 hardened from "
                        "3E4F1718 proposal). Bound to genuine PASS datacheck 1428701.mmaster02 (V3 manifest "
                        "5D83B37BE6C01C883A425064619E50CD9EF7D8DDFEE578C3718E59A4DA840E14; deck "
                        "13750172C8C811D71170B68AB70EF5EC72CC2B3F869F01EE4A6D5EB6D5A60B18; UEL "
                        "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6; reconstructed "
                        "receipt 50047BAD...). Submission requires fresh Decision A; do NOT submit under "
                        "iter32/iter33. Once-only; 0 retries. detector_mode OBSERVATION_ONLY.")
    man["review_correlation_id"] = "HND-C22R-FACT33-20261214-001"

    manifest_path = JOBDIR / "P1_F11_SOLVE_AUTHORIZATION_FINAL.json"
    pbs_path = JOBDIR / "submit_P1_F11_SOLVE.pbs"
    blob = (json.dumps(man, indent=2) + "\n").encode()
    msha = hashlib.sha256(blob).hexdigest().upper()
    pbs_text = pbs_template.replace("__FINAL_MANIFEST_SHA256__", msha)
    manifest_path.write_bytes(blob)
    pbs_path.write_bytes(pbs_text.encode())
    # verify anchor round-trip: PBS pins the FINAL manifest hash; manifest
    # pins the PBS template hash (circularity break documented above).
    assert hashlib.sha256(manifest_path.read_bytes()).hexdigest().upper() == msha
    assert msha in pbs_path.read_text(encoding="utf-8")
    assert man["files"]["submit_P1_F11_SOLVE.pbs"] == hashlib.sha256(pbs_template.encode()).hexdigest()

    # ---- exact deployment diffs (proposal artifacts; nothing deployed) ----
    def text(p):
        return pathlib.Path(p).read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)

    diffs = []
    diffs.append("# P1 FINAL deployment diffs (iter33 zero-PBS PROPOSAL; NOT deployed)\n")
    diffs.append("# Generated deterministically by build_final_package.py\n\n")
    diffs.append("## 1. n2_execution_guard.py (deployed E862C18E -> proposal 3E4F1718 -> FINAL hardened C2365186)\n")
    diffs.append("# Deployment target: models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11/n2_execution_guard.py\n")
    diffs.append("".join(difflib.unified_diff(text(PROP / "n2_execution_guard.py"), text(FINAL / "n2_execution_guard.py"),
                                              fromfile="a/p1_final_runtime/n2_execution_guard.py (3E4F1718 proposal)",
                                              tofile="b/p1_final_runtime/n2_execution_guard.py (C2365186 FINAL hardened)", n=3)))
    diffs.append("\n## 2. submit_P1_F11_SOLVE.pbs (old 093341C8 -> FINAL; pinned manifest anchor + --mandatory-binding + private RUN_DIR)\n")
    diffs.append("".join(difflib.unified_diff(text(PROP / "submit_P1_F11_SOLVE.pbs"), text(pbs_path),
                                              fromfile="a/submit_P1_F11_SOLVE.pbs (093341C8)", tofile="b/submit_P1_F11_SOLVE.pbs (FINAL)", n=3)))
    diffs.append("\n## 3. Submit-Mode1Batch.ps1 (deployed 90BDB249 -> FINAL producer branch; see Submit-Mode1Batch_FINAL.ps1.proposed)\n")
    diffs.append("".join(difflib.unified_diff(text(REPO / "scripts/hpc/Submit-Mode1Batch.ps1"), text(CAMP / "p1_binding_fix_proposal/Submit-Mode1Batch.ps1"),
                                              fromfile="a/scripts/hpc/Submit-Mode1Batch.ps1 (90BDB249 deployed)", tofile="b/proposal Submit-Mode1Batch.ps1 (EB53DAFD iter32)", n=3)))
    diffs.append("\n# NOTE: FINAL producer differs from iter32 proposal only in (i) gate final_runtime_package=true and\n# (ii) unique binding filename $Job_BINDING.json (P1_F11_SOLVE_BINDING.json). Exact FINAL insert text:\n")
    diffs.append((FINAL / "Submit-Mode1Batch_FINAL.ps1.proposed").read_text(encoding="utf-8"))
    diffs.append("\n## 4. Solve manifest (5F0B4429 -> FINAL %s)\n" % msha)
    diffs.append("".join(difflib.unified_diff(text(PREP / "P1_F11_SOLVE_AUTHORIZATION.json"), text(manifest_path),
                                              fromfile="a/P1_F11_SOLVE_AUTHORIZATION.json (5F0B4429)", tofile="b/P1_F11_SOLVE_AUTHORIZATION_FINAL.json (FINAL)", n=2)))
    (FINAL / "P1_FINAL_DEPLOYMENT.diff").write_text("".join(diffs), encoding="utf-8")
    print(json.dumps({"final_manifest_sha256": msha,
                      "final_manifest_reservation": "RES-M1C3-N2-%s-P1_F11_SOLVE" % msha[:12],
                      "guard_final_sha256": guard_sha.upper(),
                      "pbs_final_sha256": hashlib.sha256(pbs_text.encode()).hexdigest().upper(),
                      "pbs_template_sha256": pbs_placeholder_sha.upper(),
                      "command_sha256": command_sha.upper(),
                      "manifest_path": str(manifest_path),
                      "pbs_path": str(pbs_path),
                      "diff_path": str(FINAL / "P1_FINAL_DEPLOYMENT.diff")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
