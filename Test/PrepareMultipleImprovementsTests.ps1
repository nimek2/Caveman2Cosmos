param([string]$DependencyRoot)
$ErrorActionPreference = 'Stop'
$repository = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
if (!$DependencyRoot) { $DependencyRoot = Join-Path $repository 'Build/deps' }
$DependencyRoot = [IO.Path]::GetFullPath($DependencyRoot)
$testBuild = Join-Path $repository 'Build/MultipleImprovementsTests'
New-Item -ItemType Directory -Path $testBuild -Force | Out-Null
# Compile the actual implementation against isolated engine/stream substitutes.
Copy-Item -LiteralPath (Join-Path $repository 'Sources/CvAdditionalImprovements.cpp') -Destination $testBuild -Force
# Exercise real visibility calculations as well, without linking the game engine.
$extracted = ''
foreach ($spec in @(
    @('Sources/CvCity.cpp', 'int CvCity::countNumImprovedPlots(ImprovementTypes eImprovement, bool bPotential) const'),
    @('Sources/CvCity.cpp', 'int CvCity::totalFreeSpecialists() const'),
    @('Sources/CvPlotAdditionalImprovements.cpp', 'bool CvPlot::hasImprovement(ImprovementTypes type) const'),
    @('Sources/CvPlotAdditionalImprovements.cpp', 'bool CvPlot::hasAnyImprovement() const'),
    @('Sources/CvPlotAdditionalImprovements.cpp', 'ImprovementTypes CvPlot::getPillageImprovementType() const'),
    @('Sources/CvPlotAdditionalImprovements.cpp', 'void CvPlot::pillageImprovement()'),
    @('Sources/CvPlotAdditionalImprovements.cpp', 'int CvPlot::getImprovementVisibilityChange() const'),
    @('Sources/CvPlotAdditionalImprovements.cpp', 'int CvPlot::getImprovementSeeFrom() const'),
    @('Sources/CvPlotAdditionalImprovements.cpp', 'bool CvPlot::isImprovementBonusTrade(BonusTypes bonus) const'),
    @('Sources/CvPlotAdditionalImprovements.cpp', 'bool CvPlot::isImprovementBonusTradeWith(ImprovementTypes candidate, BonusTypes bonus) const'),
    @('Sources/CvPlotAdditionalImprovements.cpp', 'int CvPlot::calculateAdditionalImprovementYield(YieldTypes yield, PlayerTypes player, ImprovementTypes replacement, TeamTypes revealedTeam) const'),
    @('Sources/CvPlot.cpp', 'void CvPlot::updatePlotGroupBonus(bool bAdd)'),
    @('Sources/CvPlot.cpp', 'bool CvPlot::isBonusExtracted(const TeamTypes eTeamPerspective) const'),
    @('Sources/CvPlot.cpp', 'void CvPlot::updateYield()'),
    @('Sources/CvUnit.cpp', 'int CvUnit::visibilityRange(const CvPlot* pPlot) const')
)) {
    $source = [IO.File]::ReadAllText((Join-Path $repository $spec[0]))
    $start = $source.IndexOf($spec[1])
    if ($start -lt 0) { throw "Missing production function: $($spec[1])" }
    $opening = $source.IndexOf('{', $start)
    $closing = $opening + 1
    $depth = 1
    while ($depth -gt 0) {
        if ($source[$closing] -eq '{') { $depth++ }
        if ($source[$closing] -eq '}') { $depth-- }
        $closing++
    }
    $extracted += $source.Substring($start, $closing - $start) + "`n`n"
}
[IO.File]::WriteAllText((Join-Path $testBuild 'VisibilityUnderTest.inc'), $extracted, [Text.UTF8Encoding]::new($false))
$toolkit = Join-Path $DependencyRoot 'Microsoft Visual C++ Toolkit 2003'
$sdk = Join-Path $DependencyRoot 'Microsoft SDKs/Windows/v6.0'
$configuration = @"
ObjectList('LayerTestObjects')
{
    .Compiler = '$toolkit\bin\cl.exe'
    .CompilerInputFiles = { '$testBuild\CvAdditionalImprovements.cpp', '$repository\Test\MultipleImprovementsTests.cpp' }
    .CompilerOutputPath = '$testBuild\objects'
    .CompilerOptions = ' /nologo /c /EHsc /MD /I"$repository\Test\MultipleImprovementsStubs" /I"$testBuild" /I"$repository\Sources" /I"$DependencyRoot\Boost-1.55.0\include" /I"$toolkit\include" /Fo"%2" "%1"'
}
Executable('LayerTests')
{
    .Linker = '$toolkit\bin\link.exe'
    .LinkerOutput = '$testBuild\LayerTests.exe'
    .LinkerOptions = ' /NOLOGO /OUT:"%2" "%1" /LIBPATH:"$toolkit\lib" /LIBPATH:"$sdk\Lib" /SUBSYSTEM:CONSOLE kernel32.lib'
    .Libraries = { 'LayerTestObjects' }
}
Exec('LayerTests-run')
{
    .ExecExecutable = '$testBuild\LayerTests.exe'
    .ExecOutput = '$testBuild\passed.txt'
    .ExecUseStdOutAsOutput = true
    .PreBuildDependencies = { 'LayerTests' }
}
"@
[IO.File]::WriteAllText((Join-Path $testBuild 'tests.bff'), $configuration, [Text.UTF8Encoding]::new($false))
foreach ($runtimeName in @('msvcp71.dll', 'msvcr71.dll')) {
    $runtimePath = Join-Path $toolkit "bin/$runtimeName"
    if (Test-Path -LiteralPath $runtimePath) { Copy-Item -LiteralPath $runtimePath -Destination $testBuild -Force }
}
Write-Output "Prepared offline layer tests: $testBuild"
