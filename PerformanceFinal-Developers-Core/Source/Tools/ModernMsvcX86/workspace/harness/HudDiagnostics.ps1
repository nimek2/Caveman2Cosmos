function Add-C2CHudDiagnostics([string]$Text) {
    if (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'hold-game.txt')) {
        throw 'Game launch paused by user'
    }
    $source = '. (Join-Path $PSScriptRoot "../SpikeSamples.ps1")'
    $install = ' $eventTarget=Join-Path $mod ''Assets/Python/EntryPoints/CvRandomEventInterface.py'''
    $launch = ' $process=Start-Process -FilePath (Join-Path $gameRoot ''Civ4BeyondSword.exe'')'
    $failure = ' # Keep the original failure even if a delayed DLL unload complicates cleanup.'
    $stopped = ' if($null -ne $process){$process.Refresh();if(!$process.HasExited){Stop-Process -Id $process.Id -Force;$process.WaitForExit()}}'
    $memory = '$process.PrivateMemorySize64,$process.TotalProcessorTime.TotalSeconds))'
    foreach ($anchor in $source,$install,$launch,$failure,$stopped,$memory) {
        if (!$Text.Contains($anchor)) { throw "HUD diagnostic anchor moved: $anchor" }
    }
    $Text = $Text.Replace($source, $source + "`n" + '. (Join-Path $PSScriptRoot "../HudDiagnostics.ps1")')
    $Text = $Text.Replace($install, @'
 $hudTarget=Join-Path $mod 'Assets/Python/Screens/CvMainInterface.py'
 Protect-File $hudTarget
 Install-C2CHudStyleTrace -Path $hudTarget -Output $output
'@ + "`n" + $install)
    $Text = $Text.Replace($launch, @'
 $existingNativeDumps=@(Get-ChildItem -LiteralPath $gameRoot -File -Filter 'MiniDump-*.dmp' | Select-Object -ExpandProperty Name)
 $nativeDumpStart=[DateTime]::UtcNow
'@ + "`n" + $launch)
    $Text = $Text.Replace($failure, $failure + "`n" + @'
 try { Save-C2CHudFailure -Process $process -Output $output -Failure $_ } catch { Write-Warning $_ }
'@)
    $Text = $Text.Replace($stopped, $stopped + "`n" + @'
 if($nativeDumpStart){
  try { Copy-C2CHudNativeDumps -GameRoot $gameRoot -Output $output -Start $nativeDumpStart -Existing $existingNativeDumps } catch { Write-Warning $_ }
 }
'@)
    $Text = $Text.Replace(",'PythonErr.log'", ",'PythonCallstack.log','PythonErr.log'")
    $Text = $Text.Replace('privateBytes`tCPUSeconds"', 'privateBytes`tCPUSeconds`tvirtualBytes`thandles"')
    $Text = $Text.Replace('{4:F3}",$watch.Elapsed.TotalSeconds', '{4:F3}`t{5}`t{6}",$watch.Elapsed.TotalSeconds')
    return $Text.Replace($memory, '$process.PrivateMemorySize64,$process.TotalProcessorTime.TotalSeconds,$process.VirtualMemorySize64,$process.HandleCount))')
}

function Install-C2CHudStyleTrace([string]$Path, [string]$Output) {
    $original = [IO.File]::ReadAllText($Path)
    if (!$original.Contains('screen.setStyle(') -or $original.Contains('_c2cBenchmarkSetStyle')) {
        throw 'Unexpected HUD source before installing trace'
    }
    $trace = @'

def _c2cBenchmarkSetStyle(screen, widget, style):
    try:
        return screen.setStyle(widget, style)
    except Exception:
        print "C2C_BENCH_HUD_STYLE_ERROR widget=%r style=%r" % (widget, style)
        raise
'@
    $overlay = $original.Replace('screen.setStyle(', '_c2cBenchmarkSetStyle(screen, ') + "`n" + $trace
    $encoding = [Text.UTF8Encoding]::new($false)
    [IO.File]::WriteAllText($Path, $overlay, $encoding)
    [IO.File]::WriteAllText((Join-Path $Output 'main-interface-trace.py'), $overlay, $encoding)
}

function Save-C2CHudFailure($Process, [string]$Output, $Failure) {
    $snapshot = @{utc=[DateTime]::UtcNow.ToString('o'); error=$Failure.Exception.Message}
    $status = Join-Path $Output 'status.txt'
    if (Test-Path -LiteralPath $status) { $snapshot.status = Get-Content -LiteralPath $status -Raw }
    if ($null -ne $Process) {
        try {
            $Process.Refresh()
            $snapshot.processId = $Process.Id
            if ($Process.HasExited) {
                $snapshot.exitCode = $Process.ExitCode
            } else {
                $snapshot.workingSetBytes = $Process.WorkingSet64
                $snapshot.privateBytes = $Process.PrivateMemorySize64
                $snapshot.virtualBytes = $Process.VirtualMemorySize64
                $snapshot.handles = $Process.HandleCount
            }
        } catch {
            $snapshot.processReadError = $_.Exception.Message
        }
    }
    $snapshot | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $Output 'failure-evidence.json')
}

function Copy-C2CHudNativeDumps([string]$GameRoot, [string]$Output, [DateTime]$Start, [string[]]$Existing) {
    $copied = @()
    foreach ($dump in Get-ChildItem -LiteralPath $GameRoot -File -Filter 'MiniDump-*.dmp') {
        if ($dump.Name -in $Existing -or $dump.LastWriteTimeUtc -lt $Start) { continue }
        try {
            $target = Join-Path $Output $dump.Name
            Copy-Item -LiteralPath $dump.FullName -Destination $target
            $copied += @{name=$dump.Name; size=$dump.Length; sha256=(Get-FileHash -LiteralPath $target).Hash}
        } catch {
            $copied += @{name=$dump.Name; copyError=$_.Exception.Message}
        }
    }
    ConvertTo-Json -InputObject @($copied) | Set-Content -LiteralPath (Join-Path $Output 'native-dumps.json')
}
