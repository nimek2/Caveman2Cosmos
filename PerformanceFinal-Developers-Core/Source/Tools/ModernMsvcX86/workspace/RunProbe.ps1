param([string]$GameRoot = 'C:/GOG Games/Civilization IV Complete/Civ4/Beyond the Sword')

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$legacy = Join-Path $root 'Build/deps/Microsoft Visual C++ Toolkit 2003'
$legacySdk = Join-Path $root 'Build/deps/Microsoft SDKs/Windows/v6.0'
$modern = Join-Path $PSScriptRoot 'msvc'
$shared = Join-Path $root 'Build/OpenCiv4/deps/msvc'
$modernInclude = Join-Path $shared 'VC/Tools/MSVC/14.44.35207/include'
$modernSdk = Join-Path $shared 'Windows Kits/10'
$version = '10.0.26100.0'
$game = Join-Path $GameRoot 'Civ4BeyondSword.exe'
$dumpbin = Join-Path $modern 'bin/Hostx64/x86/dumpbin.exe'

function Invoke-ProbeTool($tool, $arguments, $log) {
    & $tool @arguments *> $log
    if ($LASTEXITCODE -ne 0) {
        Get-Content -LiteralPath $log
        throw "Probe build failed, exit $LASTEXITCODE from $tool"
    }
}

$originalEnvironment = @{}
foreach ($name in 'PATH','INCLUDE','LIB') {
    $originalEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
Push-Location -LiteralPath $PSScriptRoot
try {
    $env:PATH = (Join-Path $legacy 'bin') + ';' + $env:PATH
    $env:INCLUDE = @((Join-Path $legacy 'include'), (Join-Path $legacySdk 'Include')) -join ';'
    $env:LIB = @((Join-Path $legacy 'lib'), (Join-Path $legacySdk 'Lib')) -join ';'
    $legacyCompiler = Join-Path $legacy 'bin/cl.exe'
    Invoke-ProbeTool $legacyCompiler @('/nologo','/O2','/MD','/EHsc','/LD','/Folegacy-menu.obj',
        '/Felegacy-menu.dll','MenuProbe.cpp') 'legacy-dll-build.log'
    Invoke-ProbeTool $legacyCompiler @('/nologo','/O2','/MD','/EHsc','/Folegacy-caller.obj',
        '/Felegacy-caller.exe','LegacyCaller.cpp') 'legacy-caller-build.log'

    $modernBin = Join-Path $modern 'bin/Hostx64/x86'
    $env:PATH = "$modernBin;$env:PATH"
    $env:INCLUDE = @($modernInclude, (Join-Path $modernSdk "Include/$version/ucrt"),
        (Join-Path $modernSdk "Include/$version/shared"), (Join-Path $modernSdk "Include/$version/um")) -join ';'
    $env:LIB = @((Join-Path $modern 'lib/x86'), (Join-Path $modernSdk "Lib/$version/ucrt/x86"),
        (Join-Path $modernSdk "Lib/$version/um/x86"), (Join-Path $legacySdk 'Lib'),
        (Join-Path $legacy 'lib')) -join ';'
    Invoke-ProbeTool (Join-Path $modernBin 'cl.exe') @('/nologo','/O2','/MT','/EHsc','/LD','/DNDEBUG',
        '/D_ITERATOR_DEBUG_LEVEL=0','/Fomodern-menu.obj','/Femodern-menu.dll','MenuProbe.cpp') 'modern-dll-build.log'

    $env:INCLUDE = @((Join-Path $legacy 'include'), (Join-Path $legacySdk 'Include')) -join ';'
    $env:LIB = @((Join-Path $legacy 'lib'), (Join-Path $legacySdk 'Lib'), (Join-Path $modern 'lib/x86')) -join ';'
    Invoke-ProbeTool (Join-Path $modernBin 'cl.exe') @('/nologo','/O2','/MD','/EHsc','/permissive',
        '/Zc:wchar_t-','/Zc:forScope-','/c','/Fomodern-with-legacy-headers.obj','MenuProbe.cpp') 'modern-with-legacy-headers.log'
    Invoke-ProbeTool (Join-Path $modernBin 'link.exe') @('/NOLOGO','/DLL','/OUT:modern-legacy-crt.dll',
        'modern-with-legacy-headers.obj',(Join-Path $modern 'lib/x86/vcruntime.lib')) 'modern-legacy-bridge-link.log'

    $asmOptions = @('/nologo','/O2','/MD','/EHsc','/c','/FA')
    Invoke-ProbeTool $legacyCompiler ($asmOptions + @('/FaArtTagLegacy.asm','/FoArtTagLegacy.obj','ArtTagProbe.cpp')) 'legacy-art-tag-build.log'
    Invoke-ProbeTool (Join-Path $modernBin 'cl.exe') ($asmOptions + @('/permissive',
        '/FaArtTagModern.asm','/FoArtTagModern.obj','ArtTagProbe.cpp')) 'modern-art-tag-build.log'

    & $dumpbin /imports:CvGameCoreDLL.dll $game *> 'civ4-imports.txt'
    if ($LASTEXITCODE -ne 0) { throw 'Could not inspect the original Civ4 imports' }
    $symbol = '?getScene@CvMainMenuInfo@@QBE?AV?$basic_string@DU?$char_traits@D@std@@V?$allocator@D@2@@std@@XZ'
    if (!(Select-String -LiteralPath 'civ4-imports.txt' -Pattern $symbol -SimpleMatch -Quiet)) {
        throw 'The original executable does not import the tested symbol'
    }
    foreach ($build in 'legacy', 'modern') {
        & $dumpbin /headers /exports "$build-menu.dll" *> "$build-dll-headers.txt"
        & ./legacy-caller.exe (Join-Path $PSScriptRoot "$build-menu.dll") *> "$build-result.txt"
        $result = $LASTEXITCODE
        Write-Output "$build DLL: exit $result"
        Get-Content -LiteralPath "$build-result.txt"
        if (($build -eq 'legacy' -and $result -ne 0) -or ($build -eq 'modern' -and $result -notin 0,4)) {
            throw "Unexpected $build probe failure: $result"
        }
    }
    Invoke-ProbeTool ./legacy-caller.exe @((Join-Path $PSScriptRoot 'modern-legacy-crt.dll')) 'modern-legacy-bridge-result.txt'
    Get-Content -LiteralPath 'modern-legacy-bridge-result.txt'
} finally {
    foreach ($name in $originalEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($name, $originalEnvironment[$name], 'Process')
    }
    Pop-Location
}
