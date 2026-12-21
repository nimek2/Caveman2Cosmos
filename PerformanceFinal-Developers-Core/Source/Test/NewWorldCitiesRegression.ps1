param([string]$OutputDirectory)
$ErrorActionPreference='Stop'
$repo=Split-Path -Parent $PSScriptRoot
if(!$OutputDirectory){$OutputDirectory=Join-Path $repo 'Build/NewWorldCitiesRegression'}
$common=git -C $repo rev-parse --git-common-dir
if(![IO.Path]::IsPathRooted($common)){$common=Join-Path $repo $common}
$deps=Join-Path (Split-Path -Parent ([IO.Path]::GetFullPath($common))) 'Build/deps'
$toolkit=Join-Path $deps 'Microsoft Visual C++ Toolkit 2003'
$python24=Join-Path $deps 'Python24'
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$baseline=Join-Path $OutputDirectory 'baseline-event.py'
$start=[Diagnostics.ProcessStartInfo]::new((Get-Command git).Source)
$start.UseShellExecute=$false;$start.CreateNoWindow=$true;$start.RedirectStandardOutput=$true
foreach($arg in @('-C',$repo,'show','5a543a387967884bd3792a503b79dadb8b7809f5:Assets/Python/EntryPoints/CvRandomEventInterface.py')){$start.ArgumentList.Add($arg)}
$export=[Diagnostics.Process]::Start($start);$stream=[IO.File]::Create($baseline)
try {$export.StandardOutput.BaseStream.CopyTo($stream)}finally{$stream.Dispose()}
$export.WaitForExit();if($export.ExitCode){throw 'Cannot recover immutable event baseline'}
Copy-Item -LiteralPath (Join-Path $python24 'libs/python24.dll') -Destination $OutputDirectory -Force
$oldPath=$env:PATH
try {
 $env:PATH="$toolkit/bin;$oldPath"
 $exe=Join-Path $OutputDirectory 'NewWorldCitiesPython24.exe'
 & "$toolkit/bin/cl.exe" /nologo /EHsc /MD "/I$toolkit/include" "/I$deps/Microsoft SDKs/Windows/v6.0/Include" "/I$python24/include" (Join-Path $PSScriptRoot 'NewWorldCitiesPython24.cpp') "/Fo$OutputDirectory/NewWorldCitiesPython24.obj" "/Fe$exe" /link "/LIBPATH:$toolkit/lib" "/LIBPATH:$python24/libs"
 if($LASTEXITCODE){throw 'Python 2.4 test harness did not compile'}
 & $exe (Join-Path $PSScriptRoot 'NewWorldCitiesRegression.py') (Join-Path $repo 'Assets/Python/EntryPoints/CvRandomEventInterface.py') $baseline
 if($LASTEXITCODE){throw 'New World Python 2.4 regression failed'}
} finally {$env:PATH=$oldPath}
