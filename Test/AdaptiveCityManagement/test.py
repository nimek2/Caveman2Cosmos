"""Compile the DLL's actual decision gates against a small deterministic city."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
root = here.parents[1]
assets = root / 'Assets'
key = 'MainInterface__AdaptiveCityManagement'
xml = ET.parse(assets / 'Config/BUG Main Interface.xml')
options = xml.findall("./options[@id='MainInterface']/section[@id='Main']/option[@id='AdaptiveCityManagement']")
assert len(options) == 1 and options[0].get('default') == 'False'
assert options[0].get('key') == 'AdaptiveCityManagement' and options[0].get('type') == 'boolean'
tab = (assets / 'Python/BUG/Tabs/BugGeneralOptionsTab.py').read_text()
assert tab.count(key) == 1 and '__PersistentAIPlans")\n\t\tself.addCheckbox(screen, right, "' + key + '")' in tab
labels = ET.parse(assets / 'XML/GameText/AdaptiveCityManagement_CIV4GameText.xml')
for suffix in ('TEXT', 'HOVER'):
    entry, = [e for e in labels.getroot() if e[0].text == 'TXT_KEY_BUG_OPT_' + key.upper() + '_' + suffix]
    for language in ('English', 'Polish'):
        label = entry.findtext('{http://www.firaxis.com}' + language)
        assert label and (suffix == 'HOVER' or label == 'Adaptive City Management')


def source(name):
    return (root / 'Sources' / (name + '.cpp')).read_text(encoding='latin-1')


def method(cls, name):
    body = source(cls)
    start = body.rindex('\n', 0, body.index(cls + '::' + name + '(')) + 1
    return body[start:body.index('\n}', start) + 2] + '\n'


game = source('CvGame')
assert game.count('getBugOptionBOOL("' + key + '", false)') == 1
start = game.index('AdaptiveCities::option.beginRound(')
boundary = game[start:game.index(';', start) + 1]
for name in ('AI_reset', 'read'):
    assert 'm_reviews = AdaptiveCities::State();' in method('CvCityAI', name)
for name in ('verifyWorkingPlot', 'processNumBonusChange', 'changeMaxSpecialistCount'):
    assert 'm_reviews' in method('CvCity', name)
assert 'm_reviews' not in method('CvCityAI', 'write')
assert 'AI_noteTechChange(unlocks, yieldsChanged)' in method('CvTeam', 'setHasTech')
assert 'AI_notePlotYieldChange()' in method('CvPlot', 'updateYield')
production = method('CvCity', 'doProduction')
assert 'AI_chooseProduction();' in production[production.index('popOrder('):]
gate = production[production.index('if (!isHuman()'):production.index('if (!bAllowNoProduction')]
snippets = [method('CvCity', name) for name in ('useAdaptiveReviews', 'reviewProduction',
            'assignmentSignature', 'verifyWorkingPlot')]
snippets += [method('CvCityAI', name) for name in ('AI_assignWorkingPlots', 'AI_doTurn',
             'AI_setChooseProductionDirty', 'AI_markBestBuildValuesStale', 'AI_noteTechChange')]
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder / 'city.inc').write_text(''.join(snippets))
    (folder / 'boundary.inc').write_text(boundary)
    (folder / 'production.inc').write_text(gate)
    binary = folder / 'test'
    subprocess.run([os.getenv('CXX', 'g++'), '-std=c++03', '-O2', '-Wall', '-Wextra', '-Werror',
                    *shlex.split(os.getenv('CXXFLAGS', '')), '-I' + str(root / 'Sources'), '-I' + tmp,
                    str(here / 'city.cpp'), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
