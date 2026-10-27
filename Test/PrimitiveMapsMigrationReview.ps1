param([string]$DependencyRoot)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
if (!$DependencyRoot) { $DependencyRoot = Join-Path $repo 'Build/deps' }
$DependencyRoot = [IO.Path]::GetFullPath($DependencyRoot)
$output = Join-Path $repo 'Build/PrimitiveMapsTests'
[IO.Directory]::CreateDirectory($output) | Out-Null
[xml]$optionXML = Get-Content -LiteralPath (Join-Path $repo 'Assets/XML/GameInfo/CIV4GameOptionInfos.xml') -Raw
$option = $optionXML.SelectSingleNode("//*[local-name()='GameOptionInfo'][*[local-name()='Type']='GAMEOPTION_MAP_PRIMITIVE_MAPS']")
if (!$option -or $option.bDefault -ne '0' -or $option.bVisible -ne '1') { throw 'Standalone Primitive Maps must remain visible and optional' }
[xml]$initXML = Get-Content -LiteralPath (Join-Path $repo 'Assets/Config/init.xml') -Raw
$loads = @($initXML.bug.load | ForEach-Object {$_.mod})
foreach ($module in @('PrimitiveMaps', 'NaturalWonders')) {
    if (@($loads | Where-Object {$_ -eq $module}).Count -ne 1) { throw "Missing or duplicate BUG registration: $module" }
}
if ([Array]::IndexOf($loads, 'NaturalWonders') -gt [Array]::IndexOf($loads, 'PrimitiveMaps')) { throw 'Natural wonder discovery must run before Primitive Maps' }
[xml]$moduleXML = Get-Content -LiteralPath (Join-Path $repo 'Assets/Config/PrimitiveMaps.xml') -Raw
if ($moduleXML.mod.module -ne 'PrimitiveMaps' -or $moduleXML.mod.event.Count -ne 2) { throw 'Invalid Primitive Maps BUG module' }
foreach ($entry in @(@('plotRevealed', 'onPlotRevealed'), @('BeginPlayerTurn', 'onBeginPlayerTurn'))) {
    if (@($moduleXML.mod.event | Where-Object {$_.type -eq $entry[0] -and $_.function -eq $entry[1]}).Count -ne 1) { throw "Missing BUG event: $($entry[0])" }
}
function Read-Function($path, $signature) {
    $text = [IO.File]::ReadAllText((Join-Path $repo $path))
    $start = $text.IndexOf($signature)
    if ($start -lt 0) { throw "Missing function $signature" }
    $brace = $text.IndexOf('{', $start)
    $depth = 1
    $end = $brace + 1
    while ($depth -gt 0) {
        if ($text[$end] -eq '{') { $depth++ }
        if ($text[$end] -eq '}') { $depth-- }
        $end++
    }
    return $text.Substring($start, $end - $start)
}
$enumText = [IO.File]::ReadAllText((Join-Path $repo 'Sources/CvEnums.h'))
$enumBody = [regex]::Match($enumText, 'enum GameOptionTypes\s*\{([\s\S]*?)\};').Groups[1].Value
$enumOptions = @([regex]::Matches($enumBody, '\bGAMEOPTION_[A-Z0-9_]+\b') | ForEach-Object {$_.Value})
$xmlOptions = @($optionXML.SelectNodes("//*[local-name()='GameOptionInfo']/*[local-name()='Type']") | ForEach-Object {$_.InnerText})
if (($enumOptions -join ',') -ne ($xmlOptions -join ',')) { throw 'Game option XML order differs from native enum order' }
$presence = Read-Function 'Sources/CvTaggedSaveFormatWrapper.cpp' 'bool CvTaggedSaveFormatWrapper::hasSavedClassEnumValue('
$popup = Read-Function 'Sources/CvInitCore.cpp' 'void CvInitCore::checkPrimitiveMapsOption()'
$coreText = [IO.File]::ReadAllText((Join-Path $repo 'Sources/CvInitCore.cpp'))
$detection = [regex]::Match($coreText, 'm_bPrimitiveMapsMissingFromSave = wrapper.isUsingTaggedFormat\(\)[\s\S]*?;').Value
$override = '' # Standalone XML default is off; it needs no default-on override.
if (!$detection) { throw 'Missing production load-time presence detection' }
$clickText = [IO.File]::ReadAllText((Join-Path $repo 'Sources/CvDLLButtonPopup.cpp'))
$click = [regex]::Match($clickText, 'case BUTTONPOPUP_PRIMITIVE_MAPS_MIGRATION:[\s\S]*?break;\s*\}').Value
if (!$click) { throw 'Missing production popup callback' }
$source = @'
#include <vector>
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef int RemappedClassType;
typedef int PlayerTypes;
const int REMAPPED_CLASS_TYPE_GAMEOPTIONS = 0;
const int GAMEOPTION_MAP_PRIMITIVE_MAPS = 57;
const int BUTTONPOPUP_PRIMITIVE_MAPS_MIGRATION = 70;
const int NO_PLAYER = -1;
const char* PYCivModule = "CvAppInterface";

// Fixtures represent the saved mapping and its independently stored bool values.
class CvTaggedSaveFormatWrapper {
public:
    bool tagged;
    std::vector<int> mapping;
    std::vector<bool> values;
    CvTaggedSaveFormatWrapper() : tagged(true) {}
    bool isUsingTaggedFormat() { return tagged; }
    int getNumClassEnumValues(RemappedClassType) { return mapping.size(); }
    int getNewClassEnumValue(RemappedClassType, int oldID, bool allowMissing) {
        assert(allowMissing);
        return mapping[oldID];
    }
    bool hasSavedClassEnumValue(RemappedClassType, int);
};
__PRESENCE__

struct FakePlayer {
    bool alive, human;
    bool isAlive() { return alive; }
    bool isHumanPlayer() { return human; }
} player = {true, true};
#define GET_PLAYER(id) player
struct FakeGame {
    int active;
    bool network;
    int getActivePlayer() { return active; }
    bool isNetworkMultiPlayer() { return network; }
};
struct FakeGlobals {
    FakeGame game;
    FakeGame& getGame() { return game; }
} GC;
struct CvPopupInfo {
    int type;
    CvPopupInfo(int value) : type(value) {}
};
struct FakeInterface {
    int popupCount;
    void addPopup(CvPopupInfo* info, int active, bool, bool) {
        assert(info->type == BUTTONPOPUP_PRIMITIVE_MAPS_MIGRATION);
        assert(active != NO_PLAYER);
        ++popupCount;
        delete info;
    }
};
struct FakeDLL {
    FakeInterface iface;
    FakeInterface* getInterfaceIFace() { return &iface; }
} dll;
FakeDLL* gDLL = &dll;
class CvInitCore {
public:
    bool m_bPrimitiveMapsMissingFromSave;
    bool option;
    bool getOption(int index) {
        assert(index == GAMEOPTION_MAP_PRIMITIVE_MAPS);
        return option;
    }
    void setOption(int index, bool enabled) {
        assert(index == GAMEOPTION_MAP_PRIMITIVE_MAPS);
        option = enabled;
    }
    void readPresence(CvTaggedSaveFormatWrapper& wrapper) {
        __DETECTION__
        __OVERRIDE__
    }
    void checkPrimitiveMapsOption();
};
__POPUP__

int calls = 0;
namespace Cy {
    void call(const char* module, const char* function) {
        assert(strcmp(module, "CvAppInterface") == 0);
        assert(strcmp(function, "enablePrimitiveMapsFromLegacySave") == 0);
        ++calls;
    }
}
struct PopupReturn {
    int button;
    int getButtonClicked() { return button; }
};
void click(PopupReturn* pPopupReturn) {
    switch (BUTTONPOPUP_PRIMITIVE_MAPS_MIGRATION) {
        __CLICK__
    }
}
int main() {
    GC.game.active = 0;
    GC.game.network = false;
    dll.iface.popupCount = 0;
    CvInitCore core;
    core.option = false; // Standalone XML default must not silently enable old saves.
    CvTaggedSaveFormatWrapper oldSave;
    oldSave.mapping.push_back(1);
    oldSave.mapping.push_back(-1); // Removed option tolerated during remapping.
    oldSave.mapping.push_back(58); // Option shifted when Primitive Maps was added.
    oldSave.values.resize(3, false);
    core.readPresence(oldSave);
    assert(core.m_bPrimitiveMapsMissingFromSave);
    core.checkPrimitiveMapsOption();
    assert(dll.iface.popupCount == 1 && !core.option);
    core.checkPrimitiveMapsOption();
    assert(dll.iface.popupCount == 1); // One popup per loaded game.

    CvTaggedSaveFormatWrapper newSave = oldSave;
    newSave.mapping.insert(newSave.mapping.begin(), GAMEOPTION_MAP_PRIMITIVE_MAPS);
    newSave.values.insert(newSave.values.begin(), false);
    core.readPresence(newSave);
    assert(!core.m_bPrimitiveMapsMissingFromSave);
    core.checkPrimitiveMapsOption();
    assert(dll.iface.popupCount == 1); // Explicit false: no offer.
    newSave.values[0] = true;
    core.option = true;
    core.readPresence(newSave);
    core.checkPrimitiveMapsOption();
    assert(!core.m_bPrimitiveMapsMissingFromSave && dll.iface.popupCount == 1);

    // Resaving after No writes the new mapping with false; next load stays quiet.
    core.option = false;
    newSave.values[0] = false;
    core.readPresence(newSave);
    core.checkPrimitiveMapsOption();
    assert(dll.iface.popupCount == 1);

    // No stale absence flag when a different save is loaded in the same process.
    core.readPresence(oldSave);
    assert(core.m_bPrimitiveMapsMissingFromSave);
    core.readPresence(newSave);
    assert(!core.m_bPrimitiveMapsMissingFromSave);

    // Raw saves have no named mapping: never guess based on a false value.
    oldSave.tagged = false;
    core.readPresence(oldSave);
    assert(!core.m_bPrimitiveMapsMissingFromSave);
    oldSave.tagged = true;
    core.readPresence(oldSave);
    GC.game.network = true;
    core.checkPrimitiveMapsOption();
    assert(dll.iface.popupCount == 1);
    GC.game.network = false;
    GC.game.active = NO_PLAYER;
    core.checkPrimitiveMapsOption();
    assert(dll.iface.popupCount == 1);
    GC.game.active = 0;
    player.alive = false;
    core.checkPrimitiveMapsOption();
    assert(dll.iface.popupCount == 1);
    player.alive = true;
    player.human = false;
    core.checkPrimitiveMapsOption();
    assert(dll.iface.popupCount == 1);
    player.human = true;
    core.checkPrimitiveMapsOption();
    assert(dll.iface.popupCount == 2);

    PopupReturn response;
    response.button = 0;
    click(&response);
    assert(calls == 0); // No leaves the game alone.
    response.button = -1;
    click(&response);
    assert(calls == 0);
    response.button = 1;
    click(&response);
    assert(calls == 1); // OK calls the tested Python migration entry point.
    puts("Primitive Maps native migration checks passed.");
    return 0;
}
'@
$source = $source.Replace('__PRESENCE__', $presence).Replace('__POPUP__', $popup).Replace('__DETECTION__', $detection).Replace('__CLICK__', $click).Replace('__OVERRIDE__', $override)
$sourcePath = Join-Path $output 'PrimitiveMapsMigrationReview.cpp'
[IO.File]::WriteAllText($sourcePath, $source, [Text.Encoding]::ASCII)
$toolkit = Join-Path $DependencyRoot 'Microsoft Visual C++ Toolkit 2003'
$sdk = Join-Path $DependencyRoot 'Microsoft SDKs/Windows/v6.0'
Push-Location $output
try {
    & "$toolkit/bin/cl.exe" /nologo /EHsc /MT /I"$toolkit/include" /I"$sdk/Include" $sourcePath /FePrimitiveMapsMigrationReview.exe /link /LIBPATH:"$toolkit/lib" /LIBPATH:"$sdk/Lib"
    if ($LASTEXITCODE -ne 0) { throw 'Migration checks compilation failed' }
    & (Join-Path $output 'PrimitiveMapsMigrationReview.exe')
    if ($LASTEXITCODE -ne 0) { throw 'Migration checks failed' }
} finally { Pop-Location }

# Execute the production Python module with the game's interpreter, without a game.
$python24 = Join-Path $DependencyRoot 'Python24'
Copy-Item -LiteralPath (Join-Path $python24 'libs/python24.dll') -Destination (Join-Path $output 'python24.dll') -Force
$pythonSource = @'
#include <Python.h>
#include <direct.h>
int main(int argc, char** argv) {
    if (argc != 2 || _chdir(argv[1]) != 0) return 2;
    Py_NoSiteFlag = 1;
    Py_Initialize();
    const int redirect = PyRun_SimpleString("import sys\nsys.stdout=open('Build/PrimitiveMapsTests/python-results.txt','w')\nsys.stderr=sys.stdout");
    const int result = redirect ? redirect : PyRun_SimpleString("execfile('Test/PrimitiveMapsOptionReview.py')");
    Py_Finalize();
    return result != 0;
}
'@
$pythonSourcePath = Join-Path $output 'PrimitiveMapsPython24.cpp'
[IO.File]::WriteAllText($pythonSourcePath, $pythonSource, [Text.Encoding]::ASCII)
$originalTestPath = $env:PATH
$env:PATH = (Join-Path $toolkit 'bin') + ';' + $env:PATH
Push-Location $output
try {
    & "$toolkit/bin/cl.exe" /nologo /EHsc /MT /I"$toolkit/include" /I"$sdk/Include" /I"$python24/include" $pythonSourcePath /FePrimitiveMapsPython24.exe /link /LIBPATH:"$toolkit/lib" /LIBPATH:"$sdk/Lib" /LIBPATH:"$python24/libs"
    if ($LASTEXITCODE -ne 0) { throw 'Python 2.4 harness compilation failed' }
    & (Join-Path $output 'PrimitiveMapsPython24.exe') $repo
    $result = $LASTEXITCODE
    Get-Content -LiteralPath (Join-Path $output 'python-results.txt')
    if ($result -ne 0) { throw 'Primitive Maps Python 2.4 checks failed' }
} finally { Pop-Location; $env:PATH = $originalTestPath }
