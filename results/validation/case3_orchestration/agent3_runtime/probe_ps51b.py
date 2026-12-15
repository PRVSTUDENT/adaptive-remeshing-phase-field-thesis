#!/usr/bin/env python3
"""Probe PS 5.1 child-hop quoting, take 2: parent ps1 written with PowerShell-native "`" escaping.

Copies the EXACT Assert-RemoteHash + bindExec command construction from the deployed
stage-verify (.proposed unescaped) and Submit production lines, runs through a REAL
child powershell -File hop into a mock child that echoes received argv, then feeds the
received string to WSL bash -c to see if it parses. All in scratchpad.
"""
import pathlib, subprocess, os, hashlib, json

SCRATCH = pathlib.Path(os.environ["COMMANDCODE_SCRATCHPAD"])
SCRATCH.mkdir(parents=True, exist_ok=True)
child = SCRATCH / "probe_child2.ps1"
child.write_text(
    "[CmdletBinding()] param([Parameter(ParameterSetName='Command')][string]$RemoteCommand,"
    "[Parameter(ParameterSetName='Upload')][string]$UploadFile,[Parameter(ParameterSetName='Upload')][string]$RemotePath,"
    "[string]$HostAlias='tu_freiberg',[string]$ConfigPath='', [int]$TimeoutSeconds=120,"
    "[Parameter(ValueFromRemainingArguments=$true)][string[]]$Rest)\n"
    "$ErrorActionPreference='Stop'\n"
    "[IO.File]::WriteAllText($env:PROBE_ARGV_JSON, ($RemoteCommand | ConvertTo-Json -Compress), [Text.UTF8Encoding]::new($false))\n"
    "Write-Output ('CHILD_RemoteCommand=[' + $RemoteCommand + ']')\n"
    "Write-Output ('CHILD_Rest=[' + ($Rest -join '|') + ']')\n",
    encoding="utf-8")
parent = SCRATCH / "probe_parent2.ps1"
lines = []
lines.append("$ErrorActionPreference='Stop'")
lines.append(f"$child='{str(child).replace(chr(92),'/')}'")
# EXACT stage-verify Assert-RemoteHash construction (with PS-native `" instead of proposed \")
lines.append("$RemotePath='/scratchtemp/pr21vyci/runs/mode1_x/PK.inp'; $Expected='ABCDEF'")
lines.append(r"$hashcmd = \"python3 -c 'import hashlib,sys; h=hashlib.sha256(open(sys.argv[1],`\"rb`\").read()).hexdigest().upper(); assert h==sys.argv[2], `\"hash mismatch`\"; print(h)' $RemotePath $Expected\"")
lines.append("Write-Output ('PARENT_hashcmd=['+$hashcmd+']')")
lines.append("$out = & powershell -NoProfile -ExecutionPolicy Bypass -File $child -RemoteCommand $hashcmd")
lines.append("Write-Output ('PARENT_out=['+($out -join '|')+']')")
lines.append("Write-Output ('PARENT_LASTEXIT='+$LASTEXITCODE)")
# EXACT Submit bindExec + call construction (double-quoted literal already PS-native in prod)
lines.append(r"$bindExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(\"import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)\"))")
lines.append(r"$bindB64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes('{\"a\":1}'))")
lines.append(r"""$cmd2=\"python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $bindExec /scratchtemp/pr21vyci/runs/mode1_x/P1_F11_SOLVE_BINDING.json $bindB64\"""")
lines.append("Write-Output ('PARENT_cmd2=['+$cmd2+']')")
lines.append("$out2 = & powershell -NoProfile -ExecutionPolicy Bypass -File $child -RemoteCommand $cmd2")
lines.append("Write-Output ('PARENT_out2=['+($out2 -join '|')+']')")
lines.append("Write-Output ('PARENT_LASTEXIT2='+$LASTEXITCODE)")
# EXACT derivation command construction from stage-verify (.proposed unescaped)
lines.append(r"$tmplRemote='/scratchtemp/pr21vyci/runs/mode1_x/submit_P1_F11_SOLVE.pbs.template'; $v2ManifestSha='C0FA67C6'; $SubstitutedPbsSha256='1F0C13CA'")
lines.append(r"$derivCmd = \"python3 -c 'import hashlib,pathlib,sys; t=pathlib.Path(sys.argv[1]).read_text(encoding=`\"utf-8`\"); n=t.count(`\"__FINAL_MANIFEST_SHA256__`\"); assert n==1, `\"placeholder count %d`\" % n; s=t.replace(`\"__FINAL_MANIFEST_SHA256__`\", sys.argv[2]); assert hashlib.sha256(s.encode(`\"utf-8`\")).hexdigest().upper()==sys.argv[3], `\"PBS derivation mismatch`\"; print(`\"PBS-DERIVATION-OK`\")' $tmplRemote $v2ManifestSha $SubstitutedPbsSha256\"")
lines.append("Write-Output ('PARENT_deriv=['+$derivCmd+']')")
lines.append("$out3 = & powershell -NoProfile -ExecutionPolicy Bypass -File $child -RemoteCommand $derivCmd")
lines.append("Write-Output ('PARENT_out3=['+($out3 -join '|')+']')")
parent.write_text("\n".join(lines) + "\n", encoding="utf-8")
env = dict(os.environ); env["PROBE_ARGV_JSON"] = str(SCRATCH / "probe_argv.json")
r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(parent)],
                   capture_output=True, text=True, timeout=120, env=env)
print("RC", r.returncode)
print("STDOUT:\n", r.stdout)
print("STDERR:\n", r.stderr[-4000:])
aj = SCRATCH / "probe_argv.json"
if aj.exists():
    print("LAST_ARGV_JSON:", aj.read_text(encoding="utf-8")[:2000])
print("child_sha", hashlib.sha256(child.read_bytes()).hexdigest().upper())
print("parent_sha", hashlib.sha256(parent.read_bytes()).hexdigest().upper())
