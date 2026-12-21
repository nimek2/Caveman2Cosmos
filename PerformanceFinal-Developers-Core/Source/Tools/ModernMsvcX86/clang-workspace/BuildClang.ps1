param(
    [ValidateRange(1,8)][int]$Jobs = 4,
    [switch]$Rebuild,
    [switch]$Lto,
    [ValidateSet('Train','Pgo')][string]$ProfileMode
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$clang = Join-Path $PSScriptRoot 'llvm/bin/clang-cl.exe'
$source = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'Sources')).Path
$native = Join-Path $PSScriptRoot $(if ($Lto) { 'native-lto' } else { 'native' })
$baseline = Join-Path $repo 'Build/MinimalAIDrawing/variants/current-viewport20-pgo/build.bff'
$legacy = Join-Path $repo 'Build/deps/Microsoft Visual C++ Toolkit 2003'
$msvc = Join-Path $repo 'Build/CrossCompilerDeterminism/msvc/bin/Hostx64/x86'
if ($ProfileMode -and (!$Lto -or !$Rebuild)) { throw 'Profile modes require -Lto -Rebuild.' }
if (!(Test-Path -LiteralPath $clang -PathType Leaf)) { throw 'Missing the portable clang-cl binary.' }
if (Get-Process oc4core,Civ4BeyondSword,Civ4BeyondSword_PitBoss,FBuild,cl,clang-cl,link,ninja -ErrorAction SilentlyContinue) {
    throw 'Game or compiler slot in use.'
}
New-Item -ItemType Directory -Force -Path $native | Out-Null
$config = Join-Path $native 'build.bff'
$bff = [IO.File]::ReadAllText($baseline).Replace('PerfFinalSnofru', 'ClangSnofru')
foreach ($entry in @{ BUILD_DIR=$native; SOURCE_DIR=$source; Compiler=$clang }.GetEnumerator()) {
    $pattern = "(?m)^\.$($entry.Key)\s*= '[^'\r\n]+'"
    if ([regex]::Matches($bff, $pattern).Count -ne 1) { throw "Unexpected build field $($entry.Key)" }
    $bff = [regex]::Replace($bff, $pattern, ".$($entry.Key) = '$($entry.Value.Replace('\','/'))'")
}
$msvcFlags = ' /GL /permissive /Zc:forScope- /Zc:wchar_t- /Zc:sizedDealloc- /Zc:threadSafeInit-'
$clangFlags = ' --target=i686-pc-windows-msvc /Zc:wchar_t- /clang:-fno-threadsafe-statics' +
    ' /clang:-fno-sized-deallocation /clang:-fms-compatibility-version=19.44' +
    ' /D__cplusplus=199711L /W0 /clang:-ferror-limit=24'
if ($Lto) {
    $clangFlags += ' /clang:-flto=full'
    $xercesMode = if ($ProfileMode) { "xerces-lto-$($ProfileMode.ToLowerInvariant())" } else { 'xerces-lto' }
    $xerces = Join-Path $PSScriptRoot "$xercesMode/XercesLib-clang-lto.lib"
} else {
    $xerces = Join-Path $PSScriptRoot 'xerces-native/XercesLib-clang.lib'
}
if (!(Test-Path -LiteralPath $xerces -PathType Leaf)) { throw 'Build Clang Xerces in the selected mode first.' }
$lld = (Join-Path $PSScriptRoot 'llvm/bin/lld-link.exe').Replace('\','/')
$bff = [regex]::Replace($bff, "(?m)^\.Linker\s*= '[^'\r\n]+'", ".Linker = '$lld'")
$bff = [regex]::Replace($bff, '"[^"\r\n]+/XercesLib-modern\.lib"', ('"{0}"' -f $xerces.Replace('\','/')))
$bff = $bff.Replace("+ ' /LTCG'", "+ ''").Replace("+ ' /TLBID:1'", "+ ''")
if ($ProfileMode -eq 'Train') {
    $clangFlags += ' /clang:-fprofile-generate /DC2C_CLANG_PGO_TRAIN=1'
} elseif ($ProfileMode -eq 'Pgo') {
    $profile = (Join-Path $PSScriptRoot 'profile/snofru-120.profdata').Replace('\','/')
    if (!(Test-Path -LiteralPath $profile -PathType Leaf)) { throw 'Merge the completed 120-turn profile first.' }
    $clangFlags += ' /clang:-fprofile-use="{0}"' -f $profile
}
if (!$bff.Contains($msvcFlags)) { throw 'Unexpected MSVC compatibility flags.' }
$bff = $bff.Replace($msvcFlags, $clangFlags).Replace("+ ' /G7'", "+ ''").Replace("+ ' /Zm200'", "+ ''").Replace("+ ' /Gm-'", "+ ''")
$headers = (Join-Path $PSScriptRoot 'legacy-include').Replace('\','/')
$bff = [regex]::Replace($bff, "(?m)^\.INCS\s*=\s*'", ('.INCS = '' /I"{0}" ' -f $headers))
if (!$bff.Contains($headers)) { throw 'Could not prepend the VC 7.1 header overlay.' }
$compilerConfig = (Join-Path $PSScriptRoot 'ClangCompilerConfig.h').Replace('\','/')
$bff = [regex]::Replace($bff, '/FI"[^"\r\n]+/LegacyCompilerConfig\.h"', ('/FI"{0}"' -f $compilerConfig))
if (!$bff.Contains($compilerConfig)) { throw 'Could not set the Clang compatibility header.' }
# FASTBuild 0.99 otherwise classifies clang-cl as the GNU-style Clang driver.
$bff = $bff.Replace('// ### FastBuild Settings ###', @'
Compiler( 'ClangClCompiler' )
{
    .Executable = '$Compiler$'
    .CompilerFamily = 'msvc'
}

// ### FastBuild Settings ###
'@)
$bff = $bff.Replace("    ObjectList( '`$ConfigName`$-Objs' )`r`n    {", "    ObjectList( '`$ConfigName`$-Objs' )`r`n    {`r`n        .Compiler = 'ClangClCompiler'")
if (!$bff.Contains(".Compiler = 'ClangClCompiler'")) {
    $bff = $bff.Replace("    ObjectList( '`$ConfigName`$-Objs' )`n    {", "    ObjectList( '`$ConfigName`$-Objs' )`n    {`n        .Compiler = 'ClangClCompiler'")
}
if (!$bff.Contains(".Compiler = 'ClangClCompiler'")) { throw 'Unexpected FastBuild ObjectList.' }
$bff = [regex]::Replace($bff, ' /USEPROFILE:PGD="[^"\r\n]+"', '')
[IO.File]::WriteAllText($config, $bff, [Text.Encoding]::ASCII)

$previous = $env:PATH
Push-Location -LiteralPath $source
try {
    $env:PATH = "$(Split-Path -Parent $clang);$msvc;$legacy\bin;$previous"
    $log = Join-Path $native 'build.log'
    $arguments = @('ClangSnofru-build','-config',$config,'-graphdb',(Join-Path $native 'build.fdb'),"-j$Jobs",'-noprogress','-nostoponerror')
    if ($Rebuild) { $arguments += '-clean' }
    & (Join-Path $repo 'Tools/FBuild.exe') @arguments *> $log
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) {
        Select-String -LiteralPath $log -Pattern 'error:|error #[0-9]+|error LNK[0-9]+' | Select-Object -First 40 | ForEach-Object Line
    }
    Get-Content -LiteralPath $log -Tail 8
    exit $exitCode
} finally {
    $env:PATH = $previous
    Pop-Location
}
