"""Actual remote pickup scoring blocks: exact winner and fewer path searches."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','82b36d98b:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
code=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <algorithm>
#include <climits>
#include "TransportPickupPathLimit.h"
enum{UNITAI_ASSAULT_SEA,UNITAI_SETTLER_SEA,AREAAI_ASSAULT,AREAAI_ASSAULT_ASSIST,AREAAI_DEFENSIVE};
int dangerCalls=0;
struct CvPlot{int id;int getX()const{return id;}int getY()const{return 0;}};
CvPlot plots[100];
struct Area{int kind;int getAreaAIType(int)const{return kind;}};
struct CvCity{int id,turns,waypoint,value;bool reachable,danger,exposed;Area a;
 CvPlot* plot(){return &plots[id];}Area* area(){return &a;}bool AI_isDanger(){++dangerCalls;return danger;}};
struct Base{int role,origin,paths,last,chosen;CvCity*current;
 int AI_getUnitAIType(){return role;}int getTeam(){return 0;}bool atPlot(const CvPlot*p){return p->id==origin;}
 bool generatePath(const CvPlot*,int,bool,int*turns,int max){++paths;*turns=current->turns;last=current->waypoint;return current->reachable&&*turns<=max;}
 CvPlot*getPathEndTurnPlot(){return &plots[last];}bool exposedToDanger(const CvPlot*,int){return current->exposed;}
};
struct Before:Base{void consider(CvCity*,int,int&,CvPlot*&,CvPlot*&,CvPlot*&);};
struct CvUnitAI:Base{void consider(CvCity*,int,int&,CvPlot*&,CvPlot*&,CvPlot*&);};
'''
for s,klass in [(old,'Before'),(new,'CvUnitAI')]:
 body=function(function(s,'bool CvUnitAI::AI_pickup('),'if (bCheck)')
 code+='void '+klass+'::consider(CvCity* pLoopCity,int iMaxPath,int& iBestValue,CvPlot*&pBestPlot,CvPlot*&pBestPickupPlot,CvPlot*&endTurnPlot){current=pLoopCity;int iValue=pLoopCity->value;int iPathTurns;bool bCheck=true;'+body+'}\n'
code+=r'''
unsigned seed=2581;int rnd(int n){seed=1664525*seed+1013904223;return(seed>>1)%n;}
int main(){long before=0,after=0,bd=0,ad=0;int winners=0;
 for(int i=0;i<100;++i)plots[i].id=i;
 for(int t=0;t<24000;++t){Before a;CvUnitAI b;a.role=b.role=rnd(2);a.origin=b.origin=rnd(100);a.paths=b.paths=0;
  int av=0,bv=0;CvPlot*ap=0,*at=0,*ae=0,*bp=0,*bt=0,*be=0;
  const int max=rnd(4)==0?INT_MAX:rnd(15);
  for(int c=0;c<60;++c){CvCity city;city.id=rnd(100);city.turns=rnd(300);if(rnd(3)==0)city.turns=rnd(6);
   city.waypoint=rnd(3)==0?city.id:rnd(100);city.value=1+rnd(20000);city.reachable=rnd(6)!=0;city.danger=rnd(5)==0;city.exposed=rnd(4)==0;city.a.kind=AREAAI_ASSAULT+rnd(3);
   dangerCalls=0;a.consider(&city,max,av,ap,at,ae);bd+=dangerCalls;
   dangerCalls=0;b.consider(&city,max,bv,bp,bt,be);ad+=dangerCalls;
   assert(av==bv&&ap==bp&&at==bt);if(ap)++winners;
  }
  before+=a.paths;after+=b.paths;
 }
 // Exhaustive integer threshold, zero-turn arrivals, ties and max-path caps.
 for(int raw=1;raw<300;raw+=3)for(int best=1;best<1000;best+=7){int limit=transportPickupPathLimit(raw,best,INT_MAX);
  for(int turn=0;turn<500;++turn)assert((raw*1000/(turn+3)>best)==(turn<=limit));
  assert(transportPickupPathLimit(raw,best,4)==std::min(4,limit));
 }
 assert(transportPickupPathLimit(INT_MAX,300,7)==7);assert(transportPickupPathLimit(100,INT_MAX,7)==-1);
 assert(after<before&&ad<bd&&winners>0);
 printf("PASS 24000 actual 60-port pickup sequences, zero turns, area multipliers, exposure, unreachable destinations and exact ties. Path calls %ld -> %ld; danger calls %ld -> %ld. No persistent cache.\n",before,after,bd,ad);
}
'''
compile_and_run(code,'transport_pickup_bound')
