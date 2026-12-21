$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$controller=Join-Path $root 'Tools/ModernMsvcX86/workspace/harness/controller'
$out=Join-Path $root 'Build/BenchmarkLoggingRegression'
New-Item -ItemType Directory -Path $out -Force | Out-Null
function Function-Text([string]$Path,[string]$Name){
 $tokens=$null;$errors=$null
 $ast=[Management.Automation.Language.Parser]::ParseFile($Path,[ref]$tokens,[ref]$errors)
 if($errors.Count){throw ($errors|Out-String)}
 $functions=@($ast.FindAll({param($a) $a -is [Management.Automation.Language.FunctionDefinitionAst] -and $a.Name -eq $Name},$true))
 if($functions.Count -ne 1){throw "Expected one $Name in $Path"}
 return $functions[0].Extent.Text.Replace("`r`n","`n")
}
. (Join-Path $root 'Tools/BenchmarkEnvironment.ps1')
$reader=Function-Text (Join-Path $root 'Tools/BenchmarkEnvironment.ps1') 'Get-C2CBenchmarkLogText'
foreach($file in @((Join-Path $controller 'BenchmarkEnvironment.ps1'),(Join-Path $controller 'CpuSampler.ps1'))){
 if((Function-Text $file 'Get-C2CBenchmarkLogText') -ne $reader){throw 'Reader copies differ'}
}
$file=Join-Path $out 'status.txt'
[IO.File]::WriteAllText($file,'RUNNING currentTurn=821')
$writer=[IO.FileStream]::new($file,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::ReadWrite)
try {
 if((Get-C2CBenchmarkLogText $file) -ne 'RUNNING currentTurn=821'){throw 'Reader failed with live writer'}
 for($i=0;$i -lt 100;$i++){
  $data=[Text.Encoding]::ASCII.GetBytes(('RUNNING currentTurn='+[string](821+$i)))
  $writer.Position=0;$writer.SetLength(0);$writer.Write($data,0,$data.Length);$writer.Flush()
  if((Get-C2CBenchmarkLogText $file) -ne [Text.Encoding]::ASCII.GetString($data)){throw 'Live status read differs'}
 }
} finally {$writer.Dispose()}

# Run the actual sampler through Start-Job -FilePath; only PDH input is fake.
$initialization={
 function global:Get-Counter {
  param($Counter,$SampleInterval,[switch]$Continuous)
  for($i=0;$i -lt 3;$i++){
   $samples=@(
    [pscustomobject]@{Status=0;InstanceName='0,2';Path='\Processor Information(0,2)\Actual Frequency';CookedValue=3900},
    [pscustomobject]@{Status=0;InstanceName='0,2';Path='\Processor Information(0,2)\Processor Frequency';CookedValue=3500},
    [pscustomobject]@{Status=0;InstanceName='0,2';Path='\Processor Information(0,2)\% Processor Time';CookedValue=70})
   [pscustomobject]@{Timestamp=[datetime]::UtcNow;CounterSamples=$samples}
  }
 }
}
$job=Start-Job -InitializationScript $initialization -FilePath (Join-Path $controller 'CpuSampler.ps1') -ArgumentList $out
try {
 if(!(Wait-Job $job -Timeout 30)){throw 'Owned sampler fixture timed out'}
 Receive-Job $job -ErrorAction Stop
 if($job.State -ne 'Completed'){throw 'Actual sampler job failed'}
 $samples=@(Import-Csv -LiteralPath (Join-Path $out 'cpu-frequency.tsv') -Delimiter "`t")
 if($samples.Count -ne 3 -or @($samples|Where-Object{$_.turn -ne '920' -or $_.actualMHz -ne '3900.000000'}).Count){throw 'Sampler lost status or counter rows'}
} finally {
 if($job.State -eq 'Running'){Stop-Job $job}
 Remove-Job $job -Force
}

# Execute each real inventory function with synthetic objects, never Documents.
$launchers=@((Join-Path $root 'Tools/RunAIRoleBenchmark.ps1'),(Join-Path $controller 'RunReference.ps1'))
if(Test-Path -LiteralPath (Join-Path $root 'Tools/RunPathOpportunity.ps1')){$launchers+=Join-Path $root 'Tools/RunPathOpportunity.ps1'}
foreach($launcher in $launchers){
 $text=Get-Content -LiteralPath $launcher -Raw
 if($text -match 'Get-Content\s+(?:-LiteralPath\s+)?\$(?:statusFile|latestStatusPath)\s+-Raw'){throw 'Blocking live-status reader remains'}
 $code=[scriptblock]::Create((Function-Text $launcher 'Save-Inventory'))
 & {
  param($code)
  $userRoot='C:\synthetic-inventory';$stamp=[datetime]'2026-11-21T00:00:00Z'
  $fakeFiles=@()
  foreach($pair in @(@('local',32),@('cached',1024),@('offline',4096),@('recall-open',262144),@('recall-data',4194304))){
   $fakeFiles+=[pscustomobject]@{FullName=$pair[0];Extension='.CivBeyondSwordSave';Attributes=$pair[1];Length=100;LastWriteTimeUtc=$stamp}
  }
  $calls=[Collections.Generic.List[string]]::new()
  function Test-Path {param($LiteralPath) return $true}
  function Get-ChildItem {param($LiteralPath,[switch]$Recurse,[switch]$File) return $fakeFiles}
  function Get-FileHash {param($LiteralPath,$Algorithm)
   if($LiteralPath -notin @('local','cached')){throw 'Would hydrate a cloud placeholder'}
   $calls.Add($LiteralPath);[pscustomobject]@{Hash=('A'*64)}
  }
  . $code
  $inventory=Save-Inventory
  if($inventory.Count -ne 5 -or $calls.Count -ne 2){throw 'Inventory coverage differs'}
  foreach($name in @('offline','recall-open','recall-data')){if(!$inventory[$name].StartsWith('CLOUD-NOT-READ:')){throw 'Cloud metadata missing'}}
 } $code
}
'PASS actual shared readers with an open writer and100rewrites;actual Start-Job sampler3rows;launcher syntax and live-status gates;actual save inventories local hashes/cloud metadata only;no game or original saves accessed'
