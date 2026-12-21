param(
    [Parameter(Mandatory)][string]$Lab,
    [ValidateSet('capture','load')][string]$Mode = 'capture',
    [string]$Name,
    [string]$InputSave,
    [int]$Turn = 0,
    [string]$WarmFrom,
    [int]$WarmFromTurn = 745,
    [int]$WarmTargetTurn = 746,
    [string]$ToolBuild,
    [string]$Python = 'python.exe',
    [string]$Zstd,
    [string]$TestDll
)

$ErrorActionPreference = 'Stop'
$Lab = (Resolve-Path -LiteralPath $Lab).ProviderPath
$root = (Resolve-Path -LiteralPath (Join-Path $Lab '../..')).ProviderPath
if (!$Name) { $Name = "v16-shared-$Mode" }
if ($Name -notmatch '^[a-z0-9][a-z0-9-]+$') { throw 'Invalid run name.' }
if (!$ToolBuild) { $ToolBuild = Join-Path $root 'Build/SharedSaveV16' }
$ToolBuild = (Resolve-Path -LiteralPath $ToolBuild).ProviderPath
if (!$Zstd) { $Zstd = Join-Path $Lab 'delta-save-four/upstream/zstd-v1.5.7-win32/zstd.exe' }
$Zstd = (Resolve-Path -LiteralPath $Zstd).ProviderPath
if (!$TestDll) { $TestDll = Join-Path $Lab 'save-v15-sparse-plots/use/CvGameCoreDLL.dll' }
$engine = Join-Path $root 'Build/ForumPgo_r11687/smoke/Civ4/Beyond the Sword/Civ4BeyondSword.exe'
if ((Get-FileHash -LiteralPath $engine).Hash -ne '90DBDBDCBD6C631C9D575881D0241D9A2012B1A5957BACBE68212745DA22174E') {
    throw 'Unexpected private EXE.'
}
$run = Join-Path $Lab "runs/$Name"
if (Test-Path -LiteralPath $run) { throw 'Use a fresh run name.' }
$tag = 'Local\C2CRawSave-' + [Guid]::NewGuid().ToString('N')
$ready = Join-Path $ToolBuild "$Name.ready"
if (Test-Path -LiteralPath $ready) { throw 'The worker readiness file already exists.' }
$params = @{
    Lab = $Lab
    Name = $Name
    TestDll = $TestDll
    Proxy = Join-Path $ToolBuild 'zlib1.dll'
    Gate = Join-Path $ToolBuild '_c2c_memory_phase.pyd'
    Hook = Join-Path $Lab 'benchmark-hook.py'
}
$environment = 'BTS_C2C_RAW_SAVE_TAG', 'BTS_C2C_RAW_LOAD_TAG', 'BTS_C2C_ZSTD', 'BTS_C2C_WARM_TARGET',
    'BTS_C2C_WARM_SOURCE_TURN', 'BTS_C2C_WARM_TARGET_TURN', 'PYTHONDONTWRITEBYTECODE'
$previous = @{}
foreach ($key in $environment) { $previous[$key] = [Environment]::GetEnvironmentVariable($key, 'Process') }
$job = $null
$command = $null
try {
    Remove-Item Env:BTS_C2C_RAW_SAVE_TAG, Env:BTS_C2C_RAW_LOAD_TAG -ErrorAction SilentlyContinue
    $env:BTS_C2C_ZSTD = $Zstd
    $env:PYTHONDONTWRITEBYTECODE = '1'
    if ($Mode -eq 'capture') {
        if ($InputSave -or $Turn -or $WarmFrom) { throw 'Capture uses the original Snofru checkpoint sequence.' }
        $env:BTS_C2C_RAW_SAVE_TAG = $tag
        $text = Get-Content -LiteralPath $params.Hook -Raw
        $call = '    game.saveGame(path)'
        if ([regex]::Matches($text, [regex]::Escape($call)).Count -ne 1) {
            throw 'Expected one native save call in the benchmark hook.'
        }
        $replacement = @'
    if not _saveProbe.capture_begin(os.environ['BTS_C2C_RAW_SAVE_TAG'], turn):
        raise RuntimeError('Could not open the free shared save slot')
    try:
        game.saveGame(path)
    finally:
        if not _saveProbe.capture_end():
            raise RuntimeError('Raw stream capture did not complete')
'@
        $params.Hook = Join-Path $ToolBuild "$Name-hook.py"
        $text.Replace($call, $replacement) | Set-Content -LiteralPath $params.Hook -Encoding ascii
        $command = @('capture-worker', $run, $tag, $ready, '--continuous')
    } else {
        if (!$InputSave) { throw 'Specify the archive or native save for loading.' }
        $source = (Resolve-Path -LiteralPath $InputSave).ProviderPath
        $params.InputSave = $source
        $head = New-Object byte[] 12
        $stream = [IO.File]::OpenRead($source)
        try { $n = $stream.Read($head, 0, 12) } finally { $stream.Dispose() }
        if ($n -eq 12 -and [Text.Encoding]::ASCII.GetString($head) -eq 'C2C-RAW-SAVE') {
            $env:BTS_C2C_RAW_LOAD_TAG = $tag
            $shell = Join-Path $ToolBuild "$Name-shell.CivBeyondSwordSave"
            $proof = Join-Path $ToolBuild "$Name-consumed.json"
            $command = @('prepare-loader', $source, $tag, $shell, $ready, $proof)
            if ($Turn) { $command += @('--turn', $Turn) }
            $params.InputSave = $shell
        } elseif ($Turn) {
            throw 'Turn selection requires a shared-stream archive.'
        }
    }
    if ($WarmFrom) {
        if ($WarmFromTurn -eq $WarmTargetTurn -or ($Turn -and $Turn -ne $WarmTargetTurn)) {
            throw 'Warm load requires a different source turn and a matching target turn.'
        }
        $env:BTS_C2C_WARM_TARGET = $params.InputSave
        $env:BTS_C2C_WARM_SOURCE_TURN = [string]$WarmFromTurn
        $env:BTS_C2C_WARM_TARGET_TURN = [string]$WarmTargetTurn
        $params.InputSave = (Resolve-Path -LiteralPath $WarmFrom).ProviderPath
        $text = Get-Content -LiteralPath $params.Hook -Raw
        $warmHook = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'WarmHook.py') -Raw
        $params.Hook = Join-Path $ToolBuild "$Name-hook.py"
        "$text`n$warmHook" | Set-Content -LiteralPath $params.Hook -Encoding ascii
    }
    if ($command) {
        $stdout = Join-Path $ToolBuild "$Name-worker.log"
        $stderr = Join-Path $ToolBuild "$Name-worker.err.log"
        $arguments = @((Join-Path $PSScriptRoot 'SharedSave.py')) + $command
        $job = Start-Process -FilePath $Python -ArgumentList (($arguments | ForEach-Object { '"' + $_ + '"' }) -join ' ') -PassThru -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr
        $deadline = [DateTime]::UtcNow.AddSeconds(45)
        while (!(Test-Path -LiteralPath $ready)) {
            if ($job.HasExited -or [DateTime]::UtcNow -ge $deadline) {
                Get-Content -LiteralPath $stderr -ErrorAction SilentlyContinue
                throw 'Shared-memory worker did not prepare the slot.'
            }
            Start-Sleep -Milliseconds 30
        }
    }
    & (Join-Path $PSScriptRoot 'RunSnofru.ps1') @params
    if ($job) {
        if (!$job.WaitForExit(20000) -or $job.ExitCode -ne 0) {
            Get-Content -LiteralPath $stderr -ErrorAction SilentlyContinue
            throw 'Shared save worker did not complete.'
        }
        Get-Content -LiteralPath $stdout
    }
    if (!(Test-Path -LiteralPath (Join-Path $run 'installation-integrity.json'))) {
        throw 'Private game restoration not verified.'
    }
} finally {
    foreach ($key in $environment) {
        $value = $previous[$key]
        if ($null -eq $value) { [Environment]::SetEnvironmentVariable($key, [NullString]::Value, 'Process') }
        else { [Environment]::SetEnvironmentVariable($key, $value, 'Process') }
    }
    if ($job) {
        if (!$job.HasExited) { Stop-Process -Id $job.Id; $job.WaitForExit() }
        $job.Dispose()
    }
}
