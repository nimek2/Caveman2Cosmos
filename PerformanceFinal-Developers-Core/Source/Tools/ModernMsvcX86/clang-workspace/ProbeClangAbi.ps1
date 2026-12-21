$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$legacy = Join-Path $repo 'Build/deps/Microsoft Visual C++ Toolkit 2003'
$sdk = Join-Path $repo 'Build/deps/Microsoft SDKs/Windows/v6.0'
$msvc = Join-Path $repo 'Build/CrossCompilerDeterminism/msvc'
$game = Join-Path $repo 'Build/ForumPgo_r11687/smoke/Civ4/Beyond the Sword'
$probeSource = Join-Path $repo 'Tools/ModernMsvcX86/workspace'
$compiler = Join-Path $PSScriptRoot 'llvm/bin/clang-cl.exe'
$linker = Join-Path $msvc 'bin/Hostx64/x86/link.exe'
$directory = Join-Path $PSScriptRoot 'abi-probe'
New-Item -ItemType Directory -Force -Path $directory | Out-Null

function Invoke-ProbeTool($tool, $arguments, $log) {
    & $tool @arguments 2>&1 | Set-Content -LiteralPath $log -Encoding utf8
    if ($LASTEXITCODE -ne 0) {
        Get-Content -LiteralPath $log -Tail 50
        throw "Probe failed, exit $LASTEXITCODE from $tool"
    }
}

$original = @{}
foreach ($name in 'PATH','INCLUDE','LIB') { $original[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
Push-Location -LiteralPath $directory
try {
    $env:PATH = "$legacy\bin;$msvc\bin\Hostx64\x86;$env:PATH"
    $env:INCLUDE = "$PSScriptRoot\legacy-include;$legacy\include;$sdk\Include"
    $env:LIB = "$legacy\lib;$sdk\Lib;$msvc\lib\x86"
    $reference = Join-Path $repo 'Build/ModernMsvcX86Abi'
    $knownCaller = [IO.File]::ReadAllText((Join-Path $reference 'LegacyCaller.cpp')).Replace("`r`n", "`n")
    $callerSource = [IO.File]::ReadAllText((Join-Path $probeSource 'LegacyCaller.cpp')).Replace("`r`n", "`n")
    if ($knownCaller -cne $callerSource) { throw 'The original caller source changed.' }
    Copy-Item -LiteralPath (Join-Path $reference 'legacy-caller.exe') -Destination $directory -Force
    Invoke-ProbeTool $compiler @('--target=i686-pc-windows-msvc','/nologo','/O2','/MD','/EHsc',
        '/Zc:wchar_t-','/clang:-fms-compatibility-version=19.44','/c','/Foclang-menu.obj',
        (Join-Path $probeSource 'MenuProbe.cpp')) 'clang-compile.log'
    Invoke-ProbeTool $linker @('/nologo','/machine:x86','/dll','/out:clang-menu.dll',
        'clang-menu.obj',(Join-Path $msvc 'lib/x86/vcruntime.lib')) 'clang-link.log'
    $env:PATH = "$game;$env:PATH"
    Invoke-ProbeTool ./legacy-caller.exe @((Join-Path $directory 'clang-menu.dll')) 'legacy-caller-result.txt'
    Get-Content -LiteralPath 'legacy-caller-result.txt'
} finally {
    foreach ($name in $original.Keys) { [Environment]::SetEnvironmentVariable($name, $original[$name], 'Process') }
    Pop-Location
}
