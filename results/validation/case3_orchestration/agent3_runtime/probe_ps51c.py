#!/usr/bin/env python3
"""Probe PS 5.1 child-hop quoting, take 3: assemble parent from REAL production line texts.

Reads the exact lines from:
 - P1_V2_STAGE_VERIFY.ps1.proposed (Assert-RemoteHash cmd + derivation cmd), unescaping \" -> `"
 - Submit-Mode1Batch.ps1 production (bindExec + qsub RemoteCommand construction)
and executes them in a parent ps1 whose only substitution is the child script path
(mock boundary) + variable presets. Child mock echoes argv. Then WSL bash -n / exec check.
All scratchpad-only.
"""
import pathlib, subprocess, os, hashlib, re, json

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
SCRATCH = pathlib.Path(os.environ["COMMANDCODE_SCRATCHPAD"])
SCRATCH.mkdir(parents=True, exist_ok=True)

stage = (REPO / "results/validation/case3_factorial_campaign/p1_final_runtime_v2/P1_V2_STAGE_VERIFY.ps1.proposed").read_text(encoding="utf-8")
submit = (REPO / "scripts/hpc/Submit-Mode1Batch.ps1").read_text(encoding="utf-8")

def grab(text, needle):
    for line in text.splitlines():
        if needle in line:
            return line.strip()
    raise RuntimeError("not found: " + needle)

# Real lines (strip leading indent only)
l_hash = grab(stage, "h=hashlib.sha256(open(sys.argv[1]")
# unescape JSON-style \" to PS-native `"
l_hash_ps = l_hash.replace('\\"', '`"')
l_deriv = grab(stage, 'import hashlib,pathlib,sys; t=pathlib.Path')
l_deriv_ps = l_deriv.replace('\\"', '`"')
l_bind = grab(submit, "$bindExec=[Convert]::ToBase64String")
l_qsub_call = grab(submit, "-RemoteCommand $remote")
l_remote = grab(submit, "$remote='qsub -q entry_imfdfkmq '")

child = SCRATCH / "probe_child3.ps1"
child.write_text(
    "[CmdletBinding()] param([Parameter(ParameterSetName='Command')][string]$RemoteCommand,"
    "[Parameter(ParameterSetName='Upload')][string]$UploadFile,[Parameter(ParameterSetName='Upload')][string]$RemotePath,"
    "[string]$HostAlias='tu_freiberg',[string]$ConfigPath='', [int]$TimeoutSeconds=120,"
    "[Parameter(ValueFromRemainingArguments=$true)][string[]]$Rest)\n"
    "$ErrorActionPreference='Stop'\n"
    "$env:PROBE_LAST = $RemoteCommand\n"
    "if ($UploadFile) { Write-Output ('CHILD_UPLOAD ' + $UploadFile + ' -> ' + $RemotePath); exit 0 }\n"
    "[IO.File]::WriteAllText($env:PROBE_ARGV_JSON, ($RemoteCommand | ConvertTo-Json -Compress), [Text.UTF8Encoding]::new($false))\n"
    "Write-Output ('CHILD_RemoteCommand=[' + $RemoteCommand + ']')\n"
    "Write-Output ('CHILD_Rest=[' + ($Rest -join '|') + ']')\n"
    "exit 0\n",
    encoding="utf-8")

parent = SCRATCH / "probe_parent3.ps1"
lines = []
lines.append("$ErrorActionPreference='Stop'")
lines.append(f"$child='{str(child).replace(chr(92),'/')}'")
lines.append("function Invoke-Remote([string]$Cmd) { $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $child -RemoteCommand $Cmd; if ($LASTEXITCODE -ne 0) { throw \"Remote failed: $Cmd :: $out\" }; return $out }")
lines.append("$RemotePath='/scratchtemp/pr21vyci/runs/mode1_x/PK.inp'; $Expected='ABCDEF'")
lines.append(l_hash_ps)
lines.append("Write-Output ('PARENT_hashcmd=['+$cmd+']')")
lines.append("$o1 = Invoke-Remote $cmd; Write-Output ('PARENT_o1=['+($o1 -join '|')+'] LASTEXIT='+$LASTEXITCODE)")
lines.append("$tmplRemote='/scratchtemp/pr21vyci/runs/mode1_x/submit_P1_F11_SOLVE.pbs.template'; $v2ManifestSha='C0FA67C6'; $SubstitutedPbsSha256='1F0C13CA'")
lines.append(l_deriv_ps)
lines.append("Write-Output ('PARENT_deriv=['+$derivCmd+']')")
lines.append("$o3 = Invoke-Remote $derivCmd; Write-Output ('PARENT_o3=['+($o3 -join '|')+'] LASTEXIT='+$LASTEXITCODE)")
lines.append("$run='/scratchtemp/pr21vyci/runs/mode1_x'; $Job='P1_F11_SOLVE'; $bindB64='PAYLOAD64'")
lines.append(l_bind)
lines.append("""$call = "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $bindExec $run/$Job`_BINDING.json $bindB64\"""")
# fix above: rebuild correctly below (the line above intentionally replaced)
lines[-1] = '$call = "python3 -c \'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))\' $bindExec $run/$Job`_BINDING.json $bindB64"'
lines.append("Write-Output ('PARENT_bindcall=['+$call+'] bindExec_len='+$bindExec.Length)")
lines.append("$o2 = Invoke-Remote $call; Write-Output ('PARENT_o2=['+($o2 -join '|')+'] LASTEXIT='+$LASTEXITCODE)")
lines.append(l_remote)
lines.append("Write-Output ('PARENT_remote=['+$remote+']')")
lines.append("$o4 = & powershell -NoProfile -ExecutionPolicy Bypass -File $child -RemoteCommand $remote; Write-Output ('PARENT_o4=['+($o4 -join '|')+'] LASTEXIT='+$LASTEXITCODE)")
parent.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("PARENT_LINES:")
for ln in lines:
    print("  ", ln[:220])
env = dict(os.environ); env["PROBE_ARGV_JSON"] = str(SCRATCH / "probe_argv3.json")
r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(parent)],
                   capture_output=True, text=True, timeout=120, env=env)
print("RC", r.returncode)
print("STDOUT:\n", r.stdout)
print("STDERR:\n", r.stderr[-4000:])
aj = SCRATCH / "probe_argv3.json"
if aj.exists():
    print("LAST_ARGV_JSON:", aj.read_text(encoding="utf-8")[:2000])
print("child_sha", hashlib.sha256(child.read_bytes()).hexdigest().upper())
print("parent_sha", hashlib.sha256(parent.read_bytes()).hexdigest().upper())
print("stage_proposed_sha", hashlib.sha256((REPO / "results/validation/case3_factorial_campaign/p1_final_runtime_v2/P1_V2_STAGE_VERIFY.ps1.proposed").read_bytes()).hexdigest().upper())
print("submit_prod_sha", hashlib.sha256((REPO / "scripts/hpc/Submit-Mode1Batch.ps1").read_bytes()).hexdigest().upper())
