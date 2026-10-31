param(
 [Parameter(Mandatory=$true)][string]$DependencyRoot,
 [Parameter(Mandatory=$true)][string]$Python3,
 [string]$Output
)
$ErrorActionPreference='Stop'
$repo=Split-Path -Parent $PSScriptRoot
if(!$Output){$Output=Join-Path $repo 'Build/DoctrinePromotionsTests'}
$Output=[IO.Path]::GetFullPath($Output)
& $Python3 (Join-Path $PSScriptRoot 'DoctrinePromotionsRegression.py') $Output
if($LASTEXITCODE){throw 'Doctrine XML/integration contracts failed'}
$toolkit=Join-Path $DependencyRoot 'Microsoft Visual C++ Toolkit 2003'
$sdk=Join-Path $DependencyRoot 'Microsoft SDKs/Windows/v6.0'
$oldPath=$env:PATH
$env:PATH=(Join-Path $toolkit 'bin')+';'+$env:PATH
Push-Location $Output
try {
 & "$toolkit/bin/cl.exe" /nologo /EHsc /Zc:forScope /MT /I"$toolkit/include" /I"$sdk/Include" /I"$repo/Sources" DoctrineRules.cpp /FeDoctrineRules.exe /link /LIBPATH:"$toolkit/lib" /LIBPATH:"$sdk/Lib"
 if($LASTEXITCODE){throw 'Production doctrine rules compilation failed'}
 & (Join-Path $Output 'DoctrineRules.exe')
 if($LASTEXITCODE){throw 'Production doctrine rule tests failed'}
} finally {
 Pop-Location
 $env:PATH=$oldPath
}
