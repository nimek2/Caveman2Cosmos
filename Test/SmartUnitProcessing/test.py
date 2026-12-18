"""Compile the production scheduler and timer entry points with a synthetic engine."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
root = here.parents[1]
assets = root / 'Assets'
key = 'MainInterface__SmartUnitProcessing'
config = ET.parse(assets / 'Config/BUG Main Interface.xml')
opt, = config.findall("./options[@id='MainInterface']/section[@id='Main']/option[@id='SmartUnitProcessing']")
assert opt.get('type') == 'boolean' and opt.get('default') == 'False'
assert opt.get('key') == 'SmartUnitProcessing' and opt.get('get') == 'isSmartUnitProcessing'
tab = (assets / 'Python/BUG/Tabs/BugGeneralOptionsTab.py').read_text()
assert tab.count(key) == 1 and '__AdaptiveEmpireManagement")\n\t\tself.addCheckbox(screen, right, "' + key + '")' in tab
text = ET.parse(assets / 'XML/GameText/SmartUnitProcessing_CIV4GameText.xml')
for suffix in ('TEXT','HOVER'):
    entry, = [e for e in text.getroot() if e[0].text == 'TXT_KEY_BUG_OPT_' + key.upper() + '_' + suffix]
    for lang in ('English','Polish'):
        assert entry.findtext('{http://www.firaxis.com}' + lang)


def source(cls):
    return (root / 'Sources' / (cls + '.cpp')).read_text(encoding='latin1')


def method(cls, name, result='void'):
    body = source(cls)
    start = body.index(result + ' ' + cls + '::' + name + '(')
    return body[start:body.index('\n}', start)+2] + '\n'


game = source('CvGame')
assert game.count('getBugOptionBOOL("' + key + '", false)') == 1
start = game.index('SmartUnits::beginRound(')
guard = game[start:game.index(';', start)+1]
assert 'SmartUnits::reset()' in method('CvGame', 'uninit')
assert 'SmartUnits::reset()' in method('CvGame', 'setCurrentMap')
assert 'SmartUnits::removed' in method('CvPlayer','deleteSelectionGroup')
assert 'SmartUnits::resume' in method('CvPlayerAI','AI_unitUpdate')
for cls, funcs in [('CvUnit', ['killUnconditional', 'setAttackPlot', 'setCombatUnit', 'setCombatTimer']),
                   ('CvSelectionGroup', ['reset', 'setMissionTimer', 'addUnit', 'deleteUnitNode'])]:
    for func in funcs:
        src = source(cls).split(cls+'::'+func+'(',1)[1].split('\n}',1)[0]
        assert 'SmartUnits::changed' in src, func

group = 'CvSelectionGroup'
snippets = [method(group, 'isBusy', 'bool'), method(group, 'isCombat', 'bool'),
            method(group,'setMissionTimer'), method(group,'changeMissionTimer'),
            method(group, 'updateMission'), method('CvUnit','setCombatTimer'),
            method(group,'updateTimers').replace('PROFILE_EXTRA_FUNC();','++visits;')]
# Substitute the engine's filtered unit range with fixture storage.
deaths = method(group, 'doDelayedDeath', 'bool')
a = deaths.index('foreach_ (CvUnit* unit, units_safe()')
b = deaths.index('unit->doDelayedDeath();', a)
deaths = deaths[:a]+'foreach_(CvUnit* unit, units()) if (unit->isDelayedDeath()) {\n\t\t'+deaths[b:]
snippets.append(deaths)
player = method('CvPlayer', 'updateTimers')
snippets.append(player[:player.index('// if a unit was busy')].replace(
    'algo::for_each(groups(), CvSelectionGroup::fn::updateTimers());',
    'for (auto g : groups()) g->updateTimers();') + '}\n')
busy = method('CvPlayer', 'hasBusyUnit', 'bool')
snippets.append(busy[:busy.index('foreach_')] + 'for (auto g : groups()) { if (g->isBusy()) return true; } return false; }\n')


def fixture():
    rows = (here / 'groups.txt').read_text().splitlines()
    counts = ','.join('{' + ','.join(r.split()) + '}' for r in rows)
    body = (here / 'units.cpp').read_text()
    return body.replace('#include "methods.inc"', ''.join(snippets)).replace(
        '#include "guard.inc"', guard).replace('#include "groups.inc"', counts)


with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / 'units.cpp'
    path.write_text(fixture())
    exe = Path(tmp) / 'units'
    subprocess.run([os.getenv('CXX','g++'), '-std=c++14','-O2','-Wall','-Wextra','-Werror',
                    *shlex.split(os.getenv('CXXFLAGS','')), '-I'+str(root/'Sources'),str(path),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
