"""Compile the real schedules and selected DLL decision paths with a small engine fixture."""
from pathlib import Path
import os
import re
import shlex
import subprocess
import tempfile
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
root = here.parents[1]
src = root / 'Sources'
assets = root / 'Assets'
key = 'MainInterface__AdaptiveEmpireManagement'
config = ET.parse(assets / 'Config/BUG Main Interface.xml')
entry, = config.findall("./options[@id='MainInterface']/section[@id='Main']/option[@id='AdaptiveEmpireManagement']")
assert entry.get('key') == 'AdaptiveEmpireManagement' and entry.get('default') == 'False'
assert entry.get('type') == 'boolean'
tab = (assets / 'Python/BUG/Tabs/BugGeneralOptionsTab.py').read_text()
series = ['LimitSceneRedraw', 'SmartTurnProcessing', 'PersistentAIPlans', 'AdaptiveCityManagement', 'AdaptiveEmpireManagement']
assert '\n'.join('\t\tself.addCheckbox(screen, right, "MainInterface__' + opt + '")' for opt in series) in tab
text = ET.parse(assets / 'XML/GameText/AdaptiveEmpireManagement_CIV4GameText.xml')
for suffix in ('TEXT', 'HOVER'):
    entry, = [e for e in text.getroot() if e[0].text == 'TXT_KEY_BUG_OPT_' + key.upper() + '_' + suffix]
    for lang in ('English', 'Polish'):
        assert entry.findtext('{http://www.firaxis.com}' + lang)


def source(name):
    return (src / name).read_text(encoding='latin1')


ai = source('CvPlayerAI.cpp')
game = source('CvGame.cpp')
team = source('CvTeam.cpp')
assert game.count('getBugOptionBOOL("' + key + '", false)') == 1
assert 'EmpireAI::reset();' in game
assert 'plan->resourceChanged()' in source('CvCity.cpp')
assert 'plan->militaryChanged()' in source('CvTeamAI.cpp')
assert 'plan->religion.wake()' in source('CvPlayer.cpp')


def method(name, result='void'):
    start = ai.index(result + ' CvPlayerAI::' + name + '(')
    return ai[start:ai.index('\n}', start)+2] + '\n'


assert 'EmpireAI::forget' in method('read') and 'EmpireAI::forget' in method('AI_reset')
assert 'EmpireAI' not in method('write')
assert 'AI_bestTech(' in method('AI_chooseResearch')
assert 'AI_chooseResearch();' in source('CvPlayer.cpp').split('int CvPlayer::doMultipleResearch(', 1)[1].split('\n}', 1)[0]

# Keep decision guards and real control flow. Replace game scoring and data access with counters.
pre = method('AI_doTurnPre')
pre = pre[:pre.index('FAssertMsg')] + pre[pre.index('if (!plan || plan->resources.due'):]
civics = method('AI_doCivics')
civics = (civics[:civics.index('CivicTypes* paeBestCivic')] + '++civicChecks; AI_setCivicTimer(25); const bool switched=false;\n' +
          civics[civics.index('if (plan)\n\t{\n\t\tunsigned policy'):civics.index('m_iCityGrowthValueBase = -1;')] + '}\n')
budget = method('AI_reviewCommerce')
budget = (budget[:budget.index('int64_t iGoldTarget')] + '++budgets; int iEspionageTargetRate = 1;\n' +
          budget[budget.index('if (plan && bFlexEspionage && refreshWeights)'):budget.index('// If economy is weak')].rsplit('if (bFlexEspionage',1)[0] +
          'if (refreshWeights) ++espionageChecks;\n' + budget[budget.rindex('verifyGoldCommercePercent();'):])
victory = method('AI_getVictoryStrategyHash', 'int')
victory = victory[:victory.index('bool bStartedOtherLevel3')] + '++victories;\n' + victory[victory.index('if (plan) plan->victory.finish'):]
enemy = method('AI_doEnemyUnitData')
enemy = 'void CvPlayerAI::AI_doEnemyUnitData() { ++scans; int aiUnitCounts[1] = {1};\n' + enemy[enemy.index('if (EmpireAI::Plan* plan'):enemy.index('if (iNewTotal == 0)')] + '}\n'
research = method('AI_chooseResearch')
research = (research[:research.index('CvTechInfo& tech =')] +
            research[research.index('pushResearch(eBestTech);'):])
snippets = [pre, civics, budget, victory, enemy, research] + [method(n) for n in (
    'AI_doTurnPost','AI_reviewTurnPolicy','AI_doReligion','AI_doCommerce',
    'AI_doMilitaryProductionCity','AI_startGoldenAge','AI_noteWarStatusChange')]
tech = team[team.index('EmpireAI::Plan* plan = EmpireAI::plan(player);',team.index('void CvTeam::setHasTech(')):]
tech = tech[:tech.index('//\tRecalculate bonus values')]
guard = game[game.index('EmpireAI::beginRound('):]
limit = int(re.search(r'#define MAX_PC_PLAYERS\s+\((\d+)\)', source('CvDefines.h')).group(1))
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder / 'boundary.inc').write_text(guard[:guard.index(';')+1])
    (folder / 'ai.inc').write_text(''.join(snippets))
    (folder / 'tech.inc').write_text(tech)
    binary = folder / 'empire'
    for count in sorted({limit, 50}):
        subprocess.run([os.getenv('CXX', 'g++'), '-std=c++14', '-O2', '-Wall', '-Wextra',
                        '-Werror', '-Wno-unused-parameter', '-DMAX_PC_PLAYERS='+str(count),
                        *shlex.split(os.getenv('CXXFLAGS', '')), '-I'+str(src), '-I'+tmp,
                        str(here / 'empire.cpp'), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True)
