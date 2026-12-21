param(
 [Parameter(Mandatory=$true)][string]$Repository,
 [Parameter(Mandatory=$true)][string]$Dll,
 [Parameter(Mandatory=$true)][string]$Name,
 [Parameter(Mandatory=$true)][string]$OutputRoot,
 [Parameter(Mandatory=$true)][string]$AssetRepository,
 [Parameter(Mandatory=$true)][ValidatePattern('^[a-f0-9]{40}$')][string]$SourceCommit,
 [string]$GameRoot='C:/GOG Games/Civilization IV Complete/Civ4/Beyond the Sword',
 [Parameter(Mandatory=$true)][string]$Save,
 [ValidateRange(5,505)][int]$Rounds=105,
 [ValidateRange(1,500)][int]$MeasuredTurns=100,
 [string]$ReferenceDirectory,
 [string]$BenchmarkHook,
 [string]$GameUtilsSource,
 [switch]$StateOnly,
 [string[]]$ArtDirectories=@(),
 [int]$WindowWidth=0,
 [int]$WindowHeight=0,
 [switch]$VisibleGame,
 [switch]$ManualLoad,
 [string[]]$TextOverlay=@(),
 [switch]$KeepAudioEnabled,
 [switch]$DiagnosticShort,
 [switch]$RoadAudit,
 [switch]$LightRoadAudit,
 [switch]$CheckpointOnly,
 [switch]$AllowIsolatedDiagnosticCompilers,
 [ValidateRange(1,3600)][int]$TurnTimeoutSeconds=90,
 [ValidateRange(1,3600)][int]$StartupTimeoutSeconds=300
)
$ErrorActionPreference='Stop'
$null=Get-CimInstance Win32_Processor -ErrorAction Stop
. (Join-Path $PSScriptRoot 'DiagnosticCompilerGuard.ps1')
if(Get-C2CDiagnosticBlockingBuilds ($DiagnosticShort -and $AllowIsolatedDiagnosticCompilers) (Join-Path $PSScriptRoot 'diagnostic-startup-compilers.jsonl')){throw 'Shared or non-isolated build active'}
. (Join-Path $PSScriptRoot 'BenchmarkEnvironment.ps1')
. (Join-Path $PSScriptRoot 'DiagnosticCompilerGuard.ps1')
. (Join-Path $PSScriptRoot 'PriorityJob.ps1')
. (Join-Path $PSScriptRoot '../BenchmarkWatchdog.ps1')
. (Join-Path $PSScriptRoot "../SpikeSamples.ps1")
. (Join-Path $PSScriptRoot "../HudDiagnostics.ps1")
$repo=[IO.Path]::GetFullPath($Repository)
$AssetRepository=[IO.Path]::GetFullPath($AssetRepository)
$Save=[IO.Path]::GetFullPath($Save)
$gameRoot=[IO.Path]::GetFullPath($GameRoot)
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
$priorityJob=[IntPtr]::Zero
$cpuSamplerJob=$null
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
# The timing hook uses the real native NO_MOVIES option. Preserve profile bytes
# before that real service can write them; the existing finally restores them.
$nativeProfileRoots=@((Join-Path $userRoot 'Profiles'),
 (Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'My Games/Beyond The Sword/Profiles'),
 (Join-Path ([Environment]::GetFolderPath('ApplicationData')) 'My Games/Beyond The Sword/Profiles'),
 (Join-Path $gameRoot 'Profiles'))
foreach($nativeProfiles in $nativeProfileRoots){if(Test-Path -LiteralPath $nativeProfiles){foreach($f in Get-ChildItem -LiteralPath $nativeProfiles -File -Recurse){Protect-File $f.FullName}}}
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
 $allFlags=@{}
 foreach($n in @([Environment]::GetEnvironmentVariables('Process').Keys | Where-Object {$_ -like 'C2C_*'})){$allFlags[$n]=[Environment]::GetEnvironmentVariable($n,'Process')}
 $allFlags | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $output 'all-benchmark-flags.json') -Encoding UTF8
 $diagnosticFlags | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $output 'environment-flags.json') -Encoding UTF8
 $logNames=@('ComparisonRNG.log','ComparisonState.log','ComparisonAI.log','ComparisonSnapshot.log','ComparisonFood.log','ComparisonSafety.log','ComparisonInitCore.log','ComparisonDiplo.log','ComparisonDefense.log','MovementCostIdentity.log','CombatTargetIdentity.log','TransportRequests.log','CivilianDecision.log','SettlementPerfTrace.log','CitySupportCacheTrace.log','DefenseDispatchTrace.log','ReadOnlyFailureAudit.log','SlowAITrace.log','UnitScanProfile.log','DoctrineBenchmark.log','DoctrineFixture.log','AIIntentAudit.log','MultipleResources.log','StackPromotions.log','RailRoadRevolution.log','TradeNetwork.log','Shipyards.log','PythonCallstack.log','PythonErr.log','PythonErr2.log','PythonDbg.log','BenchmarkRecalculation.log','PerfComparison_Mod.log','AIPerf_Optimized.log','LocalEconomyAudit.log','xml.log','init.log','C2C.log')
 $logNames += @('DefenderWitness.log')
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
    if(!$f.FullName.StartsWith([IO.Path]::GetFullPath($targetTree).TrimEnd('\')+'\',[StringComparison]::OrdinalIgnoreCase)){throw 'Isolation target escaped mod tree'}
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
 # Optional localization-only comparison against the user's installed rules.
 foreach($extraText in $TextOverlay){
  $sourceText=(Resolve-Path -LiteralPath $extraText).Path
  $textRoot=[IO.Path]::GetFullPath((Join-Path $Repository 'Assets/XML/GameText')).TrimEnd('\')+'\'
  if(!$sourceText.StartsWith($textRoot,[StringComparison]::OrdinalIgnoreCase) -or [IO.Path]::GetExtension($sourceText) -ne '.xml'){throw 'Text overlay must be an XML file in this checkout GameText directory'}
  $targetText=Join-Path $mod ('Assets/XML/GameText/'+[IO.Path]::GetFileName($sourceText))
  Protect-File $targetText
  Copy-Item -LiteralPath $sourceText -Destination $targetText -Force
 }
 # Preserve installed BUG settings, including runtime writes. A sparse
 # source checkout need not contain the user's untracked settings.
 $installedSettings=Join-Path $mod 'UserSettings'
 if(Test-Path -LiteralPath $installedSettings){
  foreach($setting in Get-ChildItem -LiteralPath $installedSettings -Filter '*.ini' -File){Protect-File $setting.FullName}
 }
 $sourceSettings=Join-Path $AssetRepository 'UserSettings'
 $settings=@()
 if(Test-Path -LiteralPath $sourceSettings){$settings=@(Get-ChildItem -LiteralPath $sourceSettings -Filter '*.ini' -File)}
 foreach($setting in $settings){
  $target=Join-Path $mod ('UserSettings/'+$setting.Name)
  if([IO.Path]::GetFullPath($setting.FullName) -eq [IO.Path]::GetFullPath($target)){continue}
  Protect-File $target
  Copy-Item -LiteralPath $setting.FullName -Destination $target -Force
 }
 $screenTarget=Join-Path $mod 'Assets/Python/EntryPoints/CvScreensInterface.py'
 Protect-File $screenTarget
 $screenSource=[IO.File]::ReadAllText($screenTarget)
 $screenNeedle="`tmainInterface.interfaceScreen()"
 if(([regex]::Matches($screenSource,[regex]::Escape($screenNeedle))).Count -ne 2){throw 'Interface-ready gate entry points changed'}
 $screenReplacement=$screenNeedle+"`n`timport os`n`tif os.environ.get('C2C_AI_BENCH_OUTPUT'):`n`t`timport AIPerfBenchmark`n`t`tAIPerfBenchmark.onInterfaceReady()"
 $screenSource=$screenSource.Replace($screenNeedle,$screenReplacement)
 [IO.File]::WriteAllText($screenTarget,$screenSource,[Text.Encoding]::ASCII)
 [IO.File]::WriteAllText((Join-Path $output 'interface-ready-overlay.py'),$screenSource,[Text.Encoding]::ASCII)
 # Capture this checkout's exact build/gameplay inputs; temporary hook overlays
 # are recorded separately in overlays.json and benchmark-hook.py.
 $inputHashes=[ordered]@{}
 foreach($inputTree in @('Sources','Assets','PublicMaps','PrivateMaps','UserSettings')){
  $inputRepository=$AssetRepository
  if($inputTree -eq 'Sources'){$inputRepository=$Repository}
  $inputFolder=Join-Path $inputRepository $inputTree
  if(Test-Path -LiteralPath $inputFolder){
   foreach($inputFile in Get-ChildItem -LiteralPath $inputFolder -Recurse -File | Sort-Object FullName){
    if($inputFile.Extension -in @('.h','.hpp','.cpp','.def','.xml','.py','.ini','.cfg')){
     $relativeInput=$inputFile.FullName.Substring($inputRepository.Length+1)
     $inputHashes[$relativeInput]=(Get-FileHash -LiteralPath $inputFile.FullName -Algorithm SHA256).Hash
    }
   }
  }
 }
 $inputHashes | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $output 'source-assets-settings.json') -Encoding UTF8
 # UI Python and its C2C theme definitions are one input. Do not pair this
 # checkout's new controls with the installation's older Resource tree.
 $resourceSource=Join-Path $AssetRepository 'Resource'
 if(Test-Path -LiteralPath $resourceSource){
  foreach($f in Get-ChildItem -LiteralPath $resourceSource -Recurse -File){
   $relative=$f.FullName.Substring($resourceSource.TrimEnd('/','\').Length+1)
   $target=Join-Path (Join-Path $mod 'Resource') $relative
   if((Test-Path -LiteralPath $target) -and (Get-FileHash -LiteralPath $target).Hash -eq (Get-FileHash -LiteralPath $f.FullName).Hash){continue}
   Protect-File $target
   New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force | Out-Null
   Copy-Item -LiteralPath $f.FullName -Destination $target -Force
  }
 }

 $hudTarget=Join-Path $mod 'Assets/Python/Screens/CvMainInterface.py'
 Protect-File $hudTarget
 Install-C2CHudStyleTrace -Path $hudTarget -Output $output
 $eventTarget=Join-Path $mod 'Assets/Python/EntryPoints/CvRandomEventInterface.py'
 Protect-File $eventTarget
 $eventSource=[IO.File]::ReadAllText($eventTarget)
 $eventObserver=@'

# Temporary read-only event completion evidence; original callback still runs.
_C2CBenchmarkNewWorldOriginal = triggerNewWorldCities
def triggerNewWorldCities(argsList):
 import os
 player = GC.getPlayer(argsList[1].ePlayer)
 before = player.getNumCities()
 _C2CBenchmarkNewWorldOriginal(argsList)
 path = os.path.join(os.environ['C2C_AI_BENCH_OUTPUT'], 'new-world-events.tsv')
 target = open(path, 'a')
 try:
  target.write('%d\t%d\t%d\t%d\t%d\n' % (GC.getGame().getGameTurn(), argsList[0], argsList[1].ePlayer, before, player.getNumCities()))
 finally:
  target.close()
'@
 [IO.File]::WriteAllText($eventTarget,$eventSource+"`n"+$eventObserver,[Text.UTF8Encoding]::new($false))
 [IO.File]::WriteAllText((Join-Path $output 'event-observer-overlay.py'),$eventObserver,[Text.UTF8Encoding]::new($false))
 if($GameUtilsSource){
  $gameUtilsTarget=Join-Path $mod 'Assets/Python/CvGameUtils.py';Protect-File $gameUtilsTarget
  Copy-Item -LiteralPath $GameUtilsSource -Destination $gameUtilsTarget -Force
  @{source=$GameUtilsSource;target=$gameUtilsTarget;sha256=(Get-FileHash -LiteralPath $gameUtilsTarget).Hash}|ConvertTo-Json|Set-Content (Join-Path $output 'game-utils-overlay.json')
 }
 $dllTarget=Join-Path $mod 'Assets/CvGameCoreDLL.dll';Protect-File $dllTarget;Copy-Item -LiteralPath $dll -Destination $dllTarget -Force
 $iniTarget=Join-Path $userRoot 'CivilizationIV.ini';Protect-File $iniTarget
 $ini=[IO.File]::ReadAllText($iniTarget)
 foreach($pair in @(@('FullScreen','0'),@('LoggingEnabled','1'),@('AudioEnable',$(if($KeepAudioEnabled){'1'}else{'0'})),@('AutoSaveInterval','0'),@('MaxAutoSaves','0'))){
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
 [IO.File]::WriteAllText((Join-Path $output 'benchmark-hook.py'),$hook,[Text.Encoding]::ASCII)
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
 [IO.File]::WriteAllText($marker,'No-save performance 100-turn benchmark; full recalculation.')
 $overlays | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $output 'overlays.json') -Encoding UTF8
 [Environment]::SetEnvironmentVariable('C2C_AI_BENCH_OUTPUT',$output,'Process')
 [Environment]::SetEnvironmentVariable('C2C_AI_BENCH_ROUNDS',[string]$Rounds,'Process')
 [Environment]::SetEnvironmentVariable('C2C_POPULATION_DIAGNOSTICS','0','Process')
 if($RoadAudit){[Environment]::SetEnvironmentVariable('C2C_ROAD_JOB_AUDIT','1','Process')}
 if($LightRoadAudit){[Environment]::SetEnvironmentVariable('C2C_ROAD_JOB_AUDIT','2','Process')}
 $roleMetadata=Join-Path $AssetRepository 'role-instrumentation.json'
 $census=if((Test-Path -LiteralPath $roleMetadata) -and (Get-Content -LiteralPath $roleMetadata -Raw | ConvertFrom-Json).allRoles){'1'}else{'0'}
 [Environment]::SetEnvironmentVariable('C2C_UNIT_CENSUS',$census,'Process')
 if(Get-Process Civ4BeyondSword -ErrorAction SilentlyContinue){throw 'A different game appeared before launch.'}

 $hardware=@{processors=@(Get-CimInstance Win32_Processor | Select-Object Name,MaxClockSpeed,NumberOfCores,NumberOfLogicalProcessors);powerPlan=(& powercfg /getactivescheme | Out-String).Trim();battery=@(Get-CimInstance Win32_Battery | Select-Object BatteryStatus,EstimatedChargeRemaining);sampleIntervalSeconds=1;qpcFrequency=[Diagnostics.Stopwatch]::Frequency;affinityMask='0x554';priorityClass='BelowNormal';clockTargetMHz=4200;exactHardwareLock=$false}
 $hardware | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $output 'cpu-hardware.json') -Encoding UTF8
 $cpuSamplerJob=Start-Job -FilePath (Join-Path $PSScriptRoot 'CpuSampler.ps1') -ArgumentList $output
 $cpuReadyWatch=[Diagnostics.Stopwatch]::StartNew()
 while(!(Test-Path -LiteralPath (Join-Path $output 'cpu-ready.txt'))){
  if($cpuSamplerJob.State -eq 'Failed' -or $cpuReadyWatch.Elapsed.TotalSeconds -gt 30){Receive-Job $cpuSamplerJob;throw 'CPU frequency sampler did not start'}
  Start-Sleep -Milliseconds 250
 }
 $arguments=@('"mod= mods\Caveman2Cosmos"',('/fxsload="'+$saveCopy+'"'))
 if($ManualLoad){$arguments=@('-mod="Caveman2Cosmos"')}
 @{arguments=$arguments;manualLoad=[bool]$ManualLoad;copiedInput=$saveCopy;assetRepository=$AssetRepository;
   textOverlay=@($TextOverlay | ForEach-Object {@{path=(Resolve-Path -LiteralPath $_).Path;sha256=(Get-FileHash -LiteralPath $_).Hash}})} |
  ConvertTo-Json -Depth 4 | Set-Content (Join-Path $output 'launch-configuration.json')
 $windowStyle='Hidden';if($VisibleGame){$windowStyle='Normal'}
 $pdb=[IO.Path]::ChangeExtension($dll,'pdb')
 $buildIdentity=@{sourceCommit=$SourceCommit;dll=$dll;dllSha256=(Get-FileHash -LiteralPath $dll).Hash;saveSha256=$inputSaveHash}
 if(Test-Path -LiteralPath $pdb){$buildIdentity.pdb=$pdb;$buildIdentity.pdbSha256=(Get-FileHash -LiteralPath $pdb).Hash}
 $dumpWriter=Build-C2CBenchmarkDumpWriter -Output $output
 $existingNativeDumps=@(Get-ChildItem -LiteralPath $gameRoot -File -Filter 'MiniDump-*.dmp' | Select-Object -ExpandProperty Name)
 $nativeDumpStart=[DateTime]::UtcNow
 $process=Start-Process -FilePath (Join-Path $gameRoot 'Civ4BeyondSword.exe') -ArgumentList $arguments -WorkingDirectory $gameRoot -WindowStyle $windowStyle -PassThru
 $turnWatchdog=New-C2CBenchmarkWatchdog -Process $process -Output $output -DumpWriter $dumpWriter -BuildIdentity $buildIdentity -TurnSeconds $TurnTimeoutSeconds -StartupSeconds $StartupTimeoutSeconds
 $priorityJob=[C2CBenchmarkPriorityJob]::Hold($process.Id)
 $process.Refresh()
 @{id=$process.Id;affinity=[long]$process.ProcessorAffinity;priority=[string]$process.PriorityClass;jobPriorityAndAffinityEnforced=$true} | ConvertTo-Json | Set-Content (Join-Path $output 'process-environment.json')
 $watch=[Diagnostics.Stopwatch]::StartNew()
 $memory=[Collections.Generic.List[string]]::new();$memory.Add("elapsedSeconds`tturn`tworkingSetBytes`tprivateBytes`tCPUSeconds`tvirtualBytes`thandles")
 while($true){
  Start-Sleep -Seconds 2
  if($cpuSamplerJob.State -eq 'Failed'){Receive-Job $cpuSamplerJob;throw 'CPU sampler failed'}
  if(Get-C2CDiagnosticBlockingBuilds ($DiagnosticShort -and $AllowIsolatedDiagnosticCompilers) (Join-Path $output 'isolated-compiler-observations.jsonl')){throw 'A non-isolated or shared build appeared during measurement'}
  if(Get-Process Civ4BeyondSword -ErrorAction SilentlyContinue | Where-Object {$_.Id -ne $process.Id}){throw 'Another game appeared during measurement'}
  if(Get-Process oc4core -ErrorAction SilentlyContinue){throw 'Other agent game appeared; stopping only this benchmark'}
  $process.Refresh()
  foreach($errName in @('PythonErr.log','PythonErr2.log')){
   $errPath=Join-Path $userRoot ('Logs/'+$errName)
   if((Test-Path $errPath) -and (Get-Item $errPath).LastWriteTimeUtc -ge $process.StartTime.ToUniversalTime() -and (Get-C2CBenchmarkLogText $errPath) -match 'Traceback \(most recent call last\)'){throw ('Startup/runtime Python error: '+$errName)}
  }
  if($process.HasExited){@{exitCode=$process.ExitCode;utc=[DateTime]::UtcNow.ToString('o')} | ConvertTo-Json | Set-Content (Join-Path $output 'game-exit.json');throw 'Game exited before the diagnostic campaign completed.'}
  # The executable/background handling can adjust priority during startup.
  # Normalize only before the measured window; later changes invalidate a run.
  $latestStatusPath=Join-Path $output 'status.txt';$lastBoundary=-1
  if(Test-Path $latestStatusPath){$latestStatus=Get-C2CBenchmarkLogText $latestStatusPath;if($latestStatus -match 'currentTurn=(\d+)'){$lastBoundary=[int]$Matches[1]}}
  if([long]$process.ProcessorAffinity -ne 0x554 -or $process.PriorityClass -ne [Diagnostics.ProcessPriorityClass]::BelowNormal){
   @{utc=[DateTime]::UtcNow.ToString('o');affinity=[long]$process.ProcessorAffinity;priority=[string]$process.PriorityClass} | ConvertTo-Json | Set-Content (Join-Path $output 'environment-change.json')
   throw 'Game CPU affinity/priority changed during the run'
  }
  if($watch.Elapsed.TotalSeconds -gt 14400){throw 'Diagnostic campaign timeout.'}
  $statusFile=Join-Path $output 'status.txt'
  $status=''
  if(Test-Path -LiteralPath $statusFile){$status=(Get-C2CBenchmarkLogText $statusFile) ?? ''}
  if($status.StartsWith('ERROR')){throw $status}
  Assert-C2CBenchmarkProgress -Watchdog $turnWatchdog -Status $status
  Save-C2CSpikeSample -Watchdog $turnWatchdog -Output $output
  if($StateOnly -and $status.StartsWith('STATE_COMPLETE')){break}
  if($DiagnosticShort -and $status.StartsWith('DIAGNOSTIC_COMPLETE') -and $status -match 'startTurn=(\d+)'){
   $diagnosticLast=[int]$Matches[1]+4
   $aggregate=Join-Path $userRoot 'Logs/PerfComparison_Mod.log'
   if((Test-Path $aggregate) -and (Get-C2CBenchmarkLogText $aggregate) -match ('PERF_ROUND [^\r\n]*turn='+$diagnosticLast+' ')){break}
  }
  if($status -match 'startTurn=(\d+) endTurn=(\d+)'){
   $start=[int]$Matches[1];$end=[int]$Matches[2];$turn=$start
   if($status -match 'currentTurn=(\d+)'){$turn=[int]$Matches[1]}
   $memory.Add([string]::Format([Globalization.CultureInfo]::InvariantCulture,"{0:F3}`t{1}`t{2}`t{3}`t{4:F3}`t{5}`t{6}",$watch.Elapsed.TotalSeconds,$turn,$process.WorkingSet64,$process.PrivateMemorySize64,$process.TotalProcessorTime.TotalSeconds,$process.VirtualMemorySize64,$process.HandleCount))
   $memory | Set-Content -LiteralPath (Join-Path $output 'memory-samples.tsv') -Encoding ASCII
   if($RoadAudit -and $status.StartsWith('AUDIT_COMPLETE')){
    $MeasuredTurns=$turn-$start;$end=$turn;break
   }
   if($CheckpointOnly -and $status.StartsWith('CHECKPOINT_COMPLETE')){
    $MeasuredTurns=$turn-$start;$end=$turn;break
   }
   if($turn -ge $start+$MeasuredTurns){
    $aggregate=Join-Path $userRoot 'Logs/PerfComparison_Mod.log'
    break
   }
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
 } elseif($DiagnosticShort) {
  @{configuration=$Name;diagnosticOnly=$true;initializationOnly=$false;fullDllRecalculation=$true;autosaveDisabledInDLL=$true;lastRequiredNativeTurn=$diagnosticLast;dllSha256=(Get-FileHash -LiteralPath $dll).Hash;saveSha256=(Get-FileHash -LiteralPath $saveCopy).Hash;sourceCommit=$SourceCommit} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $output 'diagnostic-manifest.json') -Encoding UTF8
  Write-Output "Completed $Name; four full native turns retained for detailed counters, excluded from headline timing."
 } else {
  @{architecture='x86';configuration=$Name;rounds=$Rounds;startTurn=$start;endTurn=$start+$MeasuredTurns;comparedTurns=@(($start+1)..($start+$MeasuredTurns));fullDllRecalculation=$true;timingClaim=(!$RoadAudit -and !$CheckpointOnly);functionalRoadAudit=[bool]$RoadAudit;checkpointPreparation=[bool]$CheckpointOnly;autosaveDisabledInDLL=$true;dllSha256=(Get-FileHash -LiteralPath $dll).Hash;saveSha256=(Get-FileHash -LiteralPath $saveCopy).Hash;sourceCommit=$SourceCommit} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $output 'manifest.json') -Encoding UTF8
  # State comparison only; no aggregate performance-instrumented DLL required.
  Write-Output "Completed $Name, turns $start to $($end-1)."
 }
} catch {
 # Keep the original failure even if a delayed DLL unload complicates cleanup.
 try { Save-C2CHudFailure -Process $process -Output $output -Failure $_ } catch { Write-Warning $_ }
 $_ | Out-String | Set-Content -LiteralPath (Join-Path $output 'failure.txt') -Encoding UTF8
 foreach($logName in $logNames){$path=Join-Path (Join-Path $userRoot 'Logs') $logName;if(Test-Path -LiteralPath $path){Copy-Item -LiteralPath $path -Destination (Join-Path $output $logName)}}
 throw
} finally {
 if($null -ne $process){$process.Refresh();if(!$process.HasExited){Stop-Process -Id $process.Id -Force;$process.WaitForExit()}}
 if($nativeDumpStart){
  try { Copy-C2CHudNativeDumps -GameRoot $gameRoot -Output $output -Start $nativeDumpStart -Existing $existingNativeDumps } catch { Write-Warning $_ }
 }
 if($priorityJob -ne [IntPtr]::Zero){[C2CBenchmarkPriorityJob]::CloseHandle($priorityJob) | Out-Null}
 if($null -ne $cpuSamplerJob){
  Stop-Job -Job $cpuSamplerJob
  Receive-Job -Job $cpuSamplerJob -ErrorAction Continue *> (Join-Path $output 'cpu-sampler-job.log')
  Remove-Job -Job $cpuSamplerJob
 }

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
