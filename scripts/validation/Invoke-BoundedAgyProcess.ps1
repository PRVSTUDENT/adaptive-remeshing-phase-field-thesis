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
    public void Join() { output.Join(1000); error.Join(1000); input.Join(1000); }
}
'@
}
if(-not ('KillOnCloseJob' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class KillOnCloseJob {
    [StructLayout(LayoutKind.Sequential)]
    public struct JOBOBJECT_BASIC_LIMIT_INFORMATION {
        public long PerProcessUserTimeLimit;
        public long PerJobUserTimeLimit;
        public uint LimitFlags;
        public ulong MinimumWorkingSetSize;
        public ulong MaximumWorkingSetSize;
        public uint ActiveProcessLimit;
        public ulong Affinity;
        public uint PriorityClass;
        public uint SchedulingClass;
    }
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode)]
    public static extern IntPtr CreateJobObject(IntPtr lpJobAttributes, string lpName);
    [DllImport("kernel32.dll", SetLastError=true)]
    public static extern bool SetInformationJobObject(IntPtr hJob, int JobObjectInfoClass, IntPtr lpJobObjectInfo, uint cbJobObjectInfoLength);
    [DllImport("kernel32.dll", SetLastError=true)]
    public static extern bool AssignProcessToJobObject(IntPtr hJob, IntPtr hProcess);
    [DllImport("kernel32.dll")]
    public static extern bool CloseHandle(IntPtr hObject);
}
'@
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
        $limit = New-Object 'KillOnCloseJob+JOBOBJECT_BASIC_LIMIT_INFORMATION'
        $limit.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        $size = [System.Runtime.InteropServices.Marshal]::SizeOf($limit)
        $ptr = [System.Runtime.InteropServices.Marshal]::AllocHGlobal($size)
        try {
            [System.Runtime.InteropServices.Marshal]::StructureToPtr($limit, $ptr, $false)
            $ok = [KillOnCloseJob]::SetInformationJobObject($job, 2, $ptr, [uint32]$size)
        } finally {
            [System.Runtime.InteropServices.Marshal]::FreeHGlobal($ptr)
        }
        if (-not $ok) { [KillOnCloseJob]::CloseHandle($job) | Out-Null; $job = [IntPtr]::Zero; throw 'CONTAINMENT_JOB_CONFIGURE_FAILED' }
    }
    try {
        [void]$proc.Start(); $started=$true
        if ($EnableContainment -and $job -ne [IntPtr]::Zero) {
            $assigned = [KillOnCloseJob]::AssignProcessToJobObject($job, $proc.Handle)
            if (-not $assigned) { throw 'CONTAINMENT_ASSIGN_FAILED' }
        }
        & $OnStarted $proc.Id | Out-Null
        $pump=[AgyProcessPumpV3]::new(); $pump.Start($proc,$InputText)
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
            if($proc.HasExited -and $pump.OutDone -and $pump.ErrDone -and $pump.Out.IsEmpty -and $pump.Err.IsEmpty){break}
            if($clock.Elapsed.TotalSeconds -ge $TimeoutSeconds){$reason='WORK_DEADLINE';break}
            if($NoProgressSeconds -gt 0 -and ($clock.Elapsed.TotalSeconds-$lastProgress) -ge $NoProgressSeconds){$reason='NO_DURABLE_PROGRESS';break}
            if($InactivityTimeoutSeconds -gt 0 -and ($clock.Elapsed.TotalSeconds-$lastActivity) -ge $InactivityTimeoutSeconds){$reason='STALLED_OUTPUT';break}
            [Threading.Thread]::Sleep(50)
        }
    } catch { $failure=$_ }
    finally {
        if($started -and -not $proc.HasExited) {
            $killer=Start-Process -FilePath "$env:SystemRoot/System32/taskkill.exe" -ArgumentList @('/PID',$proc.Id,'/T','/F') -WindowStyle Hidden -PassThru
            if(-not $killer.WaitForExit(5000)){$killer.Kill()}
            $killer.Dispose()
            if(-not $proc.WaitForExit(2000)){$failure='Cannot terminate owned CLI process'}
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
        $nativeExitCode=if($started -and $proc.HasExited){$proc.ExitCode}else{$null}
        $exitCode=if($reason){124}elseif($failure){1}elseif($started){$proc.ExitCode}else{1}
        if($OutputLogPath){
            [IO.File]::WriteAllText(($OutputLogPath+'.stdout.txt'),$out.ToString(),[Text.UTF8Encoding]::new($false))
            [IO.File]::WriteAllText(($OutputLogPath+'.stderr.txt'),$err.ToString(),[Text.UTF8Encoding]::new($false))
            $capture=@{exit_code=$exitCode;native_exit_code=$nativeExitCode;stop_reason=$(if($reason){$reason}elseif($failure){'CAPTURE_EXCEPTION'}else{'PROCESS_EXIT'});failure=[string]$failure;stdout_chars=$out.Length;stderr_chars=$err.Length;reader_error=$(if($pump){[string]$pump.ReadError}else{''});input_error=$(if($pump){[string]$pump.InputError}else{''});readers_completed=$(if($pump){$pump.OutDone -and $pump.ErrDone}else{$false})}
            [IO.File]::WriteAllText(($OutputLogPath+'.process.json'),($capture|ConvertTo-Json),[Text.UTF8Encoding]::new($false))
        }
        $proc.Dispose()
        if ($job -ne [IntPtr]::Zero) { [KillOnCloseJob]::CloseHandle($job) | Out-Null; $job = [IntPtr]::Zero }
    }
    if($failure){throw $failure}
    [pscustomobject]@{ExitCode=$exitCode;NativeExitCode=$nativeExitCode;TimedOut=[bool]$reason;StopReason=$(if($reason){$reason}else{'PROCESS_EXIT'});Stdout=$out.ToString();Stderr=$err.ToString();ReaderError=$(if($pump){[string]$pump.ReadError}else{''});Output=($out.ToString()+"`r`n"+$err.ToString());DurationSeconds=$clock.Elapsed.TotalSeconds}
}
