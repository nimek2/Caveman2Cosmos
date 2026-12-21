$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
. (Join-Path $root 'Tools/BenchmarkEnvironment.ps1')
if(Get-Process Civ4BeyondSword,FBuild,cl,link -ErrorAction SilentlyContinue){throw 'No native compilation during a game/build'}
$common=(& git -C $root rev-parse --git-common-dir).Trim()
if(![IO.Path]::IsPathRooted($common)){$common=Join-Path $root $common}
$deps=Join-Path ([IO.Path]::GetFullPath((Join-Path $common '..'))) 'Build/deps'
$sdk=Join-Path $deps 'Microsoft Visual C++ Toolkit 2003';$win=Join-Path $deps 'Microsoft SDKs/Windows/v6.0'
$out=Join-Path $root 'Build/NativeAIRegression/benchmark-environment'
New-Item -ItemType Directory -Path $out -Force | Out-Null
$names=@(Get-C2CBenchmarkDiagnosticNames);$saved=@{}
foreach($n in $names){$saved[$n]=[Environment]::GetEnvironmentVariable($n,'Process')}
$savedPath=$env:PATH
function Check([bool]$Absent,[string]$Case){
 $file=Join-Path $out ($Case+'.txt')
 $child=Start-Process -FilePath (Join-Path $out 'probe.exe') -ArgumentList ('"'+$file+'"') -WindowStyle Hidden -PassThru
 if(!$child.WaitForExit(15000)){Stop-Process -Id $child.Id -Force;throw 'Own probe timed out'}
 if($child.ExitCode -ne 0){throw 'Native environment probe failed'}
 $lines=@(Get-Content -LiteralPath $file)
 if($lines.Count -ne 4){throw 'Missing native flags'}
 foreach($line in $lines){
  if($Absent -and $line -notmatch 'CRT=<NULL> WIN32_length=0 WIN32_error=203$'){throw $line}
  if(!$Absent -and $line -notmatch 'CRT= WIN32_length=0 WIN32_error=0$'){throw $line}
 }
}
try {
 $env:PATH=(Join-Path $sdk 'bin')+';'+$savedPath
 & (Join-Path $sdk 'bin/cl.exe') /nologo /O2 /MD /EHsc ('/I'+(Join-Path $sdk 'include')) ('/I'+(Join-Path $win 'Include')) ('/Fe'+(Join-Path $out 'probe.exe')) ('/Fo'+(Join-Path $out 'probe.obj')) (Join-Path $PSScriptRoot 'BenchmarkEnvironmentProbe.cpp') /link ('/LIBPATH:'+(Join-Path $sdk 'lib')) ('/LIBPATH:'+(Join-Path $win 'Lib'))
 if($LASTEXITCODE -ne 0){throw 'Native environment probe compilation failed'}
 foreach($n in $names){[Environment]::SetEnvironmentVariable($n,$null,'Process')}
 Check $false 'old-null-coercion'
 Repair-C2CBenchmarkEmptyDiagnosticFlags
 Check $true 'normalized-absent'
 foreach($n in $names){Set-C2CBenchmarkEnvironmentValue $n '1';Set-C2CBenchmarkEnvironmentValue $n $null}
 Check $true 'explicit-remove'
 Set-C2CBenchmarkEnvironmentValue 'C2C_FAST_AID_AUDIT' '1'
 $snapshot=Get-C2CBenchmarkDiagnosticSnapshot
 if(!$snapshot['C2C_FAST_AID_AUDIT'].present -or $snapshot['C2C_SHIPYARD_TRACE'].present){throw 'Actual snapshot mismatch'}
 $file=Join-Path $out 'fake-diagnostic.log';[IO.File]::WriteAllText($file,'prior run')
 $before=Get-C2CBenchmarkLogEvidence 'test.log' $file $null
 $stale=Get-C2CBenchmarkLogEvidence 'test.log' $file $before
 if($stale.fresh -or $stale.copied){throw 'Stale diagnostic accepted'}
 [IO.File]::WriteAllText($file,'current run')
 $disabled=Get-C2CBenchmarkLogEvidence 'test.log' $file $before $false
 $fresh=Get-C2CBenchmarkLogEvidence 'test.log' $file $before $true
 if(!$disabled.fresh -or $disabled.copied -or !$fresh.copied){throw 'Fresh/enabled diagnostic gate failed'}
 $writer=[IO.FileStream]::new($file,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::ReadWrite)
 try {
  $shared=Get-C2CBenchmarkLogEvidence 'test.log' $file $before $true
  if(!$shared.copied -or $shared.sha256 -ne $fresh.sha256){throw 'Native-style open writer prevented log hashing'}
 } finally {$writer.Dispose()}
 $launcher=Join-Path $root 'Tools/RunAIRoleBenchmark.ps1'
 if(Test-Path -LiteralPath $launcher){
  $tokens=$null;$errors=$null
  [void][Management.Automation.Language.Parser]::ParseFile($launcher,[ref]$tokens,[ref]$errors)
  if($errors.Count){throw ($errors|Out-String)}
 }
 Write-Output 'PASS actual MSVCR71 child: old null becomes present/empty; normalized and explicit removals are getenv(NULL)/Win32 missing. Actual snapshots, stale/disabled log rejection, fresh enabled log acceptance, hashing with open writer, launcher syntax.'
} finally {
 $env:PATH=$savedPath
 foreach($n in $names){Set-C2CBenchmarkEnvironmentValue $n $saved[$n]}
}
