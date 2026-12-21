param([switch]$NoLto, [ValidateSet('Train','Pgo')][string]$ProfileMode)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$source = Join-Path $PSScriptRoot 'Sources'
$native = Join-Path $PSScriptRoot $(if ($NoLto) { 'native' } else { 'native-lto' })
$objects = Join-Path $native 'ClangSnofru'
$llvm = Join-Path $PSScriptRoot 'llvm/bin'
$variant = if ($NoLto) { 'clang-no-lto' } elseif ($ProfileMode) { "clang-$($ProfileMode.ToLowerInvariant())" } else { 'clang-lto' }
$output = Join-Path $PSScriptRoot "variants/$variant"
$deps = Join-Path $repo 'Build/deps'
$legacy = Join-Path $deps 'Microsoft Visual C++ Toolkit 2003'
$sdk = Join-Path $deps 'Microsoft SDKs/Windows/v6.0'
$msvc = Join-Path $repo 'Build/CrossCompilerDeterminism/msvc/lib/x86'
$ucrt = Join-Path $repo 'Build/OpenCiv4/deps/msvc/Windows Kits/10/Lib/10.0.26100.0/ucrt/x86'
$compileLog = Join-Path $native 'build.log'
$configPath = Join-Path $native 'build.bff'
$compileConfig = Get-Content -LiteralPath $configPath -Raw
$hasLto = $compileConfig.Contains('/clang:-flto=full')
$hasInstrumentation = $compileConfig.Contains('/clang:-fprofile-generate')
$hasProfile = $compileConfig.Contains('/clang:-fprofile-use=')
if (($NoLto -and $ProfileMode) -or $hasLto -ne (!$NoLto) -or
    $hasInstrumentation -ne ($ProfileMode -eq 'Train') -or $hasProfile -ne ($ProfileMode -eq 'Pgo')) {
    throw 'The last compile used a different LTO or profile mode.'
}
if (Select-String -LiteralPath $compileLog -Pattern 'error:|Error #[0-9]+|Failed to build Object' -CaseSensitive -Quiet) {
    throw 'Resolve compile errors before linking.'
}
$expected = @((Get-ChildItem -LiteralPath $source -Filter 'Cy*.cpp' -File).BaseName)
$expected += 'CvGameCoreDLL.pch','CvGameTextMgr','CvPythonCityLoader','CvPythonGlobalContextLoader'
$expected += @(1..20 | ForEach-Object { "Unity$_" })
$actual = @((Get-ChildItem -LiteralPath $objects -Filter '*.obj' -File).BaseName)
if (Compare-Object ($expected | Sort-Object) ($actual | Sort-Object)) { throw 'Incomplete or unexpected x86 object set.' }
New-Item -ItemType Directory -Force -Path $output | Out-Null
$arguments = @(
    '/dll','/machine:x86','/subsystem:windows','/largeaddressaware','/debug','/opt:ref','/opt:icf',
    '/nodefaultlib:msvcrt.lib','/nodefaultlib:msvcprtd.lib','/alternatename:_terminate=?terminate@@YAXXZ',
    ('/def:"{0}"' -f (Join-Path $source 'CvGameCoreDLL.def')),
    ('/out:"{0}"' -f (Join-Path $output 'CvGameCoreDLL.dll')),
    ('/pdb:"{0}"' -f (Join-Path $output 'CvGameCoreDLL.pdb'))
)
foreach ($directory in (Join-Path $deps 'Python24/libs'),(Join-Path $deps 'Boost-1.32.0/libs'),
    (Join-Path $deps 'Boost-1.55.0/libs'),(Join-Path $source 'lib'),(Join-Path $legacy 'lib'),(Join-Path $sdk 'Lib'),$msvc,$ucrt) {
    $arguments += '/libpath:"{0}"' -f $directory
}
$arguments += @($expected | ForEach-Object { '"{0}"' -f (Join-Path $objects "$_.obj") })
$arguments += '"{0}"' -f (Join-Path $objects 'CvGameCoreDLL.res')
if ($NoLto) {
    $xerces = Join-Path $PSScriptRoot 'xerces-native/XercesLib-clang.lib'
} else {
    $xercesMode = if ($ProfileMode) { "xerces-lto-$($ProfileMode.ToLowerInvariant())" } else { 'xerces-lto' }
    $xerces = Join-Path $PSScriptRoot "$xercesMode/XercesLib-clang-lto.lib"
}
$arguments += '"{0}"' -f $xerces
$arguments += '"{0}"' -f (Join-Path $repo 'Build/MinimalAIDrawing/native/msvcrt71-compat.lib')
$arguments += '"{0}"' -f (Join-Path $msvc 'msvcrt.lib')
$arguments += '"{0}"' -f (Join-Path $msvc 'vcruntime.lib')
$arguments += 'boost_python-vc71-mt-1_32.lib','ws2_32.lib','winmm.lib','user32.lib','psapi.lib','advapi32.lib','ucrt.lib'
if ($ProfileMode -eq 'Train') {
    $profileRuntime = Join-Path $PSScriptRoot 'llvm/lib/clang/21/lib/i686-pc-windows-msvc'
    if (!(Test-Path -LiteralPath (Join-Path $profileRuntime 'clang_rt.profile.lib') -PathType Leaf)) {
        throw 'Prepare the matching x86 LLVM profiling archive before linking.'
    }
    $arguments += '/libpath:"{0}"' -f $profileRuntime
    $arguments += '/include:___llvm_profile_runtime'
}
$response = Join-Path $output 'link.rsp'
[IO.File]::WriteAllLines($response, $arguments, [Text.Encoding]::ASCII)
$log = Join-Path $output 'link.log'
& (Join-Path $llvm 'lld-link.exe') "@$response" *> $log
$code = $LASTEXITCODE
Copy-Item -LiteralPath $compileLog,$configPath -Destination $output -Force
Get-Content -LiteralPath $log -Tail 70
exit $code
