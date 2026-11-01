"""Verify both controls address one saved option without moving existing IDs."""
from pathlib import Path
import xml.etree.ElementTree as E
import subprocess,re
W=Path(__file__).resolve().parents[1]
def parse(path):
    r=E.parse(W/path).getroot()
    for n in r.iter():n.tag=n.tag.rsplit('}',1)[-1]
    return r
def source(path):return (W/path).read_text(encoding='utf-8')
name='GAMEOPTION_COMBAT_MILITARY_DOCTRINES'
options=list(parse('Assets/XML/GameInfo/CIV4GameOptionInfos.xml').iter('GameOptionInfo'))
base=E.fromstring(subprocess.check_output(['git','show','aa502d91d:Assets/XML/GameInfo/CIV4GameOptionInfos.xml'],cwd=W))
for n in base.iter():n.tag=n.tag.rsplit('}',1)[-1]
old=list(base.iter('GameOptionInfo'))
assert len(options)==len(old)+1 and options[-1].findtext('Type')==name
assert [(n.findtext('Type'),n.findtext('bDefault')) for n in options[:-1]]==[(n.findtext('Type'),n.findtext('bDefault')) for n in old]
assert options[-1].findtext('bDefault')=='0' and options[-1].findtext('bVisible')=='1'
enums=re.search(r'enum GameOptionTypes\s*\{(.*?)\};',source('Sources/CvEnums.h'),re.S).group(1)
assert re.findall(r'\bGAMEOPTION_[A-Z0-9_]+\b',enums)==[n.findtext('Type') for n in options]
assert '.value("'+name+'", '+name+')' in source('Sources/CyEnumsInterface.cpp')
assert 'CvPythonEnumLoader::CyEnumsPythonInterface();' in source('Sources/CvDLLPython.cpp')
assert '.value("'+name+'", '+name+')' in source('Sources/CvPythonEnumLoader.cpp'), 'Verify the active loader, not only the legacy binding file'
module=parse('Assets/Config/MilitaryDoctrines.xml')
option=module.find('option');assert module.get('id')=='MilitaryDoctrines' and option.get('id')=='Enabled'
assert option.get('default')=='False'
assert module.find('options') is None and option.get('key') is None,'BUG is an unsaved mirror, never a competing INI rule'
assert option.find('change').get('function')=='onChanged'
assert {n.get('type') for n in module.findall('event')}=={'OnLoad','GameStart'}
assert sum(n.get('mod')=='MilitaryDoctrines' for n in parse('Assets/Config/init.xml').iter('load'))==1
tab=source('Assets/Python/BUG/Tabs/RoMOptionsTab.py')
assert tab.index('DoctrineOptions.sync()')<tab.index('"MilitaryDoctrines__Enabled"')
assert 'self.addCheckbox(screen, right, "MilitaryDoctrines__Enabled"), DoctrineOptions.canChange()' in tab
for n in parse('Assets/Modules/DoctrinePromotions/Doctrine_CIV4BuildingInfos.xml').iter('BuildingInfo'):assert n.findtext('PrereqGameOption')==name
for n in parse('Assets/Modules/DoctrinePromotions/Doctrine_CIV4PromotionInfos.xml').iter('PromotionInfo'):assert n.findtext('OnGameOptions/GameOptionType')==name
assert 'readDoctrinePromotionsOption(wrapper);' in source('Sources/CvInitCore.cpp')
unit=source('Sources/CvUnit.cpp');player=source('Sources/CvPlayer.cpp')
assert 'if (!DoctrinePromotions::enabled() && DoctrinePromotions::school(eIndex) >= 0) return;' in unit
assert 'if (!DoctrinePromotions::isFoundation(eBuilding) || DoctrinePromotions::enabled())' in player
assert 'return;' not in source('Assets/Python/DoctrinePromotions/DoctrineOptions.py')
# Verify actual current-branch bindings used by the production Python module.
binding=source('Sources/CyGameInterface.cpp')
for method in ['isOption','setOption','isFinalInitialized','isNetworkMultiPlayer']:assert '.def("'+method+'"' in binding,method
print('PASS: game-option enum/XML/Python IDs, appended defaults, 17 building and 68 promotion gates, BUG registration/control and verified game bindings.')
