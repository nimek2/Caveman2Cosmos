param([ValidatePattern('^[a-z0-9][a-z0-9-]*$')][string]$Run = 'clang-train-viewports-off-120')

$ErrorActionPreference = 'Stop'
$training = Join-Path $PSScriptRoot "runs/$Run"
$manifest = Get-Content -LiteralPath (Join-Path $training 'manifest.json') -Raw | ConvertFrom-Json
$dll = Join-Path $PSScriptRoot 'variants/clang-train/CvGameCoreDLL.dll'
if ($manifest.startTurn -ne 742 -or $manifest.endTurn -ne 862 -or
    $manifest.comparedTurns.Count -ne 120 -or $manifest.dllSha256 -ne (Get-FileHash -LiteralPath $dll).Hash) {
    throw 'Expected the completed 120-turn run from the current training DLL.'
}
if ((Get-Content -LiteralPath (Join-Path $training 'drawing-options.tsv')) -notcontains "EnableViewports`t0") {
    throw 'Expected viewports off during training.'
}

$output = Join-Path $PSScriptRoot 'profile'
New-Item -ItemType Directory -Force -Path $output | Out-Null
$tool = Join-Path $PSScriptRoot 'llvm/bin/llvm-profdata.exe'
$raw = Join-Path $training 'snofru.profraw'
$merged = Join-Path $output 'snofru-120.profdata'
if (Test-Path -LiteralPath $merged) { throw 'An existing merged profile is already retained.' }
& $tool merge $raw -o $merged
if ($LASTEXITCODE -ne 0) { throw 'Could not merge the x86 profile counters.' }
$summary = & $tool show --detailed-summary $merged
if ($LASTEXITCODE -ne 0) { throw 'Could not read the merged x86 profile.' }
$summary | Set-Content -LiteralPath (Join-Path $output 'snofru-120-summary.txt')
@($raw, $merged, $dll) | ForEach-Object { Get-FileHash -LiteralPath $_ } |
    ConvertTo-Json -AsArray | Set-Content -LiteralPath (Join-Path $output 'snofru-120-hashes.json')
$summary | Select-Object -First 9
