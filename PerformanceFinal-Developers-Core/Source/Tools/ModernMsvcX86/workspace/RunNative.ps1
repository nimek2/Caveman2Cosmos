param(
    [Parameter(Mandatory)][string]$Dll,
    [Parameter(Mandatory)][ValidatePattern('^[a-z0-9][a-z0-9-]*$')][string]$Name,
    [ValidateRange(2,120)][int]$Turns = 4,
    [ValidateRange(120,1200)][int]$StartupTimeout = 240,
    [string]$GameRoot = 'C:/GOG Games/Civilization IV Complete/Civ4/Beyond the Sword',
    [string]$Checkout,
    [string]$AssetRepository,
    [string]$Save,
    [switch]$Train
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$audit = Join-Path $root 'Build/PerformanceFinalAudit_2026-11-10'
if (!$Checkout) { $Checkout = Join-Path $audit 'checkout' }
if (!$Save) { $Save = Join-Path $root 'RecoveredSaves_2026-10-15/Snofru_Atomic.CivBeyondSwordSave' }
if (!$AssetRepository) { $AssetRepository = Join-Path $audit 'final-120/assets-x86' }
$dllPath = (Resolve-Path -LiteralPath $Dll).Path
$dllHash = (Get-FileHash -LiteralPath $dllPath).Hash
$gameHash = (Get-FileHash -LiteralPath (Join-Path $GameRoot 'Civ4BeyondSword.exe')).Hash
$hook = Join-Path $PSScriptRoot $(if ($Turns -eq 120 -and !$Train) { 'x86-stack-off-state-hook.py' } else { 'x86-stack-off-hook.py' })
$controller = Join-Path $PSScriptRoot 'harness/controller/RunReference.ps1'
$outputRoot = Join-Path $PSScriptRoot 'runs'
$expectedSave = '0744E0047E5D7DB0493DBFAA3058F2EC78F9D32160B24C3AA1991E4AFE887226'
$sourceCommit = '0b101470995a30d0fa93a6811706382fdc83a943'
if ((Get-FileHash -LiteralPath $save).Hash -ne $expectedSave -or
    (& git -C $checkout rev-parse HEAD).Trim() -ne $sourceCommit) {
    throw 'Unexpected source baseline or Snofru save.'
}
if (Get-Process Civ4BeyondSword,oc4core,FBuild,cl,link,ninja,MSBuild -ErrorAction SilentlyContinue) {
    throw 'A game or build is already running.'
}
$options = @{
    Repository = $Checkout; AssetRepository = $AssetRepository; SourceCommit = $sourceCommit
    Dll = $dllPath; Save = $Save; Name = $Name; OutputRoot = $outputRoot; GameRoot = $GameRoot
    BenchmarkHook = $hook; Rounds = $Turns + 3; MeasuredTurns = $Turns
    WindowWidth = 1024; WindowHeight = 768; TurnTimeoutSeconds = 240; StartupTimeoutSeconds = $StartupTimeout
}
$originalEnvironment = @{}
try {
    foreach ($key in @([Environment]::GetEnvironmentVariables('Process').Keys | Where-Object {$_ -like 'C2C_*'})) {
        $originalEnvironment[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
        [Environment]::SetEnvironmentVariable($key, [NullString]::Value, 'Process')
    }
    if ($Train) {
        $profile = Join-Path $PSScriptRoot 'profile'
        $pgc = Join-Path $profile 'CvGameCoreDLL!1.pgc'
        if (!(Test-Path -LiteralPath (Join-Path $profile 'CvGameCoreDLL.pgd')) -or (Test-Path -LiteralPath $pgc)) {
            throw 'Expected a fresh instrumented PGD and no existing training capture.'
        }
        $pgtools = Join-Path $PSScriptRoot 'msvc/bin/Hostx86/x86'
        foreach ($key in 'PATH','VCPROFILE_PATH','C2C_NATIVE_PGOSWEEP','C2C_NATIVE_PGC') {
            if (!$originalEnvironment.ContainsKey($key)) {
                $originalEnvironment[$key] = [Environment]::GetEnvironmentVariable($key,'Process')
            }
        }
        $env:PATH = "$pgtools;$env:PATH"
        $env:VCPROFILE_PATH = $profile
        $env:C2C_NATIVE_PGOSWEEP = Join-Path $pgtools 'pgosweep.exe'
        $env:C2C_NATIVE_PGC = $pgc
        $source = [IO.File]::ReadAllText($controller)
        $anchor = '  if($turn -ge $start+$MeasuredTurns){'
        if ([regex]::Matches($source,[regex]::Escape($anchor)).Count -ne 1) {
            throw 'Unexpected completion block in the benchmark controller.'
        }
        $sweep = @'
    & $env:C2C_NATIVE_PGOSWEEP ('/pid:'+$process.Id) $dllTarget $env:C2C_NATIVE_PGC *> (Join-Path $output 'pgosweep.log')
    if ($LASTEXITCODE -ne 0 -or !(Test-Path -LiteralPath $env:C2C_NATIVE_PGC -PathType Leaf)) {
        Get-Content -LiteralPath (Join-Path $output 'pgosweep.log')
        throw 'PGO training completed its turns but did not produce a capture.'
    }
'@
        $source = $source.Replace($anchor, $anchor + [Environment]::NewLine + $sweep)
        $controller = Join-Path (Split-Path -Parent $controller) 'RunModernNativePgo.ps1'
        [IO.File]::WriteAllText($controller,$source,[Text.UTF8Encoding]::new($false))
    }
    & $controller @options
} finally {
    foreach ($key in $originalEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($key, $originalEnvironment[$key], 'Process')
    }
}

$run = Join-Path $outputRoot $Name
$manifest = Get-Content -LiteralPath (Join-Path $run 'manifest.json') -Raw | ConvertFrom-Json
$witness = @(Get-Content -LiteralPath (Join-Path $run 'stack-promotions.tsv'))
$end = 742 + $Turns
$expectedWitness = @(742..$end | ForEach-Object { $_.ToString() + [char]9 + '0' })
if ($manifest.startTurn -ne 742 -or $manifest.endTurn -ne $end -or $manifest.dllSha256 -ne $dllHash -or
    ($witness -join ',') -ne ($expectedWitness -join ',')) {
    throw 'Incomplete native run or unexpected game settings.'
}
if ($Turns -eq 120 -and !$Train) {
    foreach ($boundary in 742,862) {
        $file = Get-Item -LiteralPath (Join-Path $run "decision-state-T$boundary.txt")
        if (!$file.Length) { throw "Missing detailed state at T$boundary." }
    }
}
@{sourceBaseline=$sourceCommit; experimentalSource=(Join-Path $PSScriptRoot 'source'); dll=$dllPath; dllSha256=$dllHash; gameExeSha256=$gameHash} |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $run 'experimental-build.json') -Encoding UTF8
