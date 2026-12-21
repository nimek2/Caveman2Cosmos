function Get-C2CDiagnosticBlockingBuilds([bool]$AllowIsolated,[string]$EvidenceFile) {
 $builds=@(Get-Process FBuild,cl,link,nmake,MSBuild -ErrorAction SilentlyContinue)
 foreach($build in $builds){
  $allowed=$false;$command=''
  if($AllowIsolated -and $build.ProcessName -in @('cl','link')){
   $item=Get-CimInstance Win32_Process -Filter ("ProcessId="+$build.Id) -ErrorAction SilentlyContinue
   if(!$item){continue}
   $command=[string]$item.CommandLine
   $buildRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
   $shared=Join-Path $buildRoot 'ReachableDemand_2026-10-23/after'
   $roots=@((Join-Path $buildRoot 'RouteRevMasterSync/Build'))
   $pattern=if($build.ProcessName -eq 'cl'){'(?i)(?:^|\s)"?/(?:Fo|Fp|Fe|Fd)(?<output>"[^"]+"|\S+)'}else{'(?i)(?:^|\s)"?/(?:OUT|PDB|IMPLIB|MANIFESTFILE):(?<output>"[^"]+"|\S+)'}
   $outputs=@([regex]::Matches($command,$pattern))
   $allowed=$outputs.Count -gt 0 -and !$command.Replace('/','\').ToLowerInvariant().Contains($shared.ToLowerInvariant())
   $workingDirectory=$null
   if($outputs | Where-Object {![IO.Path]::IsPathRooted($_.Groups['output'].Value.Trim('"'))}){
    $python=Get-Command python -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if($python){
     $cwdJson=& $python.Source (Join-Path $PSScriptRoot 'ReadCompilerDirectory.py') $build.Id 2>$null
     if($LASTEXITCODE -eq 0 -and $cwdJson){$workingDirectory=($cwdJson|ConvertFrom-Json).cwd}
    }
   }
   if($build.ProcessName -eq 'cl'){
    $allowed=$allowed -and ($command -match '(?i)(?:^|\s)/(?:c|Zs)(?:\s|$)' -or $command -match '(?i)(?:^|\s)"?/Fe')
    if($command -match '(?i)(?:^|\s)/Zi(?:\s|$)' -and $command -notmatch '(?i)(?:^|\s)"?/Fd'){$allowed=$false}
    if($command -match '(?i)(?:^|\s)/Yc' -and $command -notmatch '(?i)(?:^|\s)"?/Fp'){$allowed=$false}
   }
   foreach($output in $outputs){
    $path=$output.Groups['output'].Value.Trim('"')
    if(![IO.Path]::IsPathRooted($path)){
     if(!$workingDirectory){$allowed=$false;continue}
     $path=Join-Path $workingDirectory $path
    }
    $absolute=[IO.Path]::GetFullPath($path);$within=$false
    foreach($root in $roots){
     if($absolute.StartsWith($root+'\',[StringComparison]::OrdinalIgnoreCase)){
      $within=$true;$ancestor=Split-Path -Parent $absolute
      while($ancestor -and $ancestor.Length -ge $root.Length){
       if(Test-Path -LiteralPath $ancestor){$entry=Get-Item -LiteralPath $ancestor;if($entry.Attributes -band [IO.FileAttributes]::ReparsePoint){$within=$false}}
       $ancestor=Split-Path -Parent $ancestor
      }
     }
    }
    if(!$within){$allowed=$false}
   }
   if($allowed){
    if(!$script:isolatedCompilerSeen){$script:isolatedCompilerSeen=@{}}
    if(!$script:isolatedCompilerSeen.ContainsKey($build.Id)){
     $script:isolatedCompilerSeen[$build.Id]=$true
     @{utc=[DateTime]::UtcNow.ToString('o');pid=$build.Id;name=$build.ProcessName;command=$command;cwd=$workingDirectory;outputs=@($outputs|ForEach-Object {$_.Groups['output'].Value});qualification='Isolated native test outputs only; root-cause diagnostic observation, excluded from clean timing comparisons'}|ConvertTo-Json -Compress -Depth 4|Add-Content -LiteralPath $EvidenceFile -Encoding UTF8
    }
   }
  }
  if(!$allowed){
   if(!$command){$command=[string](Get-CimInstance Win32_Process -Filter ("ProcessId="+$build.Id) -ErrorAction SilentlyContinue).CommandLine}
   @{utc=[DateTime]::UtcNow.ToString('o');pid=$build.Id;name=$build.ProcessName;command=$command;allowed=$false;reason='Shared, unknown, relative-output or linked output path; diagnostic stopped'}|ConvertTo-Json -Compress -Depth 4|Add-Content -LiteralPath $EvidenceFile -Encoding UTF8
   $build
  }
 }
}
