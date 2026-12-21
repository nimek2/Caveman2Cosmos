# Capture bounded, small native stack samples while the measured turn is running.
function Save-C2CSpikeSample {
    param([hashtable]$Watchdog,[string]$Output,[double]$MinimumThreshold=35,[double]$MinimumExtra=10)
    if ($null -eq $Watchdog.boundary) { return }
    $turn=[int]$Watchdog.boundary
    if ($Watchdog.sampleBoundary -ne $turn) {
        $Watchdog.sampleBoundary=$turn
        $Watchdog.sampleCount=0
        $recent=@(Get-Content -LiteralPath (Join-Path $Output 'native-turn-times.csv') -Tail 10 -ErrorAction SilentlyContinue |
            ForEach-Object {
                if ($_ -match '^\d+,\d+,([\d.]+),[\d.]+,\d+,[\d.]+$') {
                    [double]::Parse($Matches[1],[Globalization.CultureInfo]::InvariantCulture)
                }
            } | Sort-Object)
        $threshold=45.0
        if ($recent.Count -ge 3) {
            $middle=$recent.Count -shr 1
            $baseline=$recent[$middle]
            if (($recent.Count % 2) -eq 0) { $baseline=($baseline+$recent[$middle-1])/2 }
            $threshold=[Math]::Min(90,[Math]::Max($MinimumThreshold,[Math]::Max(1.5*$baseline,$baseline+$MinimumExtra)))
        }
        $Watchdog.sampleThreshold=$threshold
    }
    $elapsed=$Watchdog.clock.Elapsed.TotalSeconds-$Watchdog.boundarySeconds
    $slot=[int]$Watchdog.sampleCount
    if ($slot -ge 2 -or $elapsed -lt ($Watchdog.sampleThreshold + 25*$slot)) { return }
    $target=$Watchdog.process
    if ($target.HasExited) { return }
    $Watchdog.sampleCount=$slot+1
    $directory=New-Item -ItemType Directory -Path (Join-Path $Output "spikes/turn-$turn-sample-$($slot+1)") -Force
    $metadata=Join-Path $directory.FullName 'sample.json'
    $snapshot=@{code='C2C_BENCH_SPIKE_SAMPLE';turn=$turn;sample=$slot+1;
      elapsedSeconds=[Math]::Round($elapsed,3);thresholdSeconds=$Watchdog.sampleThreshold;
      pid=$target.Id;processStartUtc=$Watchdog.processStartUtc.ToString('o');
      utc=[DateTime]::UtcNow.ToString('o');build=$Watchdog.build;dumpStatus='pending'}
    $snapshot | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $metadata
    $writer=$null
    try {
        $writer=Start-Process -FilePath $Watchdog.dumpWriter -ArgumentList @($target.Id,$Watchdog.processStartUtc.Ticks,('"' + $metadata + '"')) `
            -WindowStyle Hidden -PassThru -RedirectStandardError (Join-Path $directory.FullName 'writer.log')
        if (!$writer.WaitForExit(5000)) {
            if (!$writer.HasExited) { $writer.Kill(); $writer.WaitForExit() }
            $snapshot.dumpStatus='writer_timeout'
        } elseif ($writer.ExitCode -eq 0 -and (Test-Path -LiteralPath (Join-Path $directory.FullName 'turn-timeout.dmp'))) {
            $snapshot.dumpStatus='written'
        } else {
            $snapshot.dumpStatus='writer_failed'
            $snapshot.writerExitCode=$writer.ExitCode
        }
    } catch {
        $snapshot.dumpStatus='writer_failed'
        $snapshot.dumpError=$_.ToString()
    } finally {
        if ($writer) { $writer.Dispose() }
        $snapshot | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $metadata
    }
}
