"""Actual healer selectors: sparse-field filtering preserves targets and paths."""
import ast,subprocess,re
from NativeRegression import ROOT,function,compile_and_run
tree=ast.parse((ROOT/'Test/HealerCandidateValueRegression.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='fixture' for t in n.targets))
fixture=fixture.replace('#include <cstdio>','#include <cstdio>\n#include <ctime>\nstatic long geometryQueries=0;\nstruct CvCity{bool useful;};')
fixture=fixture.replace('struct CvPlot {int id,need,injured,count,turns;', 'struct CvPlot {int id,need,injured,count,turns,numUnits;bool connected;CvCity*city;')
fixture=fixture.replace(' int getUnitCombatsUnsupportedByHealer', ' int getNumUnits()const{return numUnits;}CvCity*getPlotCity()const{return city;}\n int getUnitCombatsUnsupportedByHealer',1)
fixture+='namespace UnitTravelConnectivity{bool landUnitCanReach(const Base*,const CvPlot*p){++geometryQueries;return p->connected;}}\n'
fixture+='namespace CityUnitEffects{bool healerUseful(const CvCity*c,const Base*,int){return c->useful;}}\n'
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='utf-8')
old=subprocess.check_output(['git','show','25261fb30:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('utf-8')
fixture+='namespace scoring{'+function(new,'bool healerTargetSafe(').replace('const CvUnitAI* unit','const Base* unit')+'}\n'
for sig in ['bool CvUnitAI::AI_fulfillHealerNeed(','bool CvUnitAI::AI_fulfillImmediateHealerNeed(']:
    reference=re.sub(r'^.*CityUnitEffects::healerUseful.*\n','',function(old,sig),flags=re.M)
    # Normalize only routeRev's excluded city-effect cap; keep the pinned
    # selector, connectivity checks and scoring as the independent reference.
    fixture+=reference.replace('CvUnitAI::','Old::')+'\n'+function(new,sig).replace('CvUnitAI::','New::')+'\n'
fixture+=r'''
extern "C" __declspec(dllimport) int __stdcall QueryPerformanceCounter(__int64*);
extern "C" __declspec(dllimport) int __stdcall QueryPerformanceFrequency(__int64*);
unsigned seed=4317;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int main(){long beforeQueries=0,afterQueries=0;
 for(int trial=0;trial<40000;++trial){
  CvPlot p[24],list;CvCity cities[24];
  for(int i=0;i<24;++i){p[i].id=i;p[i].numUnits=rnd(5)?0:1+rnd(40);p[i].need=rnd(p[i].numUnits/3+1);p[i].injured=rnd(p[i].numUnits+1);p[i].count=rnd(std::min(5,p[i].numUnits)+1);p[i].turns=rnd(12);p[i].reachable=rnd(3)!=0;p[i].unsafe=rnd(3)==0;p[i].connected=rnd(5)!=0;cities[i].useful=rnd(3)!=0;p[i].city=rnd(4)==0?&cities[i]:NULL;list.targets.push_back(&p[i]);}
  CvPlot* here=&p[rnd(24)];
  for(int mode=0;mode<2;++mode){Old a;New b;a.here=b.here=here;geometryQueries=0;
   bool x=mode?a.AI_fulfillImmediateHealerNeed(&list):a.AI_fulfillHealerNeed(&list);beforeQueries+=geometryQueries;geometryQueries=0;
   bool y=mode?b.AI_fulfillImmediateHealerNeed(&list):b.AI_fulfillHealerNeed(&list);afterQueries+=geometryQueries;
   assert(x==y&&a.group.selected==b.group.selected&&a.group.waiting==b.group.waiting&&a.paths==b.paths);
  }
 }
 assert(afterQueries*3<beforeQueries);
 printf("PASS 80000 actual healer selections: identical targets, path order/count, waits, safety and uncapped city rules; geometry queries %ld -> %ld\n",beforeQueries,afterQueries);
 // This measures the actual selector loops on a controlled empty rectangle;
 // it is a native fixture timing, not Pathfinder or whole-game timing.
 CvPlot empty,list;empty.id=0;empty.need=empty.injured=empty.count=empty.numUnits=0;empty.turns=0;empty.city=NULL;empty.connected=empty.reachable=true;empty.unsafe=false;
 for(int i=0;i<2601;++i)list.targets.push_back(&empty);
 Old a;New b;a.here=b.here=&empty;
 __int64 start,middle,end,hz;QueryPerformanceFrequency(&hz);QueryPerformanceCounter(&start);
 for(int n=0;n<3000;++n)a.AI_fulfillHealerNeed(&list);QueryPerformanceCounter(&middle);
 for(int n=0;n<3000;++n)b.AI_fulfillHealerNeed(&list);QueryPerformanceCounter(&end);
 printf("Native empty-rectangle selector fixture, 3000x2601 candidates: before %.3f ms, after %.3f ms\n",1000.0*(middle-start)/hz,1000.0*(end-middle)/hz);
}
'''
compile_and_run(fixture,'HealerEmptyPlotsRegression')
