param(
    [ValidatePattern('^[a-zA-Z][a-zA-Z0-9-]*$')][string]$Name = 'ModernMsvcX86Replay'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$workspace = Join-Path $root "Build/$Name"
$revision = '0b101470995a30d0fa93a6811706382fdc83a943'
if (Test-Path -LiteralPath $workspace) { throw "Use a fresh Build workspace name: $workspace" }
New-Item -ItemType Directory -Path $workspace -Force | Out-Null
Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'workspace') -Force |
    Copy-Item -Destination $workspace -Recurse
$archive = Join-Path $workspace 'baseline-sources.tar'
& git -C $root archive --format=tar "--output=$archive" $revision Sources
if ($LASTEXITCODE) { throw "Cannot archive the pinned source $revision" }
$source = Join-Path $workspace 'source'
New-Item -ItemType Directory -Path $source | Out-Null
& tar.exe -xf $archive -C $source --strip-components 1
if ($LASTEXITCODE) { throw 'Cannot extract the pinned Sources archive' }
Remove-Item -LiteralPath $archive
$patch = Join-Path $PSScriptRoot 'source-compat.patch'
& git -C $root apply --check "--directory=Build/$Name/source" $patch
if ($LASTEXITCODE) { throw 'The compatibility patch did not validate against the pinned source' }
& git -C $root apply "--directory=Build/$Name/source" $patch
if ($LASTEXITCODE) { throw 'Cannot apply the compatibility patch' }
Write-Output $workspace
