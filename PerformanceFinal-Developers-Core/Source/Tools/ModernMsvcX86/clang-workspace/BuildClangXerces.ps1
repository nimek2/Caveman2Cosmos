param(
    [ValidateRange(1,8)][int]$Jobs = 6,
    [switch]$NoLto,
    [ValidateSet('Train','Pgo')][string]$ProfileMode
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$reference = Join-Path $repo 'Build/ModernMsvcX86Abi/xerces-build/build.ninja'
$ninja = Join-Path $repo 'Build/OpenCiv4/deps/ninja/ninja.exe'
$compiler = Join-Path $PSScriptRoot 'llvm/bin/clang-cl.exe'
$librarian = Join-Path $PSScriptRoot 'llvm/bin/llvm-lib.exe'
$headers = Join-Path $PSScriptRoot 'legacy-include'
$xercesMode = if ($NoLto) { 'xerces-native' } elseif ($ProfileMode) { "xerces-lto-$($ProfileMode.ToLowerInvariant())" } else { 'xerces-lto' }
$archive = if ($NoLto) { 'XercesLib-clang.lib' } else { 'XercesLib-clang-lto.lib' }
$directory = Join-Path $PSScriptRoot $xercesMode
if ($NoLto -and $ProfileMode) { throw 'Profile modes require LTO.' }
if (Get-Process oc4core,Civ4BeyondSword,Civ4BeyondSword_PitBoss,FBuild,cl,clang-cl,link,ninja -ErrorAction SilentlyContinue) {
    throw 'Game or compiler slot in use.'
}
New-Item -ItemType Directory -Force -Path (Join-Path $directory 'obj') | Out-Null

$graph = [IO.File]::ReadAllText($reference)
$graph = [regex]::Replace($graph, '(?m)^  command = "[^"\r\n]+[\\/]cl\.exe"', ('  command = "{0}" --target=i686-pc-windows-msvc' -f $compiler))
$graph = [regex]::Replace($graph, '(?m)^  command = "[^"\r\n]+[\\/]lib\.exe"', ('  command = "{0}"' -f $librarian))
$old = '/GL /Zc:wchar_t- /permissive /Zc:forScope- /Zc:sizedDealloc- /Zc:threadSafeInit-'
$new = '/clang:-std=c++03 /Zc:wchar_t- /clang:-fno-sized-deallocation /clang:-fno-threadsafe-statics ' +
    '/clang:-fms-compatibility-version=19.44 /D__cplusplus=199711L /W0 /clang:-ferror-limit=12 ' + ('/I"{0}"' -f $headers)
if (!$NoLto) { $new = "/clang:-flto=full $new" }
if ($ProfileMode -eq 'Train') {
    $new += ' /clang:-fprofile-generate'
} elseif ($ProfileMode -eq 'Pgo') {
    $profile = Join-Path $PSScriptRoot 'profile/snofru-120.profdata'
    if (!(Test-Path -LiteralPath $profile -PathType Leaf)) { throw 'Merge the completed 120-turn profile first.' }
    $new += ' /clang:-fprofile-use="{0}"' -f $profile
}
if (!$graph.Contains($old) -or !$graph.Contains($compiler) -or !$graph.Contains($librarian)) { throw 'Unexpected archived Xerces graph.' }
$graph = $graph.Replace($old, $new).Replace('XercesLib-modern.lib', $archive)
[IO.File]::WriteAllText((Join-Path $directory 'build.ninja'), $graph, [Text.Encoding]::ASCII)
Push-Location -LiteralPath $directory
try {
    & $ninja "-j$Jobs" -k 0 *> 'build.log'
    $code = $LASTEXITCODE
    if ($code -ne 0) { Select-String -LiteralPath 'build.log' -Pattern 'error:|fatal:' | Select-Object -First 24 | ForEach-Object Line }
    Get-Content -LiteralPath 'build.log' -Tail 7
    exit $code
} finally {
    Pop-Location
}
