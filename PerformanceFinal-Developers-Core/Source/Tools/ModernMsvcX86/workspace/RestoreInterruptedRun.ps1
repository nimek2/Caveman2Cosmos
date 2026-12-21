param(
    [Parameter(Mandatory)][ValidatePattern('^[a-z0-9][a-z0-9-]*$')]
    [string]$Name,
    [string]$GameRoot = 'C:/GOG Games/Civilization IV Complete/Civ4/Beyond the Sword'
)

$ErrorActionPreference = 'Stop'
$run = Join-Path $PSScriptRoot "runs/$Name"
$backup = Join-Path $run 'original-files'
$records = @(Get-Content -LiteralPath (Join-Path $run 'overlays.json') -Raw | ConvertFrom-Json)
$lastActivity = (Get-Item -LiteralPath (Join-Path $run 'status.txt')).LastWriteTimeUtc.AddMinutes(1)
$game = [IO.Path]::GetFullPath($GameRoot)
$mod = Join-Path $game 'Mods/Caveman2Cosmos'
$user = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'My Games/Beyond The Sword'
$profileRoots = @((Join-Path $user 'Profiles'), (Join-Path $game 'Profiles'))
foreach ($folder in 'LocalApplicationData', 'ApplicationData') {
    $profileRoots += Join-Path ([Environment]::GetFolderPath($folder)) 'My Games/Beyond The Sword/Profiles'
}
if (!$records.Count -or (Get-Process Civ4BeyondSword,oc4core -ErrorAction SilentlyContinue)) {
    throw 'Recovery requires the overlay manifest and an idle game.'
}
function Hash($path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash }
function Under($path, $parent) {
    $path.StartsWith([IO.Path]::GetFullPath($parent).TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)
}

$seen = @{}
for ($i = 0; $i -lt $records.Count; $i++) {
    $record = $records[$i]
    $target = [IO.Path]::GetFullPath($record.target)
    $allowed = (Under $target $mod) -or $target -eq [IO.Path]::GetFullPath((Join-Path $user 'CivilizationIV.ini'))
    foreach ($profiles in $profileRoots) { $allowed = $allowed -or (Under $target $profiles) }
    if (!$allowed -or $seen.ContainsKey($target) -or $record.backup -ne (Join-Path $backup "$i") -or
        ($record.existed -and !(Test-Path -LiteralPath $record.backup -PathType Leaf))) {
        throw "Unexpected benchmark overlay: $target"
    }
    $seen[$target] = $true
    $existing = Get-Item -LiteralPath $target -ErrorAction SilentlyContinue
    if ($existing -and ($existing.PSIsContainer -or ($existing.LastWriteTimeUtc -gt $lastActivity -and
        (!$record.existed -or (Hash $target) -ne (Hash $record.backup))))) {
        throw "This path changed after the benchmark ended: $target"
    }
}

$stash = Join-Path $run 'interrupted-overlays'
New-Item -Path $stash -ItemType Directory -Force | Out-Null
$restored = for ($i = $records.Count - 1; $i -ge 0; $i--) {
    $record = $records[$i]
    if ($record.existed) {
        Copy-Item -LiteralPath $record.backup -Destination $record.target -Force
        $hash = Hash $record.target
        @{path=$record.target;sha256=$hash;matches=($hash -eq (Hash $record.backup))}
    } else {
        if (Test-Path -LiteralPath $record.target) {
            Move-Item -LiteralPath $record.target -Destination (Join-Path $stash "$i")
        }
        @{path=$record.target;sha256=$null;matches=!(Test-Path -LiteralPath $record.target)}
    }
}
$restored | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $run 'recovery-integrity.json') -Encoding UTF8
if ($restored | Where-Object { !$_.matches }) { throw 'An interrupted benchmark overlay did not restore.' }

$before = Get-Content -LiteralPath (Join-Path $run 'saves-before.json') -Raw | ConvertFrom-Json -AsHashtable
$after = @{}
$saveRoot = Join-Path $user 'Saves'
if (Test-Path -LiteralPath $saveRoot) {
    foreach ($file in Get-ChildItem -LiteralPath $saveRoot -File -Recurse) {
        if ($file.Extension -in '.CivBeyondSwordSave', '.CivBeyondSwordWBSave') { $after[$file.FullName] = Hash $file.FullName }
    }
}
$after | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $run 'recovery-saves-after.json') -Encoding UTF8
if ($after.Count -ne $before.Count -or ($before.Keys | Where-Object { $after[$_] -ne $before[$_] })) {
    throw 'The current save inventory differs from the earlier benchmark snapshot.'
}
Write-Output "Restored and verified $($restored.Count) benchmark overlays. Save hashes match."
