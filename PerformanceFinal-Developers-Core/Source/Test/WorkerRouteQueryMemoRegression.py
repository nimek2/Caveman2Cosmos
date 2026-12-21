from pathlib import Path
"""Compare actual native routeValid before/after, including scope boundaries."""
from NativeRegression import ROOT, function, compile_and_run
import subprocess,os
source=(ROOT/'Sources/CvGameCoreUtils.cpp').read_text(encoding='latin1')
before=subprocess.check_output(['git','show','cd03cc6a9:Sources/CvGameCoreUtils.cpp'],cwd=ROOT).decode('latin1')
old=function(before,'int routeValid(').replace('int routeValid(','int originalRouteValid(',1)
new=function(source,'int routeValid(')
prefix=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#define C2C_RECALCULATED_BENCHMARK
unsigned long activeThread=7;
unsigned long GetCurrentThreadId(){return activeThread;}
#include "WorkerRouteQueryMemo.h"
typedef int PlayerTypes;typedef int RouteTypes;
#include "NativeRoutePolicy.h"
struct CvPlot {int owner,road,best;bool owned;
 bool isOwned()const{return owned;}int getTeam()const{return owner;}
 int getRouteType()const{return road;}};
struct Map {int type;CvPlot plots[128];int getType()const{return type;}
 int plotNum(int x,int y)const{return x+y*16;}CvPlot*plotSorenINLINE(int x,int y){return &plots[plotNum(x,y)];}};
struct Globals {Map map;Map&getMap(){return map;}}GC;
unsigned queries=0;
struct Player {int team;int getTeam()const{return team;}
 int getBestRoute(const CvPlot*p)const{++queries;return p->best;}}players[4];
#define GET_PLAYER(x) players[x]
struct FAStar {int owner;};struct FAStarNode {int m_iX,m_iY;};
struct Face {int GetInfo(FAStar*f){return f->owner;}};
struct DLL {Face face;Face*getFAStarIFace(){return &face;}}dll,*gDLL=&dll;
unsigned seed=81383;unsigned randomValue(){seed=seed*1664525u+1013904223u;return seed>>8;}
'''
body=r'''
int main(int argc,char**){bool cached=argc==1;assert(WorkerRouteQueryMemo::enabled()==cached);
 for(int p=0;p<4;++p)players[p].team=p;
 unsigned cases=0;FAStarNode parent,node;FAStar finder;
 for(int trial=0;trial<1000;++trial){GC.map.type=trial%3;finder.owner=trial%4;
  for(int i=0;i<128;++i){CvPlot&p=GC.map.plots[i];p.owner=randomValue()%4;p.owned=randomValue()%2!=0;
   p.road=(int)(randomValue()%5)-1;p.best=(int)(randomValue()%5)-1;}
  {WorkerRouteQueryMemo::Scope scope(finder.owner,GC.map.type,128);
   for(int pass=0;pass<5;++pass)for(int i=0;i<128;++i){node.m_iX=i%16;node.m_iY=i/16;
    int expected=originalRouteValid(&parent,&node,0,NULL,&finder);
    assert(routeValid(&parent,&node,0,NULL,&finder)==expected);
    assert(routeValid(NULL,&node,0,NULL,&finder)==1);++cases;
   }
   if(cached){assert(WorkerRouteQueryMemo::current()->misses==128);
    assert(WorkerRouteQueryMemo::current()->hits==512);}
   else assert(WorkerRouteQueryMemo::current()==NULL);
  }
  assert(WorkerRouteQueryMemo::current()==NULL);
 }
 // Match cached negatives, native root exceptions and NO_ROUTE literally.
 GC.map.type=0;finder.owner=0;node.m_iX=node.m_iY=0;
 CvPlot&plot=GC.map.plots[0];plot.owner=0;plot.owned=true;plot.best=2;plot.road=1;
 {WorkerRouteQueryMemo::Scope scope(0,0,128);
  assert(routeValid(&parent,&node,0,NULL,&finder)==0);
  assert(routeValid(NULL,&node,0,NULL,&finder)==1);
  scope.end();plot.road=2; // An order changes the world only after ending.
  assert(routeValid(&parent,&node,0,NULL,&finder)==1);
 }
 assert(WorkerRouteQueryMemo::current()==NULL);
 plot.best=plot.road=-1;
 {WorkerRouteQueryMemo::Scope scope(0,0,128);assert(routeValid(&parent,&node,0,NULL,&finder)==originalRouteValid(&parent,&node,0,NULL,&finder));}
 // Compatible nested city queries share the worker's exact memo. Other
 // players, maps, sizes and threads never read its values.
 plot.best=2;plot.road=1;
 {WorkerRouteQueryMemo::Scope outer(0,0,128);assert(routeValid(&parent,&node,0,NULL,&finder)==0);
  unsigned n=queries;
  {WorkerRouteQueryMemo::Scope inner(0,0,128);assert(routeValid(&parent,&node,0,NULL,&finder)==0);}
  assert(queries==n+(cached?0:1));
  activeThread=8;assert(routeValid(&parent,&node,0,NULL,&finder)==0);activeThread=7;
  GC.map.type=1;assert(routeValid(&parent,&node,0,NULL,&finder)==0);
  {WorkerRouteQueryMemo::Scope otherMap(0,1,128);assert(routeValid(&parent,&node,0,NULL,&finder)==0);}
  GC.map.type=0;finder.owner=1;assert(routeValid(&parent,&node,0,NULL,&finder)==0);
  {WorkerRouteQueryMemo::Scope otherPlayer(1,0,128);assert(routeValid(&parent,&node,0,NULL,&finder)==0);}
  finder.owner=0;
  if(cached){assert(WorkerRouteQueryMemo::entry(0,0,-1)==NULL);assert(WorkerRouteQueryMemo::entry(0,0,128)==NULL);}
 }
 // Real A* style revisits: bound expensive native queries by unique plots.
 queries=0;plot.best=plot.road=2;
 {WorkerRouteQueryMemo::Scope scope(0,0,128);
  for(int i=0;i<100000;++i)assert(routeValid(&parent,&node,0,NULL,&finder)==1);
 }
 assert(queries==(cached?1u:100000u));
 printf("PASS %u actual old/new predicates; roots, NO_ROUTE, roads/rails/owners, nested queries, stop-before-orders, map/player/thread boundaries; cache=%d repeated expensive queries=%u\n",cases,cached?1:0,queries);
}
'''
compile_and_run(prefix+old+'\n'+new+'\n'+body,'worker_route_query_memo')
env=dict(os.environ,C2C_WORKER_ROUTE_QUERY_MEMO='0')
common = Path(subprocess.check_output(['git', 'rev-parse', '--git-common-dir'], cwd=ROOT, text=True).strip())
common = (ROOT / common).resolve() if not common.is_absolute() else common.resolve()
env['PATH']=str(common.parent/'Build/deps/Microsoft Visual C++ Toolkit 2003/bin')+os.pathsep+env['PATH']
subprocess.run([str(os.path.join(os.environ.get('C2C_NATIVE_TEST_OUTPUT',str(ROOT/'Build/NativeAIRegression')),'worker_route_query_memo.exe')),'disabled'],env=env,check=True)
# Keep the exact cache boundary on the production order-issuing entry.
unit=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
route=function(unit,'bool CvUnitAI::AI_routeCity()')
assert 'WorkerRouteQueryMemo::Scope' in function((ROOT/'Sources/ConnectionRequests.cpp').read_text(),'bool nativeNeeded(int owner,')
