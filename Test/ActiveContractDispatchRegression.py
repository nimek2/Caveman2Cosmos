"""Compare the current and previous production broker dispatch passes."""
import subprocess
from NativeRegression import ROOT, compile_and_run, function

old = subprocess.check_output(['git', 'show', 'fc7faf157:Sources/CvContractBroker.cpp'], cwd=ROOT).decode('latin1')
new = (ROOT / 'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
fixture = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <map>
#include <set>
#include <vector>
#include <boost155/dynamic_bitset.hpp>
#include "ContractCandidateIndex.h"
#include "ContractTravel.h"
#define MAX_INT INT_MAX
#define HIGH_PRIORITY_ESCORT_PRIORITY 400
#define PROFILE_FUNC()
#define FAssert(x)
#define foreach_(decl,seq) for(size_t n=0;n<(seq).size();++n) for(bool once=true;once;once=false) for(decl=(seq)[n];once;once=false)
void logContractBroker(int,const char*,...){}
namespace DefenseDemandPerf {enum{CANCELLED,ASSIGNED,EPOCH_SKIPS};void count(int){}}
struct ReadOnlyPathFailures{};
struct Phase {ReadOnlyPathFailures* paths(){return NULL;}void beforeOrders(){}};
struct CvUnit;
struct Group {CvUnit* head;CvUnit* getHeadUnit()const{return head;}};
struct CvUnit {
 int id,strength;bool alive,transport;Group group;
 int getID()const{return id;}const Group* getGroup()const{return &group;}
 int AI_genericUnitValueTimes100(int)const{return strength;}
};
struct workRequest{
 int iUnitId,iWorkRequestId,iAtX,iAtY,iPriority,iRequiredStrengthTimes100,eUnitFlags,iDefenseCount,iDefenseAttemptEpoch,iMaxPath;
 bool bFulfilled,bDefenseDemand;
};
struct advertisingUnit {int iUnitId,iContractedWorkRequest,iMatchedToRequestSeqThisPlot,iMatchedToRequestSeqAnyPlot;};
struct Map {int plot(int x,int){return x;}};
struct Globals {Map map;Map& getMap(){return map;}} GC;
struct CvContractBroker {
 std::vector<workRequest> m_workRequests;
 std::vector<advertisingUnit> m_advertisingUnits;
 std::vector<CvUnit> units;
 std::vector<int> oldIndices[4], m_defenseCandidates;
 boost155::dynamic_bitset<> m_dispatchRequestIndices[4];
 std::set<int> m_pendingDefenders;
 std::map<int,std::pair<int,int> > m_defenseReservations;
 bool m_dispatchRequestIndicesValid,oldValid,m_defenseCandidatesReady;
 int m_iNextWorkRequestId,m_defenseAvailabilityEpoch;const wchar_t* m_ownerName;
 Phase* m_pathFailurePhase;
 long visits;mutable long lookups;
 CvContractBroker():m_dispatchRequestIndicesValid(false),oldValid(false),m_iNextWorkRequestId(0),
  m_defenseAvailabilityEpoch(1),m_ownerName(L""),m_pathFailurePhase(NULL),visits(0),lookups(0){}
 void beginContractSearchTurn(){}
 void refreshDefenderRequests(){}
 bool defenseNeedsDefender(int x)const{return x%7!=0;}
 bool isTransportCommitted(const CvUnit* u)const{return u->transport;}
 CvUnit* findUnit(int id)const{
  if(id<0)return NULL;
  ++lookups;
  return id<(int)units.size()&&units[id].alive?const_cast<CvUnit*>(&units[id]):NULL;
 }
 int unitCapabilities2UnitValueFlags(int f)const{return f;}
 int lowerPartiallyFulfilledRequestPriority(int priority,int,int)const{return priority-1;}
 const workRequest* findWorkRequest(int id)const;
 advertisingUnit* findBestUnit(const workRequest& r,bool same,const std::vector<int>& c,ReadOnlyPathFailures&,bool) {
  for(size_t i=0;i<c.size();++i){
   advertisingUnit& u=m_advertisingUnits[c[i]];
   if(u.iContractedWorkRequest<0&&u.iUnitId!=r.iUnitId&&units[u.iUnitId].alive&&!units[u.iUnitId].transport
      &&(same?u.iMatchedToRequestSeqThisPlot:u.iMatchedToRequestSeqAnyPlot)<r.iWorkRequestId)return &u;
  }
  return NULL;
 }
 const std::vector<int>& beforeIndices(bool,bool);
 const boost155::dynamic_bitset<>& dispatchRequestIndices(bool,bool);
 void updateDispatchRequestIndex(int,bool);
 void setWorkRequestFulfilled(int,bool);
 void cancelDefenseAssignment(int);
 bool before(CvUnit*,int&,int&,CvUnit*&,bool,bool*,int*);
 bool after(CvUnit*,int&,int&,CvUnit*&,bool,bool*,int*);
};
'''
fixture += function(old, 'const std::vector<int>& CvContractBroker::dispatchRequestIndices(').replace(
    '::dispatchRequestIndices(', '::beforeIndices(').replace('m_dispatchRequestIndicesValid', 'oldValid').replace('m_dispatchRequestIndices', 'oldIndices') + '\n'
fixture += function(old, 'bool CvContractBroker::makeContract(').replace('::makeContract(', '::before(').replace(
    ' = dispatchRequestIndices(', ' = beforeIndices(').replace('foreach_(const int iI, requests)\n\t{', 'foreach_(const int iI, requests)\n\t{\n++visits;') + '\n'
fixture += function(new, 'bool CvContractBroker::makeContract(').replace('::makeContract(', '::after(').replace(
    'const int iI = (int)index;', 'const int iI = (int)index; ++visits;') + '\n'
for signature in ('void CvContractBroker::updateDispatchRequestIndex(', 'void CvContractBroker::setWorkRequestFulfilled(',
                  'const boost155::dynamic_bitset<>& CvContractBroker::dispatchRequestIndices(', 'const workRequest* CvContractBroker::findWorkRequest('):
    fixture += function(new, signature) + '\n'
fixture += function((ROOT / 'Sources/DefenseNeedCache.inl').read_text(), 'void CvContractBroker::cancelDefenseAssignment(') + '\n'
fixture += r'''
static unsigned seed=3847;
static int random(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
void compare(const CvContractBroker& a,const CvContractBroker& b){
 assert(a.m_defenseReservations==b.m_defenseReservations&&a.m_pendingDefenders==b.m_pendingDefenders);
 for(size_t i=0;i<a.m_workRequests.size();++i){
  const workRequest& x=a.m_workRequests[i];const workRequest& y=b.m_workRequests[i];
  assert(x.bFulfilled==y.bFulfilled&&x.iPriority==y.iPriority&&x.iRequiredStrengthTimes100==y.iRequiredStrengthTimes100
   &&x.iDefenseCount==y.iDefenseCount&&x.iDefenseAttemptEpoch==y.iDefenseAttemptEpoch&&x.iMaxPath==y.iMaxPath);
 }
 for(size_t i=0;i<a.m_advertisingUnits.size();++i){
  const advertisingUnit& x=a.m_advertisingUnits[i];const advertisingUnit& y=b.m_advertisingUnits[i];
  assert(x.iContractedWorkRequest==y.iContractedWorkRequest&&x.iMatchedToRequestSeqThisPlot==y.iMatchedToRequestSeqThisPlot
   &&x.iMatchedToRequestSeqAnyPlot==y.iMatchedToRequestSeqAnyPlot);
 }
}
int main(){
 long visitsBefore=0,visitsAfter=0,lookupsBefore=0,lookupsAfter=0,reopened=0,decisions=0;
 for(int round=0;round<3000;++round){
  CvContractBroker a;a.units.resize(12);
  for(int i=0;i<12;++i){
   CvUnit& unit=a.units[i];unit.id=i;unit.alive=random(9)!=0;unit.transport=random(6)==0;
   unit.strength=50+random(250);unit.group.head=random(8)!=0?&unit:NULL;
   const advertisingUnit ad={i,-1,-1,-1};a.m_advertisingUnits.push_back(ad);
  }
  for(int i=0;i<64;++i){
   const workRequest r={random(2)==0?-1:random(15),++a.m_iNextWorkRequestId,i,3,100,
    random(2)==0?-1:50+random(500),1,random(3),random(6)==0?1:-1,10,
    random(8)<round%8,random(4)==0};
   a.m_workRequests.push_back(r);
  }
  CvContractBroker b=a;
  for(int i=0;i<12;++i)if(a.units[i].group.head)b.units[i].group.head=&b.units[i];
  for(int pass=0;pass<8;++pass){
   if(pass==4){
    // Simulate a priority insertion after the indices have already been used.
    workRequest r={-1,++a.m_iNextWorkRequestId,81,3,900,-1,1,0,-1,8,false,false};
    b.m_iNextWorkRequestId=a.m_iNextWorkRequestId;
    a.m_workRequests.insert(a.m_workRequests.begin(),r);a.oldValid=false;
    b.m_workRequests.insert(b.m_workRequests.begin(),r);b.m_dispatchRequestIndicesValid=false;
   }
   bool same=random(2)!=0,da=false,db=false;int ax=-1,bx=-1,ay=-1,by=-1,ma=-1,mb=-1;
   int unit=random(12);CvUnit *ja=NULL,*jb=NULL;
   bool x=a.before(&a.units[unit],ax,ay,ja,same,&da,&ma),y=b.after(&b.units[unit],bx,by,jb,same,&db,&mb);
   assert(x==y&&ax==bx&&ay==by&&da==db&&ma==mb&&(ja?ja->id:-1)==(jb?jb->id:-1));++decisions;
   compare(a,b);
   if(!a.m_defenseReservations.empty()){
    const int defender=a.m_defenseReservations.begin()->first;
    const std::pair<int,int> item=a.m_defenseReservations.begin()->second;
    for(size_t i=0;i<a.m_workRequests.size();++i)if(a.m_workRequests[i].iWorkRequestId==item.first){
      workRequest& r=a.m_workRequests[i];reopened+=r.bFulfilled;r.bFulfilled=false;r.iDefenseAttemptEpoch=-1;
      if(item.second<0)++r.iDefenseCount;else r.iRequiredStrengthTimes100+=item.second;
      break;
    }
    a.m_pendingDefenders.erase(defender);a.m_defenseReservations.erase(defender);b.cancelDefenseAssignment(defender);
    compare(a,b);
   }
  }
  visitsBefore+=a.visits;visitsAfter+=b.visits;lookupsBefore+=a.lookups;lookupsAfter+=b.lookups;
 }
 assert(reopened>0&&visitsAfter<visitsBefore&&lookupsAfter<lookupsBefore);
 printf("PASS %ld dispatches, %ld closed defense orders reopened; visits %ld -> %ld, unit lookups %ld -> %ld\n",
  decisions,reopened,visitsBefore,visitsAfter,lookupsBefore,lookupsAfter);
}
'''
compile_and_run(fixture, 'active_contract_broker')
