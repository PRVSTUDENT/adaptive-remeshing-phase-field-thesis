#!/usr/bin/env python3
"""Probe PS 5.1 child-hop quoting (parent & powershell -File child -RemoteCommand "python3 -c '...' ...").

Writes a tiny parent ps1 that mimics Submit/stage-verify call shape into scratchpad,
runs it, and prints exact child argv received. No repo writes.
"""
import pathlib, subprocess, os, json, hashlib

SCRATCH = pathlib.Path(os.environ.get("COMMANDCODE_SCRATCHPAD", tempfile.gettempdir() if False else r"C:\Users\pruth\AppData\Local\Temp\commandcode\d--Master-thesis-Adaptive-remeshing\0aa3229f-d9a0-42e7-8882-d2d8657b4195\scratchpad"))
SCRATCH.mkdir(parents=True, exist_ok=True)
child = SCRATCH / "probe_child.ps1"
child.write_text(
    "[CmdletBinding()] param([Parameter(ParameterSetName='Command')][string]$RemoteCommand,"
    "[Parameter(ParameterSetName='Upload')][string]$UploadFile,[Parameter(ParameterSetName='Upload')][string]$RemotePath,"
    "[string]$HostAlias='tu_freiberg',[string]$ConfigPath='', [int]$TimeoutSeconds=120,"
    "[Parameter(ValueFromRemainingArguments=$true)][string[]]$Rest)\n"
    "$ErrorActionPreference='Stop'\n"
    "Write-Output ('CHILD_RemoteCommand=[' + $RemoteCommand + ']')\n"
    "Write-Output ('CHILD_Rest=[' + ($Rest -join '|') + ']')\n"
    "Write-Output ('CHILD_LastExit=' + $LASTEXITCODE)\n",
    encoding="utf-8")
parent = SCRATCH / "probe_parent.ps1"
# Mimic Assert-RemoteHash call: & powershell ... -RemoteCommand $cmd where cmd contains single-quoted python -c
parent.write_text(
    "$ErrorActionPreference='Stop'\n"
    f"$child='{str(child).replace(chr(92),'/')}'\n"
    "$hashcmd=\"python3 -c 'import hashlib,sys; h=hashlib.sha256(open(sys.argv[1],\"rb\").read()).hexdigest().upper(); assert h==sys.argv[2], \\\"hash mismatch\\\"; print(h)' /scratchtemp/pr21vyci/runs/mode1_x/PK.inp ABCDEF\"\n"
    "Write-Output ('PARENT_hashcmd=['+$hashcmd+']')\n"
    "$out = & powershell -NoProfile -ExecutionPolicy Bypass -File $child -RemoteCommand $hashcmd\n"
    "Write-Output ('PARENT_out=['+($out -join '|')+']')\n"
    "Write-Output ('PARENT_LASTEXIT='+$LASTEXITCODE)\n"
    "$bindExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(\"import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)\"))\n"
    "Write-Output ('PARENT_bindExec='+ $bindExec)\n"
    "$cmd2=\"python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $bindExec /scratchtemp/pr21vyci/runs/mode1_x/P1_F11_SOLVE_BINDING.json PAYLOAD64\"\n"
    "Write-Output ('PARENT_cmd2=['+$cmd2+']')\n"
    "$out2 = & powershell -NoProfile -ExecutionPolicy Bypass -File $child -RemoteCommand $cmd2\n"
    "Write-Output ('PARENT_out2=['+($out2 -join '|')+']')\n",
    encoding="utf-8")
r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(parent)],
                   capture_output=True, text=True, timeout=120)
print("RC", r.returncode)
print("STDOUT:\n", r.stdout)
print("STDERR:\n", r.stderr[-3000:])
print("child_sha", hashlib.sha256(child.read_bytes()).hexdigest().upper())
print("parent_sha", hashlib.sha256(parent.read_bytes()).hexdigest().upper())
