# An untyped $null in a .NET string argument becomes an empty string in
# PowerShell. MSVCR71 getenv then returns non-NULL for presence-based flags.
function Set-C2CBenchmarkEnvironmentValue {
 param([Parameter(Mandatory=$true)][string]$Name,[AllowNull()][object]$Value)
 if($null -eq $Value){[Environment]::SetEnvironmentVariable($Name,[NullString]::Value,'Process')}
 else {[Environment]::SetEnvironmentVariable($Name,[string]$Value,'Process')}
}
function Get-C2CBenchmarkDiagnosticNames {
 @('C2C_AI_DECISION_TRACE','C2C_SHIPYARD_TRACE','C2C_FAST_AID_EXPERIMENT',
   'C2C_FAST_AID_AUDIT','C2C_STACK_SUPPORT_TRACE','C2C_PATH_OPT_VERIFY')
}
function Repair-C2CBenchmarkEmptyDiagnosticFlags {
 foreach($n in Get-C2CBenchmarkDiagnosticNames){
  $value=[Environment]::GetEnvironmentVariable($n,'Process')
  if($null -ne $value -and $value.Length -eq 0){Set-C2CBenchmarkEnvironmentValue $n $null}
 }
}
function Get-C2CBenchmarkDiagnosticSnapshot {
 $values=[Environment]::GetEnvironmentVariables('Process');$snapshot=@{}
 foreach($n in Get-C2CBenchmarkDiagnosticNames){
  $snapshot[$n]=@{present=$values.Contains($n);value=[Environment]::GetEnvironmentVariable($n,'Process')}
 }
 return $snapshot
}
function Get-C2CBenchmarkSharedLogHash {
 param([string]$Path)
 # Native loggers can keep their file open for writing during collection.
 # Get-FileHash's sharing mode refuses such files even when readers are allowed.
 $stream=[IO.FileStream]::new($Path,[IO.FileMode]::Open,[IO.FileAccess]::Read,([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
 $sha=[Security.Cryptography.SHA256]::Create()
 try {return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','')}
 finally {$sha.Dispose();$stream.Dispose()}
}
function Get-C2CBenchmarkLogEvidence {
 param([string]$Name,[string]$Path,[AllowNull()][object]$Before,[bool]$Enabled=$true)
 if(!(Test-Path -LiteralPath $Path)){return @{name=$Name;present=$false;fresh=$false;enabled=$Enabled;copied=$false}}
 $file=Get-Item -LiteralPath $Path;$hash=Get-C2CBenchmarkSharedLogHash $Path
 $fresh=$null -eq $Before -or $hash -ne $Before.sha256 -or $file.LastWriteTimeUtc.Ticks -ne $Before.lastWriteTicks
 return @{name=$Name;present=$true;fresh=$fresh;enabled=$Enabled;copied=($fresh -and $Enabled);sha256=$hash;lastWriteTicks=$file.LastWriteTimeUtc.Ticks;lastWriteUtc=$file.LastWriteTimeUtc.ToString('o')}
}
function Get-C2CBenchmarkLogText([string]$Path){
 $stream=[IO.FileStream]::new($Path,[IO.FileMode]::Open,[IO.FileAccess]::Read,([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
 $reader=[IO.StreamReader]::new($stream)
 try {return $reader.ReadToEnd()} finally {$reader.Dispose()}
}
