param([string]$Archive)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$package = 'LLVM-21.1.8-win32.exe'
if (!$Archive) { $Archive = Join-Path $PSScriptRoot $package }
$expected = '0492C5C292E515EBBBC2533671E54C5895FE209E534812313F64257407233181'
if ((Get-FileHash -LiteralPath $Archive -Algorithm SHA256).Hash -ne $expected) {
    throw 'Unexpected LLVM win32 installer hash.'
}

$sevenZip = Join-Path $repo 'Tools/Utils/7z.exe'
$destination = Join-Path $PSScriptRoot 'profile-runtime'
New-Item -ItemType Directory -Force -Path $destination | Out-Null
& $sevenZip e $Archive "-o$destination" '-y' '-ir!clang_rt.profile-i386.lib' '-ir!clang_rt.profile.lib'
if ($LASTEXITCODE -ne 0) { throw 'Could not extract the LLVM profiling archive.' }

$tools = Join-Path $PSScriptRoot 'llvm/bin'
$library = @(
    Get-ChildItem -LiteralPath $destination -Filter 'clang_rt.profile*.lib' -File |
        Where-Object { $_.Name -in ('clang_rt.profile-i386.lib','clang_rt.profile.lib') } |
        Where-Object {
            $headers = & (Join-Path $tools 'llvm-readobj.exe') --file-headers $_.FullName
            $LASTEXITCODE -eq 0 -and $headers -match 'IMAGE_FILE_MACHINE_I386' -and
                $headers -notmatch 'IMAGE_FILE_MACHINE_AMD64|IMAGE_FILE_MACHINE_ARM64'
        }
)
if ($library.Count -ne 1) { throw 'Expected exactly one x86 LLVM profiling archive.' }
$output = Join-Path $PSScriptRoot 'llvm/lib/clang/21/lib/i686-pc-windows-msvc'
New-Item -ItemType Directory -Force -Path $output | Out-Null
$runtime = Join-Path $output 'clang_rt.profile.lib'
# The shipped runtime has a UCRT fprintf COMDAT. Keep Civ4's legacy CRT
# import available by renaming that wrapper only inside this private archive.
& (Join-Path $tools 'llvm-objcopy.exe') --redefine-sym '_fprintf=_c2c_llvm_profile_fprintf' $library[0].FullName $runtime
if ($LASTEXITCODE -ne 0) { throw 'Could not isolate the profile runtime fprintf symbol.' }
Get-FileHash -LiteralPath $library[0].FullName,$runtime -Algorithm SHA256
