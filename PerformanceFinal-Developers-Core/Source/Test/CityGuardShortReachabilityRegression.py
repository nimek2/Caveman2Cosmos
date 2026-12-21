"""Actual short certificate + actual cached flood: answers, callbacks and storage."""
import ast
import re
import subprocess
from pathlib import Path
from NativeRegression import ROOT, function, compile_and_run

BASE = 'c3cb0df79'
units = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
# Independently tested per-position safety reuse and read-only scope.
units = units.replace('PlotDangerCacheScope positionDangerCache(getOwner());', '').replace('!exposedToDanger(pLoopPlot, 60, true) && (getPathEndTurnPlot() == pLoopPlot || !exposedToDanger(getPathEndTurnPlot(), 60, true))', '!exposedToDanger(pLoopPlot, 60, true) && !exposedToDanger(getPathEndTurnPlot(), 60, true)')
old = subprocess.check_output(['git', 'show', BASE+':Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
def tokens(s):
    return re.findall(r'\w+|[^\s]',re.sub(r'//[^\n]*|/\*.*?\*/','',s,flags=re.S))
assert tokens(function(units, 'bool CvUnitAI::AI_guardCity(').replace(
    'guardCityReachable(plotSet, getGroup(), pPlot, bReachabilityReady)',
    'guardCityReachable(plotSet, getGroup()->plot(), pPlot, bReachabilityReady)')) == tokens(function(old, 'bool CvUnitAI::AI_guardCity('))

tree = ast.parse((ROOT/'Test/ReachableExpansionRegression.py').read_text())
template = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == 'fixture' for t in n.targets))
prefix = template[:template.index('ACTUAL')]
world = template[template.index('void world('):template.index('template<class A,class B>')]
world = world.replace('GC.map.width=width;', 'worldWrap=wrap;GC.map.width=width;')
header = (ROOT/'Sources/CvReachablePlotSet.h').read_text(encoding='latin1')
header = re.sub(r'^#(?:pragma once|ifndef CvReachablePlotSet_h__|define CvReachablePlotSet_h__|endif[^\n]*)\s*$', '', header, flags=re.M)
header = header.replace('class CvPlot;', '').replace('class CvSelectionGroup;', '')
cpp = (ROOT/'Sources/CvReachablePlotSet.cpp').read_text(encoding='latin1')
cpp = re.sub(r'^#include [^\n]+\n', '', cpp, flags=re.M)
cpp = cpp.replace(function(cpp, 'bool CvReachablePlotSet::canMoveBetweenWithFlags('), '')
cpp = re.sub(r'foreach_\(CvPlot\* pAdjacentPlot, \(\*itr\).first->adjacent\(\)\)\s*\{',
             'for(size_t ai=0;ai<(*itr).first->adjacent().size();++ai){CvPlot* pAdjacentPlot=(*itr).first->adjacent()[ai];', cpp)
helpers = '\n'.join(function(units, sig) for sig in (
    'bool cityGuardReachableEdge(', 'bool cityGuardHasShortPath(', 'bool guardCityReachable('))
helpers = helpers.replace('foreach_(const CvPlot* via, origin->adjacent())',
                          'for(size_t vi=0;vi<origin->adjacent().size();++vi) for(const CvPlot* via=origin->adjacent()[vi];via;via=NULL)')
common = Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
if not common.is_absolute(): common = ROOT/common
kernel = (common.resolve().parent/'Build/deps/Microsoft SDKs/Windows/v6.0/Lib/Kernel32.lib').as_posix()
fixture = prefix+r'''
extern "C" __declspec(dllimport) int __stdcall QueryPerformanceCounter(__int64*);
extern "C" __declspec(dllimport) int __stdcall QueryPerformanceFrequency(__int64*);
#pragma comment(lib,"KERNEL_LIBRARY")
double milliseconds(){__int64 ticks,frequency;QueryPerformanceCounter(&ticks);QueryPerformanceFrequency(&frequency);return double(ticks)*1000.0/double(frequency);}
static bool worldWrap=false;
int stepDistance(int x,int y,int tx,int ty){int dx=abs(x-tx),dy=abs(y-ty);
 if(worldWrap){dx=std::min(dx,GC.map.width-dx);dy=std::min(dy,GC.map.height-dy);}return std::max(dx,dy);}
'''+world+'\nnamespace Full {\n'+header+'\n'+cpp+'\n}\ntypedef Full::CvReachablePlotSet CvReachablePlotSet;\n'+helpers+r'''
int main(){
 long beforeChecks=0,afterChecks=0;int cases=0,certificates=0,warmCases=0;
 for(int trial=0;trial<1600;++trial){Full::CvReachablePlotSet::ClearCache();
  world(1+rnd(14),1+rnd(12),trial%2!=0);worldSeed=rng;policy=trial%3!=0;
  CvSelectionGroup group={&GC.map.data[rnd(GC.map.numPlots())],rnd(4),rnd(4),rnd(8)};
  for(int k=0;k<16;++k){CvPlot* target=&GC.map.data[rnd(GC.map.numPlots())];
   Full::CvReachablePlotSet::ClearCache();trace.clear();
   CvReachablePlotSet before(&group,0,2);bool expected=before.find(target)!=before.end();beforeChecks+=trace.size();
   Full::CvReachablePlotSet::ClearCache();trace.clear();
   CvReachablePlotSet after(&group,0);bool ready=false;
   bool got=guardCityReachable(after,&group,target,ready);afterChecks+=trace.size();
   assert(got==expected);if(got&&!ready)++certificates;++cases;
   // A ready view must remain authoritative, including cached negative answers.
   trace.clear();assert(guardCityReachable(after,&group,target,ready)==expected);
   if(ready)assert(trace.empty());
   Full::CvReachablePlotSet::ClearCache();
  }
  Full::CvReachablePlotSet::ClearCache();
  CvReachablePlotSet warm(&group,0,3);
  for(int k=0;k<8;++k){CvPlot* target=&GC.map.data[rnd(GC.map.numPlots())];
   CvReachablePlotSet before(&group,0,2);bool expected=before.find(target)!=before.end();
   CvReachablePlotSet after(&group,0);bool ready=false;trace.clear();
   assert(guardCityReachable(after,&group,target,ready)==expected);assert(trace.empty());++warmCases;
  }
 }
 Full::CvReachablePlotSet::ClearCache();world(9,9,false);worldSeed=1;policy=0;
 for(size_t i=0;i<GC.map.data.size();++i)GC.map.data[i].visible=15;
 CvSelectionGroup group={GC.map.plot(4,4),0,0,0};
 // No allocation or eviction for a miss, incompatible key, or insufficient range.
 CvReachablePlotSet fresh(&group,0);traceEnabled=false;allocations=0;recordAllocations=true;
 assert(!fresh.tryPopulateFromCache(2));assert(!fresh.tryPopulateFromCache(-1));recordAllocations=false;assert(allocations==0);
 CvReachablePlotSet one(&group,0,1);CvReachablePlotSet shortView(&group,0);
 assert(!shortView.tryPopulateFromCache(2));
 CvReachablePlotSet wrongFlags(&group,2);assert(!wrongFlags.tryPopulateFromCache(1));
 CvReachablePlotSet wrongBorder(&group,0,-1,true,3);assert(!wrongBorder.tryPopulateFromCache(1));
 CvSelectionGroup other=group;CvReachablePlotSet wrongGroup(&other,0);assert(!wrongGroup.tryPopulateFromCache(1));
 CvReachablePlotSet full(&group,0,3);full.find(GC.map.plot(5,4)).setOpaqueInfo(0,1234);
 CvReachablePlotSet view(&group,0);allocations=0;recordAllocations=true;
 assert(view.tryPopulateFromCache(2));recordAllocations=false;assert(allocations==0);
 assert(view.find(GC.map.plot(5,4)).getOpaqueInfo(0)==1234);
 assert(view.find(GC.map.plot(7,4))==view.end());
 Full::CvReachablePlotSet::ClearCache();
 printf("PASS: %d cold and %d warm actual-flood/certificate queries; %d cold positive certificates; movement callbacks %ld -> %ld\n",cases,warmCases,certificates,beforeChecks,afterChecks);
 puts("PASS: wrapped/tiny maps, edge-only restrictions, terminal-only/unrevealed intermediates, range and key isolation, opaque metadata, no persistent fields, no cache-miss allocations");
 // Controlled favorable city approaches: measure the complete old/new query.
 for(int variant=0;variant<2;++variant){double start=milliseconds();unsigned checksum=0;expense=16;
  for(int n=0;n<12000;++n){Full::CvReachablePlotSet::ClearCache();CvPlot* target=GC.map.plot(6,5);
   if(variant==0){CvReachablePlotSet set(&group,0,2);checksum+=set.find(target)!=set.end();}
   else{CvReachablePlotSet set(&group,0);bool ready=false;checksum+=guardCityReachable(set,&group,target,ready);}}
  printf("BENCH variant=%d queries=12000 ms=%.3f checksum=%u\n",variant,milliseconds()-start,checksum);assert(checksum==12000);
 }
 Full::CvReachablePlotSet::ClearCache();
}
'''
compile_and_run(fixture.replace('KERNEL_LIBRARY',kernel), 'city_guard_short_reachability')
