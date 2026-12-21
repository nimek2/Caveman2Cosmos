param(
    [string]$Repository = (Get-Location).Path,
    [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9-]*$')][string]$Name = 'ClangClX86Replay',
    [string]$LlvmArchive,
    [string]$Python = 'python'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $Repository).Path
$build = Join-Path $root 'Build'
$workspace = Join-Path $build $Name
$revision = '15a486dfccb34de1e2b54ab50b7013f560d277ee'
if (!(Test-Path -LiteralPath (Join-Path $build 'deps') -PathType Container)) {
    throw 'Use the original C2C workspace containing the saved x86 build dependencies.'
}
if (Test-Path -LiteralPath $workspace) { throw 'Use a new Clang workspace name.' }
$llvmPackage = 'clang+llvm-21.1.8-x86_64-pc-windows-msvc'
if (!$LlvmArchive) { $LlvmArchive = Join-Path $build "ClangClX86/$llvmPackage.tar.xz" }
$llvmHash = '749D22F565FCD5718DBED06512572D0E5353B502C03FE1F7F17EE8B8ACA21A47'
if ((Get-FileHash -LiteralPath $LlvmArchive -Algorithm SHA256).Hash -ne $llvmHash) {
    throw 'Unexpected LLVM archive hash.'
}

New-Item -ItemType Directory -Path $workspace | Out-Null
Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'clang-workspace') -File |
    Copy-Item -Destination $workspace
$sourceArchive = Join-Path $workspace 'source.tar'
& git -C $root archive --format=tar "--output=$sourceArchive" $revision Sources
if ($LASTEXITCODE) { throw 'Cannot archive the pinned Sources tree.' }
& tar.exe -xf $sourceArchive -C $workspace
if ($LASTEXITCODE) { throw 'Cannot extract the pinned Sources tree.' }
$patch = Join-Path $PSScriptRoot 'clang-source-compat.patch'
& git -C $root apply --check --whitespace=nowarn "--directory=Build/$Name" $patch
if ($LASTEXITCODE) { throw 'The Clang compatibility patch failed validation.' }
& git -C $root apply --whitespace=nowarn "--directory=Build/$Name" $patch
if ($LASTEXITCODE) { throw 'Cannot apply the Clang compatibility patch.' }
Remove-Item -LiteralPath $sourceArchive
@{sourceCommit=$revision} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $workspace 'source-identity.json')

$settings = Join-Path $workspace 'settings'
Copy-Item -LiteralPath (Join-Path $build 'PagerSnofru120/settings') -Destination $settings -Recurse
$openingFiles = @('Assets/Python/EntryPoints/CvScreensInterface.py','Assets/Python/Screens/CvScreenEnums.py')
& git -C $root archive --format=tar "--output=$sourceArchive" $revision @openingFiles
if ($LASTEXITCODE) { throw 'Cannot archive the pinned opening-view assets.' }
& tar.exe -xf $sourceArchive -C $settings
if ($LASTEXITCODE) { throw 'Cannot extract the pinned opening-view assets.' }
Remove-Item -LiteralPath $sourceArchive

$llvm = Join-Path $workspace 'llvm'
New-Item -ItemType Directory -Path $llvm | Out-Null
$llvmMembers = @('bin/clang.exe','bin/clang-cl.exe','bin/lld.exe','bin/lld-link.exe',
    'bin/llvm-lib.exe','bin/llvm-profdata.exe','bin/llvm-readobj.exe','bin/llvm-objcopy.exe','lib/clang/21')
$members = @($llvmMembers | ForEach-Object { "$llvmPackage/$_" })
& tar.exe -xf $LlvmArchive -C $llvm --strip-components 1 @members
if ($LASTEXITCODE) { throw 'Cannot extract the pinned LLVM tools.' }
& $Python (Join-Path $workspace 'PrepareLegacyHeaders.py')
if ($LASTEXITCODE) { throw 'Cannot prepare the VC 7.1 header overlay.' }
Write-Output $workspace
