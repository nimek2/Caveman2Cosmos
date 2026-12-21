"""Replay the original broker selection differential for candidate indexing."""
from pathlib import Path
import os
import subprocess
repo=Path(__file__).resolve().parents[1]
out=repo/'Build/ContractCandidateRegression';out.mkdir(parents=True,exist_ok=True)
prefix = r'''
#include <vector>
#include <string>
#include <algorithm>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#define MAX_INT INT_MAX
#define PATH_OPP_ELEMENT(x)
#define PROFILE_FUNC()
#define AI_PERF_SCOPE(x)
#define AI_PERF_COUNT(x,y) if(strcmp(#x,"CONTRACT_CANDIDATES")==0)candidateChecks+=(y);
#define MOVE_SAFE_TERRITORY 1
#define MOVE_AVOID_ENEMY_UNITS 2
#define LOW_PRIORITY_ESCORT_PRIORITY 100
#define NO_UNITAI -1
#define NO_MISSIONAI -1
#define WORKER_UNITCAPABILITIES 4
#define HEALER_UNITCAPABILITIES 8
#define DEFENSIVE_UNITCAPABILITIES 1
#define OFFENSIVE_UNITCAPABILITIES 2
typedef int UnitAITypes;
typedef int MissionAITypes;
struct CvUnitSelectionCriteria {};
struct CvPlot { int id; };
static CvPlot plots[128];
static int pathCalls;static int candidateChecks;
static std::vector<std::pair<int,int> > checkedPaths;
struct CvString : std::string {
 static CvString format(const char*,...) {return CvString();}
};
void OutputDebugString(const char*) {}
void logContractBroker(int,const char*,...) {}
struct CvUnit {
 int id, ai, turns;
 bool eligible, reachable;
 CvPlot* position;
 int AI_getUnitAIType() const {return ai;}
 bool meetsUnitSelectionCriteria(const CvUnitSelectionCriteria*) const {return eligible;}
 CvPlot* plot() const {return position;}
 bool atPlot(const CvPlot* p) const {return position==p;}
 bool generatePath(CvPlot*,int,bool,int* result,int maxTurns) const {
  ++pathCalls; checkedPaths.push_back(std::make_pair(id,maxTurns));
  *result=reachable ? turns : MAX_INT;
  return reachable && turns<=maxTurns;
 }
};
struct FakeMap {CvPlot* plot(int x,int) {return &plots[x];}};
struct FakeGlobals {FakeMap map; FakeMap& getMap() {return map;}} GC;
int applyDistanceScoringFactor(int score,const CvPlot* from,const CvPlot* to,int) {
 return score/(1+abs(from->id-to->id));
}
struct workRequest {
 int iPriority,eUnitFlags,eAIType,iAtX,iAtY,iMaxPath,iUnitId,iWorkRequestId;
 CvUnitSelectionCriteria criteria;
};
struct advertisingUnit {
 int iUnitId,iDefensiveValue,iOffensiveValue,iMinPriority,iContractedWorkRequest;
 int iMatchedToRequestSeqThisPlot,iMatchedToRequestSeqAnyPlot;
 bool bIsWorker,bIsHealer;
};
class CvContractBroker {
public:
 std::vector<advertisingUnit> m_advertisingUnits;
 std::vector<CvUnit> units;
 const wchar_t* m_ownerName;
 CvUnit* findUnit(int id) const {return id>=0 && id<(int)units.size() ? const_cast<CvUnit*>(&units[id]) : NULL;}
 advertisingUnit* before(const workRequest&,bool);
 advertisingUnit* after(const workRequest&,bool,const std::vector<int>&);
};
struct CvSelectionGroup {
 const CvUnit* target;
 CvPlot* position;
 int mission, turns, count, volume;
 bool allMove, reachable;
 const CvUnit* AI_getMissionAIUnit() const {return target;}
 int AI_getMissionAIType() const {return mission;}
 CvPlot* plot() const {return position;}
 bool canAllMove() const {return allMove;}
 int getNumUnits() const {return count;}
 int getNumUnitCargoVolumeTotal() const {return volume;}
 bool generatePath(const CvPlot*,const CvPlot*,int,bool,int* result) const {
  ++pathCalls; *result=reachable ? turns : MAX_INT;
  return reachable;
 }
};
class CvPlayerAI {
public:
 std::vector<CvSelectionGroup*> groupList;
 const std::vector<CvSelectionGroup*>& groups() const {return groupList;}
 int queryBaseline(const CvUnit*,MissionAITypes*,int,const CvSelectionGroup*,int,bool) const;
 int queryOptimized(const CvUnit*,MissionAITypes*,int,const CvSelectionGroup*,int,bool) const;
};
#define foreach_(decl,range) \
 for(size_t index=0;index<(range).size();++index) \
 for(bool once=true;once;) \
 for(decl=(range)[index];once;once=false)

#include "ContractCandidateIndex.h"
'''
def extract(source,name):
 start=source.index('advertisingUnit* CvContractBroker::findBestUnit(')
 end=source.index('CvUnit* CvContractBroker::findUnit(',start)
 return source[start:end].replace('findBestUnit(',name+'(')
old=subprocess.check_output(['git','show','08eac6788:Sources/CvContractBroker.cpp'],cwd=repo).decode('latin1')
# Later releases also changed path ranking and eligibility. The current
# dispatch buckets are covered by ActiveContractDispatchRegression.py.
new=subprocess.check_output(['git','show','8e0ce9049:Sources/CvContractBroker.cpp'],cwd=repo).decode('latin1')
body=prefix+extract(old,'before')+extract(new,'after')
body+=r'''
#include <cassert>
int main(){
 srand(779);for(int i=0;i<128;++i)plots[i].id=i;
 long oldCandidates=0,newCandidates=0;
 for(int trial=0;trial<12000;++trial){
  CvContractBroker broker;broker.units.resize(64);
  for(int i=0;i<64;++i){
   CvUnit& u=broker.units[i];u.id=i;u.ai=rand()%4;u.turns=rand()%16;
   u.eligible=rand()%5!=0;u.reachable=rand()%4!=0;u.position=&plots[rand()%128];
   advertisingUnit a;a.iUnitId=rand()%17==0?-1:i;
   a.iDefensiveValue=rand()%70;a.iOffensiveValue=rand()%70;a.iMinPriority=rand()%180;
   a.iContractedWorkRequest=rand()%5==0?1:-1;
   a.iMatchedToRequestSeqThisPlot=rand()%3==0?rand()%20:20;
   a.iMatchedToRequestSeqAnyPlot=rand()%3==0?rand()%20:20;
   a.bIsWorker=rand()%2!=0;a.bIsHealer=rand()%2!=0;broker.m_advertisingUnits.push_back(a);
  }
  const bool samePlot=rand()%2!=0;std::vector<int> candidates;
  selectContractCandidates(broker.m_advertisingUnits,samePlot,20,candidates);
  for(int request=0;request<12;++request){
   workRequest r;r.iPriority=250-request*20;r.eUnitFlags=rand()%16;r.eAIType=rand()%5-1;
   r.iAtX=rand()%128;r.iAtY=0;r.iMaxPath=rand()%18;
   r.iUnitId=rand()%3==0?rand()%64:-1;r.iWorkRequestId=1+rand()%20;
   candidateChecks=0;pathCalls=0;checkedPaths.clear();
   advertisingUnit* a=broker.before(r,samePlot);oldCandidates+=candidateChecks;
   const std::vector<std::pair<int,int> > original=checkedPaths;
   candidateChecks=0;pathCalls=0;checkedPaths.clear();
   advertisingUnit* b=broker.after(r,samePlot,candidates);newCandidates+=candidateChecks;
   assert(a==b && original==checkedPaths);
   // Partial requests and assignments must be respected without rebuilding.
   if(b && rand()%2)b->iContractedWorkRequest=1;
  }
 }
 assert(newCandidates<oldCandidates);
 printf("PASS: 144000 actual selection cases, identical paths; candidates %ld -> %ld\n",oldCandidates,newCandidates);
}
'''
(out/'test.cpp').write_text(body)
sdk=next(p/'Build/deps/Microsoft Visual C++ Toolkit 2003' for p in (repo,*repo.parents) if (p/'Build/deps/Microsoft Visual C++ Toolkit 2003/bin/cl.exe').exists())
env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env['PATH']
subprocess.run([str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/I'+str(sdk/'include'),'/I'+str(repo/'Sources'),'/Fetest.exe','/Fotest.obj','test.cpp','/link','/LIBPATH:'+str(sdk/'lib')],cwd=out,env=env,check=True)
subprocess.run([str(out/'test.exe')],cwd=out,env=env,check=True)
