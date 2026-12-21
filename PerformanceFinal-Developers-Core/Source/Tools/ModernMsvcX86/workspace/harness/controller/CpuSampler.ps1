param([Parameter(Mandatory=$true)][string]$OutputDirectory)
$ErrorActionPreference='Stop'
# Start-Job -FilePath does not reliably supply PSScriptRoot; keep this reader self-contained.
function Get-C2CBenchmarkLogText([string]$Path){
 $stream=[IO.FileStream]::new($Path,[IO.FileMode]::Open,[IO.FileAccess]::Read,([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
 $reader=[IO.StreamReader]::new($stream)
 try {return $reader.ReadToEnd()} finally {$reader.Dispose()}
}

$counterPaths=@()
foreach($instance in @('0,2','0,4','0,6','0,8','0,10')){
 foreach($counter in @('Actual Frequency','Processor Frequency','% Processor Performance','% Processor Utility','% Processor Time','Performance Limit Flags','% Performance Limit')){
  $counterPaths+=('\Processor Information('+ $instance +')\'+$counter)
 }
}
$writer=[IO.StreamWriter]::new((Join-Path $OutputDirectory 'cpu-frequency.tsv'),$false,[Text.Encoding]::ASCII)
$writer.WriteLine("utc`tqpc`tuptimeMs`tturn`tinstance`tactualMHz`tbaseMHz`tperformancePct`tutilityPct`tbusyPct`tlimitFlags`tperformanceLimitPct")
try {
 Get-Counter -Counter $counterPaths -SampleInterval 1 -Continuous | ForEach-Object {
  $sample=$_;$rows=@{};$turn=-1
  $sampleQpc=[Diagnostics.Stopwatch]::GetTimestamp()
  $sampleUptime=[long][Environment]::TickCount
  if($sampleUptime -lt 0){$sampleUptime+=4294967296}
  $statusPath=Join-Path $OutputDirectory 'status.txt'
  if(Test-Path -LiteralPath $statusPath){
   try {$status=(Get-C2CBenchmarkLogText $statusPath);if($status -match 'currentTurn=(\d+)'){$turn=[int]$Matches[1]}}
   catch [IO.IOException] {$turn=-1}
  }
  foreach($item in $sample.CounterSamples){
   if($item.Status -ne 0 -and $item.Status -ne 1){continue}
   if(!$rows.ContainsKey($item.InstanceName)){$rows[$item.InstanceName]=@{}}
   $counterName=$item.Path.Substring($item.Path.LastIndexOf('\')+1).ToLowerInvariant()
   $rows[$item.InstanceName][$counterName]=[double]$item.CookedValue
  }
  foreach($instance in ($rows.Keys | Sort-Object)){
   $row=$rows[$instance];$values=@($sample.Timestamp.ToUniversalTime().ToString('o'),[string]$sampleQpc,[string]$sampleUptime,[string]$turn,$instance)
   foreach($key in @('actual frequency','processor frequency','% processor performance','% processor utility','% processor time','performance limit flags','% performance limit')){
    $values+= $(if($row.ContainsKey($key)){$row[$key].ToString('F6',[Globalization.CultureInfo]::InvariantCulture)}else{''})
   }
   $writer.WriteLine(($values -join "`t"))
  }
  $writer.Flush()
  if($rows.Count -gt 0){[IO.File]::WriteAllText((Join-Path $OutputDirectory 'cpu-ready.txt'),'Sampling per-core Windows PDH counters; no power/affinity changes.')}
 }
} catch {
 $_ | Out-String | Set-Content -LiteralPath (Join-Path $OutputDirectory 'cpu-error.txt') -Encoding UTF8
 throw
} finally {$writer.Dispose()}
