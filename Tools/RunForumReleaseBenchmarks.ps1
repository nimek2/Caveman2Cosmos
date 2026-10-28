param(
 [string]$WorkspaceRoot='C:/civ4-dev/Caveman2Cosmos',
 [ValidateRange(1,99)][int]$RunNumber=1
)
$ErrorActionPreference='Stop'
$repo=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$workspace=[IO.Path]::GetFullPath($WorkspaceRoot)
$campaign=Join-Path $workspace 'Build/PerformanceForum_2026-10-16'
$plan=Get-Content -LiteralPath (Join-Path $campaign 'release-plan.json') -Raw | ConvertFrom-Json
foreach($label in @('master','performance','production')){
 if(!(Select-String -LiteralPath (Join-Path $campaign ($label+'/build.log')) -SimpleMatch 'FBuild: OK: Release-build' -Quiet)){throw ('Build incomplete: '+$label)}
}
if(Get-Process -Name FBuild,cl,link -ErrorAction SilentlyContinue){throw 'Never benchmark during compilation.'}
foreach($label in @('master','performance')){
 $name='forum-'+$label+'-'+$RunNumber.ToString('00')
 if(Test-Path -LiteralPath (Join-Path $campaign $name)){throw 'Use a new run number; never overwrite existing measurements.'}
}
$save=Join-Path $workspace 'RecoveredSaves_2026-10-15/Snofru_Atomic.CivBeyondSwordSave'
$hash=(Get-FileHash -LiteralPath $save -Algorithm SHA256).Hash
$hash | Set-Content -LiteralPath (Join-Path $campaign 'source-save-before.sha256') -Encoding ASCII
try {
 foreach($label in @('master','performance')){
  $snapshot=Join-Path $campaign $label
  $name='forum-'+$label+'-'+$RunNumber.ToString('00')
  $benchmarkArgs=@{
   Repository=$snapshot
   Dll=(Join-Path $snapshot 'Build/Release/CvGameCoreDLL.dll')
   Name=$name
   OutputRoot=$campaign
   AssetRepository=$repo
   Save=$save
   Rounds=$plan.roundsPerRun
   ReferenceDirectory=(Join-Path $workspace 'Build/CityStatsFinal_2026-10-16/routeRev-final-01')
  }
  & (Join-Path $PSScriptRoot 'RunPathPortBenchmark.ps1') @benchmarkArgs *> (Join-Path $campaign ('run-'+$name+'.log'))
  if(!(Test-Path -LiteralPath (Join-Path $campaign ($name+'/manifest.json')))){throw ('Incomplete run: '+$label)}
  Write-Output ('Completed '+$name)
 }
} finally {
 $after=(Get-FileHash -LiteralPath $save -Algorithm SHA256).Hash
 $after | Set-Content -LiteralPath (Join-Path $campaign 'source-save-after.sha256') -Encoding ASCII
 if($after -ne $hash){throw 'Original input save changed.'}
}
