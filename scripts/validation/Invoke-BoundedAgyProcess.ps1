# Background .NET readers keep anonymous-pipe I/O off the PowerShell watchdog thread.
if(-not ('AgyProcessPumpV3' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Text;
using System.Threading;
using System.Diagnostics;
using System.Collections.Concurrent;

public sealed class AgyProcessPumpV3 {
    public readonly ConcurrentQueue<string> Out = new ConcurrentQueue<string>();
    public readonly ConcurrentQueue<string> Err = new ConcurrentQueue<string>();
    public volatile bool OutDone, ErrDone, InputDone;
    public Exception InputError, ReadError;
    Thread output, error, input;

    void Read(Stream stream, ConcurrentQueue<string> queue, bool isError) {
        try {
            var bytes = new byte[4096];
            var chars = new char[8192];
            var decoder = new UTF8Encoding(false, false).GetDecoder();
            int n;
            while((n = stream.Read(bytes, 0, bytes.Length)) > 0) {
                int count = decoder.GetChars(bytes, 0, n, chars, 0, false);
                if(count > 0) queue.Enqueue(new string(chars, 0, count));
            }
            int remaining = decoder.GetChars(bytes, 0, 0, chars, 0, true);
            if(remaining > 0) queue.Enqueue(new string(chars, 0, remaining));
        } catch(Exception ex) { ReadError = ex; }
        finally { if(isError) ErrDone = true; else OutDone = true; }
    }

    public void Start(Process process, string text) {
        output = new Thread(() => Read(process.StandardOutput.BaseStream, Out, false));
        error = new Thread(() => Read(process.StandardError.BaseStream, Err, true));
        input = new Thread(() => {
            try {
                if(!string.IsNullOrEmpty(text)) {
                    byte[] utf8Bytes = new UTF8Encoding(false, false).GetBytes(text + "\n");
                    process.StandardInput.BaseStream.Write(utf8Bytes, 0, utf8Bytes.Length);
                    process.StandardInput.BaseStream.Flush();
                }
                process.StandardInput.Close();
            } catch(Exception ex) { InputError = ex; }
            finally { InputDone = true; }
        });
        output.IsBackground = true; error.IsBackground = true; input.IsBackground = true;
        output.Start(); error.Start(); input.Start();
    }
    public void StartStreams(Stream outS, Stream errS, Stream inS, string text) {
        output = new Thread(() => Read(outS, Out, false));
        error = new Thread(() => Read(errS, Err, true));
        input = new Thread(() => {
            try {
                if(!string.IsNullOrEmpty(text)) {
                    byte[] utf8Bytes = new UTF8Encoding(false, false).GetBytes(text + "\n");
                    inS.Write(utf8Bytes, 0, utf8Bytes.Length);
                    inS.Flush();
                }
                inS.Close();
            } catch(Exception ex) { InputError = ex; }
            finally { InputDone = true; }
        });
        output.IsBackground = true; error.IsBackground = true; input.IsBackground = true;
        output.Start(); error.Start(); input.Start();
    }
    public void Join() { output.Join(1000); error.Join(1000); input.Join(1000); }
}
'@
}
if(-not ('KillOnCloseJob' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class KillOnCloseJob {
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode)]
    public static extern IntPtr CreateJobObject(IntPtr lpJobAttributes, string lpName);
    [DllImport("kernel32.dll", SetLastError=true)]
    public static extern bool SetInformationJobObject(IntPtr hJob, int JobObjectInfoClass, byte[] lpJobObjectInfo, uint cbJobObjectInfoLength);
    [DllImport("kernel32.dll", SetLastError=true)]
    public static extern bool AssignProcessToJobObject(IntPtr hJob, IntPtr hProcess);
    [DllImport("kernel32.dll")]
    public static extern bool CloseHandle(IntPtr hObject);
}
'@
}

if(-not ('SuspendedProc' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class SuspendedProc {
    [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)]
    public struct STARTUPINFO {
        public int cb;
        public string lpReserved;
        public string lpDesktop;
        public string lpTitle;
        public int dwX;
        public int dwY;
        public int dwXSize;
        public int dwYSize;
        public int dwXCountChars;
        public int dwYCountChars;
        public int dwFillAttribute;
        public int dwFlags;
        public short wShowWindow;
        public short cbReserved2;
        public IntPtr lpReserved2;
        public IntPtr hStdInput;
        public IntPtr hStdOutput;
        public IntPtr hStdError;
    }
    [StructLayout(LayoutKind.Sequential)]
    public struct PROCESS_INFORMATION {
        public IntPtr hProcess;
        public IntPtr hThread;
        public int dwProcessId;
        public int dwThreadId;
    }
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    public static extern bool CreateProcess(string app, string cmdline, IntPtr pa, IntPtr ta, bool inherit, uint flags, IntPtr env, string cwd, ref STARTUPINFO si, out PROCESS_INFORMATION pi);
    [DllImport("kernel32.dll", SetLastError=true)]
    public static extern uint ResumeThread(IntPtr hThread);
    [DllImport("kernel32.dll", SetLastError=true)]
    public static extern uint WaitForSingleObject(IntPtr h, uint ms);
    [DllImport("kernel32.dll", SetLastError=true)]
    public static extern bool GetExitCodeProcess(IntPtr h, out uint code);
    [DllImport("kernel32.dll", SetLastError=true)]
    public static extern bool TerminateProcess(IntPtr hProcess, uint uExitCode);
    [DllImport("kernel32.dll")]
    public static extern bool CloseHandle(IntPtr h);
}
'@
}

function Start-SuspendedContainedProcess {
    param([string]$FilePath, [string[]]$ArgumentList, [string]$WorkingDirectory)
    $quoted = foreach($arg in $ArgumentList){ '"'+([regex]::Replace(([regex]::Replace($arg,'(\\*)"','$1$1\"')),'(\\+)$','$1$1'))+'"' }
    $cmdline = '"' + $FilePath + '"'
    if ($quoted) { $cmdline += ' ' + ($quoted -join ' ') }
    $outPipe = New-Object System.IO.Pipes.AnonymousPipeServerStream([System.IO.Pipes.PipeDirection]::In, [System.IO.HandleInheritability]::Inheritable)
    $errPipe = New-Object System.IO.Pipes.AnonymousPipeServerStream([System.IO.Pipes.PipeDirection]::In, [System.IO.HandleInheritability]::Inheritable)
    $inPipe = New-Object System.IO.Pipes.AnonymousPipeServerStream([System.IO.Pipes.PipeDirection]::Out, [System.IO.HandleInheritability]::Inheritable)
    $si = New-Object 'SuspendedProc+STARTUPINFO'
    $si.cb = [System.Runtime.InteropServices.Marshal]::SizeOf($si)
    $si.dwFlags = 0x100  # STARTF_USESTDHANDLES
    $si.hStdOutput = $outPipe.ClientSafePipeHandle.DangerousGetHandle()
    $si.hStdError = $errPipe.ClientSafePipeHandle.DangerousGetHandle()
    $si.hStdInput = $inPipe.ClientSafePipeHandle.DangerousGetHandle()
    $pi = New-Object 'SuspendedProc+PROCESS_INFORMATION'
    $flags = 0x4 -bor 0x08000000  # CREATE_SUSPENDED | CREATE_NO_WINDOW
    $ok = [SuspendedProc]::CreateProcess($FilePath, $cmdline, [IntPtr]::Zero, [IntPtr]::Zero, $true, $flags, [IntPtr]::Zero, $WorkingDirectory, [ref]$si, [ref]$pi)
    if (-not $ok) {
        $outPipe.Dispose(); $errPipe.Dispose(); $inPipe.Dispose()
        throw ('CREATE_PROCESS_FAILED: ' + [System.Runtime.InteropServices.Marshal]::GetLastWin32Error())
    }
    $outPipe.ClientSafePipeHandle.Dispose(); $errPipe.ClientSafePipeHandle.Dispose(); $inPipe.ClientSafePipeHandle.Dispose()
    [pscustomobject]@{
        ProcessHandle = $pi.hProcess; ThreadHandle = $pi.hThread; ProcessId = $pi.dwProcessId
        StdoutStream = $outPipe; StderrStream = $errPipe; StdinStream = $inPipe
    }
}

function Invoke-BoundedAgyProcess {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$FilePath,
        [string[]]$ArgumentList=@(), [string]$InputText='',
        [ValidateRange(1,86400)][int]$TimeoutSeconds=2460,
        [string]$WorkingDirectory=(Get-Location).Path,
        [scriptblock]$Checkpoint={}, [scriptblock]$OnStarted={},
        [int]$CheckpointIntervalSeconds=15,
        [scriptblock]$ProgressProbe={ $false },
        [int]$NoProgressSeconds=0, [int]$StatusIntervalSeconds=30,
        [string]$OutputLogPath='', [scriptblock]$OnOutput={param($Chunk)},
        [int]$InactivityTimeoutSeconds=0,
        [switch]$EnableContainment
    )
    $quoted=foreach($arg in $ArgumentList){ '"'+([regex]::Replace(([regex]::Replace($arg,'(\\*)"','$1$1\"')),'(\\+)$','$1$1'))+'"' }
    $info=[Diagnostics.ProcessStartInfo]::new()
    $info.FileName=$FilePath; $info.Arguments=$quoted -join ' '; $info.WorkingDirectory=$WorkingDirectory
    $info.UseShellExecute=$false; $info.CreateNoWindow=$true
    $info.RedirectStandardInput=$true; $info.RedirectStandardOutput=$true; $info.RedirectStandardError=$true
    $info.StandardOutputEncoding=[Text.UTF8Encoding]::new($false)
    $info.StandardErrorEncoding=[Text.UTF8Encoding]::new($false)
    $proc=[Diagnostics.Process]::new(); $proc.StartInfo=$info
    $clock=[Diagnostics.Stopwatch]::StartNew(); $started=$false
    $out=[Text.StringBuilder]::new(); $err=[Text.StringBuilder]::new()
    $reason=''; $nextCheckpoint=0.0; $nextStatus=[double]$StatusIntervalSeconds; $lastProgress=0.0; $lastActivity=0.0
    $pump=$null; $failure=$null
    if($OutputLogPath){
        foreach($suffix in @('.stdout.txt','.stderr.txt')){
            if(Test-Path ($OutputLogPath+$suffix)){throw 'CAPTURE_PATH_ALREADY_EXISTS'}
            [IO.File]::WriteAllText(($OutputLogPath+$suffix),'',[Text.UTF8Encoding]::new($false))
        }
    }
    $job = [IntPtr]::Zero
    if ($EnableContainment) {
        $job = [KillOnCloseJob]::CreateJobObject([IntPtr]::Zero, $null)
        if ($job -eq [IntPtr]::Zero) { throw 'CONTAINMENT_JOB_CREATE_FAILED' }
        # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE requires JOBOBJECT_EXTENDED_LIMIT_INFORMATION with
        # JobObjectExtendedLimitInformation (info class 9). The extended structure is
        # BasicLimitInformation(64) + IO_COUNTERS(48) + ProcessMemoryLimit + JobMemoryLimit +
        # PeakProcessMemoryUsed + PeakJobMemoryUsed (4*8) = 144 bytes; LimitFlags(0x2000) sits in
        # BasicLimitInformation.LimitFlags at byte offset 16.
        $limit = New-Object byte[] 144
        [System.BitConverter]::GetBytes([uint32]0x2000).CopyTo($limit, 16)
        $ok = [KillOnCloseJob]::SetInformationJobObject($job, 9, $limit, [uint32]144)
        if (-not $ok) { [KillOnCloseJob]::CloseHandle($job) | Out-Null; $job = [IntPtr]::Zero; throw 'CONTAINMENT_JOB_CONFIGURE_FAILED' }
    }
    try {
        if ($EnableContainment -and $job -ne [IntPtr]::Zero) {
            # F02B: launch suspended, assign to the Job Object before any code runs, then resume.
            # Residual limitation (documented): suspended creation followed by assignment is NOT
            # atomic creation-time Job Object association. Abrupt wrapper termination between
            # CreateProcess(CREATE_SUSPENDED) and AssignProcessToJobObject can leave a suspended
            # process behind; it cannot execute the workload, and it is reconciled before any
            # subsequent attempt, but it is not impossible. No owned process/thread handle is
            # closed before the corresponding termination and bounded wait have been confirmed.
            $suspended = Start-SuspendedContainedProcess -FilePath $FilePath -ArgumentList $ArgumentList -WorkingDirectory $WorkingDirectory
            $started = $true
            $assigned = [KillOnCloseJob]::AssignProcessToJobObject($job, $suspended.ProcessHandle)
            if (-not $assigned) {
                # F02B_CLEANUP: terminate the unassigned suspended child on its own native handle,
                # check the terminate result, and wait (bounded) for it to actually exit before
                # surfacing the assignment failure. WAIT_OBJECT_0 (0) confirms termination; a
                # timeout (258) or failed wait is surfaced as a distinct containment-cleanup
                # failure carrying the owned process identity. CloseHandle is not called until
                # cleanup is confirmed (the finally block retains the owned handles).
                $termOk = [SuspendedProc]::TerminateProcess($suspended.ProcessHandle, 1)
                $termErr = if ($termOk) { 0 } else { [System.Runtime.InteropServices.Marshal]::GetLastWin32Error() }
                $waitResult = [SuspendedProc]::WaitForSingleObject($suspended.ProcessHandle, 5000)
                $waitClass = if ($waitResult -eq 0) { 'CONFIRMED' } elseif ($waitResult -eq 258) { 'TIMEOUT' } else { 'FAILED' }
                if ($waitClass -ne 'CONFIRMED') {
                    throw ('CONTAINMENT_ASSIGN_FAILED:TERMINATE_ERR_' + $termErr + ':CLEANUP_' + $waitClass + ':PID_' + $suspended.ProcessId)
                }
                throw 'CONTAINMENT_ASSIGN_FAILED'
            }
            $resumeResult = [SuspendedProc]::ResumeThread($suspended.ThreadHandle)
            # ResumeThread returns the previous suspend count on success and (DWORD)-1 = 0xFFFFFFFF
            # on failure. PowerShell parses the hex literal 0xFFFFFFFF as signed Int32 -1, so the
            # sentinel is expressed as its decimal UInt32 value 4294967295 (with a signed -1 fallback).
            if ($resumeResult -eq 4294967295 -or $resumeResult -eq -1) {
                # A suspended thread that cannot be resumed is deterministically terminated on its
                # own handle and awaited before surfacing the resume failure.
                $termOk = [SuspendedProc]::TerminateProcess($suspended.ProcessHandle, 1)
                $termErr = if ($termOk) { 0 } else { [System.Runtime.InteropServices.Marshal]::GetLastWin32Error() }
                $waitResult = [SuspendedProc]::WaitForSingleObject($suspended.ProcessHandle, 5000)
                $waitClass = if ($waitResult -eq 0) { 'CONFIRMED' } elseif ($waitResult -eq 258) { 'TIMEOUT' } else { 'FAILED' }
                if ($waitClass -ne 'CONFIRMED') {
                    throw ('CONTAINMENT_RESUME_FAILED:CLEANUP_' + $waitClass + ':PID_' + $suspended.ProcessId)
                }
                throw 'CONTAINMENT_RESUME_FAILED'
            }
            try { $proc = [Diagnostics.Process]::GetProcessById($suspended.ProcessId) } catch { $proc = $null }
            if ($null -ne $proc) { & $OnStarted $proc.Id | Out-Null }
            $pump=[AgyProcessPumpV3]::new(); $pump.StartStreams($suspended.StdoutStream, $suspended.StderrStream, $suspended.StdinStream, $InputText)
        } else {
            [void]$proc.Start(); $started=$true
            & $OnStarted $proc.Id | Out-Null
            $pump=[AgyProcessPumpV3]::new(); $pump.Start($proc,$InputText)
        }
        while($true) {
            foreach($queue in @($pump.Out,$pump.Err)) {
                $chunk=$null
                while($queue.TryDequeue([ref]$chunk)) {
                    if([object]::ReferenceEquals($queue,$pump.Out)){[void]$out.Append($chunk)}else{[void]$err.Append($chunk)}
                    if($OutputLogPath){[IO.File]::AppendAllText($OutputLogPath,$chunk,[Text.UTF8Encoding]::new($false))}
                    if($OutputLogPath){$suffix=if([object]::ReferenceEquals($queue,$pump.Out)){'.stdout.txt'}else{'.stderr.txt'};[IO.File]::AppendAllText(($OutputLogPath+$suffix),$chunk,[Text.UTF8Encoding]::new($false))}
                    & $OnOutput $chunk | Out-Null
                    $lastActivity=$clock.Elapsed.TotalSeconds
                    $chunk=$null
                }
            }
            if($clock.Elapsed.TotalSeconds -ge $nextCheckpoint) {
                & $Checkpoint | Out-Null
                if(& $ProgressProbe){$lastProgress=$clock.Elapsed.TotalSeconds}
                $nextCheckpoint=$clock.Elapsed.TotalSeconds+$CheckpointIntervalSeconds
            }
            if($clock.Elapsed.TotalSeconds -ge $nextStatus) {
                $idleSec = [Math]::Max(0.0, ($clock.Elapsed.TotalSeconds - $lastActivity))
                Write-Host ('[PROGRESS] elapsed={0:N0}s; idle={1:N0}s; captured={2} chars; PID={3}' -f $clock.Elapsed.TotalSeconds,$idleSec,($out.Length+$err.Length),$proc.Id)
                $nextStatus=$clock.Elapsed.TotalSeconds+$StatusIntervalSeconds
            }
            $procExited = if ($suspended) { ([SuspendedProc]::WaitForSingleObject($suspended.ProcessHandle, 0) -eq 0) } elseif ($null -ne $proc) { $proc.HasExited } else { $true }
            if($procExited -and $pump.OutDone -and $pump.ErrDone -and $pump.Out.IsEmpty -and $pump.Err.IsEmpty){break}
            if($clock.Elapsed.TotalSeconds -ge $TimeoutSeconds){$reason='WORK_DEADLINE';break}
            if($NoProgressSeconds -gt 0 -and ($clock.Elapsed.TotalSeconds-$lastProgress) -ge $NoProgressSeconds){$reason='NO_DURABLE_PROGRESS';break}
            if($InactivityTimeoutSeconds -gt 0 -and ($clock.Elapsed.TotalSeconds-$lastActivity) -ge $InactivityTimeoutSeconds){$reason='STALLED_OUTPUT';break}
            [Threading.Thread]::Sleep(50)
        }
    } catch { $failure=$_ }
    finally {
        $procExited = if ($suspended) { ([SuspendedProc]::WaitForSingleObject($suspended.ProcessHandle, 0) -eq 0) } elseif ($null -ne $proc) { $proc.HasExited } else { $true }
        $procPid = if ($suspended) { $suspended.ProcessId } elseif ($null -ne $proc) { $proc.Id } else { 0 }
        if($started -and -not $procExited -and $procPid -gt 0) {
            $killer=Start-Process -FilePath "$env:SystemRoot/System32/taskkill.exe" -ArgumentList @('/PID',$procPid,'/T','/F') -WindowStyle Hidden -PassThru
            if(-not $killer.WaitForExit(5000)){$killer.Kill()}
            $killer.Dispose()
            if ($suspended) {
                $finalWait = [SuspendedProc]::WaitForSingleObject($suspended.ProcessHandle, 2000)
                if ($finalWait -ne 0 -and -not $failure) {
                    $finalClass = if ($finalWait -eq 258) { 'TIMEOUT' } else { 'FAILED_' + $finalWait }
                    $failure = 'CONTAINMENT_CLEANUP_INCOMPLETE:WAIT_' + $finalClass + ':PID_' + $procPid
                }
            }
            elseif ($null -ne $proc) { if(-not $proc.WaitForExit(2000)){$failure='Cannot terminate owned CLI process'} }
        }
        # Drain bytes queued before termination, including incomplete JSON lines.
        if($null -ne $pump){
            $pump.Join()
            foreach($queue in @($pump.Out,$pump.Err)){
                $chunk=$null
                while($queue.TryDequeue([ref]$chunk)){
                    if([object]::ReferenceEquals($queue,$pump.Out)){[void]$out.Append($chunk)}else{[void]$err.Append($chunk)}
                    if($OutputLogPath){[IO.File]::AppendAllText($OutputLogPath,$chunk,[Text.UTF8Encoding]::new($false))}
                    if($OutputLogPath){$suffix=if([object]::ReferenceEquals($queue,$pump.Out)){'.stdout.txt'}else{'.stderr.txt'};[IO.File]::AppendAllText(($OutputLogPath+$suffix),$chunk,[Text.UTF8Encoding]::new($false))}
                    $chunk=$null
                }
            }
        }
        if ($suspended) {
            $exitCodeRaw = [uint32]0
            [void][SuspendedProc]::GetExitCodeProcess($suspended.ProcessHandle, [ref]$exitCodeRaw)
            $nativeExitCode = [int]$exitCodeRaw
            $exitCode = if($reason){124}elseif($failure){1}elseif($started){[int]$exitCodeRaw}else{1}
        } else {
            $nativeExitCode=if($started -and $proc.HasExited){$proc.ExitCode}else{$null}
            $exitCode=if($reason){124}elseif($failure){1}elseif($started){$proc.ExitCode}else{1}
        }
        if($OutputLogPath){
            [IO.File]::WriteAllText(($OutputLogPath+'.stdout.txt'),$out.ToString(),[Text.UTF8Encoding]::new($false))
            [IO.File]::WriteAllText(($OutputLogPath+'.stderr.txt'),$err.ToString(),[Text.UTF8Encoding]::new($false))
            $capture=@{exit_code=$exitCode;native_exit_code=$nativeExitCode;stop_reason=$(if($reason){$reason}elseif($failure){'CAPTURE_EXCEPTION'}else{'PROCESS_EXIT'});failure=[string]$failure;stdout_chars=$out.Length;stderr_chars=$err.Length;reader_error=$(if($pump){[string]$pump.ReadError}else{''});input_error=$(if($pump){[string]$pump.InputError}else{''});readers_completed=$(if($pump){$pump.OutDone -and $pump.ErrDone}else{$false})}
            [IO.File]::WriteAllText(($OutputLogPath+'.process.json'),($capture|ConvertTo-Json),[Text.UTF8Encoding]::new($false))
        }
        if ($null -ne $proc) { $proc.Dispose() }
        if ($suspended) {
            [SuspendedProc]::CloseHandle($suspended.ProcessHandle) | Out-Null
            [SuspendedProc]::CloseHandle($suspended.ThreadHandle) | Out-Null
            $suspended.StdoutStream.Dispose(); $suspended.StderrStream.Dispose(); $suspended.StdinStream.Dispose()
        }
        if ($job -ne [IntPtr]::Zero) { [KillOnCloseJob]::CloseHandle($job) | Out-Null; $job = [IntPtr]::Zero }
    }
    if($failure){throw $failure}
    [pscustomobject]@{ExitCode=$exitCode;NativeExitCode=$nativeExitCode;TimedOut=[bool]$reason;StopReason=$(if($reason){$reason}else{'PROCESS_EXIT'});Stdout=$out.ToString();Stderr=$err.ToString();ReaderError=$(if($pump){[string]$pump.ReadError}else{''});Output=($out.ToString()+"`r`n"+$err.ToString());DurationSeconds=$clock.Elapsed.TotalSeconds}
}
