param(
    [string]$SourceDirectory,
    [ValidateRange(1,8)][int]$Jobs = 4,
    [ValidateSet('Lto','Train','Pgo')][string]$Mode = 'Lto'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$baseline = Join-Path $PSScriptRoot 'LegacyBuild.bff'
if (!$SourceDirectory) {
    $SourceDirectory = Join-Path $PSScriptRoot 'source'
}
$source = (Resolve-Path -LiteralPath $SourceDirectory).Path
$build = Join-Path $PSScriptRoot 'native'
$modern = Join-Path $PSScriptRoot 'msvc'
$modernBin = Join-Path $modern 'bin/Hostx64/x86'
$deps = Join-Path $root 'Build/deps'
$legacy = Join-Path $deps 'Microsoft Visual C++ Toolkit 2003'
$legacyBin = Join-Path $legacy 'bin'
$sdk = Join-Path $deps 'Microsoft SDKs/Windows/v6.0'
New-Item -ItemType Directory -Path $build -Force | Out-Null
$config = Join-Path $build 'build.bff'
$bff = [IO.File]::ReadAllText($baseline)
foreach ($setting in @{BUILD_DIR=$build; SOURCE_DIR=$source; TOOLKIT=$legacy; PSDK=$sdk; BOOST_PATH=$deps;
                       Compiler=(Join-Path $modernBin 'cl.exe');
                       Linker=(Join-Path $modernBin 'link.exe')}.GetEnumerator()) {
    $pattern = "(?m)^\.$($setting.Key)\s*= '[^'\r\n]+'"
    if ([regex]::Matches($bff,$pattern).Count -ne 1) { throw "Unexpected build field $($setting.Key)" }
    $bff = [regex]::Replace($bff,$pattern,".$($setting.Key) = '$($setting.Value.Replace('\','/'))'")
}
$original = "    .CLOptions + ' /DC2C_PERFORMANCE_PORT_TEST'"
$compat = (Join-Path $PSScriptRoot 'LegacyCompilerConfig.h').Replace('\','/')
$boostCompat = (Join-Path $PSScriptRoot 'compat').Replace('\','/')
$bff = $bff.Replace('''$PROJECT_INCS$ $GLOBAL_INCS$''', (' '' /I"{0}" $PROJECT_INCS$ $GLOBAL_INCS$''' -f $boostCompat))
$compilerOption = ('    .CLOptions + '' /DC2C_PERFORMANCE_PORT_TEST /GL /permissive /Zc:forScope- /Zc:wchar_t- ' +
    '/Zc:sizedDealloc- /Zc:threadSafeInit- /FI"{0}"''') -f $compat
$bff = $bff.Replace($original,
    $compilerOption)
$vcruntime = (Join-Path $modern 'lib/x86/vcruntime.lib').Replace('\','/')
$oldCrtSource = (Join-Path $legacyBin '../lib/msvcrt.lib').Replace('\','/')
$oldCrt = (Join-Path $build 'msvcrt71-compat.lib').Replace('\','/')
if (!(Test-Path -LiteralPath $oldCrt)) {
    # The modern array cleanup object exports both the signed and unsigned
    # count overloads, so keep only its copy of the old signed overload.
    & (Join-Path $modernBin 'lib.exe') /NOLOGO '/REMOVE:build\intel\dll_obj\ehvecdtr.obj' "/OUT:$oldCrt" $oldCrtSource
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the isolated legacy CRT archive.' }
}
$newCrt = (Join-Path $modern 'lib/x86/msvcrt.lib').Replace('\','/')
$ucrtDir = (Join-Path $root 'Build/OpenCiv4/deps/msvc/Windows Kits/10/Lib/10.0.26100.0/ucrt/x86').Replace('\','/')
$xerces = (Join-Path $PSScriptRoot 'xerces-build/XercesLib-modern.lib').Replace('\','/')
if (!(Test-Path -LiteralPath $xerces -PathType Leaf)) { throw 'Run BuildXerces.py before linking the DLL.' }
$bff = $bff.Replace(' XercesLib-3.1.1-x86-windows-vc-7.1.lib', (' "{0}" ws2_32.lib' -f $xerces))
$configName = "    .ConfigName = 'PerfFinalSnofru'"
$runtimeOption = ('    .LDOptions + '' /NODEFAULTLIB:msvcrt.lib "{0}" "{1}" "{2}" ' +
    '/LIBPATH:"{3}" ucrt.lib /ALTERNATENAME:_terminate=?terminate@@YAXXZ''') -f $oldCrt, $newCrt, $vcruntime, $ucrtDir
if ($Mode -ne 'Lto') {
    $profile = Join-Path $PSScriptRoot 'profile'
    New-Item -ItemType Directory -Force -Path $profile | Out-Null
    $pgd = (Join-Path $profile 'CvGameCoreDLL.pgd').Replace('\','/')
    $modernLib = (Join-Path $modern 'lib/x86').Replace('\','/')
    $switch = if ($Mode -eq 'Train') { '/FASTGENPROFILE' } else { '/USEPROFILE' }
    if ($Mode -eq 'Pgo' -and (!(Test-Path -LiteralPath $pgd) -or
        !(Test-Path -LiteralPath (Join-Path $profile 'CvGameCoreDLL!1.pgc')))) {
        throw 'Missing the PGD or the measured training profile.'
    }
    $runtimeOption = $runtimeOption.TrimEnd("'") + (' /LIBPATH:"{0}" {1}:PGD="{2}"''' -f $modernLib,$switch,$pgd)
}
$bff = $bff.Replace($configName, ($configName + [Environment]::NewLine + $runtimeOption))
[IO.File]::WriteAllText($config,$bff,[Text.Encoding]::ASCII)
$arguments = @('PerfFinalSnofru-build', '-config', $config, '-graphdb', (Join-Path $build 'build.fdb'),
    "-j$Jobs", '-noprogress')
$previousPath = $env:PATH
$previousVersion = [Environment]::GetEnvironmentVariable('C2C_VERSION', 'Process')
Push-Location -LiteralPath $source
try {
    $env:PATH = "$modernBin;$legacyBin;$env:PATH"
    [Environment]::SetEnvironmentVariable('C2C_VERSION', [NullString]::Value, 'Process')
    & (Join-Path $root 'Tools/FBuild.exe') @arguments *> (Join-Path $build 'build.log')
    $result = $LASTEXITCODE
    $log = Join-Path $build 'build.log'
    if ($result -ne 0) { Select-String -LiteralPath $log -Pattern '(?:fatal )?error [CL][0-9]+' | Select-Object -First 24 | ForEach-Object Line }
    Get-Content -LiteralPath $log -Tail 8
    if ($result -ne 0) { exit $result }
    $variant = Join-Path $PSScriptRoot ('variants/' + $Mode.ToLowerInvariant())
    New-Item -ItemType Directory -Path $variant -Force | Out-Null
    $target = Join-Path $build 'PerfFinalSnofru'
    foreach ($file in 'CvGameCoreDLL.dll','CvGameCoreDLL.pdb') {
        Copy-Item -LiteralPath (Join-Path $target $file) -Destination $variant -Force
    }
    Copy-Item -LiteralPath $log -Destination (Join-Path $variant 'build.log') -Force
    Copy-Item -LiteralPath $config -Destination (Join-Path $variant 'build.bff') -Force
} finally {
    $env:PATH = $previousPath
    [Environment]::SetEnvironmentVariable('C2C_VERSION', $previousVersion, 'Process')
    Pop-Location
}
