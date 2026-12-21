$script:C2CBenchmarkDumpSource = Join-Path $PSScriptRoot 'WriteBenchmarkMinidump.cs'

function Build-C2CBenchmarkDumpWriter {
    param([string]$Output, [ValidateSet('x86','x64')][string]$Architecture = 'x86')

    $compiler = Join-Path $env:WINDIR 'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    $writer = Join-Path ([IO.Path]::GetFullPath($Output)) 'WriteBenchmarkMinidump.exe'
    $log = & $compiler /nologo /target:exe "/platform:$Architecture" "/out:$writer" $script:C2CBenchmarkDumpSource
    if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $writer -PathType Leaf)) {
        throw "C2C_BENCH_DUMP_WRITER_BUILD_FAILED $log"
    }
    $writer
}

function New-C2CBenchmarkWatchdog {
    param(
        [Diagnostics.Process]$Process, [string]$Output, [string]$DumpWriter, [hashtable]$BuildIdentity,
        [ValidateSet('x86','x64')][string]$Architecture = 'x86',
        [int]$TurnSeconds = 90, [int]$StartupSeconds = 300
    )
    @{
        process=$Process; output=[IO.Path]::GetFullPath($Output); build=$BuildIdentity; dumpWriter=$DumpWriter
        processStartUtc=$Process.StartTime.ToUniversalTime()
        architecture=$Architecture; turnSeconds=$TurnSeconds; startupSeconds=$StartupSeconds
        clock=[Diagnostics.Stopwatch]::StartNew(); boundary=$null; boundarySeconds=0.0
    }
}

function Assert-C2CBenchmarkProgress {
    param([hashtable]$Watchdog, [AllowEmptyString()][string]$Status)

    $now = $Watchdog.clock.Elapsed.TotalSeconds
    if ($Status -match '\bcurrentTurn=(\d+)\b' -or $Status -match '^RUNNING startTurn=(\d+)\b') {
        $turn = [int]$Matches[1]
        if ($null -eq $Watchdog.boundary -or $turn -gt $Watchdog.boundary) {
            $Watchdog.boundary = $turn
            $Watchdog.boundarySeconds = $now
        }
    }
    $code = 'C2C_BENCH_TURN_TIMEOUT'
    $limit = $Watchdog.turnSeconds
    if ($null -eq $Watchdog.boundary) {
        $code = 'C2C_BENCH_STARTUP_TIMEOUT'
        $limit = $Watchdog.startupSeconds
    }
    $elapsed = $now - $Watchdog.boundarySeconds
    if ($elapsed -lt $limit) { return }

    $target = $Watchdog.process
    $reportPath = Join-Path $Watchdog.output 'benchmark-error.json'
    $dumpPath = Join-Path $Watchdog.output 'turn-timeout.dmp'
    $report = @{
        code=$code; turn=$Watchdog.boundary; elapsedSeconds=[Math]::Round($elapsed, 3); limitSeconds=$limit
        pid=$target.Id; processStartUtc=$Watchdog.processStartUtc.ToString('o'); utc=[DateTime]::UtcNow.ToString('o')
        status=$Status
        architecture=$Watchdog.architecture; build=$Watchdog.build; dumpStatus='pending'
    }
    try { $report.cpuSeconds = $target.TotalProcessorTime.TotalSeconds } catch {}
    $report | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $reportPath -Encoding UTF8

    $writer = $null
    try {
        $arguments = @($target.Id, $Watchdog.processStartUtc.Ticks, ('"'+$reportPath+'"'))
        $writerLog = Join-Path $Watchdog.output 'minidump-writer.log'
        $writer = Start-Process -FilePath $Watchdog.dumpWriter -ArgumentList $arguments -WindowStyle Hidden -PassThru -RedirectStandardError $writerLog
        if (!$writer.WaitForExit(15000)) {
            $report.dumpStatus = 'writer_timeout'
            if (!$writer.HasExited) { $writer.Kill() }
        } elseif ($writer.ExitCode -eq 0 -and (Test-Path -LiteralPath $dumpPath -PathType Leaf)) {
            $report.dumpStatus = 'written'
            $report.dumpPath = $dumpPath
        } else {
            $report.dumpStatus = 'writer_failed'
            $report.dumpWriterExitCode = $writer.ExitCode
        }
    } catch {
        $report.dumpStatus = 'writer_failed'
        $report.dumpError = $_.ToString()
    } finally {
        if ($null -ne $writer) { $writer.Dispose() }
        $report | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $reportPath -Encoding UTF8
    }
    $message = "$code turn=$($report.turn) elapsed=$($report.elapsedSeconds)s limit=${limit}s dump=$($report.dumpStatus) report=$reportPath"
    throw [Management.Automation.ErrorRecord]::new([TimeoutException]::new($message), $code,
        [Management.Automation.ErrorCategory]::OperationTimeout, $target.Id)
}
