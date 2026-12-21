"""Replay the original empty stationary matching differential."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

# Keep both sides of the isolated optimization. The current broker has since
# changed its selector and is covered by ActiveContractDispatchRegression.py.
old = subprocess.check_output(['git','show','52dd64de8^:Sources/CvContractBroker.cpp'],cwd=ROOT).decode('latin1')
new = subprocess.check_output(['git','show','52dd64de8:Sources/CvContractBroker.cpp'],cwd=ROOT).decode('latin1')
fixture = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define FAssert(x)
void logContractBroker(int,const char*,...){}
struct CvUnit;
struct Group {CvUnit*head;mutable int roleReads;CvUnit*getHeadUnit()const{return head;}int getHeadUnitAI()const{++roleReads;return 0;}};
struct CvUnit {int id,strength;bool alive;Group group;int getID()const{return id;}Group*getGroup()const{return const_cast<Group*>(&group);}int AI_genericUnitValueTimes100(int)const{return strength;}};
struct workRequest {int iUnitId,iWorkRequestId,iAtX,iAtY,iPriority,iRequiredStrengthTimes100,eUnitFlags;bool bFulfilled;};
struct advertisingUnit {int iUnitId,iContractedWorkRequest,iMatchedToRequestSeqThisPlot,iMatchedToRequestSeqAnyPlot;};
struct CvContractBroker {
 std::vector<workRequest>m_workRequests;std::vector<advertisingUnit>m_advertisingUnits;std::vector<CvUnit>units;
 int m_iNextWorkRequestId,m_iEmployedUnits,findCalls;const char*m_ownerName;
 CvUnit*findUnit(int id)const{return id>=0&&id<(int)units.size()&&units[id].alive?const_cast<CvUnit*>(&units[id]):NULL;}
 const workRequest*findWorkRequest(int id)const;
 int unitCapabilities2UnitValueFlags(int f)const{return f;}
 int lowerPartiallyFulfilledRequestPriority(int,int,int)const;
 advertisingUnit*findBestUnit(const workRequest&r,bool same,const std::vector<int>&candidates){
  ++findCalls;
  // Controlled selection payload; actual makeContract and candidate indexing
  // are compared. Empty unit-target queries retain observable role reads.
  if(r.iUnitId!=-1&&findUnit(r.iUnitId))findUnit(r.iUnitId)->getGroup()->getHeadUnitAI();
  for(size_t c=0;c<candidates.size();++c){advertisingUnit&u=m_advertisingUnits[candidates[c]];
   if(u.iContractedWorkRequest==-1&&(same?u.iMatchedToRequestSeqThisPlot:u.iMatchedToRequestSeqAnyPlot)<r.iWorkRequestId&&findUnit(u.iUnitId))return &u;
  }
  return NULL;
 }
 bool before(CvUnit*,int&,int&,CvUnit*&,bool);bool after(CvUnit*,int&,int&,CvUnit*&,bool);
};
#include "ContractCandidateIndex.h"
'''
for sig in ['const workRequest* CvContractBroker::findWorkRequest(',
            'int\tCvContractBroker::lowerPartiallyFulfilledRequestPriority(']:
    fixture += function(new,sig)+'\n'
for source,label in [(old,'before'),(new,'after')]:
    fixture += function(source,'bool CvContractBroker::makeContract(').replace('::makeContract','::'+label)+'\n'
fixture += r'''
unsigned seed=8117;unsigned rnd(unsigned n){seed=1664525*seed+1013904223;return(seed>>8)%n;}
int main(){long oldFind=0,newFind=0,emptyCases=0,roleReads=0;
 for(int run=0;run<24000;++run){
  CvContractBroker a;a.m_ownerName="";a.findCalls=0;a.m_iNextWorkRequestId=40;a.m_iEmployedUnits=0;a.units.resize(12);
  for(int i=0;i<12;++i){CvUnit&u=a.units[i];u.id=i;u.strength=1+rnd(500);u.alive=rnd(7)!=0;u.group.roleReads=0;u.group.head=&u;
   advertisingUnit v;v.iUnitId=i;v.iContractedWorkRequest=rnd(4)==0?1:-1;v.iMatchedToRequestSeqThisPlot=v.iMatchedToRequestSeqAnyPlot=(run%3==0?40:(int)rnd(42));a.m_advertisingUnits.push_back(v);}
  for(int i=0;i<40;++i){workRequest r;r.iUnitId=rnd(3)?-1:(int)rnd(15);r.iWorkRequestId=i+1;r.iAtX=i;r.iAtY=3;r.iPriority=100;r.iRequiredStrengthTimes100=rnd(3)?(int)rnd(900):-1;r.eUnitFlags=1;r.bFulfilled=rnd(8)==0;a.m_workRequests.push_back(r);}
  CvContractBroker b=a;for(int i=0;i<12;++i){b.units[i].group.head=&b.units[i];if(run%11==0)a.units[i].group.head=b.units[i].group.head=NULL;}
  bool same=rnd(2)!=0;int ax=-1,ay=-1,bx=-1,by=-1;CvUnit*aj=NULL,*bj=NULL;
  bool ar=a.before(&a.units[run%12],ax,ay,aj,same),br=b.after(&b.units[run%12],bx,by,bj,same);
  assert(ar==br&&ax==bx&&ay==by&&(aj?aj->id:-1)==(bj?bj->id:-1));oldFind+=a.findCalls;newFind+=b.findCalls;
  for(size_t i=0;i<a.m_workRequests.size();++i){const workRequest&x=a.m_workRequests[i];const workRequest&y=b.m_workRequests[i];assert(x.bFulfilled==y.bFulfilled&&x.iPriority==y.iPriority&&x.iRequiredStrengthTimes100==y.iRequiredStrengthTimes100);}
  for(size_t i=0;i<a.m_advertisingUnits.size();++i){const advertisingUnit&x=a.m_advertisingUnits[i];const advertisingUnit&y=b.m_advertisingUnits[i];assert(x.iContractedWorkRequest==y.iContractedWorkRequest&&x.iMatchedToRequestSeqThisPlot==y.iMatchedToRequestSeqThisPlot&&x.iMatchedToRequestSeqAnyPlot==y.iMatchedToRequestSeqAnyPlot);}
  for(int i=0;i<12;++i){assert(a.units[i].group.roleReads==b.units[i].group.roleReads);roleReads+=b.units[i].group.roleReads;}
  if(run%3==0)++emptyCases;
 }
 assert(newFind<oldFind&&roleReads>0);
 printf("PASS 24000 actual dispatches: priority/partial assignments, prior work retrieval, seq stamps, dead/invalid/changed heads, empty candidates and unit-target role effects; selection calls %ld -> %ld; explicit empty worlds %ld; preserved role reads %ld\n",oldFind,newFind,emptyCases,roleReads);
}
'''
# Production selector is unchanged: this optimization only skips a known
# empty, stationary call, never criteria/RNG or a candidate's real path query.
assert function(old,'advertisingUnit* CvContractBroker::findBestUnit(')==function(new,'advertisingUnit* CvContractBroker::findBestUnit(')
compile_and_run(fixture,'empty_contract_matching')
