"""Build actual map lifecycle and path store fragments with an i386-friendly fixture."""
from pathlib import Path
import os, subprocess, tempfile, sys

root = Path(__file__).resolve().parents[2]
src = root / 'Sources'
def read(name):
    return (src/name).read_text(encoding='latin1')

def function(code, signature):
    a = code.index(signature)
    return code[a:code.index('\n}', a)+2]

cpp = read('CvPathGenerator.cpp')
maps = read('CvMap.cpp')
groups = read('CvSelectionGroup.cpp')
release = function(maps, 'void CvMap::uninit(')
assert release.index('invalidatePathGeneratorForMap(this)') < release.index('SAFE_DELETE_ARRAY(m_pMapPlots)')
switch = function(read('CvGlobals.cpp'), 'void cvInternalGlobals::switchMap(')
assert switch.index('setCurrentMap(eMap)') < switch.index('invalidatePathGeneratorForMap') < switch.index('getMap().afterSwitch()')
assert 'boundMap() == map' in function(groups, 'void CvSelectionGroup::invalidatePathGeneratorForMap(')
reset = function(cpp, 'void CvPathGenerator::discardMapState(')
assert reset.index('m_priorityQueue.discard') < reset.index('m_nodeAllocationPool->reset()')
for expr in ['m_generatedPath.Set(NULL)', 'm_plotInfo->reset()', 'm_pTerminalPlot = NULL', 'reset();']:
    assert expr in reset
print('PASS teardown, rebind, queue/pool order and path invalidation')

data = (Path(__file__).parent/'store.cpp.in').read_text()
pool = function(read('CvPathGenerator.h'), 'template <class T>\nclass CvAllocationPool')+';'
store = cpp[cpp.index('class CvPathGeneratorPlotInfo'):cpp.index('// Unlink a node')]
with tempfile.TemporaryDirectory() as folder:
    fixture = Path(folder)/'store.cpp'
    exe = Path(folder)/'store'
    fixture.write_text(data.replace('//POOL',pool).replace('//STORE',store))
    subprocess.run([os.getenv('CXX','g++'),'-std=c++14','-O2',fixture,'-o',exe],check=True)
    subprocess.run([exe],check=True)
