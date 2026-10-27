"""Offline standalone-module/master merge contracts (Python 3)."""
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]

def read(path):
    return (ROOT / path).read_bytes().decode('latin1')

def members(source):
    result = []
    for line in source.splitlines():
        if line.lstrip().startswith('//') or 'static ' in line or '(' in line:
            continue
        match = re.search(r'\b(m_\w+)\s*(?:\[[^;]+\])?\s*;', line)
        if match:
            result.append(match.group(1))
    return result

baseline = members(subprocess.check_output(
    ['git', 'show', 'master:Sources/CvInitCore.h'], cwd=ROOT).decode('latin1'))
current = members(read('Sources/CvInitCore.h'))
assert current[:len(baseline)] == baseline, 'Primitive Maps must not shift existing EXE fields'
extensions = {'m_bPrimitiveMapsMissingFromSave'}
for optional in ('m_bMultipleImprovementsMissingFromSave', 'm_bStackPromotionsMissingFromSave'):
    if optional in current:
        extensions.add(optional)
assert set(current[len(baseline):]) == extensions

for path in ['Assets/Config/init.xml', 'Assets/Config/PrimitiveMaps.xml',
             'Assets/XML/GameInfo/CIV4GameOptionInfos.xml',
             'Assets/XML/GameText/Gameoptions_CIV4GameText.xml',
             'Assets/XML/GameText/Tech_CIV4GameText.xml',
             'Assets/XML/Technologies/CIV4TechInfos.xml']:
    ET.parse(ROOT / path)
init = ET.parse(ROOT / 'Assets/Config/init.xml').getroot()
assert len(init.findall("events[@module='VolcanoCycle']")) == 1
assert len(init.findall("events[@module='WoodlandCycle']")) == 1
option_text = read('Sources/CvEnums.h')
assert 'GAMEOPTION_NOMADIC_START' in option_text
assert 'GAMEOPTION_MAP_PRIMITIVE_MAPS' in read('Sources/CvPythonEnumLoader.cpp')
assert 'checkPrimitiveMapsOption();' in read('Sources/CvGame.cpp')
assert 'isHumanTeam(iTeam)' in read('Assets/Python/PrimitiveMaps/PrimitiveMaps.py')
print('PASS: standalone option, master cycle registrations/Nomadic Start, migration hook, human teams and %d unchanged EXE field positions.' % len(baseline))
