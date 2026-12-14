"""C3-B45K-FIXED-RIKS-PREPARATION-V1 (offline, 0 PBS). Builds isolated RIKS candidate from verified B deck."""
import hashlib, pathlib, json, difflib, shutil
ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = ROOT / "results/validation/case3_reference_qualification/b45k_prep"
OUT.mkdir(parents=True, exist_ok=True)
BASE = ROOT / "models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/job2_adaptive_case3/PK_F1859_J2_C3.inp"
BASE_SHA = "DDDC337F311F90EBD130882D2D1CD9AD4F3F1EDF59C95F3DD25009727ACCC14A"
UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
UEL_SRC = ROOT / "models/pandey_kumar_mode1/290_method_c_case3/f42_mixed_uel.for"

def sha_bytes(b): return hashlib.sha256(b).hexdigest().upper()
def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""): h.update(c)
    return h.hexdigest().upper()

raw = BASE.read_bytes()
assert sha_bytes(raw) == BASE_SHA, "BASE DECK HASH MISMATCH — STOP"
assert sha_file(UEL_SRC) == UEL_SHA, "UEL HASH MISMATCH — STOP"
lf = b"\n" not in raw.replace(b"\r\n", b"")  # pure LF?
lines = raw.decode("utf-8", errors="ignore").splitlines(keepends=True)
# locate Step-2 STATIC (second *STEP block)
step2_idx = None
for i, l in enumerate(lines):
    if l.strip().upper().startswith("*STEP") and "STEP-2" in l.upper():
        step2_idx = i
        break
assert step2_idx is not None
assert lines[step2_idx + 1].strip().upper() == "*STATIC", lines[step2_idx + 1]
assert lines[step2_idx + 2].strip() == "0.002, 1.0, 1.0e-8, 0.002", lines[step2_idx + 2]
# also confirm Step-1 block untouched pattern
step1_idx = next(i for i, l in enumerate(lines) if l.strip().upper().startswith("*STEP") and "STEP-1" in l.upper())
assert lines[step1_idx + 1].strip().upper() == "*STATIC"
assert lines[step1_idx + 2].strip() == "0.02, 1.0, 1.0e-7, 0.02"

nl = "\r\n" if lines[step2_idx + 1].endswith("\r\n") else "\n"
new = list(lines)
new[step2_idx + 1] = "*STATIC, RIKS" + nl
new[step2_idx + 2] = "0.002, 1.0, 1.0E-14, 0.002, 1.0" + nl
# provenance header comment (comment only, prepended)
header = ("** C3-B45K-FIXED-RIKS-PREPARATION-V1 candidate (offline prep, 0 PBS). Base PK_F1859_J2_C3.inp DDDC337F;\n"
          "** Step-2 STATIC->RIKS only (min-inc 1e-8->1e-14 per REF-CORR-06). Step-1/mesh/materials/UEL CE8D5EDC unchanged.\n")
new = [header] + new
cand_bytes = "".join(new).encode("utf-8")
cand = OUT / "PK_C3_B45K_RIKS.inp"
cand.write_bytes(cand_bytes)
# copy frozen UEL verbatim
uel_dst = OUT / "f42_mixed_uel.for"
shutil.copyfile(UEL_SRC, uel_dst)
assert sha_file(uel_dst) == UEL_SHA
# notifications helper: copy from source dir if present
notif_src = BASE.parent / "job_notifications.sh"
if notif_src.exists():
    shutil.copyfile(notif_src, OUT / "job_notifications.sh")

# exact diff (original vs candidate, minus header accounting stated separately)
orig_txt = raw.decode("utf-8", errors="ignore").splitlines(keepends=True)
cand_txt = cand_bytes.decode("utf-8").splitlines(keepends=True)
diff = "".join(difflib.unified_diff(orig_txt, [header] + cand_txt[1:] if False else cand_txt, fromfile="PK_F1859_J2_C3.inp (DDDC337F)", tofile="PK_C3_B45K_RIKS.inp", n=2))
(OUT / "ORIGINAL_TO_CANDIDATE.diff").write_text(diff, encoding="utf-8")

# element count audit: count element definition lines under *ELEMENT blocks
def count_elements(txt_lines):
    n = 0; inel = False
    for l in txt_lines:
        u = l.strip().upper()
        if u.startswith("*ELEMENT"): inel = True; continue
        if inel and u.startswith("*"): inel = False
        if inel and l.strip():
            try: int(l.replace(",", " ").split()[0]); n += 1
            except Exception: pass
    return n
n_base, n_cand = count_elements(orig_txt), count_elements(cand_txt)

manifest = {
  "record": "C3-B45K-FIXED-RIKS-PREPARATION-V1_MANIFEST",
  "operation_id": "C3-B45K-FIXED-RIKS-PREPARATION-V1",
  "status": "PREPARED_NOT_RUN (0 PBS, 0 datachecks, 0 solves) — datacheck requires fresh authenticated Decision A",
  "approved_scope_ref": "HND-C22R-REFQUAL-20261214-001 approved_preparation_scope (OFFLINE_PREPARATION_ONLY)",
  "base_deck": {"path": str(BASE.relative_to(ROOT)), "sha256": BASE_SHA, "bytes": BASE.stat().st_size},
  "candidate_deck": {"path": "results/validation/case3_reference_qualification/b45k_prep/PK_C3_B45K_RIKS.inp",
                     "sha256": sha_file(cand), "bytes": cand.stat().st_size},
  "uel": {"source": str(UEL_SRC.relative_to(ROOT)), "sha256": UEL_SHA, "staged_copy": "b45k_prep/f42_mixed_uel.for",
          "note": "Original 1424426 ran native-interface E5C98B6F; candidate binds frozen production CE8D5EDC per approved scope — declared substitution, Step-1 parity gate in datacheck proposal."},
  "change": {"step1": "UNCHANGED (*STATIC 0.02,1.0,1e-7,0.02; u2=0.05)",
             "step2_old": "*STATIC / 0.002, 1.0, 1.0e-8, 0.002",
             "step2_new": "*STATIC, RIKS / 0.002, 1.0, 1.0E-14, 0.002, 1.0",
             "controls_card": "NONE (per approved scope)",
             "header_comment_only": True,
             "geometry_connectivity_materials_BCs_outputs_UEL": "byte-identical apart from the two Step-2 lines + header"},
  "riks_semantics": {
    "data_line_fields": "initial arc, total arc (LPF target=1.0), min arc, max arc, 5th field per Abaqus 2023 manual (Case-5/RIKS-V1 precedent verbatim: init 0.002 retained from base first increment, max 0.002, min 1e-14)",
    "boundary": "Step-2 *BOUNDARY N_RP 2,2,1.5000 retained as RIKS reference-load bound (arc-length ordering; u2 need NOT be monotonic, LPF need NOT be monotonic — REF-CORR-07). Chronological accepted-increment order preserved.",
    "termination": "INC=20000 retained; arc-length total 1.0; severance assessed post-hoc from accepted (LPF,u2,RF2) path, not assumed."
  },
  "element_audit": {"base_definition_lines": n_base, "candidate_definition_lines": n_cand,
                    "expected_physical_elements": 45009,
                    "note": "Definition-line count includes split/continuation lines; parity base==candidate is the binding check; physical count per F1859 summary = 45,009."},
  "remote_staging": {"run_dir": "/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/",
                     "isolation": "dedicated dir; disjoint from 325 prospective (mode1_325_c22_riks) and 326 factorial-P1 staging"},
  "execution_request": "ONE bounded datacheck only (separate accounting, serial 1 CPU/16GB), via Invoke-Mode1Execution.ps1; solve requires a further separate Decision A after datacheck outcome review.",
  "accounting": {"pbs_consumed_this_preparation": 0, "automatic_retry": False},
  "preservation": {"HOLD_AT_V3": True, "CE8D5EDC": UEL_SHA, "MethodA_F1852": "untouched", "H15": "untouched",
                   "job_1424916": "untouched", "thresholds": "unchanged", "master_goal": "OPEN"}
}
(OUT / "C3_B45K_RIKS_PREP_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print("CANDIDATE", manifest["candidate_deck"]["sha256"], manifest["candidate_deck"]["bytes"])
print("ELEMENTS base/cand", n_base, n_cand)
print("DIFF lines:", diff.count(chr(10)))
