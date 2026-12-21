param(
    [Parameter(Mandatory)][string]$WorkspaceRoot,
    [string]$Output
)

$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath $WorkspaceRoot).ProviderPath
if (!$Output) { $Output = Join-Path $root 'Build/SharedSaveV16' }
$null=New-Item -ItemType Directory -Force -Path $Output
$Output=(Resolve-Path -LiteralPath $Output).ProviderPath
$llvm=Join-Path $root 'Build/PerformanceFinalClang23_2026-11-25/llvm/bin'
$tool=Join-Path $root 'Build/OpenCiv4/deps/msvc'
$vc=Join-Path $tool 'VC/Tools/MSVC/14.44.35207'
$kits=Join-Path $tool 'Windows Kits/10'
$version='10.0.26100.0'
$incs=@("/I$vc/include","/I$kits/Include/$version/ucrt","/I$kits/Include/$version/shared","/I$kits/Include/$version/um")
$msvcLib=Join-Path $vc 'lib/x86'
if (!(Test-Path -LiteralPath $msvcLib)) { $msvcLib=Join-Path $root 'Build/CrossCompilerDeterminism/msvc/lib/x86' }
$libs=@("/libpath:$msvcLib","/libpath:$kits/Lib/$version/ucrt/x86","/libpath:$kits/Lib/$version/um/x86")
$legacy=Join-Path $root 'Build/deps/Microsoft Visual C++ Toolkit 2003/lib/msvcrt.lib'
$cc=Join-Path $llvm 'clang-cl.exe'
$link=Join-Path $llvm 'lld-link.exe'
& $cc '--target=i686-pc-windows-msvc' /nologo /W0 /Zl /GS- /O2 @incs /c "/Fo$Output/StreamProxy.obj" "$PSScriptRoot/StreamProxy.c"
if ($LASTEXITCODE) {throw 'Stream proxy compile failed'}
& $link /dll /noentry /nodefaultlib @libs "/out:$Output/zlib1.dll" "/def:$PSScriptRoot/StreamProxy.def" "$Output/StreamProxy.obj" $legacy kernel32.lib
if ($LASTEXITCODE) {throw 'Stream proxy link failed'}
$python=Join-Path $root 'Build/deps/Python24'
& $cc '--target=i686-pc-windows-msvc' /nologo /W0 /Zl /GS- /O2 @incs "/I$python/include" /c "/Fo$Output/BenchmarkGate.obj" "$PSScriptRoot/BenchmarkGate.c"
if ($LASTEXITCODE) {throw 'Benchmark gate compile failed'}
& $link /dll /noentry /nodefaultlib @libs "/out:$Output/_c2c_memory_phase.pyd" "$Output/BenchmarkGate.obj" "$python/libs/python24.lib" $legacy kernel32.lib psapi.lib
if ($LASTEXITCODE) {throw 'Benchmark gate link failed'}
