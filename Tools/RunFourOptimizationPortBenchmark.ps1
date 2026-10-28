param(
 [string]$WorkspaceRoot='C:/civ4-dev/Caveman2Cosmos',
 [ValidateRange(8,20)][int]$Rounds=8,
 [ValidateRange(1,99)][int]$RunNumber=1
)
$ErrorActionPreference='Stop'
$repo=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$workspace=[IO.Path]::GetFullPath($WorkspaceRoot)
$campaign=Join-Path $workspace 'Build/FourOptimizationPort_2026-10-16'
$snapshot=Join-Path $campaign 'performance-final'
$name='performance-four-final-'+$RunNumber.ToString('00')
if(Test-Path -LiteralPath (Join-Path $campaign $name)){throw 'Use a new game run number; never overwrite a measured run.'}
if(!(Select-String -LiteralPath (Join-Path $snapshot 'build.log') -SimpleMatch 'FBuild: OK: Release-build' -Quiet)){throw 'Build incomplete.'}
if(Get-Process -Name FBuild,cl,link -ErrorAction SilentlyContinue){throw 'Do not run a game timing measurement during compilation.'}
$save=Join-Path $workspace 'RecoveredSaves_2026-10-15/Snofru_Atomic.CivBeyondSwordSave'
$hash=(Get-FileHash -LiteralPath $save -Algorithm SHA256).Hash
$hash | Set-Content -LiteralPath (Join-Path $campaign 'source-save-before.sha256') -Encoding ASCII
try {
 & (Join-Path $PSScriptRoot 'RunPathPortBenchmark.ps1') -Repository $snapshot `
  -Dll (Join-Path $snapshot 'Build/Release/CvGameCoreDLL.dll') -Name $name -OutputRoot $campaign `
  -AssetRepository $repo -Save $save -Rounds $Rounds `
  -ReferenceDirectory (Join-Path $workspace 'Build/CityStatsFinal_2026-10-16/routeRev-final-01') `
  *> (Join-Path $campaign ('run-'+$name+'.log'))
 if(!(Test-Path -LiteralPath (Join-Path $campaign ($name+'/manifest.json')))){throw 'Incomplete game run.'}
 Write-Output ('Completed '+$name)
} finally {
 $after=(Get-FileHash -LiteralPath $save -Algorithm SHA256).Hash
 $after | Set-Content -LiteralPath (Join-Path $campaign 'source-save-after.sha256') -Encoding ASCII
 if($after -ne $hash){throw 'Original Snofru input changed.'}
}
