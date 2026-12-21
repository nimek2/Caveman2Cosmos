"""Differential native path decisions across availability and physical changes."""
from NativeRegression import ROOT,compile_and_run,function

source=(ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
dispatch=function(source,'void CvContractBroker::postProcessUnitsLookingForWork()')
matching=function(source,'bool CvContractBroker::makeContract(')
assert dispatch.index('ReadOnlyPathFailurePhase phase(')<dispatch.index('for (int iI')
assert dispatch.index('processContracts();')<dispatch.index('phase.completeCall();')
assert matching.count('return true;')==1
assert matching.index('beforeOrders();')<matching.index('return true;')
assert 'phasePaths ? *phasePaths : failedPaths' in matching

compile_and_run(r'''
#include "ReadOnlyPathFailurePhase.h"
#include <cassert>
#include <cstdio>
#include <climits>
struct Plot{int x,y;int getX()const{return x;}int getY()const{return y;}};
struct Group{int id;int getID()const{return id;}};
struct Unit{int id,team,x,y;Group*group;mutable long calls,publications;int distances[16];
 int getID()const{return id;}int getTeam()const{return team;}int getX()const{return x;}int getY()const{return y;}Group*getGroup()const{return group;}
 bool generatePath(const Plot*p,int,bool,int*turns,int limit)const{++calls;bool found=distances[p->x]>=0&&(limit<0||distances[p->x]<=limit);if(turns)*turns=found?distances[p->x]:INT_MAX;if(found)++publications;return found;}};
unsigned seed=74183;int rnd(int n){seed=seed*1664525+1013904223;return(seed>>8)%n;}
int main(){long before=0,after=0,checks=0;
 for(int world=0;world<400;++world){Group groups[12];Unit reference[12],optimized[12];Plot plots[16];
  for(int t=0;t<16;++t){plots[t].x=t;plots[t].y=0;}
  for(int i=0;i<12;++i){groups[i].id=i;reference[i].id=i;reference[i].team=0;reference[i].x=i;reference[i].y=0;reference[i].group=&groups[i];reference[i].calls=reference[i].publications=0;for(int t=0;t<16;++t)reference[i].distances[t]=-1;optimized[i]=reference[i];}
  ReadOnlyPathFailurePhase*slot=NULL;
  {ReadOnlyPathFailurePhase batch(slot);
   for(int call=0;call<240;++call){ReadOnlyPathFailures oldCall,newFallback;
    ReadOnlyPathFailures*pooled=slot->paths();int winnerA=-1,winnerB=-1;
    // New work/advertisers/reservations change without changing physical paths.
    for(int attempt=0;attempt<18;++attempt){int u=rnd(12),target=rnd(16),flags=rnd(3),limit=rnd(4)==0?-1:rnd(12);int a=0,b=0;
     bool ar=oldCall.path(&reference[u],&plots[target],flags,&a,limit);
     bool br=(pooled?pooled:&newFallback)->path(&optimized[u],&plots[target],flags,&b,limit);
     assert(ar==br&&a==b);++checks;if(ar){winnerA=winnerB=u;break;}
    }
    assert(winnerA==winnerB);
    if(winnerA>=0){
     // Invalidate BEFORE an order, even if it later fails or calls another broker.
     batch.beforeOrders();assert(!slot->paths());
     int changed=rnd(12),target=rnd(16);reference[changed].distances[target]=optimized[changed].distances[target]=rnd(8);
     reference[changed].x=optimized[changed].x=rnd(30);
    }
    if(call%29==0){
     // A successful assignment can initiate a re-entrant callback and then fail.
     batch.beforeOrders();
     {ReadOnlyPathFailurePhase nested(slot);int u=rnd(12),t=rnd(16);int a,b;
      reference[u].distances[t]=optimized[u].distances[t]=3;
      ReadOnlyPathFailures direct;assert(direct.path(&reference[u],&plots[t],0,&a,10)==nested.paths()->path(&optimized[u],&plots[t],0,&b,10)&&a==b);
      nested.beforeOrders();reference[u].distances[t]=optimized[u].distances[t]=-1;
     }
     assert(!batch.paths());
    }
    batch.completeCall();assert(slot==&batch&&batch.paths());
   }
  }assert(slot==NULL);
  for(int i=0;i<12;++i){assert(reference[i].publications==optimized[i].publications);before+=reference[i].calls;after+=optimized[i].calls;}
 }
 assert(after<before);
 // Successful queries always publish their actual path. Failed phase state
 // never survives a physical-operation barrier or the dispatch stack frame.
 Group g={1};Unit u;u.id=u.team=u.x=u.y=0;u.group=&g;u.calls=u.publications=0;for(int i=0;i<16;++i)u.distances[i]=-1;Plot p={1,0};int t;
 ReadOnlyPathFailurePhase*slot=NULL;
 {ReadOnlyPathFailurePhase outer(slot);assert(!outer.paths()->path(&u,&p,0,&t,10));long calls=u.calls;assert(!outer.paths()->path(&u,&p,0,&t,4)&&u.calls==calls);
  outer.beforeOrders();u.distances[1]=2;
  {ReadOnlyPathFailurePhase nested(slot);assert(nested.paths()->path(&u,&p,0,&t,10));nested.beforeOrders();u.distances[1]=-1;}
  assert(!outer.paths());outer.completeCall();assert(!outer.paths()->path(&u,&p,0,&t,10)&&u.calls==calls+2);
 }assert(!slot);u.distances[1]=1;{ReadOnlyPathFailurePhase fresh(slot);assert(fresh.paths()->path(&u,&p,0,&t,10));assert(fresh.paths()->path(&u,&p,0,&t,10));}
 printf("PASS %ld native differential decisions, winners/turn counts/successful path publication; requests/new advertisers, negative bounds, movement, re-entrant orders and failed execution. Path calls %ld -> %ld; no cache survives dispatch.\n",checks,before,after);
}
''','readonly_assignment_phase')
