"""Cache-only differential with immutable pre-policy-change consumers.

The persistent request lifetime across mutations has its own production test:
an existing target deliberately survives new nearer cities/infrastructure work.
"""
import ast, re, subprocess
from NativeRegression import ROOT, function, compile_and_run

BASE='f53374e75a4caa5578d12bb6a42fd9159b367779'
values={}
for node in ast.parse((ROOT/'Test/ConnectionRequestsRegression.py').read_text()).body:
    if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ('prefix','body'):
        values[node.targets[0].id]=ast.literal_eval(node.value)
strip=lambda s:re.sub(r'^#include[^\n]*\n','',s,flags=re.M)
old=lambda path:subprocess.check_output(['git','show',BASE+':'+path],cwd=ROOT).decode('latin1')
prefix=values['prefix'].replace('bool AI_routeCity();','bool AI_routeCity();bool AI_routeCityBefore();')
prefix=prefix.replace('int cityScans=0,routeQueries=0,nativePaths=0;', 'int cityScans=0,routeQueries=0,nativePaths=0,routeSearches=0;')
prefix=prefix.replace('  const CvPlot*from=', '  ++routeSearches;const CvPlot*from=')
old_header=strip(old('Sources/ConnectionRequests.h')).replace('#pragma once','').replace('namespace ConnectionRequests','namespace ConnectionRequestsBefore')
old_graph=old('Sources/ReadOnlyRouteConnectivity.h').replace('#pragma once','').replace('ReadOnlyRouteConnectivity','ReadOnlyRouteConnectivityBefore')
old_board=strip(old('Sources/ConnectionRequests.cpp')).replace('ConnectionRequests','ConnectionRequestsBefore').replace('ReadOnlyRouteConnectivity','ReadOnlyRouteConnectivityBefore')
old_worker=function(old('Sources/CvUnitAI.cpp'),'bool CvUnitAI::AI_routeCity(').replace('AI_routeCity(','AI_routeCityBefore(').replace('ConnectionRequests::','ConnectionRequestsBefore::')
consumer=lambda path:subprocess.check_output(['git','show','b260d5d8e:'+path],cwd=ROOT).decode('latin1')
current_header=strip(consumer('Sources/ConnectionRequests.h')).replace('#pragma once','')
prefix=prefix.replace('#include "ConnectionRequests.h"',current_header)
current_board=strip(consumer('Sources/ConnectionRequests.cpp'))
current_worker=function(consumer('Sources/CvUnitAI.cpp'),'bool CvUnitAI::AI_routeCity(')
setup=values['body'].split('int main()')[0]
body=r'''
unsigned seed=0x897132;unsigned rnd(){seed=1664525u*seed+1013904223u;return seed>>8;}
int main(){unsigned decisions=0,orders=0,requests=0;
 for(int trial=0;trial<2400;++trial){CvCity cities[2];CvUnitAI worker;setup(cities,worker);
  for(int i=0;i<64;++i){CvPlot&p=GC.map.plots[i];p.owner=(int)(rnd()%3)-1;p.best=(int)(rnd()%3)-1;
   p.road=trial%5==0?1:(int)(rnd()%3)-1;p.enemy=rnd()%17==0;p.reserved=rnd()%19==0;}
  for(int i=0;i<2;++i)cities[i].tile->owner=0;
  GC.map.plots[63].owner=0;worker.position=rnd()%64;worker.group.canUpgrade=trial%9!=0;worker.group.fail=trial%13==0;
  for(int phase=0;phase<4;++phase){
   if(phase==1){++GC.game.turn;ConnectionRequests::invalidate();}
   if(phase==2){RoadConnectivity::Change change;for(int i=0;i<64;i+=7)GC.map.plots[i].road=(int)(rnd()%3)-1;}
   if(phase==3){RoadConnectivity::Change change;GC.map.plots[63].assigned=trial%2?&cities[1]:NULL;
    GC.map.plots[trial%64].owner=trial%3-1;GC.map.plots[(trial+4)%64].best=trial%3-1;}
   ConnectionRequestsBefore::invalidate();ConnectionRequests::invalidate();
   // A rebuilt cache on a mutated world must make the same initial choice.
   // Persistent cross-mutation lifetime is a separate, intentional contract.
   if(phase>=2)ConnectionRequests::reset();
   std::vector<ConnectionRequestsBefore::Request>a=ConnectionRequestsBefore::candidates(worker);
   std::vector<ConnectionRequests::Request>b=ConnectionRequests::candidates(worker);
   if(a.size()!=b.size()){printf("REQUEST SIZE trial=%d phase=%d %u/%u\n",trial,phase,(unsigned)a.size(),(unsigned)b.size());fflush(stdout);}
   assert(a.size()==b.size());for(size_t i=0;i<a.size();++i){
    if(a[i].source!=b[i].source||a[i].target!=b[i].target){printf("REQUEST trial=%d phase=%d i=%u before=%d/%d after=%d/%d\n",trial,phase,(unsigned)i,a[i].source,a[i].target,b[i].source,b[i].target);fflush(stdout);}
    assert(a[i].source==b[i].source&&a[i].target==b[i].target);++requests;}
   // The two methods execute the complete original/current worker. Only
   // native movement/mission services are controlled fixture dependencies.
   worker.group.orders.clear();nativePaths=0;worker.group.queuedAtActivation=-1;
   bool before=worker.AI_routeCityBefore();std::vector<Order>oldOrders=worker.group.orders;
   int oldPaths=nativePaths,oldActivation=worker.group.queuedAtActivation;
   worker.group.orders.clear();nativePaths=0;worker.group.queuedAtActivation=-1;
   bool after=worker.AI_routeCity();
   if(before!=after||nativePaths!=oldPaths||worker.group.queuedAtActivation!=oldActivation){
    printf("DIFF trial=%d phase=%d decision=%d/%d paths=%d/%d activation=%d/%d orders=%u/%u\n",trial,phase,before,after,oldPaths,nativePaths,oldActivation,worker.group.queuedAtActivation,(unsigned)oldOrders.size(),(unsigned)worker.group.orders.size());fflush(stdout);
   }
   assert(before==after&&nativePaths==oldPaths&&worker.group.queuedAtActivation==oldActivation);
   assert(worker.group.orders.size()==oldOrders.size());
   for(size_t i=0;i<oldOrders.size();++i){const Order&x=oldOrders[i],&y=worker.group.orders[i];assert(x.x==y.x&&x.y==y.y&&x.target==y.target);++orders;}
   ++decisions;
  }
 }
 assert(orders>1000&&requests>1000);
 // Same already-completed connection across independent validation calls:
 // the exact native fallback is still available, but no longer repeated.
 CvCity cities[2];CvUnitAI worker;setup(cities,worker);
 for(int i=0;i<64;++i)GC.map.plots[i].road=1;
 routeSearches=routeQueries=0;
 for(int i=0;i<10000;++i)assert(!ConnectionRequestsBefore::needed(0,cities[0].plot(),cities[1].plot()));
 int originalSearches=routeSearches,originalQueries=routeQueries;
 routeSearches=routeQueries=0;
 for(int i=0;i<10000;++i)assert(!ConnectionRequests::needed(0,cities[0].plot(),cities[1].plot()));
 assert(originalSearches==10000&&routeSearches==0&&routeQueries<originalQueries);
 printf("PASS %u complete original/current worker decisions, %u ordered requests and %u queued mission legs identical; cold/warm/cross-turn and rebuilt road/owner/parent snapshots, fallback routes, enemies, reservations, incapable builders, activation failures and native movement publications\n",decisions,requests,orders);
 printf("PASS repeated completed-job validation: native road searches %d -> %d, best-route queries %d -> %d (fixture work counts, not game timings)\n",originalSearches,routeSearches,originalQueries,routeQueries);
}
'''
compile_and_run(prefix+'\n#include "RoadConnectivity.h"\n#include "ReadOnlyRouteConnectivity.h"\n#include "NativeRoutePolicy.h"\n'
                +strip((ROOT/'Sources/RoadConnectivity.cpp').read_text())+old_header+old_graph+old_board
                +current_board+old_worker+current_worker+setup+body,
                'shared_road_worker_decisions')
