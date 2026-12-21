"""Production memo + full production broker selectors in a frozen assignment phase."""
import ast,subprocess,os
from NativeRegression import ROOT,function,compile_and_run
s=(ROOT/'Test/DefenderGeographyRegression.py').read_text();s=s[:s.index('policy=')]
# Its old invariance assertions concern a different historical commit. Here we
# compare the complete immediately preceding broker with the current broker.
t=ast.parse(s)
def unrelated_guard(n):
    return isinstance(n,ast.For) and ((isinstance(n.target,ast.Name) and n.target.id=="signature") or (isinstance(n.target,ast.Tuple) and [x.id for x in n.target.elts if isinstance(x,ast.Name)]==["signature","decl"]))
t.body=[n for n in t.body if not isinstance(n,ast.Assert) and not unrelated_guard(n)]
ns={};exec(compile(t,'DefenderGeographyRegression.py','exec'),ns)
prefix=ns['prefix'];adapter=ns['adapter']
prefix=prefix.replace('struct CvSelectionGroup{int getHeadUnitAI()const{return 0;}};','struct CvSelectionGroup{int getID()const{return 0;}int getHeadUnitAI()const{return 0;}};')
# The shared selector prelude already supplies unit IDs, team and coordinates.
prefix=prefix.replace('advertisingUnit* after(const workRequest&,bool,const std::vector<int>&);','advertisingUnit* after(const workRequest&,bool,const std::vector<int>&,ReadOnlyPathFailures&);')
prefix=prefix.replace('advertisingUnit* after(', 'advertisingUnit* previous(const workRequest&,bool,const std::vector<int>&,ReadOnlyPathFailures&);\n advertisingUnit* after(')
prefix=prefix.replace('class CvContractBroker {','class ReadOnlyPathFailures;\nclass CvContractBroker {')
prefix=prefix.replace('bool generatePath(CvPlot*,int,bool,int* result,int maxTurns) const {','bool generatePath(const CvPlot*,int,bool,int* result,int maxTurns) const {')
# Support/defense policies are covered by their integration suites. Here all
# requests remain ordinary, city-less requests and the geometry preflight is
# optimistic; the real adapter is tested by ReadOnlyUnitPathFilterRegression.
prefix=prefix.replace('struct workRequest {','struct workRequest {bool bDefenseDemand;workRequest():bDefenseDemand(false){}')
prefix=prefix.replace('struct CvCity {int id,owner;', 'struct CvCity {bool AI_isDanger()const{return false;}int id,owner;')
prefix=prefix.replace('class CvContractBroker {','class CvContractBroker {\n advertisingUnit*findDemandDefender(const workRequest&,bool,ReadOnlyPathFailures&){assert(false);return NULL;}')
prefix=prefix.replace('struct CvUnit {', 'struct CvUnit {int getID()const{return id;}int getTeam()const{return 0;}int getX()const{return position->getX();}int getY()const{return position->getY();}')
prefix=prefix.replace(' bool isHuman()const{return false;}',' bool canAirliftAt(const CvPlot*,int,int)const{return false;}\n bool isHuman()const{return false;}')
prefix=prefix.replace('*result=reachable ? turns : MAX_INT;', 'if(result)*result=reachable ? turns : MAX_INT;')
prefix+='''
#include "CitySupportSearch.h"
#include "ReadOnlyPathFailures.h"
#include "ReadOnlyUnitPathFilter.h"
#define HIGH_PRIORITY_ESCORT_PRIORITY 400
namespace UnitTravelConnectivity{bool landUnitCanReach(const CvUnit*,const CvPlot*){return true;}}
namespace ReadOnlyUnitPathFilter{bool couldConnect(const CvUnit*,const CvPlot*,int,ReadOnlyLandReachability&){return true;}}
namespace ContractTravel{bool mayArrive(const CvUnit*,const CvPlot*,int){return true;}}
'''
old=subprocess.check_output(['git','show','6294da822:Sources/CvContractBroker.cpp'],cwd=ROOT).decode('latin1')
previous=subprocess.check_output(['git','show','9061ddcda:Sources/CvContractBroker.cpp'],cwd=ROOT).decode('latin1')
# This fixture compares the legacy unit-keyed memo with identical scoring.
# BrokerRangeRegression exercises the current group-keyed confirmation.
new=subprocess.check_output(['git','show','1f49ad8c7:Sources/CvContractBroker.cpp'],cwd=ROOT).decode('latin1')
policy=(ROOT/'Sources/DefenderProximity.h').read_text().replace('#pragma once','')
body=prefix+policy+'\n'+adapter+'\n#include "ReadOnlyPathFailures.h"\n'
body+=function(old,'advertisingUnit* CvContractBroker::findBestUnit(').replace('::findBestUnit(','::before(')+'\n'
body+=function(previous,'advertisingUnit* CvContractBroker::findBestUnit(').replace('::findBestUnit(','::previous(')+'\n'
body+=function(new,'advertisingUnit* CvContractBroker::findBestUnit(').replace('::findBestUnit(','::after(')+'\n'
body+=r'''
unsigned seed=71381;int rnd(int n){seed=seed*1664525+1013904223;return(seed>>8)%n;}
int main(){long oldPaths=0,previousPaths=0,newPaths=0,hits=0;
 for(int i=0;i<128;++i){plots[i].id=i;plots[i].city=0;plots[i].land=0;plots[i].group=&networks[0];}
 enabled=false; // Compare Performance's unchanged geographical fallback scorer.
 for(int world=0;world<4000;++world){CvContractBroker b;b.m_eOwner=0;b.m_ownerName=L"test";b.units.resize(24);std::vector<int>candidates;ReadOnlyPathFailures memo,oldMemo;
  for(int i=0;i<24;++i){CvUnit&u=b.units[i];u.id=i;u.ai=rnd(3);u.turns=rnd(20);u.eligible=rnd(5)!=0;u.reachable=rnd(4)==0;u.position=&plots[rnd(40)];
   advertisingUnit v;v.iUnitId=i;v.iDefensiveValue=rnd(70);v.iOffensiveValue=rnd(70);v.iMinPriority=rnd(100);v.iContractedWorkRequest=-1;v.iMatchedToRequestSeqAnyPlot=v.iMatchedToRequestSeqThisPlot=-1;v.bIsWorker=v.bIsHealer=false;b.m_advertisingUnits.push_back(v);candidates.push_back(i);}
  for(int n=0;n<32;++n){workRequest r;r.iPriority=150;r.eUnitFlags=1;r.eAIType=-1;r.iAtX=n%4;r.iAtY=0;r.iMaxPath=ContractTravel::limit(false,1+rnd(20));r.iUnitId=-1;r.iWorkRequestId=n+1;
   pathCalls=0;advertisingUnit*a=b.before(r,false,candidates);oldPaths+=pathCalls;
   pathCalls=0;advertisingUnit*prior=b.previous(r,false,candidates,oldMemo);previousPaths+=pathCalls;assert(a==prior);
   pathCalls=0;advertisingUnit*z=b.after(r,false,candidates,memo);newPaths+=pathCalls;assert(a==z);
   // Reservations can change while geometry, groups and moves do not.
   if(z&&rnd(3)==0)z->iContractedWorkRequest=r.iWorkRequestId;
  }
  hits+=memo.hits();assert(memo.size()<=512);
  // A different decision sees newly opened paths; no result survives the phase.
  for(int i=0;i<24;++i)b.units[i].reachable=true;
  ReadOnlyPathFailures fresh;workRequest r;r.iPriority=200;r.eUnitFlags=1;r.eAIType=-1;r.iAtX=1;r.iAtY=0;r.iMaxPath=8;r.iUnitId=-1;r.iWorkRequestId=100;
  assert(b.before(r,false,candidates)==b.after(r,false,candidates,fresh));
 }
 assert(hits>0&&newPaths<previousPaths&&previousPaths<oldPaths);
 printf("PASS 128000 broker selections with the same deadline, identical winners/reservations; path calls %ld uncached, %ld previous, %ld current; memo hits %ld.\n",oldPaths,previousPaths,newPaths,hits);
}
'''
os.environ['INCLUDE']=str(ROOT/'Build/deps/Boost-1.55.0/include')+os.pathsep+os.environ.get('INCLUDE','')
compile_and_run(body,'readonly_contract_failures')
# A standalone makeContract has its own memo; a dispatch may share only its
# read-only failures until the selected work returns for physical execution.
f=function(new,'bool CvContractBroker::makeContract(')
assert f.index('ReadOnlyPathFailures failedPaths;')<f.index('for (int iI')
assert 'findBestUnit(m_workRequests[iI], bThisPlotOnly, candidates, phasePaths ? *phasePaths : failedPaths)'in f
assert 'pushMission'not in f and 'joinGroup'not in f
compile_and_run(r'''
#include "ReadOnlyPathFailures.h"
#include <cassert>
#include <cstdio>
struct Plot{int x,y;int getX()const{return x;}int getY()const{return y;}};
struct Group{int id;int getID()const{return id;}};
struct Guard{int calls;bool operator()(){++calls;return true;}};
struct Unit{int id,team,x,y;Group* group;mutable int calls;bool reachable;
 int getID()const{return id;}int getTeam()const{return team;}int getX()const{return x;}int getY()const{return y;}Group* getGroup()const{return group;}
 bool generatePath(const Plot*,int,bool,int* turns,int max)const{++calls;if(turns)*turns=reachable?1:INT_MAX;return reachable&&max>=1;}};
int main(){Group a={2},b={3};Unit base={1,0,0,0,&a,0,false};Plot target={8,7};
 for(int mode=0;mode<8;++mode){ReadOnlyPathFailures memo;Unit u=base;Plot p=target;int turns=0;
  assert(!memo.path(&u,&p,514,&turns,8)&&u.calls==1);
  assert(!memo.path(&u,&p,514,&turns,4)&&u.calls==1&&turns==INT_MAX);
  assert(!memo.path(&u,&p,514,&turns,9)&&u.calls==2);
  int flags=514;
  switch(mode){case 0:++u.id;break;case 1:u.group=&b;break;case 2:++u.team;break;case 3:++u.x;break;case 4:++u.y;break;case 5:++p.x;break;case 6:++p.y;break;case 7:++flags;}
  assert(!memo.path(&u,&p,flags,&turns,4)&&u.calls==3);
  assert(!memo.path(&u,&p,flags,0,-1)&&u.calls==4);
 }
 ReadOnlyPathFailures memo;Unit u=base;u.reachable=true;int turns;
 assert(memo.path(&u,&target,514,&turns,4)&&memo.path(&u,&target,514,&turns,4)&&u.calls==2&&memo.size()==0);
 u.reachable=false;for(int i=0;i<600;++i){target.x=i;memo.path(&u,&target,514,&turns,4);}assert(memo.size()==512);
 ReadOnlyPathFailures probes;u=base;u.reachable=true;Guard guard={0};
 assert(probes.canReach(&u,&target,514,8,guard)&&probes.canReach(&u,&target,514,8,guard));
 assert(u.calls==1&&guard.calls==1);
 assert(probes.canReach(&u,&target,514,10,guard)&&u.calls==2);
 u.reachable=false;probes.clear();assert(!probes.canReach(&u,&target,514,8,guard)&&u.calls==3);
 assert(!probes.canReach(&u,&target,514,8,guard)&&u.calls==3);
 assert(!probes.canReach(&u,&target,514,7,guard)&&u.calls==3);
 assert(!probes.canReach(&u,&target,515,8,guard)&&u.calls==4);
 puts("PASS all 8 key dimensions, failure-bound monotonicity, negative sentinels, successful path publication and 512-entry cap.");
}
''','readonly_path_keys')
