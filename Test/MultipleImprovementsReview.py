"""Offline XML and hover tests. Does not import or start Civilization IV."""
from pathlib import Path
import re
import sys
import types
import subprocess
import os
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def check_extension_layouts():
    # The original EXE also accesses these classes; append new members instead
    # of shifting the offsets of existing fields. CvInitCore is checked by the
    # native compiler separately, against all 58 master data members.
    extensions = {
        'CvInitCore': {'m_bMultipleImprovementsMissingFromSave'},
        'CvMap': {'m_bAdditionalImprovementsMigrated'},
        'CvPlot': {'m_additionalImprovements'},
        'CvImprovementInfo': {'m_bSecondaryLayer', 'm_iSecondaryLayerBit'},
    }
    def members(source):
        result = []
        for line in source.splitlines():
            if line.lstrip().startswith('//') or 'static ' in line or '(' in line:
                continue
            match = re.search(r'\b(m_\w+)\s*(?:\[[^;]+\])?\s*;', line)
            if match:
                result.append(match.group(1))
        return result
    for name, additions in extensions.items():
        path = 'Sources/' + name + '.h'
        baseline_ref = os.environ.get('C2C_LAYOUT_BASELINE', 'cd03cc6a9')
        baseline = members(subprocess.check_output(['git', 'show', baseline_ref + ':' + path], cwd=ROOT).decode('latin1'))
        current = members((ROOT / path).read_bytes().decode('latin1'))
        additions = set(additions)
        if name == 'CvInitCore':
            for optional in ('m_bPrimitiveMapsMissingFromSave', 'm_bStackPromotionsMissingFromSave'):
                if optional in current and optional not in baseline:
                    additions.add(optional)
        if name == 'CvPlot' and 'm_stackSupportRevision' in current and 'm_stackSupportRevision' not in baseline:
            additions.add('m_stackSupportRevision')
        assert current[:len(baseline)] == baseline, name + ': existing member order changed'
        assert set(current[len(baseline):]) == additions, name + ': extensions must be appended'


def xml(path):
    root = ET.parse(ROOT / path).getroot()
    for element in root.iter():
        element.tag = element.tag.rsplit('}', 1)[-1]
    return root


def check_xml():
    infos = xml('Assets/XML/Terrain/CIV4ImprovementInfos.xml')
    selected = {e.findtext('Type') for e in infos.findall('.//ImprovementInfo') if e.findtext('bSecondaryLayer') == '1'}
    expected = set(('WINDMILL MODERN_WINDMILL WATERMILL HYDRO_DAM WOODEN_WATCHTOWER '
        'STONE_WATCHTOWER STEEL_WATCHTOWER RADAR_TOWER RADIO_TOWER GROUNDWATER_WELL SOLAR_PANELS '
        'SEA_MILL TIDAL_HARNESS LIGHTHOUSE_CORAL LIGHTHOUSE_REEF LIGHTHOUSE_GREAT_BARRIER_REEF '
        'BEACON_CORAL BEACON_REEF BEACON_GREAT_BARRIER_REEF AQUATIC_ANTI_AIR_DEFENSE AQUATIC_FORCEFIELD '
        'ARCHEOLOGICAL_SITE FOSSIL_DIG_SITE').split())
    assert selected == {'IMPROVEMENT_' + name for name in expected}
    fortifications = {'IMPROVEMENT_' + name for name in (
        'ABATIS_THORN_HEDGE WOODEN_PALISADE FORTIFIED_CAVE FORTIFIED_CAVE_WITH_CACHE '
        'FORT COMMAND_BUNKER COMMAND_CENTER').split()}
    assert not selected.intersection(fortifications)
    assert len(selected) <= 64
    by_type = {e.findtext('Type'): e for e in infos.findall('.//ImprovementInfo')}
    for name in fortifications:
        assert by_type[name].findtext('bSecondaryLayer', '0') == '0'
        for link in by_type[name].findall('ImprovementUpgrade') + by_type[name].findall('ImprovementPillage'):
            assert not link.text or link.text == 'NONE' or link.text in fortifications, (name, link.text)
    for name in selected:
        for successor in by_type[name].findall('ImprovementUpgrade') + by_type[name].findall('ImprovementPillage'):
            assert not successor.text or successor.text == 'NONE' or successor.text in selected, (name, successor.text)
    schema = xml('Assets/XML/Schema/C2C_CIV4TerrainSchema.xml')
    assert schema.find(".//ElementType[@name='bSecondaryLayer']") is not None
    assert schema.find(".//ElementType[@name='ImprovementInfo']/element[@type='bSecondaryLayer']") is not None
    options = xml('Assets/XML/GameInfo/CIV4GameOptionInfos.xml')
    names = [e.findtext('Type') for e in options.findall('.//GameOptionInfo')]
    header = (ROOT / 'Sources/CvEnums.h').read_text()
    enum = re.search(r'enum GameOptionTypes\s*\{(.*?)\};', header, re.S).group(1)
    enum = re.sub(r'//[^\n]*', '', enum)
    assert names == re.findall(r'\bGAMEOPTION_\w+\b', enum)
    option = next(e for e in options.findall('.//GameOptionInfo') if e.findtext('Type') == 'GAMEOPTION_MAP_MULTIPLE_IMPROVEMENTS')
    assert option.findtext('bDefault') == '0' and option.findtext('bVisible') == '1'
    texts = xml('Assets/XML/GameText/Gameoptions_CIV4GameText.xml')
    translations = {e.findtext('Tag'): e.findtext('English') for e in texts.findall('TEXT')}
    assert 'Forts and their entire fortification chain remain primary improvements.' in translations['TXT_KEY_GAMEOPTION_MAP_MULTIPLE_IMPROVEMENTS_HELP']
    assert 'one primary improvement and one additional improvement' in translations['TXT_KEY_GAMEOPTION_MAP_MULTIPLE_IMPROVEMENTS_HELP']
    assert translations['TXT_KEY_MULTIPLE_IMPROVEMENTS_DETAILS'] == 'Hold Shift to see details.'
    assert 'Choose Yes' in translations['TXT_KEY_POPUP_MULTIPLE_IMPROVEMENTS_MIGRATION_BODY']
    assert 'Choose No' in translations['TXT_KEY_POPUP_MULTIPLE_IMPROVEMENTS_MIGRATION_BODY']
    config = xml('Assets/Config/MultipleImprovements.xml')
    assert config.get('module') == 'MultipleImprovements'
    assert config.find('init').get('function') == 'init'
    assert len(xml('Assets/Config/init.xml').findall("load[@mod='MultipleImprovements']")) == 1
    for project in ['Sources/C2C (VS2019).vcxproj', 'Sources/C2C (VS2019).vcxproj.filters']:
        tree = xml(project)
        assert tree.find(".//ClCompile[@Include='CvAdditionalImprovements.cpp']") is not None
        assert tree.find(".//ClCompile[@Include='CvPlotAdditionalImprovements.cpp']") is not None


def check_hover():
    class Game:
        enabled = True
        def isOption(self, option): return self.enabled
        def getActiveTeam(self): return 0
    class Info:
        def __init__(self, name): self.name = name
        def getDescription(self): return self.name
        def isSecondaryLayer(self): return self.name != 'Mine'
    class Context:
        def getGame(self): return game
        def getImprovementInfo(self, type_id): return Info(['Mine', 'Windmill', 'Watchtower'][type_id])
    class Plot:
        revealed = True
        primary = 0
        extras = [1]
        def isRevealed(self, team, debug): return self.revealed
        def getRevealedPrimaryImprovementType(self, team): return self.primary
        def getRevealedAdditionalImprovementType(self, slot, team): return self.extras[slot]
        def getDisplayedYield(self, index): raise AssertionError('Reuse yields in the native hint')
    class Interface:
        def getMouseOverPlot(self): return plot
        def setDirty(self, bit, value): dirty_calls.append((bit, value))
    class Text:
        def getImprovementHelp(self, type_id, pedia):
            return 'Existing hint for ' + ['Mine', 'Windmill', 'Watchtower'][type_id]
    class Translator:
        def getText(self, key, args):
            return {'TXT_KEY_MULTIPLE_IMPROVEMENTS_DETAILS': 'Hold Shift to see details.'}[key]
    class Input:
        shift = False
        def getModifierKeys(self): return [False, False, self.shift]
    class Screen:
        def __init__(self): self.panels = {}; self.positions = {}
        def hide(self, name): self.panels.pop(name, None)
        def moveItem(self, name, x, y, z): self.positions[name] = (x, y)
        def moveToFront(self, name): pass
    class Main:
        xRes = 1280
        yBotBar = 700
        InputData = Input()

    game, plot = Game(), Plot()
    dirty_calls = []
    extensions = types.ModuleType('CvPythonExtensions')
    extensions.CyGlobalContext = Context
    extensions.CyInterface = Interface
    extensions.CyGameTextMgr = Text
    extensions.CyTranslator = Translator
    extensions.GameOptionTypes = type('Options', (), {'GAMEOPTION_MAP_MULTIPLE_IMPROVEMENTS': 0})
    extensions.InterfaceDirtyBits = type('Dirty', (), {'Help_DIRTY_BIT': 1})
    sys.modules['CvPythonExtensions'] = extensions
    tips = types.ModuleType('PythonToolTip')
    def tooltip(screen, x, y, text, font, name, **options):
        screen.panels[name] = text
        width = min(300, options.get('maxWidth', 300)) + 24
        height = 100
        result = (12, y - height - 12, width, height)
        return result if options.get('returnGeometry') else result[:2]
    tips.makeTooltip = tooltip
    sys.modules['PythonToolTip'] = tips
    module = types.ModuleType('MultipleImprovements')
    source = ROOT / 'Assets/Python/MultipleImprovements/MultipleImprovements.py'
    exec(compile(source.read_text(), str(source), 'exec'), module.__dict__)
    main, screen = Main(), Screen()
    original = 'Original terrain, road and mine hint\n4*  7*  2*'
    module.updateHelpState(main)
    assert dirty_calls == [(1, True)]
    module.updateHelpState(main)
    assert len(dirty_calls) == 1
    assert module.showPlotHelp(screen, main, original, '')
    assert set(screen.panels) == {'PlotHelp'}
    assert screen.panels['PlotHelp'] == 'Mine, Windmill\n' + original + '\nHold Shift to see details.'
    main.InputData.shift = True
    module.updateHelpState(main)
    assert len(dirty_calls) == 2
    assert module.showPlotHelp(screen, main, original, '')
    assert screen.panels['PlotHelp'] == 'Mine, Windmill\n' + original
    assert screen.panels['AdditionalImprovementHelp0'] == 'Existing hint for Windmill'
    assert set(screen.panels) == {'PlotHelp', 'AdditionalImprovementHelp0'}
    main.InputData.shift = False
    module.updateHelpState(main)
    assert len(dirty_calls) == 3
    module.showPlotHelp(screen, main, 'Original', '')
    assert set(screen.panels) == {'PlotHelp'}
    # Only remembered objects enter UI: hidden live world contents are never queried.
    plot.extras = [-1]
    assert not module.showPlotHelp(screen, main, 'Original', '')
    plot.primary = -1; plot.extras = [1]
    module.showPlotHelp(screen, main, 'Original', '')
    assert set(screen.panels) == {'PlotHelp'}
    assert screen.panels['PlotHelp'] == 'Windmill\nOriginal\nHold Shift to see details.'
    main.InputData.shift = True
    module.showPlotHelp(screen, main, 'Original', '')
    assert screen.panels['PlotHelp'] == 'Windmill\nOriginal'
    assert screen.panels['AdditionalImprovementHelp0'] == 'Existing hint for Windmill'
    assert set(screen.panels) == {'PlotHelp', 'AdditionalImprovementHelp0'}
    # A remembered tower still appears when the primary is empty, but no panel
    # is created for an unknown or removed second addition.
    main.InputData.shift = False
    screen.panels['ImprovementTotalOutput'] = 'Retired panel from before Python reload'
    module.showPlotHelp(screen, main, 'Original', '')
    assert set(screen.panels) == {'PlotHelp'}
    plot.revealed = False
    assert not module.showPlotHelp(screen, main, 'Original', '')
    game.enabled = False
    assert not module.showPlotHelp(screen, main, 'Original', '')
    module.updateHelpState(main)
    assert len(dirty_calls) == 3

    # WorldBuilder helper routing: remove selected extras, clear all only for None.
    class RecordingPlot:
        def __init__(self): self.calls = []
        def setImprovementType(self, type_id): self.calls.append(('primary', type_id))
        def removeAdditionalImprovementType(self, type_id): self.calls.append(('remove extra', type_id))
        def getAdditionalImprovementType(self, slot): return [1][slot]
    game.enabled = True
    edit_plot = RecordingPlot()
    module.placeImprovement(edit_plot, 1)
    assert edit_plot.calls == [('primary', 1)]  # DLL routes the XML-tagged type
    module.removeImprovement(edit_plot, 1)
    assert edit_plot.calls[-1] == ('remove extra', 1)
    edit_plot.calls = []
    module.placeImprovement(edit_plot, -1)
    assert edit_plot.calls == [('remove extra', 1), ('primary', -1)]


def check_integration():
    # Keep master's repaired fort score selector, including when this option is
    # disabled. The former MAX_INT initializer could never accept a candidate.
    current_ai = (ROOT / 'Sources/CvUnitAI.cpp').read_bytes().decode('latin1')
    master_ai = subprocess.check_output(['git', 'show', 'master:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
    def fort_selector(source):
        source = source[source.index('bool CvUnitAI::AI_fortTerritory('):]
        return source[source.index('int iBestBuildValue ='):source.index('if (eBestTempBuild != NO_BUILD')]
    assert fort_selector(current_ai).splitlines() == fort_selector(master_ai).splitlines()
    assert len(xml('Assets/Config/init.xml').findall("events[@module='VolcanoCycle']")) == 1
    assert 'GAMEOPTION_NOMADIC_START' in (ROOT / 'Sources/CvEnums.h').read_text()
    plot = (ROOT / 'Sources/CvPlot.cpp').read_text()
    additional = (ROOT / 'Sources/CvPlotAdditionalImprovements.cpp').read_text()
    setter = additional[additional.index('bool CvPlot::setAdditionalImprovementType('):additional.index('bool CvPlot::migrateAdditionalImprovement()')]
    assert setter.index('updateSight(false, true)') < setter.index('m_additionalImprovements.set(oldType, type)') < setter.index('updateSight(true, true)')
    assert 'isCarriesIrrigation()' in plot and 'carriesIrrigation || GC.getImprovementInfo(getAdditionalImprovementType(slot))' in plot
    unit = (ROOT / 'Sources/CvUnit.cpp').read_bytes().decode('latin1')
    recommend = unit[unit.index('bool CvUnit::isActionRecommended('):unit.index('int CvUnit::defenderValue(')]
    assert recommend.index('canBuild(pPlot, eBuild)') < recommend.index('getImprovementInLayer(eRequestedImprovement)')
    assert 'CvAdditionalImprovements::usesSecondaryLayer(eRequestedImprovement)' in recommend
    wb = (ROOT / 'Assets/Python/Screens/Worldbuilder/WBPlotScreen.py').read_text()
    assert 'pLooMultiple' not in wb
    assert 'MultipleImprovements.removeImprovement(pLoopPlot, iImprovement)' in wb
    assert 'pPlot.hasImprovement(item[1])' in wb
    wb_save = (ROOT / 'Assets/Python/pyWB/CvWBDesc.py').read_text()
    assert 'AdditionalImprovementType=%s' in wb_save
    assert 'self.additionalImprovementTypes.append(v)' in wb_save
    assert 'plot.setAdditionalImprovementType(typeID)' in wb_save
    # Both city display and the city's economic accounting consume aggregate yields.
    calculation = plot[plot.index('int CvPlot::calculateYield('):plot.index('bool CvPlot::hasYield()')]
    assert 'iYield += calculateAdditionalImprovementYield(' in calculation
    city = (ROOT / 'Sources/CvCity.cpp').read_bytes().decode('latin1')
    assert 'changePlotYield((YieldTypes)iI, iChange * pPlot->getYield((YieldTypes)iI))' in city
    assert 'int iBaseYield = getPlotYield(eIndex) + getTradeYield(eIndex)' in city
    ai = (ROOT / 'Sources/CvCityAI.cpp').read_bytes().decode('latin1')
    assert 'pPlot->isImprovementBonusTradeWith(ePotentialImprovement, eNonObsoleteBonus)' in ai
    citizen = ai[ai.index('bool CvCityAI::AI_addBestCitizen('):ai.index('bool CvCityAI::AI_removeWorstCitizen(')]
    assert 'AI_plotValue(pLoopPlot, bAvoidGrowth' in citizen
    value = ai[ai.index('int CvCityAI::AI_plotValue('):ai.index('int CvCityAI::AI_experienceWeight()')]
    assert 'aiYields[iI] = pPlot->getYield((YieldTypes)iI);' in value
    assert 'AI_yieldValue(aiYields, NULL,' in value
    assert 'city->AI_setAssignWorkDirty(true);' in setter


if __name__ == '__main__':
    check_extension_layouts()
    check_xml()
    check_hover()
    check_integration()
    print('PASS: 23 XML types, schema, option ordering, BUG/project registration, native hover with improvement names and existing yields, held-Shift details, no total panel, fog, WorldBuilder routing/persistence, sight invalidation, worker recommendations, city totals and aggregate yield input to citizen assignment.')
