param([string]$Name='Atomic-01',[int]$TimeoutSeconds=1800,[switch]$ResourceOverlapOnly,[switch]$ReloadOnly,[switch]$AIResume,[switch]$SeaBuildingOnly,[string]$SourceSave,[int]$Rounds=6)
$ErrorActionPreference='Stop'
$repository=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$workspace='C:\civ4-dev\Caveman2Cosmos'
$gameRoot='C:\GOG Games\Civilization IV Complete\Civ4\Beyond the Sword'
$gameExe=Join-Path $gameRoot 'Civ4BeyondSword.exe'
$mod=Join-Path $gameRoot 'Mods\Caveman2Cosmos'
$save=Join-Path $workspace 'Build\LateSaveMasterMod_2026-10-13\Snofru-standard4.CivBeyondSwordSave'
if($SourceSave){$save=[IO.Path]::GetFullPath($SourceSave)}
$output=Join-Path $repository ('Build\InGameMultipleImprovements\'+$Name)
if(Get-Process -Name Civ4BeyondSword -ErrorAction SilentlyContinue){throw 'A game is already running; it will not be stopped.'}
if(Test-Path -LiteralPath $output){throw 'Use a new run name.'}
if(!(Test-Path -LiteralPath $save)){throw 'Atomic reference save is missing.'}
$saveHash=(Get-FileHash -LiteralPath $save -Algorithm SHA256).Hash
New-Item -ItemType Directory -Path $output -Force|Out-Null
$backup=Join-Path $output 'original-files'
New-Item -ItemType Directory -Path $backup|Out-Null
$saveCopy=Join-Path $output 'Atomic_Source_Copy.CivBeyondSwordSave'
Copy-Item -LiteralPath $save -Destination $saveCopy
$hookTarget=Join-Path $mod 'Assets\Python\MultipleImprovementsInGameTest.py'
if(Test-Path -LiteralPath $hookTarget){throw 'An earlier test hook exists; restore it before testing.'}
$changed=@()
$process=$null
try{
 $runtimeFiles=@(& git -C $repository diff --name-only master -- Assets)+@(& git -C $repository ls-files --others --exclude-standard -- Assets)
 $runtimeFiles=@($runtimeFiles|Where-Object{$_ -notmatch '(\.pyproj|\.pyc)$' -and $_ -notmatch '__pycache__'}|Sort-Object -Unique)+@('Assets/CvGameCoreDLL.dll')
 foreach($asset in $runtimeFiles){
   $relative=$asset.Replace('/','\')
   $target=Join-Path $mod $relative
   $source=Join-Path $repository $relative
   if($relative -eq 'Assets\CvGameCoreDLL.dll'){$source=Join-Path $repository 'Build\Release\CvGameCoreDLL.dll'}
   if(!(Test-Path -LiteralPath $source -PathType Leaf)){continue}
   if((Test-Path -LiteralPath $target) -and (Get-FileHash -LiteralPath $source).Hash -eq (Get-FileHash -LiteralPath $target).Hash){continue}
   $saved=$null
   if(Test-Path -LiteralPath $target){
    $saved=Join-Path $backup $relative
    New-Item -ItemType Directory -Path (Split-Path -Parent $saved) -Force|Out-Null
    Copy-Item -LiteralPath $target -Destination $saved
   }
   $changed+=@{target=$target;backup=$saved}
   New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force|Out-Null
   Copy-Item -LiteralPath $source -Destination $target -Force
 }
 $init=Join-Path $mod 'Assets\Config\init.xml'
 $initBackup=Join-Path $backup 'test-init.xml'
 Copy-Item -LiteralPath $init -Destination $initBackup
 $changed+=@{target=$init;backup=$initBackup}
 $encoding=[Text.Encoding]::GetEncoding(28591)
 $text=$encoding.GetString([IO.File]::ReadAllBytes($init))
 if(!$text.Contains('</bug>')){throw 'Invalid BUG init.xml'}
 $events=@'
<event type="OnLoad" module="MultipleImprovementsInGameTest" function="onLoad"/>
<event type="gameUpdate" module="MultipleImprovementsInGameTest" function="onUpdate"/>
<event type="BeginGameTurn" module="MultipleImprovementsInGameTest" function="onBeginTurn"/>
<event type="improvementBuilt" module="MultipleImprovementsInGameTest" function="onImprovementBuilt"/>
'@
 [IO.File]::WriteAllBytes($init,$encoding.GetBytes($text.Replace('</bug>',$events+"`n</bug>")))
 $hook=[IO.File]::ReadAllText((Join-Path $PSScriptRoot 'MultipleImprovementsInGame.py'))
 $hook=$hook.Replace("_directory = ''",("_directory = r'"+$output+"'"))
 if($AIResume){$SeaBuildingOnly=$true;$hook=$hook.Replace('_aiResume = False','_aiResume = True').Replace("_resumeDirectory = ''",("_resumeDirectory = r'"+(Split-Path -Parent $save)+"'"))}
 if($ReloadOnly){$hook=$hook.Replace('_reloadOnly = False','_reloadOnly = True')}
 if($ResourceOverlapOnly){$hook=$hook.Replace('_resourceOnly = False','_resourceOnly = True')}
 if($SeaBuildingOnly){$hook=$hook.Replace('_seaOnly = False','_seaOnly = True').Replace('_rounds = 6',('_rounds = '+$Rounds))}
 [IO.File]::WriteAllText($hookTarget,$hook,[Text.Encoding]::ASCII)
 $profile=Join-Path $output 'profile'
 New-Item -ItemType Directory -Path (Join-Path $profile 'Logs') -Force|Out-Null
 New-Item -ItemType Directory -Path (Join-Path $profile 'Saves\single\auto') -Force|Out-Null
 $ini=[IO.File]::ReadAllText('C:\Users\przem\OneDrive\Documents\My Games\Beyond The Sword\CivilizationIV.ini')
 foreach($setting in @(@('fullscreen','0'),@('loggingenabled','1'),@('maxautosaves','0'),@('autosaveinterval','0'))){
  $pattern='(?im)^\s*'+$setting[0]+'\s*=.*$'
  if($ini -match $pattern){$ini=[regex]::Replace($ini,$pattern,($setting[0]+' = '+$setting[1]))}
  else{$ini+="`r`n"+$setting[0]+' = '+$setting[1]}
 }
 [IO.File]::WriteAllText((Join-Path $profile 'CivilizationIV.ini'),$ini,[Text.Encoding]::ASCII)
 @{
  sourceSave=$save;sourceSaveSha256=$saveHash;dllSha256=(Get-FileHash -LiteralPath (Join-Path $mod 'Assets\CvGameCoreDLL.dll')).Hash;
  output=$output;rounds=$Rounds;isolatedProfile=$true;temporaryChanges=$changed
 }|ConvertTo-Json -Depth 5|Set-Content -LiteralPath (Join-Path $output 'manifest.json') -Encoding UTF8
 $arguments=@('"mod= mods\Caveman2Cosmos"',('/fxsload="'+$saveCopy+'"'),('/ALTROOT="'+$profile+'"'))
 $process=Start-Process -FilePath $gameExe -ArgumentList $arguments -WorkingDirectory $gameRoot -WindowStyle Hidden -PassThru
 $process.Id|Set-Content -LiteralPath (Join-Path $output 'game-pid.txt')
 Write-Output ('Started disposable Atomic game, PID '+$process.Id+'. Results: '+$output)
 $watch=[Diagnostics.Stopwatch]::StartNew()
 $lastStatus=''
 while($true){
  Start-Sleep -Seconds 2
  $process.Refresh()
  if($process.HasExited){throw ('Game exited with code '+$process.ExitCode)}
  if($watch.Elapsed.TotalSeconds -gt $TimeoutSeconds){throw 'In-game test timed out.'}
  $statusFile=Join-Path $output 'status.txt'
  if(Test-Path -LiteralPath $statusFile){
   $state=[IO.File]::ReadAllText($statusFile)
   if($state -ne $lastStatus){Write-Output $state.Trim();$lastStatus=$state}
   if($state.StartsWith('ERROR')){throw $state}
  }
  if(Test-Path -LiteralPath (Join-Path $output 'stop.txt')){break}
 }
}finally{
 if($null -ne $process){
  $process.Refresh()
  if(!$process.HasExited){Stop-Process -Id $process.Id -Force;$process.WaitForExit()}
 }
 if(Test-Path -LiteralPath $hookTarget){Remove-Item -LiteralPath $hookTarget}
 $hookBytecode=[IO.Path]::ChangeExtension($hookTarget,'.pyc')
 if(Test-Path -LiteralPath $hookBytecode){Remove-Item -LiteralPath $hookBytecode}
 [array]::Reverse($changed)
 foreach($item in $changed){
  if($item.backup){Copy-Item -LiteralPath $item.backup -Destination $item.target -Force}
  else{
   $resolved=[IO.Path]::GetFullPath($item.target)
   if(!$resolved.StartsWith($mod+'\',[StringComparison]::OrdinalIgnoreCase)){throw 'Unsafe cleanup target.'}
   if(Test-Path -LiteralPath $resolved){Remove-Item -LiteralPath $resolved}
  }
 }
 if((Get-FileHash -LiteralPath $save -Algorithm SHA256).Hash -ne $saveHash){throw 'Original save hash changed.'}
 Write-Output ('Restored installed runtime files and verified unchanged original save. Results: '+$output)
}
