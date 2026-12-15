<#
.SYNOPSIS
  Agent3 mock boundary for REAL_PS_RUNTIME_QUAL_RECORD: replaces
  .agents/scripts/Invoke-GuardedSsh.ps1 (single SSH choke point) in the sandbox copy.
  Verbatim production call shapes only:
    - RemoteCommand mode: receives (-RemoteCommand <string> + ValueFromRemainingArguments Rest)
      exactly as production child powershell -File invocation delivers them (PS 5.1
      embedded-double-quote stripping PRESERVED - rejoin with single space is the
      documented mock-join; mangling is recorded, never repaired).
    - Upload mode: -UploadFile <local> -RemotePath <remote>.
  Executes remote semantics in the WSL2 chroot mock FS (remote_fs.py) and propagates
  stdout/stderr/exit code so parent scripts' $LASTEXITCODE gates fire exactly as deployed.
  Transport: payloads travel in files under state/ (exact bytes); wsl.exe is invoked
  with a FIXED argument string (no payload ever crosses argv quoting).
  Env contract (set by harness): A3_SANDBOX (windows path), A3_FAULT_JSON.
#>
[CmdletBinding(DefaultParameterSetName = 'Command')]
param(
    [Parameter(Mandatory = $true, ParameterSetName = 'Command')]
    [string]$RemoteCommand,
    [Parameter(Mandatory = $true, ParameterSetName = 'Upload')]
    [string]$UploadFile,
    [Parameter(Mandatory = $true, ParameterSetName = 'Upload')]
    [string]$RemotePath,
    [string]$HostAlias = 'tu_freiberg',
    [string]$ConfigPath = "$env:USERPROFILE\.ssh\codex_config",
    [int]$TimeoutSeconds = 120,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest
)
$ErrorActionPreference = 'Stop'
$sb = $env:A3_SANDBOX
if (-not $sb) { throw 'A3_SANDBOX unset (mock boundary misconfigured; refusing)' }
$stateWin = Join-Path $sb 'state'
$enc = [Text.UTF8Encoding]::new($false)
if ($UploadFile) {
    [IO.File]::WriteAllText((Join-Path $stateWin 'wsl_mode.txt'), 'upload', $enc)
    [IO.File]::WriteAllText((Join-Path $stateWin 'wsl_src.txt'), ($UploadFile -replace '\\','/'), $enc)
    [IO.File]::WriteAllText((Join-Path $stateWin 'wsl_dst.txt'), $RemotePath, $enc)
} else {
    $full = $RemoteCommand
    if ($Rest) { $full = $RemoteCommand + ' ' + ($Rest -join ' ') }
    [IO.File]::WriteAllText((Join-Path $stateWin 'wsl_mode.txt'), 'cmd', $enc)
    [IO.File]::WriteAllText((Join-Path $stateWin 'last_remote_command.txt'), $full, $enc)
}
$faultJson = if ($env:A3_FAULT_JSON) { $env:A3_FAULT_JSON } else { '{}' }
[IO.File]::WriteAllText((Join-Path $stateWin 'fault.json'), $faultJson, $enc)
# Fixed dispatch script (sandbox copy): literal drvfs paths baked in at launch
# time (wsl.exe does not reliably forward ProcessStartInfo env to the distro).
# Template ships next to this mock as remote_dispatch.sh.tmpl (harness copies both).
# NOTE: $PSScriptRoot inside the sandbox copy points at .agents/scripts/, where
# the harness also copies the template.
$launcher = Join-Path $sb 'remote_dispatch.sh'
$tmplPath = Join-Path $PSScriptRoot 'remote_dispatch.sh.tmpl'
if (-not (Test-Path -LiteralPath $tmplPath)) { throw 'remote dispatch template missing next to mock' }
$stateWsl = (& wsl.exe -e wslpath -a (($stateWin -replace '\\','/'))) | Out-String
$stateWsl = $stateWsl.Trim()
$remotePyWin = Join-Path $sb 'remote_fs.py'
$remotePyWsl = (& wsl.exe -e wslpath -a (($remotePyWin -replace '\\','/'))) | Out-String
$remotePyWsl = $remotePyWsl.Trim()
$sandboxWsl = (& wsl.exe -e wslpath -a (($sb -replace '\\','/'))) | Out-String
$sandboxWsl = $sandboxWsl.Trim()
if (-not $stateWsl -or -not $remotePyWsl -or -not $sandboxWsl) { throw 'wslpath failed for dispatch paths' }
$launcherBody = ([IO.File]::ReadAllText($tmplPath)).Replace('__STATE_WSL__', $stateWsl).Replace('__REMOTE_PY_WSL__', $remotePyWsl).Replace('__SANDBOX_WSL__', $sandboxWsl)
$launcherBody = $launcherBody.Replace("`r`n", "`n")
[IO.File]::WriteAllText($launcher, $launcherBody, $enc)
$launcherWsl = (& wsl.exe -e wslpath -a (($launcher -replace '\\','/'))) | Out-String
$launcherWsl = $launcherWsl.Trim()
if (-not $launcherWsl) { throw 'wslpath failed for dispatch script' }
$psi = [Diagnostics.ProcessStartInfo]::new()
$psi.FileName = 'wsl.exe'
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$psi.RedirectStandardInput = $false
# RESUME FIX (2026-12-14): redirect to FILES on drvfs instead of pipes +
# WaitAll. On some dispatch paths a backgrounded grandchild (sendmail/
# watchdog sleep) inherits the pipe FD after wsl.exe exits, so
# ReadToEndAsync never completes and WaitAll hangs past the 120s timeout
# kill (WaitForExit already returned; the hang check could never fire).
# A tiny wrapper script runs inside the distro bash so redirection is
# interpreted there; payloads still travel only in state files and the
# wsl.exe argv remains a fixed string. Timeout kill unchanged.
$sid = [Guid]::NewGuid().ToString('N').Substring(0, 8)
$outFile = Join-Path $stateWin ("mock_out_$sid.txt")
$errFile = Join-Path $stateWin ("mock_err_$sid.txt")
[IO.File]::WriteAllText($outFile, '', $enc)
[IO.File]::WriteAllText($errFile, '', $enc)
$psi.RedirectStandardOutput = $false
$psi.RedirectStandardError = $false
$wrapWin = Join-Path $stateWin ("mock_wrap_$sid.sh")
$outWsl = (& wsl.exe -e wslpath -a (($outFile -replace '\\', '/'))) | Out-String
$outWsl = $outWsl.Trim()
$errWsl = (& wsl.exe -e wslpath -a (($errFile -replace '\\', '/'))) | Out-String
$errWsl = $errWsl.Trim()
if (-not $outWsl -or -not $errWsl) { throw 'wslpath failed for mock output files' }
$wrapBody = "#!/bin/bash`nexec `"$launcherWsl`" > `"$outWsl`" 2> `"$errWsl`"`n"
[IO.File]::WriteAllText($wrapWin, $wrapBody, $enc)
$wrapWsl = (& wsl.exe -e wslpath -a (($wrapWin -replace '\\', '/'))) | Out-String
$wrapWsl = $wrapWsl.Trim()
if (-not $wrapWsl) { throw 'wslpath failed for mock wrapper' }
$psi.Arguments = '-e bash ' + $wrapWsl
$proc = [Diagnostics.Process]::new()
$proc.StartInfo = $psi
$null = $proc.Start()
# RESUME FIX 2 (2026-12-14): wsl.exe occasionally returns from WaitForExit
# while the distro-side bash (grandchild holding the inherited console
# handle) is still running slow drvfs I/O; the previous straight
# $proc.ExitCode read then threw "process exited" races / hangs were
# observed as invoke stalls with NO live WSL process but a live mock
# PowerShell. Poll HasExited with a bounded grace past the nominal
# timeout instead of trusting a single WaitForExit return.
if (-not $proc.WaitForExit($TimeoutSeconds * 1000)) {
    try { Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue } catch {}
    [Console]::Error.WriteLine('MOCK_SSH_TIMEOUT')
    exit 124
}
$grace = 0
while (-not $proc.HasExited -and $grace -lt 60) {
    Start-Sleep -Milliseconds 500
    $grace++
}
if (-not $proc.HasExited) {
    try { Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue } catch {}
    [Console]::Error.WriteLine('MOCK_SSH_TIMEOUT')
    exit 124
}
$proc.Refresh()
if ($proc.ExitCode -ne 0) { $global:LASTEXITCODE = $proc.ExitCode }
# Bounded late-flush wait: the distro bash may still be flushing the
# redirect files on drvfs after wsl.exe exit; poll sizes briefly.
$deadline = (Get-Date).AddSeconds(30)
do {
    $o1 = (Get-Item -LiteralPath $outFile).Length
    $e1 = (Get-Item -LiteralPath $errFile).Length
    Start-Sleep -Milliseconds 250
    $o2 = (Get-Item -LiteralPath $outFile).Length
    $e2 = (Get-Item -LiteralPath $errFile).Length
} while (($o1 -ne $o2 -or $e1 -ne $e2) -and (Get-Date) -lt $deadline)
$outTxt = [IO.File]::ReadAllText($outFile)
$errTxt = [IO.File]::ReadAllText($errFile)
if ($outTxt) { [Console]::Out.Write($outTxt) }
if ($errTxt) { [Console]::Error.WriteLine($errTxt.Trim()) }
exit $proc.ExitCode
