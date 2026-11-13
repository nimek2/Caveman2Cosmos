param(
    [ValidateSet(4,120)][int]$Turns = 120,
    [ValidatePattern('^[a-z0-9][a-z0-9-]*$')][string]$Name,
    [ValidateSet('No-Lto','Lto','Train','Pgo')][string]$Mode = 'Lto',
    [switch]$Viewport20,
    [switch]$CaptureDecisionState,
    [string]$Controller
)

$ErrorActionPreference = 'Stop'
$variant = "clang-$($Mode.ToLowerInvariant())"
if (!$Name) {
    $viewportLabel = if ($Viewport20) { 'viewport20' } else { 'viewports-off' }
    $Name = "$variant-$viewportLabel-$Turns"
}
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$snapshot = $PSScriptRoot
$settings = Join-Path $snapshot 'settings'
$game = Join-Path $repo 'Build/ForumPgo_r11687/smoke/Civ4/Beyond the Sword'
$save = Join-Path $repo 'RecoveredSaves_2026-10-15/Snofru_Atomic.CivBeyondSwordSave'
$dll = Join-Path $PSScriptRoot "variants/$variant/CvGameCoreDLL.dll"
$identity = Get-Content -LiteralPath (Join-Path $snapshot 'source-identity.json') -Raw | ConvertFrom-Json
$output = Join-Path $PSScriptRoot 'runs'
if (Test-Path -LiteralPath (Join-Path $output $Name)) { throw 'Use a fresh run name.' }
if ($identity.sourceCommit -ne '15a486dfccb34de1e2b54ab50b7013f560d277ee' -or
    (Get-FileHash -LiteralPath $save).Hash -ne '0744E0047E5D7DB0493DBFAA3058F2EC78F9D32160B24C3AA1991E4AFE887226' -or
    (Get-FileHash -LiteralPath (Join-Path $game 'Civ4BeyondSword.exe')).Hash -ne '90DBDBDCBD6C631C9D575881D0241D9A2012B1A5957BACBE68212745DA22174E') {
    throw 'Unexpected source branch, Snofru save, or Civ4 executable.'
}
if (Get-Process oc4core,Civ4BeyondSword,Civ4BeyondSword_PitBoss,FBuild,cl,link,ninja -ErrorAction SilentlyContinue) {
    throw 'Game or compiler slot in use.'
}

$archived = Join-Path $repo 'Build/PagerSnofru120'
$ini = [IO.File]::ReadAllText((Join-Path $archived 'settings/UserSettings/BUG Main Interface.ini')).Replace("`r`r`n", "`n").Replace("`r`n", "`n")
$ini = [regex]::Replace($ini, '(?m)^MinimalAIDrawing[ \t]*=[^\n]*\n', '')
$ini = [regex]::Replace($ini, '(?m)^MinimizeAITurnSlices = True$', "MinimizeAITurnSlices = True`nMinimalAIDrawing = False")
$optionsToCheck = @('MinimizeAITurnSlices = True','MinimalAIDrawing = False','EnableGraphicalPaging = True')
if ($Viewport20) {
    $ini = [regex]::Replace($ini, '(?m)^EnableViewports = False$', 'EnableViewports = True')
    $ini = [regex]::Replace($ini, '(?m)^(Viewport[XY]) = \d+$', '$1 = 20')
    $optionsToCheck += 'EnableViewports = True','ViewportX = 20','ViewportY = 20'
} else {
    $optionsToCheck += 'EnableViewports = False'
}
foreach ($option in $optionsToCheck) {
    if ($ini -notmatch ('(?m)^' + [regex]::Escape($option) + '$')) { throw "Missing $option" }
}
[IO.File]::WriteAllText((Join-Path $settings 'UserSettings/BUG Main Interface.ini'), $ini)

# Use the same preload readiness hook as the archived 120-turn opening-view runs.
$screenPath = Join-Path $settings 'Assets/Python/EntryPoints/CvScreensInterface.py'
$screen = [IO.File]::ReadAllText($screenPath).Replace("`r`n", "`n")
if (!$screen.Contains('_benchmarkOpeningViewPending')) {
    $screen = $screen.Replace("def showOpeningViewLoading():`n", "_benchmarkOpeningViewPending = False`n`ndef showOpeningViewLoading():`n`tglobal _benchmarkOpeningViewPending`n")
    $screen = $screen.Replace("`treturn [width, height]", "`t_benchmarkOpeningViewPending = width > 0 and height > 0`n`treturn [width, height]")
    $screen = $screen.Replace("def hideOpeningViewLoading():`n", "def hideOpeningViewLoading():`n`tglobal _benchmarkOpeningViewPending`n`t_benchmarkOpeningViewPending = False`n")
    if (!$screen.Contains('_benchmarkOpeningViewPending = width > 0 and height > 0')) { throw 'Unexpected opening-view callbacks.' }
    [IO.File]::WriteAllText($screenPath, $screen)
}

$hook = [IO.File]::ReadAllText((Join-Path $archived 'native-state-hook.py')).Replace("`r`n", "`n")
$endMarker = if ($CaptureDecisionState) { '_snapshotState = recordState' } else { '_recordTimingState = recordState' }
$marker = $hook.IndexOf($endMarker)
if ($marker -lt 0) { throw 'Unexpected native timing hook.' }
$hook = $hook.Substring(0, $marker)
if ($Mode -eq 'Train') {
    $finish = '        _finished = True'
    if ([regex]::Matches($hook, [regex]::Escape($finish)).Count -ne 1) {
        throw 'Unexpected final turn callback.'
    }
    $flush = "        if not game.writeLlvmProfileForBenchmark():`n            raise RuntimeError('LLVM profile write failed')"
    $hook = $hook.Replace($finish, $flush + "`n" + $finish)
}
$check = @'
        from CvAppInterface import getOptionBOOL
        options = [(key, int(getOptionBOOL(('MainInterface__' + key, False)))) for key in
                   ('MinimizeAITurnSlices', 'MinimalAIDrawing', 'EnableGraphicalPaging', 'EnableViewports')]
        assert [value for key, value in options] == [1, 0, 1, VIEWPORT_ENABLED], options
        if VIEWPORT_ENABLED:
            options.extend(zip(('ViewportWidth', 'ViewportHeight'), viewportSize()))
        target = open(os.path.join(_directory, 'drawing-options.tsv'), 'w')
        target.write(''.join('%s\t%d\n' % row for row in options))
        target.close()
'@
$anchor = '        initialOptions = [int(game.isOption(i)) for i in xrange(gc.getNumGameOptionInfos())]'
if (!$hook.Contains($anchor) -or !$hook.Contains('    recordState(turn)')) { throw 'Unexpected native timing callbacks.' }
$viewportFlag = if ($Viewport20) { '1' } else { '0' }
$hook = $hook.Replace($anchor, $check.Replace('VIEWPORT_ENABLED', $viewportFlag) + "`n" + $anchor)
if ($Viewport20) {
    $hook = $hook.Replace('    recordState(turn)', "    viewportSize()`n    recordState(turn)")
    $hook += @'

def viewportSize():
    from CvPythonExtensions import CyMap
    world = CyMap()
    size = world.getViewportWidth(), world.getViewportHeight()
    assert size == (20, 20), 'Unexpected viewport size %s' % (size,)
    return size
'@
}
$hook += @'


_nativeUpdate = onUpdate

def onUpdate(argsList):
    if _ready and not _started:
        import CvScreensInterface
        if CvScreensInterface._benchmarkOpeningViewPending:
            return
    return _nativeUpdate(argsList)
'@
$testHook = Join-Path $snapshot 'clang-timing.py'
[IO.File]::WriteAllText($testHook, $hook, [Text.Encoding]::ASCII)

foreach ($key in @([Environment]::GetEnvironmentVariables('Process').Keys | Where-Object { $_ -like 'C2C_*' })) {
    [Environment]::SetEnvironmentVariable($key, [NullString]::Value, 'Process')
}
if ($Viewport20) { $env:C2C_PAGING_WINDOW_V2 = '1' }
$options = @{
    Repository=$snapshot; SourceCommit=$identity.sourceCommit; Save=$save; Dll=$dll; AssetRepository=$settings
    GameRoot=$game; OutputRoot=$output; Name=$Name; BenchmarkHook=$testHook; Rounds=($Turns+3); MeasuredTurns=$Turns
    WindowWidth=1024; WindowHeight=768; TurnTimeoutSeconds=240; StartupTimeoutSeconds=600
}
if (!$Controller) {
    $Controller = Join-Path $repo 'Build/MinimalAIDrawing/harness/controller/RunMinimalAIDrawing.ps1'
}
$oldProfileFile = $env:LLVM_PROFILE_FILE
$profileFile = Join-Path $output "$Name/snofru.profraw"
try {
    if ($Mode -eq 'Train') { $env:LLVM_PROFILE_FILE = $profileFile }
    & $Controller @options
    if ($Mode -eq 'Train' -and (!(Test-Path -LiteralPath $profileFile -PathType Leaf) -or
        (Get-Item -LiteralPath $profileFile).Length -eq 0)) {
        throw 'Training finished without LLVM profile counters.'
    }
} finally {
    $env:LLVM_PROFILE_FILE = $oldProfileFile
}
