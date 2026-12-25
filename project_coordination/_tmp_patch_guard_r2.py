from pathlib import Path

p = Path(".agents/scripts/Invoke-GuardedSsh.ps1")
lines = p.read_text(encoding="utf-8", errors="ignore").splitlines(keepends=True)
if any("isF1859RerunR2DcUpload" in l for l in lines):
    print("already patched")
    raise SystemExit
names_dc = "PK_F1859_J2_C3_RERUN\\.inp|f42_native_miseseri_interface_v1\\.for|job_notifications\\.sh|submit_F1859_J2_C3_RERUN_R2_DC\\.pbs"
names_solve = names_dc.replace("R2_DC\\.pbs", "R2_SOLVE\\.pbs")
ins = [
    "    $isF1859RerunR2DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/f1859_j2c3_rerun_r2_dc/(?:%s)$')\n" % names_dc,
    "    $isF1859RerunR2SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/f1859_j2c3_rerun_r2_solve/(?:%s)$')\n" % names_solve,
]
out = []
done_ins = False
done_use = False
for l in lines:
    if not done_ins and "$isLegacyScratch9 =" in l:
        out.extend(ins)
        done_ins = True
    if not done_use and "$isCase3Band8SolveUpload" in l and " -or " in l:
        l = l.replace("$isCase3Band8SolveUpload", "$isCase3Band8SolveUpload -or $isF1859RerunR2DcUpload -or $isF1859RerunR2SolveUpload", 1)
        done_use = True
    out.append(l)
assert done_ins and done_use, (done_ins, done_use)
p.write_bytes("".join(out).replace("\r\n", "\n").encode("utf-8"))
print("patched")
