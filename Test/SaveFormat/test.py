"""Compile production V4/V5 code against a small, ordered, in-memory record stream."""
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


def read(file):
    return (src / file).read_text('latin1')


def between(s, start, end):
    i = s.index(start)
    return s[i:s.index(end, i + len(start))]


def function(s, name):
    return between(s, name, '\n}') + '\n}\n'


config = ET.parse(root / 'Assets/Config/AutoSave.xml')
assert config.find(".//option[@id='UseBackgroundSaves']").get('default') == 'True'
city = read('CvCity.cpp')
assert city.count('NUM_CITY_PLOTS_4, m_pabWorkingPlot);') == 2
plot = read('CvPlot.cpp')
for op in ('READ', 'WRITE'):
    tags = re.findall(r'WRAPPER_' + op + r'_DECORATED.*?"(iComm\w+)"', plot)
    assert tags == [prefix + suffix for prefix in ('iCommanderCount', 'iCommodoreCount')
                    for suffix in ('Size', 'Player', 'Count')]

init = read('CvInitCore.cpp')
header = read('CvTaggedSaveFormatWrapper.h')
stream = read('CvTaggedSaveFormatWrapper.cpp')
unit = read('CvUnit.cpp')
props = read('CvProperties.cpp')
auto = read('BackgroundAutoSave.inl')
writer = read('AutoSaveWriter.h')
fields = {
    'suffix': function(writer, 'inline int add_suffix('),
    'numeric': function(writer, 'inline int numeric_autosave('),
    'enabled': between(auto, 'bool enabled()', 'bool target('),
    # Linux swprintf uses %ls for a wide string where the Microsoft CRT uses %s.
    'target': between(auto, 'bool target(', 'bool submit(').replace('_snwprintf', 'swprintf').replace('%s.', '%ls.'),
    'request': function(auto, 'void request(bool initial)'),
    'constants': '\n'.join(line for line in (init + '\n' + read('CvDefines.h')).splitlines()
        if re.match(r'#define\s+(GAME_SAVE_UI_FLAG_VALUE_|BUG_DLL_SAVE_FORMAT|SAVE_FORMAT_VERSION)|static const int \w*SAVE_FORMAT_VERSION', line)),
    'policy': function(read('BackgroundAutoSave.inl'), 'bool useV5Format()'),
    'write': between(init, 'const bool packedSave = BackgroundAutoSave', '// record the asset checksum'),
    'read': between(init, 'int saveVersion = 0;', '//\tAsset checksum'),
    'flags': between(header, 'enum { UNIT_COMBAT_MODIFIER_DEFAULT_COUNT', '//\tGet the singleton') +
             between(header, 'inline bool isUsingTaggedFormat()', 'bst::shared_ptr'),
    'codec': '\n'.join(function(stream, 'void CvTaggedSaveFormatWrapper::' + name + '(')
                       for name in ['ReadSparseArray', 'WriteSparseArray', 'ReadModifierArray',
                                    'WriteModifierArray', 'ReadPackedRecord']).replace('CvTaggedSaveFormatWrapper::', ''),
    'rows': between(plot, 'template <typename T>\n\tvoid packSparsePlotRow', 'char readPlotSaveCount'),
    'properties': between(props, 'void CvProperties::writePackedWrapper', 'bool CvProperties::read(CvXML'),
    'keyed': between(read('CvUnit.h'), 'class UnitCombatKeyedInfo', 'struct UnitCombatSaveDefaults'),
    'members': between(unit, 'typedef int UnitCombatKeyedInfo::* SavedCombatModifier;', 'template<SavedCombatModifier') +
               between(unit, 'const SavedCombatModifier savedCombatModifiers', 'void restoreCombatModifiers'),
    'combat_write': between(unit, 'const int modifierCount = CvTaggedSaveFormatWrapper::', '\n\t}\n\telse'),
    'combat_read': between(unit[unit.index('// Materialize historical defaults'):], 'int length = 0;', '\n\t}\n\telse'),
}
code = (here / 'roundtrip.cpp').read_text().replace('@autosave@', (here / 'autosave.cpp').read_text())
for key, value in fields.items():
    assert code.count('@' + key + '@') == 1
    code = code.replace('@' + key + '@', value)
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / 'roundtrip'
    path.with_suffix('.cpp').write_text(code)
    subprocess.run(shlex.split(os.environ.get('CXX', 'g++')) +
                   ['-std=c++17', '-O2', '-I', str(src), str(path.with_suffix('.cpp')), '-o', str(path)], check=True)
    subprocess.run([str(path)], check=True)
