$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$tools = Join-Path $PSScriptRoot 'llvm/bin'
$profileRuntime = Join-Path $PSScriptRoot 'llvm/lib/clang/21/lib/i686-pc-windows-msvc'
$output = Join-Path $PSScriptRoot 'profile-probe'
New-Item -ItemType Directory -Force -Path $output | Out-Null
$source = Join-Path $output 'probe.cpp'
@'
extern "C" int __llvm_profile_write_file();

__declspec(noinline) static int score(int value)
{
    return value & 1 ? 3 * value : value / 2;
}

int main(int argc, char**)
{
    volatile int value = argc;
    for (int index = 0; index < 16; ++index)
        value = score(value + index);
    return __llvm_profile_write_file();
}
'@ | Set-Content -LiteralPath $source -Encoding ascii

$object = Join-Path $output 'probe.obj'
$compile = @('--target=i686-pc-windows-msvc','/nologo','/MD','/O2','/c',
    '/clang:-fprofile-generate','/clang:-flto=full',"/Fo$object",$source)
& (Join-Path $tools 'clang-cl.exe') @compile
if ($LASTEXITCODE) { throw 'Failed to compile the profile probe.' }

$deps = Join-Path $repo 'Build/deps'
$legacy = Join-Path $deps 'Microsoft Visual C++ Toolkit 2003/lib'
$sdk = Join-Path $deps 'Microsoft SDKs/Windows/v6.0/Lib'
$msvc = Join-Path $repo 'Build/CrossCompilerDeterminism/msvc/lib/x86'
$ucrt = Join-Path $repo 'Build/OpenCiv4/deps/msvc/Windows Kits/10/Lib/10.0.26100.0/ucrt/x86'
$exe = Join-Path $output 'probe.exe'
$libraries = @($profileRuntime, $msvc, $legacy, $sdk, $ucrt | ForEach-Object { "/libpath:$_" })
& (Join-Path $tools 'lld-link.exe') /machine:x86 /subsystem:console "/out:$exe" @libraries $object
if ($LASTEXITCODE) { throw 'Failed to link the x86 profile probe.' }

$previous = $env:LLVM_PROFILE_FILE
$raw = Join-Path $output 'probe.profraw'
try {
    $env:LLVM_PROFILE_FILE = $raw
    & $exe
    if ($LASTEXITCODE -or !(Test-Path -LiteralPath $raw -PathType Leaf)) { throw 'Profile probe failed to write its raw counters.' }
} finally {
    $env:LLVM_PROFILE_FILE = $previous
}
$profile = Join-Path $output 'probe.profdata'
& (Join-Path $tools 'llvm-profdata.exe') merge $raw -o $profile
if ($LASTEXITCODE) { throw 'Failed to merge the x86 probe counters.' }
& (Join-Path $tools 'llvm-profdata.exe') show --counts --all-functions $profile
if ($LASTEXITCODE) { throw 'Failed to read the merged x86 probe counters.' }
