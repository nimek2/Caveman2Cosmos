from pathlib import Path
# Read-only failure reuse is independent of the new endpoint-request scheduler.
from NativeRegression import ROOT,function,compile_and_run
source=r'''
#include <cassert>
#include <cstdio>
#define C2C_RECALCULATED_BENCHMARK
#include "CivilianRefinement.h"
struct Plot{int id;};struct Unit{bool possible[64];int calls,successes;
 bool generatePath(const Plot*p,int flags,bool reuse){assert(flags==19&&reuse);++calls;if(possible[p->id])++successes;return possible[p->id];}};
unsigned seed=78271;unsigned rnd(){seed=seed*1664525U+1013904223U;return seed>>8;}
int main(){Unit unit;unit.calls=unit.successes=0;CivilianRefinement::RouteFailures failures;
 bool seen[64]={false};Plot plots[64];unsigned expectedCalls=0,expectedSuccesses=0,mutations=0;
 for(int i=0;i<64;++i){plots[i].id=i;unit.possible[i]=rnd()%3!=0;}
 for(int i=0;i<500000;++i){
  if(i%113==0){failures.clear();for(int n=0;n<64;++n){seen[n]=false;unit.possible[n]=rnd()%3!=0;}++mutations;}
  int id=rnd()%64;bool native=unit.possible[id];if(native)++expectedSuccesses;
  if(!CivilianRefinement::routeFailures()||!seen[id])++expectedCalls;
  if(!native)seen[id]=true;
  assert(failures.path(unit,&plots[id],id,19)==native);
 }
 assert(unit.calls==expectedCalls&&unit.successes==expectedSuccesses);
 printf("PASS 500000 actual failure-memo operations, %u mutation boundaries, successful path publications preserved; native calls=%d mode=%d\n",mutations,unit.calls,CivilianRefinement::mode());
}
'''
compile_and_run(source,'worker_route_failures')
import os,subprocess
env=dict(os.environ,C2C_CIVILIAN_REFINE_MODE='0');common = Path(subprocess.check_output(['git', 'rev-parse', '--git-common-dir'], cwd=ROOT, text=True).strip())
common = (ROOT / common).resolve() if not common.is_absolute() else common.resolve()
env['PATH']=str(common.parent/'Build/deps/Microsoft Visual C++ Toolkit 2003/bin')+os.pathsep+env['PATH']
subprocess.run([str(os.path.join(os.environ.get('C2C_NATIVE_TEST_OUTPUT',str(ROOT/'Build/NativeAIRegression')),'worker_route_failures.exe'))],env=env,check=True)
worker=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_routeCity(')
assert 'WorkerRouteQueryMemo::Scope' in function((ROOT/'Sources/ConnectionRequests.cpp').read_text(),'bool nativeNeeded(int owner,')
assert worker.index('failedRoutes.clear();')<worker.index('pushMission(MISSION_ROUTE_TO')
