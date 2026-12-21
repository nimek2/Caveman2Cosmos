param(
    [Parameter(Mandatory)][string]$Lab,
    [Parameter(Mandatory)][string]$Name,
    [Parameter(Mandatory)][string]$TestDll,
    [Parameter(Mandatory)][string]$Proxy,
    [Parameter(Mandatory)][string]$Hook,
    [Parameter(Mandatory)][string]$Gate,
    [string]$InputSave
)

$ErrorActionPreference = 'Stop'
$Lab = (Resolve-Path -LiteralPath $Lab).ProviderPath
$root = (Resolve-Path -LiteralPath (Join-Path $Lab '../..')).ProviderPath
$checkout = Join-Path $Lab 'checkout'
$run = Join-Path $Lab "runs/$Name"
$revision = (git -C $checkout rev-parse HEAD).Trim()
$settings = Join-Path $root 'Build/ViewportsEdge/runs/pf-909e3175f-snofru-120-05/all-benchmark-flags.json'
$flags = Get-Content -LiteralPath $settings -Raw | ConvertFrom-Json -AsHashtable
$previous = @{}
foreach ($key in [Environment]::GetEnvironmentVariables('Process').Keys) {
    if ($key -like 'C2C_*') {
        $previous[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
        [Environment]::SetEnvironmentVariable($key, [NullString]::Value, 'Process')
    }
}
foreach ($key in $flags.Keys) {
    [Environment]::SetEnvironmentVariable($key, [string]$flags[$key], 'Process')
}
$env:C2C_SAVE_MEMORY_PROBE = $Gate
if ($InputSave) { $env:C2C_SAVE_RELOAD_ONLY = '1' }

$sampleJob = Start-ThreadJob -ArgumentList $run -ScriptBlock {
    param($run)
    $metadata = Join-Path $run 'process-environment.json'
    $deadline = [DateTime]::UtcNow.AddMinutes(7)
    do {
        if ([DateTime]::UtcNow -ge $deadline) { throw 'Game PID did not appear' }
        Start-Sleep -Milliseconds 100
        try {
            $pidValue = (Get-Content -LiteralPath $metadata -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop).id
        } catch {
            $pidValue = 0
        }
    } until ($pidValue)
    $game = [Diagnostics.Process]::GetProcessById([int]$pidValue)
    $writer = [IO.StreamWriter]::new((Join-Path $run 'save-memory-samples.tsv'))
    $writer.AutoFlush = $true
    try {
        $writer.WriteLine("qpc`tprivateBytes`tworkingSetBytes`tvirtualBytes")
        while (!$game.HasExited) {
            $game.Refresh()
            try {
                $qpc = [Diagnostics.Stopwatch]::GetTimestamp()
                $writer.WriteLine(('{0}' -f $qpc).Trim('\') + "`t$($game.PrivateMemorySize64)`t$($game.WorkingSet64)`t$($game.VirtualMemorySize64)")
            } catch [InvalidOperationException] {
                if ($game.HasExited) { break }
                throw
            }
            Start-Sleep -Milliseconds 20
        }
    } finally {
        $writer.Dispose()
        $game.Dispose()
    }
}
try {
    $save = if ($InputSave) { $InputSave } else { Join-Path $root 'RecoveredSaves_2026-10-15/Snofru_Atomic.CivBeyondSwordSave' }
    $argsForRun = @{
        Repository = $checkout
        SourceCommit = $revision
        Save = $save
        Dll = $TestDll
        Name = $Name
        OutputRoot = Join-Path $Lab 'runs'
        AssetRepository = Join-Path $Lab 'assets'
        GameRoot = Join-Path $root 'Build/ForumPgo_r11687/smoke/Civ4/Beyond the Sword'
        BenchmarkHook = $Hook
        Rounds = 7
        MeasuredTurns = 4
        WindowWidth = 1024
        WindowHeight = 768
        FrameRateCap = 120
        EnableViewportBeforeBugInit = $true
        StartupViewportWidth = 40
        StartupViewportHeight = 26
        StateOnly = [bool]$InputSave
        StartupTimeoutSeconds = 600
        TurnTimeoutSeconds = 150
        CompactFailureLogs = $true
        ExpectedSaveCodec = (Get-FileHash -LiteralPath $Proxy).Hash
        SaveCodecReplacement = $Proxy
        SaveCodecDependency = Join-Path $Lab 'delta-save-four/zlib12.dll'
        ReuseBackupRun = Join-Path $Lab 'runs/v15-sparse-plots-b'
    }
    & (Join-Path $root 'Build/PerformanceFinalRolling120/x86-determinism-3f6e90bc4/harness/controller/RunReference.ps1') @argsForRun
    if (!(Test-Path -LiteralPath (Join-Path $run 'save-times.tsv'))) { throw 'Missing save measurements' }
} finally {
    if (!(Wait-Job $sampleJob -Timeout 12)) { Stop-Job $sampleJob }
    Receive-Job $sampleJob -ErrorAction Continue
    Remove-Job $sampleJob -Force
    foreach ($key in @([Environment]::GetEnvironmentVariables('Process').Keys)) {
        if ($key -like 'C2C_*') {
            [Environment]::SetEnvironmentVariable($key, [NullString]::Value, 'Process')
        }
    }
    foreach ($key in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($key, $previous[$key], 'Process')
    }
}
