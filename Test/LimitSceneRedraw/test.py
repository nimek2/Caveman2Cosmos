"""Run with Python 3 and a C++03 compiler. No game binaries required."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
root = here.parents[1]
assets = root / 'Assets'
src = root / 'Sources'
key = 'MainInterface__LimitSceneRedraw'
cfg = ET.parse(assets / 'Config/BUG Main Interface.xml')
opt, = cfg.findall("./options[@id='MainInterface']/section[@id='Main']/option[@id='LimitSceneRedraw']")
assert opt.get('default') == 'True' and opt.get('key') == 'LimitSceneRedraw' and opt.get('type') == 'boolean'
assert 'LimitSceneRedraw' in (assets/'Python/BUG/PerformanceOptions.py').read_text()
labels = ET.parse(assets / 'XML/GameText/LimitSceneRedraw_CIV4GameText.xml')
for suffix in ('TEXT', 'HOVER'):
    label, = [e for e in labels.getroot() if e[0].text == 'TXT_KEY_BUG_OPT_' + key.upper() + '_' + suffix]
    for language in ('English', 'Polish', 'Spanish', 'German', 'French', 'Italian'):
        assert label.findtext('{http://www.firaxis.com}' + language)

activation = (src / 'CvPlayer.cpp').read_text(encoding='latin1').split('TurnBatch::activate(getID());', 1)[1]
assert 'SceneRedraw::sync();' in activation.split('TurnBatch::consume(getID())', 1)[0]

# Execute the actual Python 2-compatible entry guards in isolation.
ui = (assets / 'Python/Screens/CvMainInterface.py').read_text(encoding='latin1')
waiting = ui.split('def updateWaitingForPlayer(', 1)[1].split('def redraw(', 1)[0]
assert '_shouldUpdateScene' not in waiting and 'WaitingForPlayer' in waiting
for name in ('updateScreen', 'redraw'):
    part = ui[ui.index('def '+name+'(self):'):]
    guard = part[:part.index('screen = CyGInterfaceScreen')] + 'return True\n'
    scope = {'Win32': type('Window', (), {'isRenderWindowReady': staticmethod(lambda: ready)})}
    exec(guard, scope)
    screen = type('Screen', (), {})()
    ready = False
    assert not scope[name](screen)
    ready = True
    for initializing in (True, False):
        screen.bInitMiMap = initializing
        for enabled in (None, True, False):
            scope['_shouldUpdateScene'] = None if enabled is None else lambda: enabled
            assert bool(scope[name](screen)) == (initializing or enabled is not False)

def source(name):
    return (src / (name+'.cpp')).read_text(encoding='latin1')


def function(name, signature):
    s = source(name)
    start = s.index(signature)
    return s[start:s.index('\n}', start)+2]+'\n'


assert 'SceneRedraw::sync();' in function('CvPlayer', 'void CvPlayer::setTurnActive(')
assert 'SceneRedraw::finish();' in function('CvMap', 'void CvMap::beforeSwitch(')
assert 'SceneRedraw::state = SceneRedraw::State();' in function('CvGame', 'void CvGame::uninit(')
assert '.def("shouldUpdateScene", &Win32::shouldUpdateScene)' in source('Win32')
paging = source('CvPlotPaging')
snippets = [function('Win32', 'bool Win32::shouldUpdateScene('),
            function('CyMap', 'void CyMap::updateMinimapColor('),
            function('CvGame', 'void CvGame::noteGraphicRebuildNeeded('),
            paging[paging.index('struct PlotDist'):paging.index('CvPlotPaging::paging_handle CvPlotPaging::AddPlot')],
            function('CvPlotPaging', 'int ToroidalDistanceSq '),
            paging[paging.index('struct PagingCounts'):paging.index('#if defined(_WIN32)', paging.index('struct PagingCounts'))],
            function('CvPlotPaging', 'static void updateLegacyPaging('),
            function('CvPlotPaging', 'void CvPlotPaging::UpdatePaging(')]
for cls, name, stop in [('CvViewport','processActionState','if (m_globeTexturePending'), ('CvMap','updateFlagSymbolsInternal','foreach_'),
                        ('CvGame','updateColoredPlots','gDLL->getEngineIFace()->clear'),
                        ('CvGame','updateBlockadedPlots','gDLL->getEngineIFace()->clear')]:
    body = function('CvGameInterface' if cls == 'CvGame' else cls, 'void '+cls+'::'+name+'(')
    snippets.append(body[:body.index(stop)] + '++calls;\n}\n')
for signature in ('void CvPlot::refreshCenterUnit(', 'void CvPlot::updateCenterUnit(', 'CvUnit* CvPlot::getCenterUnit() const'):
    snippets.append(function('CvPlot',signature).replace('::getUnit(', 'getUnit('))
mini = function('CvPlot','void CvPlot::updateMinimapColor(')
snippets.append(mini[:mini.index('gDLL->getInterfaceIFace()->setMinimapColor')]+'++colors;\n}\n')
remove = function('CvPlot','void CvPlot::removeUnit(')
snippets.append('void CvPlot::detach(CvUnit* pUnit)'+remove[remove.index('{'):remove.index('if (pUnit->isCommanderReady()')]+'}\n')
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder / 'redraw.inc').write_text(''.join(snippets))
    binary = folder / 'scene'
    subprocess.run([os.getenv('CXX', 'g++'), '-std=c++03', '-O2', '-Wall', '-Wextra', '-Werror',
                    *shlex.split(os.getenv('CXXFLAGS', '')), '-I'+str(src), '-I'+tmp,
                    str(here / 'scene.cpp'), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
