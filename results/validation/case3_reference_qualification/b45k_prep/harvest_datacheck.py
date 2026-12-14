"""Harvest + classify B45K datacheck 1428728 outcome (read-only; run after job finishes)."""
import pathlib, hashlib, json, re, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[4]
RUN = "/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1"
WRAPPER = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
EXPECT = {"PK_C3_B45K_RIKS.inp": "B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9",
          "f42_mixed_uel.for": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"}
def remote(cmd):
    r = subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(WRAPPER),"-RemoteCommand",cmd], capture_output=True, text=True, timeout=180)
    return r.stdout + r.stderr
def sha_bytes(b): return hashlib.sha256(b).hexdigest().upper()

out = {}
q = remote("qstat -xf 1428728.mmaster02")
out["qstat_excerpt"] = [l.strip() for l in q.splitlines() if any(k in l for k in ("job_state","Exit_status","resources_used"))][:8]
out["attempts_ls"] = remote(f"ls -la -- {RUN}/attempts/").splitlines()[:20]
# hash verification of staged executed copies
out["staged_sha256sum"] = remote(f"sha256sum -- {RUN}/PK_C3_B45K_RIKS.inp {RUN}/f42_mixed_uel.for")
# locate attempt dir and classify datacheck files if present
ls = remote(f"ls -la -- {RUN}/attempts/c3b45k_riks_dc_1428728.mmaster02/")
out["attempt_ls"] = ls.splitlines()[:30]
for fname in ["C3_B45K_RIKS_DC.dat", "C3_B45K_RIKS_DC.msg", "C3_B45K_RIKS_DC_stdout.log", "C3_B45K_RIKS_DC_exec_record.json"]:
    p = f"{RUN}/attempts/c3b45k_riks_dc_1428728.mmaster02/{fname}"
    body = remote(f"cat -- {p}")
    hit = [l.strip()[:200] for l in body.splitlines() if re.search(r"DATACHECK COMPLETE|ERROR|WARNING|RIKS|Exit", l)][:12]
    out[fname] = {"matched_lines": hit, "chars": len(body)}
out["verdict_logic"] = "PASS iff datacheck COMPLETE banner present, zero ERROR lines, RIKS Step-2 accepted by input processor, executed hashes == EXPECT."
print(json.dumps(out, indent=1)[:6000])
(ROOT/"results/validation/case3_reference_qualification/b45k_prep/DC_HARVEST_RAW.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print("wrote DC_HARVEST_RAW.json")
