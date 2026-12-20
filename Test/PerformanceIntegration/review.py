"""Run from this directory: python review.py /path/to/checkout [sunlight.txt [times.csv]].
Use --all instead of the save fixture to exercise all thirteen switches.
Requires this checkout and its tests and g++ with C++14.
The optional save fixture is the export from Test/PhasedTurns/sunlight.py.
The matrix uses live IDs and owner counts. Timing also uses the bonus tables.
"""
import os, shlex, subprocess, sys, re, tempfile
from pathlib import Path
from collections import Counter
root = Path(sys.argv[1]).resolve()
src=root/'Sources'
tests=root/'Test'
limit=int(re.search(r'#define MAX_PC_PLAYERS\s+\((\d+)\)',(src/'CvDefines.h').read_text('latin1')).group(1))
grouped = sys.argv[2:] == ['--groups']
full = grouped or sys.argv[2:] == ['--all']
if len(sys.argv)>2 and not full:
    f=open(sys.argv[2])
    size,count,b,live,deals=map(int,next(f).split())
    assert (size,count,b,live,deals)==(13824,382,902,42,1200)
    slots=list(map(int,next(f).split()))
    for i in range(deals): next(f)
    n=Counter(int(l.split()[0]) for l in f)
    owners=[n[i] if i in slots else -1 for i in range(51)]
else:
    owners=[28, 20, 7, -1, 2, 7, -1, -1, 6, 10, 13, 5, 21, 9, 11, 11, 16, 13, 3, 5, 14, 4, 4, 6, 11, -1, 8, 9, 13, 10, 11, 11, 10, 14, 6, 20, 11, 6, 2, 11, 0, 0, 0, 0, -1, -1, -1, -1, -1, 0, 14]
assert sum(max(0,i) for i in owners)==382 and sum(i>=0 for i in owners)==42

def extract(folder):
    py=tests/folder/'test.py'
    ctx={'__file__':str(py)}
    exec(compile(py.read_text().split('with tempfile.TemporaryDirectory()')[0],str(py),'exec'),ctx)
    return ctx

def load(folder,source):
    return (tests/folder/source).read_text().split('int main(')[0]

def section(ns,body):
    undef=''.join('#undef '+x+'\n' for x in re.findall('^#define (\\w+)',body,re.M))
    return 'namespace '+ns+' {\n'+body+'\n}\n'+undef

def inline(body,name,s):
    needle='#include "'+name+'.inc"'
    assert needle in body
    return body.replace(needle,s)

code="""#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdlib>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cstddef>
#include <vector>
#include <set>
#include <map>
#include <string>
#include <chrono>
#include <iostream>
#include <fstream>
#include <memory>
#include <utility>
const int MAX_PC_PLAYERS="""+str(limit)+""";
int owners[]={"""+','.join(map(str,owners))+"""};
void dispatch(int,int);
int defenders;
"""
unit=extract('SmartUnitProcessing')['fixture']().split('int main(')[0]
code+=section('unitwork',unit)
code+=section('mapwork',load('SmartMapProcessing','map.cpp'))
phase=load('PhasedTurns','round.cpp')
phase=phase[:phase.index('void CvPlayerAI::doTurn()')]+'void CvPlayerAI::doTurn() {mark(TurnBatch::ECONOMY);}\n'
phase=phase.replace('++calls[phase][id];','++calls[phase][id]; dispatch(phase,id);')
code+=section('batch',phase)
city=load('AdaptiveCityManagement','city.cpp')
ctx=extract('AdaptiveCityManagement')
for name,s in [('city',''.join(ctx['snippets'])),('production',ctx['gate']),('boundary',ctx['boundary'])]:
    city=inline(city,name,s)
city=re.sub('namespace TurnBatch .*?\n','namespace TurnBatch = batch::TurnBatch;\n',city)
city=city.replace('void AI_doContractFloatingDefenders() {}','void AI_doContractFloatingDefenders() {++defenders;}')
city=city.replace('++choices; if (!order)','++choices; m_bChooseProductionDirty=false; if (!order)')
city=city.replace('++estimates; m_reviews.developed = m_reviews.interior = true;', '++estimates; m_iWorkersNeeded=owner==1 ? 2 : 0; m_reviews.developed = m_reviews.interior = m_iWorkersNeeded==0;')
if full:
    # Place the real XML catalogue next to the city scheduler. Its deposit
    # queries use the same TurnIndexes instance as the main map workload.
    rules = extract('RuleIndex')
    methods = rules['property_function']((src/'CvCityAI.cpp').read_text('latin1'), 'score')
    methods += '\n' + rules['civic_function']((src/'CvPlayer.cpp').read_text('latin1'), 'valid')
    catalogue = load('RuleIndex','catalogue.cpp').split('void checkRows()')[0]
    catalogue = inline(inline(catalogue, 'methods', methods), 'prerequisites', '')
    switch = 'AdaptiveCities::Switch AdaptiveCities::option;'
    catalogue = catalogue.replace(switch, 'namespace TurnIndexes { using namespace mapwork::TurnIndexes; }')
    city = city[:city.index('int indexedUnits;')] + 'namespace RuleIndex = catalogue::RuleIndex;\n' + city[city.index('namespace TurnBatch'):]
    city = '#include "AdaptiveCityManagement.h"\n' + section('catalogue', catalogue) + city
code+=section('local',city)
if full:
    code+=Path(__file__).with_name('cache_round.cpp').read_text()
emp=load('AdaptiveEmpireManagement','empire.cpp').split('void run(CvPlayerAI& player')[0]
ctx=extract('AdaptiveEmpireManagement')
for name,s in [('ai',''.join(ctx['snippets'])),('tech',ctx['tech']),('boundary',ctx['guard'].split(';')[0]+';')]:
    emp=inline(emp,name,s)
emp=emp[:emp.index('namespace TurnBatch')]+'namespace TurnBatch = batch::TurnBatch;\n'+emp[emp.index('struct Engine;'):]
emp=emp[:emp.index('void step(bool batch)')]+'};\n'+emp[emp.index('void CvPlayerAI::AI_doTurnPre()'):]
emp=emp.replace('CvCity core[12];','CvCity core[32];').replace('i<12;', 'i<32;')
emp=emp.replace('int id=0, danger=0','local::CvCityAI ui; int id=0, danger=0')
emp=emp.replace('flips += army!=on;', 'if(army!=on) ui.AI_setChooseProductionDirty(true); flips += army!=on;')
emp=emp.replace('flips += navy!=on;', 'if(navy!=on) ui.AI_setChooseProductionDirty(true); flips += navy!=on;')
code+=section('emp',emp)
plans=load('PersistentAIPlans','plans.cpp')
ctx=extract('PersistentAIPlans')
plans=inline(inline(plans,'boundary',ctx['guard']),'declarations',ctx['decls'])
plans=plans.replace('struct CvCity\n{','int demand=0;\nstruct CvCity\n{').replace('AI_getWorkersNeeded() const {return 2;}','AI_getWorkersNeeded() const {return demand;}')
code+=section('plans',plans)
scene=load('LimitSceneRedraw','scene.cpp')
scene=re.sub('namespace TurnBatch .*?\n','namespace TurnBatch = batch::TurnBatch;\n',scene)
ctx=extract('LimitSceneRedraw')
scene=inline(scene,'redraw',''.join(ctx['snippets']))
code+=section('scene',scene)
book=load('PhasedTurns','bench.cpp')
book=book.replace('#include "TurnBatch.h"','namespace TurnBatch {using batch::TurnBatch::BonusJournal; using batch::TurnBatch::PlotQueue;}')
ctx=extract('PhasedTurns')
fn=ctx['function']
bodies=[fn("CvCity.cpp","void CvCity::"+n+"(") for n in ("startDeferredBonusProcessing","endDeferredBonusProcessing","changeNumBonuses")]
bodies+=[b"namespace { TurnBatch::PlotQueue deferredPlots; bool usePlotQueue=false; }\nbool CvPlot::bDeferPlotGroupRecalculation=false;\n"]
bodies+=[fn("CvPlot.cpp","void CvPlot::"+n) for n in ('updatePlotGroup()', 'setDeferredPlotGroupRecalculationMode(')]
book=inline(book,'bookkeeping',b''.join(bodies).decode('latin1'))
setup=(tests/'PhasedTurns/bench.cpp').read_text().split('assert(argc==2);')[1].split('const std::vector<CvCity> original=')[0]
book+='void setup(const char* path) { '+setup.replace('argv[1]','path')+'}\n'
code+=section('book',book)
with tempfile.TemporaryDirectory() as work:
    cpp=Path(work)/'integrated.cpp'
    extra = []
    if full:
        from combined import fixtures
        extra = fixtures(Path(work), src, extract, load, inline, section)
        code += '#define ALL_OPTIONS\n'
    if grouped:
        from groups import player_masks
        code += '#define GROUPED_OPTIONS\nstatic const int profiles[] = {' + ','.join(map(str, player_masks(root))) + '};\n'
    cpp.write_text(code+Path(__file__).with_name('driver.cpp').read_text())
    binary=Path(work)/'combined'
    subprocess.run([os.getenv('CXX','g++'),'-std=c++14','-O2','-Wall','-Wextra','-Werror','-Wno-unused-parameter','-Wno-unused-function','-Wno-unused-variable',*shlex.split(os.getenv('CXXFLAGS','')),'-I'+str(src),str(cpp),*extra,'-o',str(binary)],check=True)
    if grouped:
        # Each scenario seeds its own reference traces with the all-off profile.
        from concurrent.futures import ThreadPoolExecutor
        def scenario(number):
            return subprocess.check_output([binary, str(number)], text=True)
        with ThreadPoolExecutor(max_workers=3) as pool:
            for i, csv in enumerate(pool.map(scenario, range(3))):
                sys.stdout.write(csv.split('\n', 1)[1] if i else csv)
    else:
        subprocess.run([str(binary),*sys.argv[2:]],check=True)
