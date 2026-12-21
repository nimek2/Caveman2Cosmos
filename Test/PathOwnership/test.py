"""Build actual map lifecycle and path store fragments with an i386-friendly fixture."""
from pathlib import Path
import os, re, statistics, subprocess, tempfile, sys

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
def compile_store(folder, label, source, collisions=0):
    store = source[source.index('class CvPathGeneratorPlotInfo'):source.index('// Unlink a node')]
    fixture = Path(folder)/(label+'.cpp')
    exe = Path(folder)/label
    fixture.write_text(data.replace('//POOL',pool).replace('//STORE',store))
    flags = ['-DEXPECTED_COLLISIONS='+str(collisions)]
    if label != 'current':
        flags.append('-DLEGACY_STORE')
    subprocess.run([os.getenv('CXX','g++'),'-std=c++14','-O2',*flags,fixture,'-o',exe],check=True)
    return exe

with tempfile.TemporaryDirectory() as folder:
    variants = [compile_store(folder,'current',cpp)]
    if '--compare' in sys.argv:
        for label, revision, collisions in [
            ('PF17','f5c598dde:Sources',1),
            ('forum','b957f3c5e:PerformanceFinal-Developers-Core/Source/Sources',0)
        ]:
            code = subprocess.check_output(['git','show',revision+'/CvPathGenerator.cpp'],cwd=root)
            variants.append(compile_store(folder,label,code.decode('latin1').replace('\r',''),collisions))
    timings = {exe:[] for exe in variants}
    for i in range(18 if len(variants)>1 else 1):
        for exe in variants:
            line = subprocess.check_output([exe],text=True).strip()
            if not i:
                print(exe.name,line)
            timings[exe].append(float(re.search(r'cpu=([0-9.]+)',line)[1]))
        variants.append(variants.pop(0))
    for exe, times in timings.items():
        print(exe.name,'median CPU ms',statistics.median(times))

endpoints = function(cpp,'static bool pathEndpoints(')
with tempfile.TemporaryDirectory() as folder:
    fixture = Path(folder)/'bounds.cpp'
    exe = Path(folder)/'bounds'
    fixture.write_text('''
#include <cassert>
#include <cstddef>
struct CvPlot { int x[7]; };
struct CvMap {
 CvPlot fields[17]; bool ready=false;
 bool plotsInitialized()const{return ready;}
 const CvPlot* plotByIndex(int i)const{return fields+i;}
 int numPlots()const{return 17;}
};
''' + endpoints + '''
int main(){
 CvMap a,b;
 assert(!pathEndpoints(&a,a.fields,a.fields));
 a.ready=true;
 for (int i=0;i<17;++i){
  assert(pathEndpoints(&a,a.fields+i,a.fields+16-i));
  assert(!pathEndpoints(&a,a.fields+i,b.fields+i));
  assert(!pathEndpoints(&a,NULL,a.fields+i));
  assert(!pathEndpoints(&a,a.fields+i,NULL));
 }
 assert(!pathEndpoints(&a,a.fields,a.fields+17));
}
''')
    subprocess.run([os.getenv('CXX','g++'),'-std=c++14','-O2',fixture,'-o',exe],check=True)
    subprocess.run([exe],check=True)
