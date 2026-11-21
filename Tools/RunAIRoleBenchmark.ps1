param(
 [Parameter(Mandatory=$true)][string]$Repository,
 [Parameter(Mandatory=$true)][string]$Dll,
 [Parameter(Mandatory=$true)][string]$Name,
 [Parameter(Mandatory=$true)][string]$OutputRoot,
 [Parameter(Mandatory=$true)][string]$AssetRepository,
 [string]$Save='C:/civ4-dev/Caveman2Cosmos/RecoveredSaves_2026-10-15/Snofru_Atomic.CivBeyondSwordSave',
 [ValidateRange(3,25)][int]$Rounds=12,
 [string]$ReferenceDirectory,
 [string]$BenchmarkHook,
 [switch]$StateOnly,
 [string[]]$ArtDirectories=@(),
 [int]$WindowWidth=0,
 [int]$WindowHeight=0,
 [switch]$VisibleGame
)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'BenchmarkEnvironment.ps1')
$repo=[IO.Path]::GetFullPath($Repository)
$AssetRepository=[IO.Path]::GetFullPath($AssetRepository)
$Save=[IO.Path]::GetFullPath($Save)
$gameRoot='C:/GOG Games/Civilization IV Complete/Civ4/Beyond the Sword'
$mod=Join-Path $gameRoot 'Mods/Caveman2Cosmos'
$userRoot=Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'My Games/Beyond The Sword'
$dll=[IO.Path]::GetFullPath($Dll)
if(!$OutputRoot){$OutputRoot=Join-Path $repo 'Build/PathOpportunity_2026-10-15'}
$output=Join-Path $OutputRoot $Name
if(Get-Process Civ4BeyondSword -ErrorAction SilentlyContinue){throw 'A game is running; it is never stopped by this launcher.'}
if(Test-Path -LiteralPath $output){throw 'Use a new run name.'}
if(!(Test-Path -LiteralPath $Save) -or !(Test-Path -LiteralPath $dll)){throw 'Missing copied input save or no-save benchmark DLL.'}
$inputSaveHash=(Get-FileHash -LiteralPath $Save -Algorithm SHA256).Hash
New-Item -ItemType Directory -Path $output -Force | Out-Null
$backup=Join-Path $output 'original-files'
$overlays=[Collections.Generic.List[object]]::new()
$seen=@{}
$process=$null
$envNames=@('C2C_AI_BENCH_OUTPUT','C2C_AI_BENCH_ROUNDS','C2C_POPULATION_DIAGNOSTICS','C2C_UNIT_CENSUS') + @(Get-C2CBenchmarkDiagnosticNames)
$oldEnvironment=@{}
foreach($n in $envNames){$oldEnvironment[$n]=[Environment]::GetEnvironmentVariable($n,'Process')}
function Protect-File([string]$target){
 if($seen.ContainsKey($target)){return}
 $exists=Test-Path -LiteralPath $target
 $saved=Join-Path $backup ([string]$overlays.Count)
 if($exists){New-Item -ItemType Directory -Path $backup -Force | Out-Null;Copy-Item -LiteralPath $target -Destination $saved}
 $overlays.Add(@{target=$target;backup=$saved;existed=$exists});$seen[$target]=$true
}
function Save-Inventory {
 $saves=Join-Path $userRoot 'Saves'
 $inventory=@{}
 if(Test-Path -LiteralPath $saves){
  foreach($f in Get-ChildItem -LiteralPath $saves -Recurse -File){
   if($f.Extension -in @('.CivBeyondSwordSave','.CivBeyondSwordWBSave')){
    $cloudMask=0x00441000 # Offline,RecallOnOpen,RecallOnDataAccess
    if(([int]$f.Attributes -band $cloudMask) -ne 0){
     $inventory[$f.FullName]='CLOUD-NOT-READ:'+([string]$f.Length)+':'+([string]$f.LastWriteTimeUtc.Ticks)+':'+([string][int]$f.Attributes)
    } else {$inventory[$f.FullName]=(Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash}
   }
  }
 }
 return $inventory
}
$beforeSaves=Save-Inventory
$beforeSaves | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $output 'saves-before.json') -Encoding UTF8
$saveCopy=Join-Path $output 'benchmark.CivBeyondSwordSave'
Copy-Item -LiteralPath $Save -Destination $saveCopy
$hookTarget=Join-Path $mod 'Assets/Python/AIPerfBenchmark.py'
$marker=Join-Path $mod 'Assets/AIPerfBenchmark.active'
if((Test-Path -LiteralPath $hookTarget) -or (Test-Path -LiteralPath $marker)){throw 'A previous benchmark hook is still installed.'}
try {
 Repair-C2CBenchmarkEmptyDiagnosticFlags
 $diagnosticFlags=Get-C2CBenchmarkDiagnosticSnapshot
 $diagnosticFlags | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $output 'environment-flags.json') -Encoding UTF8
 $logNames=@('AIIntentAudit.log','MultipleResources.log','TradeNetwork.log','Shipyards.log','PythonErr.log','PythonErr2.log','PythonDbg.log','BenchmarkRecalculation.log','PerfComparison_Mod.log','AIPerf_Optimized.log','xml.log','init.log','C2C.log')
 $logBefore=@{}
 foreach($logName in $logNames){$path=Join-Path (Join-Path $userRoot 'Logs') $logName;$logBefore[$logName]=Get-C2CBenchmarkLogEvidence $logName $path $null}
 # No ALTROOT, directory links, moves or save-folder writes are used here.
 # C++ autosave and CyGame.saveGame are disabled in these benchmark DLLs.
 foreach($tree in @('XML','Modules','Python','Config')){
  $source=Join-Path (Join-Path $AssetRepository 'Assets') $tree
  if(!(Test-Path -LiteralPath $source)){continue}
  # Extra mod files must not leak into the clean master/performance rules.
  # Back up and restore these installation files in the same finally block.
  $targetTree=Join-Path (Join-Path $mod 'Assets') $tree
  foreach($f in Get-ChildItem -LiteralPath $targetTree -Recurse -File){
   if($f.Extension -notin @('.xml','.py')){continue}
   $relative=$f.FullName.Substring($targetTree.TrimEnd('/','\').Length+1)
   if(!(Test-Path -LiteralPath (Join-Path $source $relative))){
    Protect-File $f.FullName
    # Keep an intact second copy while isolating the benchmark rules. User
    # installation files are moved aside, never deleted, then restored below.
    Move-Item -LiteralPath $f.FullName -Destination (Join-Path $backup ('isolated-'+[string]($overlays.Count-1)))
   }
  }
  foreach($f in Get-ChildItem -LiteralPath $source -Recurse -File){
   if($f.Extension -notin @('.xml','.py')){continue}
   $relative=$tree+'/'+$f.FullName.Substring($source.TrimEnd('/','\').Length+1)
   $target=Join-Path (Join-Path $mod 'Assets') $relative
   if((Test-Path -LiteralPath $target) -and (Get-FileHash -LiteralPath $target).Hash -eq (Get-FileHash -LiteralPath $f.FullName).Hash){continue}
   Protect-File $target
   New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
   Copy-Item -LiteralPath $f.FullName -Destination $target -Force
  }
 }
 foreach($artDirectory in $ArtDirectories){
  if($artDirectory -notmatch '^[A-Za-z0-9_-]+$'){throw 'Art overlays must be a named directory immediately under Assets/Art.'}
  $artSource=Join-Path $AssetRepository ('Assets/Art/'+$artDirectory)
  foreach($f in Get-ChildItem -LiteralPath $artSource -Recurse -File){
   $relative=$f.FullName.Substring($artSource.TrimEnd('/','\').Length+1)
   $target=Join-Path $mod ('Assets/Art/'+$artDirectory+'/'+$relative)
   if((Test-Path -LiteralPath $target) -and (Get-FileHash -LiteralPath $target).Hash -eq (Get-FileHash -LiteralPath $f.FullName).Hash){continue}
   Protect-File $target
   New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
   Copy-Item -LiteralPath $f.FullName -Destination $target -Force
  }
 }
 $dllTarget=Join-Path $mod 'Assets/CvGameCoreDLL.dll';Protect-File $dllTarget;Copy-Item -LiteralPath $dll -Destination $dllTarget -Force
 $iniTarget=Join-Path $userRoot 'CivilizationIV.ini';Protect-File $iniTarget
 $ini=[IO.File]::ReadAllText($iniTarget)
 foreach($pair in @(@('FullScreen','0'),@('LoggingEnabled','1'))){
  $pattern='(?im)^\s*'+$pair[0]+'\s*=.*$'
  if($ini -match $pattern){$ini=[regex]::Replace($ini,$pattern,($pair[0]+' = '+$pair[1]))}else{$ini+="`r`n"+$pair[0]+' = '+$pair[1]}
 }
 if($WindowWidth -or $WindowHeight){
  if($WindowWidth -lt 1024 -or $WindowHeight -lt 768){throw 'Diagnostic window dimensions must be at least 1024x768.'}
  foreach($pair in @(@('ScreenWidth',[string]$WindowWidth),@('ScreenHeight',[string]$WindowHeight))){
   $pattern='(?im)^\s*'+$pair[0]+'\s*=.*$'
   if($ini -notmatch $pattern){throw 'The existing INI has no DEBUG resolution keys.'}
   $ini=[regex]::Replace($ini,$pattern,($pair[0]+' = '+$pair[1]))
  }
 }
 [IO.File]::WriteAllText($iniTarget,$ini,[Text.Encoding]::ASCII)
 $initTarget=Join-Path $mod 'Assets/Config/init.xml';Protect-File $initTarget
 $init=[IO.File]::ReadAllText($initTarget)
 $events='<event type="OnLoad" module="AIPerfBenchmark" function="onLoad"/>'+"`n"+
  '<event type="BeginGameTurn" module="AIPerfBenchmark" function="onBeginTurn"/>'+"`n"+
  '<event type="gameUpdate" module="AIPerfBenchmark" function="onUpdate"/>'+"`n"
 [IO.File]::WriteAllText($initTarget,$init.Replace('</bug>',$events+'</bug>'),[Text.UTF8Encoding]::new($false))
 Protect-File $hookTarget;Protect-File $marker
 $hookPath=if($BenchmarkHook){[IO.Path]::GetFullPath($BenchmarkHook)}else{Join-Path $PSScriptRoot 'AIRoleBenchmark.py'}
 $hook=[IO.File]::ReadAllText($hookPath)
 $hook=$hook.Replace('_directory = "" # Filled by the launcher in its temporary copy.',('_directory = r"'+$output+'"'))
 $hook=$hook.Replace('_rounds = 8 # Filled by the launcher in its temporary copy.',('_rounds = '+$Rounds))
 if($ReferenceDirectory){
  $seeds=(Get-Content -LiteralPath (Join-Path $ReferenceDirectory 'seeds.tsv') -Raw).Trim().Split("`t")
  if($seeds.Length -ne 2){throw 'Invalid seed reference.'}
  $hook=$hook.Replace('_seed_override = None # Optimized run inherits the baseline''s starting seeds.',('_seed_override = ('+[uint32]$seeds[0]+','+[uint32]$seeds[1]+')'))
 }
 $hook+="`n# Disable optional Python autosaves and the engine's load-time WB snapshot.`nimport AutoSave`nAutoSave.autoSave = lambda *args, **kwargs: None`nimport CvWBInterface`nCvWBInterface.writeDesc = lambda *args: 0`n"
 [IO.File]::WriteAllText($hookTarget,$hook,[Text.Encoding]::ASCII)
 # These gates must not depend on importing the scenario: even a syntax error
 # in that module must never let the engine overwrite WBQuickSave on load.
 foreach($guardSpec in @(
  @('Assets/Python/EntryPoints/CvWBInterface.py','def writeDesc(argsList):'),
  @('Assets/Python/Contrib/AutoSave.py','def autoSave(prefix="", iTurn=None):')
 )){
  $guardTarget=Join-Path $mod $guardSpec[0]
  Protect-File $guardTarget
  $guardSource=[IO.File]::ReadAllText($guardTarget)
  if($guardSource -notmatch 'Independent diagnostic gate'){
   if(!$guardSource.Contains($guardSpec[1])){throw ('Missing save entry point: '+$guardSpec[0])}
   $guard="`n`t# Independent diagnostic gate: works even when the scenario cannot import.`n`timport os`n`tif os.environ.get('C2C_AI_BENCH_OUTPUT'):return 0`n"
   [IO.File]::WriteAllText($guardTarget,$guardSource.Replace($guardSpec[1],$guardSpec[1]+$guard),[Text.UTF8Encoding]::new($false))
  }
 }
 [IO.File]::WriteAllText($marker,'No-save, normal-profile path diagnostics; mandatory full recalculation.')
 $overlays | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $output 'overlays.json') -Encoding UTF8
 [Environment]::SetEnvironmentVariable('C2C_AI_BENCH_OUTPUT',$output,'Process')
 [Environment]::SetEnvironmentVariable('C2C_AI_BENCH_ROUNDS',[string]$Rounds,'Process')
 [Environment]::SetEnvironmentVariable('C2C_POPULATION_DIAGNOSTICS','0','Process')
 $roleMetadata=Join-Path $AssetRepository 'role-instrumentation.json'
 $census=if((Test-Path -LiteralPath $roleMetadata) -and (Get-Content -LiteralPath $roleMetadata -Raw | ConvertFrom-Json).allRoles){'1'}else{'0'}
 [Environment]::SetEnvironmentVariable('C2C_UNIT_CENSUS',$census,'Process')
 if(Get-Process Civ4BeyondSword -ErrorAction SilentlyContinue){throw 'A different game appeared before launch.'}
 $arguments=@('"mod= mods\Caveman2Cosmos"',('/fxsload="'+$saveCopy+'"'))
 $windowStyle='Hidden';if($VisibleGame){$windowStyle='Normal'}
 $process=Start-Process -FilePath (Join-Path $gameRoot 'Civ4BeyondSword.exe') -ArgumentList $arguments -WorkingDirectory $gameRoot -WindowStyle $windowStyle -PassThru
 $watch=[Diagnostics.Stopwatch]::StartNew()
 $memory=[Collections.Generic.List[string]]::new();$memory.Add("elapsedSeconds`tturn`tworkingSetBytes`tprivateBytes`tCPUSeconds")
 while($true){
  Start-Sleep -Seconds 2
  $process.Refresh()
  if($process.HasExited){throw 'Game exited before the diagnostic campaign completed.'}
  if($watch.Elapsed.TotalSeconds -gt 14400){throw 'Diagnostic campaign timeout.'}
  $statusFile=Join-Path $output 'status.txt'
  if(!(Test-Path -LiteralPath $statusFile)){continue}
  $status=Get-C2CBenchmarkLogText $statusFile
  if($status.StartsWith('ERROR')){throw $status}
  if($StateOnly -and $status.StartsWith('STATE_COMPLETE')){break}
  if($status -match 'startTurn=(\d+) endTurn=(\d+)'){
   $start=[int]$Matches[1];$end=[int]$Matches[2];$turn=$start
   if($status -match 'currentTurn=(\d+)'){$turn=[int]$Matches[1]}
   $memory.Add([string]::Format([Globalization.CultureInfo]::InvariantCulture,"{0:F3}`t{1}`t{2}`t{3}`t{4:F3}",$watch.Elapsed.TotalSeconds,$turn,$process.WorkingSet64,$process.PrivateMemorySize64,$process.TotalProcessorTime.TotalSeconds))
   $memory | Set-Content -LiteralPath (Join-Path $output 'memory-samples.tsv') -Encoding ASCII
   if($turn -ge $end-1){break}
  }
 }
 $memory | Set-Content -LiteralPath (Join-Path $output 'memory-samples.tsv') -Encoding ASCII
 $logEvidence=@()
 foreach($logName in $logNames){
  $path=Join-Path (Join-Path $userRoot 'Logs') $logName
  $enabled=($logName -ne 'AIIntentAudit.log' -or $diagnosticFlags['C2C_FAST_AID_AUDIT'].present) -and ($logName -ne 'Shipyards.log' -or $diagnosticFlags['C2C_SHIPYARD_TRACE'].present)
  $evidence=Get-C2CBenchmarkLogEvidence $logName $path $logBefore[$logName] $enabled
  $logEvidence+=$evidence
  if($evidence.copied){Copy-Item -LiteralPath $path -Destination (Join-Path $output $logName)}
 }
 $logEvidence | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $output 'log-provenance.json') -Encoding UTF8
 if(!(Test-Path -LiteralPath (Join-Path $output 'recalculation.tsv'))){throw 'Missing full recalculation proof.'}
 if($StateOnly){
  @{configuration=$Name;initializationOnly=$true;fullDllRecalculation=$true;dllSha256=(Get-FileHash -LiteralPath $dll).Hash;saveSha256=(Get-FileHash -LiteralPath $saveCopy).Hash} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $output 'state-manifest.json') -Encoding UTF8
  Write-Output "Completed $Name, state validation only; no measured turns."
 } else {
  @{configuration=$Name;rounds=$Rounds;startTurn=$start;endTurn=$end;fullDllRecalculation=$true;normalProfile=$true;autosaveDisabledInDLL=$true;dllSha256=(Get-FileHash -LiteralPath $dll).Hash;saveSha256=(Get-FileHash -LiteralPath $saveCopy).Hash;sourceCommit=(Get-Content -LiteralPath (Join-Path $repo 'source-commit.txt') -Raw).Trim()} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $output 'manifest.json') -Encoding UTF8
  if(!(Test-Path -LiteralPath (Join-Path $output 'PerfComparison_Mod.log'))){throw 'Missing aggregate turn profile.'}
  Write-Output "Completed $Name, turns $start to $($end-1)."
 }
} catch {
 # Keep the original failure even if a delayed DLL unload complicates cleanup.
 $_ | Out-String | Set-Content -LiteralPath (Join-Path $output 'failure.txt') -Encoding UTF8
 throw
} finally {
 if($null -ne $process){$process.Refresh();if(!$process.HasExited){Stop-Process -Id $process.Id -Force;$process.WaitForExit()}}
 $restored=[Collections.Generic.List[object]]::new()
 for($i=$overlays.Count-1;$i -ge 0;--$i){
  $file=$overlays[$i]
  if($file.existed){
   # The process handle can be signalled before Windows releases its DLL
   # mapping (notably after an error dialog). Retry this installation file;
   # never touch save files or stop another process to release a lock.
   for($restoreAttempt=0;;++$restoreAttempt){
    try {Copy-Item -LiteralPath $file.backup -Destination $file.target -Force;break}
    catch {
     if($file.target -ne $dllTarget -or $restoreAttempt -ge 29){throw}
     Start-Sleep -Milliseconds 500
    }
   }
   $expected=(Get-FileHash -LiteralPath $file.backup -Algorithm SHA256).Hash
   $actual=(Get-FileHash -LiteralPath $file.target -Algorithm SHA256).Hash
   $restored.Add(@{path=$file.target;sha256=$actual;matches=($expected -eq $actual)})
  } elseif(Test-Path -LiteralPath $file.target){Remove-Item -LiteralPath $file.target}
 }
 $restored | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $output 'installation-integrity.json') -Encoding UTF8
 foreach($n in $envNames){Set-C2CBenchmarkEnvironmentValue $n $oldEnvironment[$n]}
 $afterSaves=Save-Inventory
 $afterSaves | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $output 'saves-after.json') -Encoding UTF8
 if($beforeSaves.Count -ne $afterSaves.Count){throw 'Save inventory changed; no automatic save recovery is performed.'}
 foreach($name in $beforeSaves.Keys){if($afterSaves[$name] -ne $beforeSaves[$name]){throw 'Save hash changed; no automatic save recovery is performed.'}}
 $inputSaveHashAfter=(Get-FileHash -LiteralPath $Save -Algorithm SHA256).Hash
 @{input=$Save;before=$inputSaveHash;after=$inputSaveHashAfter} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $output 'input-integrity.json') -Encoding UTF8
 if($inputSaveHashAfter -ne $inputSaveHash){throw 'Input save hash changed; no automatic save recovery is performed.'}
 if($restored | Where-Object {!$_.matches}){throw 'A restored installation file does not match its backup.'}
 Write-Output 'Original mod/INI files restored; save inventory and hashes unchanged.'
}
