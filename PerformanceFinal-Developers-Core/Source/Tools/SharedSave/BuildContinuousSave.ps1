param(
    [Parameter(Mandatory)][string]$WorkspaceRoot,
    [Parameter(Mandatory)][string]$Output,
    [Parameter(Mandatory)][string]$PythonHome,
    [Parameter(Mandatory)][string]$Zstd,
    [Parameter(Mandatory)][string]$NativeZlib
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $WorkspaceRoot).Path
$null = New-Item -ItemType Directory -Force -Path $Output
$Output = (Resolve-Path -LiteralPath $Output).Path
$python = (Resolve-Path -LiteralPath $PythonHome).Path
$runtime = Join-Path $Output 'mod/Assets/ContinuousSave'
$modules = Join-Path $Output 'mod/Assets/Python/Contrib'
$null = New-Item -ItemType Directory -Force -Path $runtime,$modules,(Join-Path $Output 'engine')
& "$PSScriptRoot/BuildProxy.ps1" -WorkspaceRoot $root -Output (Join-Path $Output 'objects')
Copy-Item (Join-Path $Output 'objects/zlib1.dll') (Join-Path $Output 'engine/zlib1.dll')
Copy-Item -LiteralPath $NativeZlib -Destination (Join-Path $Output 'engine/zlib12.dll')

$llvm = Join-Path $root 'Build/PerformanceFinalClang23_2026-11-25/llvm/bin'
$tool = Join-Path $root 'Build/OpenCiv4/deps/msvc'
$vc = Join-Path $tool 'VC/Tools/MSVC/14.44.35207'
$kits = Join-Path $tool 'Windows Kits/10'
$version = '10.0.26100.0'
$incs = @("/I$vc/include", "/I$kits/Include/$version/ucrt", "/I$kits/Include/$version/shared", "/I$kits/Include/$version/um")
$msvcLib = Join-Path $vc 'lib/x86'
if (!(Test-Path -LiteralPath $msvcLib)) { $msvcLib = Join-Path $root 'Build/CrossCompilerDeterminism/msvc/lib/x86' }
$libs = @("/libpath:$msvcLib", "/libpath:$kits/Lib/$version/ucrt/x86", "/libpath:$kits/Lib/$version/um/x86")
$legacy = Join-Path $root 'Build/deps/Microsoft Visual C++ Toolkit 2003/lib/msvcrt.lib'
$python24 = Join-Path $root 'Build/deps/Python24'
$obj = Join-Path $Output 'objects/ContinuousBridge.obj'
$bridge = Join-Path $modules '_c2c_continuous.pyd'
& "$llvm/clang-cl.exe" '--target=i686-pc-windows-msvc' /nologo /W0 /Zl /GS- /O2 @incs "/I$python24/include" /c "/Fo$obj" "$PSScriptRoot/ContinuousBridge.c"
if ($LASTEXITCODE) { throw 'Continuous bridge compilation failed.' }
& "$llvm/lld-link.exe" /dll /noentry /nodefaultlib @libs "/out:$bridge" $obj "$python24/libs/python24.lib" $legacy kernel32.lib user32.lib
if ($LASTEXITCODE) { throw 'Continuous bridge link failed.' }

Copy-Item "$PSScriptRoot/SharedSave.py","$PSScriptRoot/ContinuousArchive.py" $runtime
Copy-Item -LiteralPath $Zstd -Destination (Join-Path $runtime 'zstd.exe')
# Bundle a private Python 3 runtime. Players need no system Python installation.
$destination = Join-Path $runtime 'Python'
$null = New-Item -ItemType Directory -Force -Path $destination
Get-ChildItem -LiteralPath $python -File | Where-Object Extension -in '.exe','.dll','.txt' | Copy-Item -Destination $destination
Copy-Item -LiteralPath (Join-Path $python 'DLLs') -Destination $destination -Recurse -Force
$env:C2C_RUNTIME_PACKAGE_DESTINATION = $destination
try {
    & "$python/python.exe" -c @'
from pathlib import Path
import os
import sys
import zipfile

target = Path(os.environ['C2C_RUNTIME_PACKAGE_DESTINATION'])
source = Path(sys.base_prefix)/'Lib'
version = f'python{sys.version_info.major}{sys.version_info.minor}'
with zipfile.ZipFile(target/(version+'.zip'), 'w', zipfile.ZIP_DEFLATED) as archive:
    for path in source.rglob('*.py'):
        relative = path.relative_to(source)
        if not set(relative.parts) & {'site-packages', '__pycache__', 'test', 'tests', 'tkinter', 'idlelib', 'ensurepip'}:
            archive.write(path, relative)
(target/(version+'._pth')).write_text(version+'.zip\nDLLs\n.\n..\n')
'@
    if ($LASTEXITCODE) { throw 'Private Python runtime packaging failed.' }
} finally {
    Remove-Item Env:C2C_RUNTIME_PACKAGE_DESTINATION
}
Write-Output "Continuous save runtime prepared in $Output"
