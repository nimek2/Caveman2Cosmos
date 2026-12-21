"""Compile production contract eligibility/entry blocks, including stale adverts.
Controlled unit/group state; no game run or reconstructed scoring algorithm.
"""
from NativeRegression import ROOT, function, compile_and_run

b = (ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
u = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
policy = function(b, 'bool CvContractBroker::isTransportCommitted(')
looking = function(b, 'void CvContractBroker::lookingForWork(')
matching = function(b, 'advertisingUnit* CvContractBroker::findBestUnit(')
making = function(b, 'bool CvContractBroker::makeContract(')
processing = function(u, 'bool CvUnitAI::processContracts(')
waiting = function(u, 'bool CvUnitAI::AI_isAwaitingContract(')
answer = function(u, 'bool CvUnitAI::AI_isAwaitingAnswer(')
release = function(u, 'void CvUnitAI::AI_releaseContractWait(')
# Execute the actual front doors, stopping at the first unrelated subsystem.
looking = looking[:looking.index('\tadvertisingUnit')]+ '\t++accepted;\n}'
making = making[:making.index('\tm_defenseCandidatesReady = false;')]+ '\t++accepted;return true;\n}'
processing = processing[:processing.index('\tbool bContractAlreadyEstablished')]+ '\t++accepted;return true;\n}'
start = matching.index('\t\t\tconst CvUnit* unitX = findUnit(')
end = matching.index('\n\t\t\tif (propertySupport', start)
candidate = matching[start:end]
assert 'isTransportCommitted(unitX)' in candidate
target_start = matching.index('\tconst CvUnit* balanceTarget = findUnit(')
target_end = matching.index('\n\tconst bool checkBalance', target_start)
target = matching[target_start:target_end].replace('return NULL;', 'return false;')
assert 'isTransportCommitted(pTargetUnit)' in function(b, 'bool CvContractBroker::makeContract(')
assert 'pJoinUnit != NULL && isTransportCommitted(pJoinUnit)' in function(b, 'bool CvContractBroker::makeContract(')

fixture = r'''
#include "ReadOnlyPathFailures.h"
#include <cassert>
#include <cstdio>
#include <climits>
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define AI_PERF_SCOPE(x)
enum {DOMAIN_LAND,DOMAIN_SEA,NO_UNITAI=-1};
enum {NO_MISSIONAI=-1,MISSIONAI_LOAD_SETTLER=1,MISSIONAI_LOAD_ASSAULT,
 MISSIONAI_LOAD_SPECIAL,MISSIONAI_GUARD_CITY,MISSIONAI_CONTRACT};
enum {CONTRACTUAL_STATE_NONE,CONTRACTUAL_STATE_AWAITING_ANSWER,
 CONTRACTUAL_STATE_AWAITING_WORK,CONTRACTUAL_STATE_FOUND_WORK,CONTRACTUAL_STATE_NO_WORK_FOUND};
typedef int MissionAITypes;
struct CvUnit;
struct CvSelectionGroup {int mission;CvUnit* target;
 int AI_getMissionAIType()const{return mission;}CvUnit* AI_getMissionAIUnit()const{return target;}};
struct CvUnit {bool cargo;int owner,domain,ai;CvSelectionGroup*group;
 bool isCargo()const{return cargo;}int getOwner()const{return owner;}int getDomainType()const{return domain;}
 int AI_getUnitAIType()const{return ai;}CvSelectionGroup*getGroup()const{return group;}};
struct CvUnitAI: CvUnit {int m_contractsLastEstablishedTurn,m_contractualState,accepted,m_iContractWaitReleasedTurn;
 bool processContracts(int);bool AI_isAwaitingContract()const;bool AI_isAwaitingAnswer()const;void AI_releaseContractWait();};
struct Game {int turn;Game():turn(754){}int getGameTurn()const{return turn;}};
struct Globals {Game game;Game&getGame(){return game;}} GC;
struct workRequest{int eAIType,iUnitId;};struct advertisingUnit{int iUnitId;};
struct CvContractBroker {int accepted;bool duplicate;CvUnit* units[2];
 static bool isTransportCommitted(const CvUnit*);
 bool alreadyLookingForWork(const CvUnit*){return duplicate;}
 CvUnit*findUnit(int id)const{return id>=0&&id<2?units[id]:NULL;}
 void lookingForWork(const CvUnit*,int);
 void beginContractSearchTurn(){}
 bool makeContract(CvUnit*,int&,int&,CvUnit*&,bool,bool* = NULL,int* = NULL);
 bool candidateAllowed(const workRequest& request,const advertisingUnit& unitInfo){
  do { CANDIDATE return true; }while(false);return false;
 }
 bool targetAllowed(const workRequest& request){TARGET return true;}
};
'''.replace('CANDIDATE', candidate).replace('TARGET', target)
fixture += policy+'\n'+looking+'\n'+making+'\n'+processing+'\n'+waiting+'\n'+answer+'\n'+release
fixture += r'''
int main(){int tested=0;
 for(int bits=0;bits<128;++bits)for(int mission=-1;mission<=5;++mission){
  CvUnit ship;ship.owner=(bits&2)?1:0;ship.domain=(bits&4)?DOMAIN_LAND:DOMAIN_SEA;
  CvSelectionGroup group;group.mission=mission;group.target=(bits&8)?NULL:&ship;
  CvUnitAI unit;unit.cargo=(bits&1)!=0;unit.owner=0;unit.domain=(bits&16)?DOMAIN_SEA:DOMAIN_LAND;
  unit.ai=10;unit.group=(bits&32)?NULL:&group;unit.accepted=0;
  unit.m_iContractWaitReleasedTurn=-1;
  const bool busy=unit.cargo || (unit.group && group.target && ship.owner==0 && ship.domain==DOMAIN_SEA
   && mission>=MISSIONAI_LOAD_SETTLER && mission<=MISSIONAI_LOAD_SPECIAL);
  assert(CvContractBroker::isTransportCommitted(&unit)==busy);
  CvContractBroker broker;broker.accepted=0;broker.duplicate=(bits&64)!=0;broker.units[0]=&unit;broker.units[1]=NULL;
  broker.lookingForWork(&unit,0);assert(broker.accepted==(!busy&&!broker.duplicate));broker.accepted=0;
  int x=3,y=7;CvUnit* join=&ship;
  bool defenseDemand=true;int defenseMaxTurns=-1;
  assert(broker.makeContract(&unit,x,y,join,false,&defenseDemand,&defenseMaxTurns)==!busy);assert(broker.accepted==!busy);
  assert(!defenseDemand && defenseMaxTurns==MAX_INT);
  assert(x==3&&y==7&&join==&ship); // Rejection does not erase/redirect a mission.
  assert(unit.processContracts(0)==(!busy&&unit.domain==DOMAIN_LAND));
  assert(unit.accepted==(!busy&&unit.domain==DOMAIN_LAND));
  workRequest request;request.eAIType=NO_UNITAI;request.iUnitId=0;advertisingUnit advert;advert.iUnitId=0;
  // This advertiser existed before embarkation: selection rechecks live state.
  assert(broker.candidateAllowed(request,advert)==!busy);
  request.eAIType=11;assert(!broker.candidateAllowed(request,advert));request.eAIType=10;
  assert(broker.candidateAllowed(request,advert)==!busy);
  advert.iUnitId=1;assert(!broker.candidateAllowed(request,advert));
  assert(broker.targetAllowed(request)==!busy);request.iUnitId=-1;assert(broker.targetAllowed(request));
  for(int turn=753;turn<=754;++turn)for(int state=0;state<=4;++state){
   unit.m_contractsLastEstablishedTurn=turn;unit.m_contractualState=state;
   assert(unit.AI_isAwaitingContract()==(turn==754&&(state==1||state==2)&&!busy));
   assert(unit.AI_isAwaitingAnswer()==(turn==754&&state==CONTRACTUAL_STATE_AWAITING_ANSWER&&!busy));
  }
  unit.m_contractualState=CONTRACTUAL_STATE_AWAITING_ANSWER;unit.m_contractsLastEstablishedTurn=754;
  unit.AI_releaseContractWait();
  assert(!unit.AI_isAwaitingAnswer()&&!unit.AI_isAwaitingContract());
  ++GC.game.turn;unit.m_contractsLastEstablishedTurn=GC.game.turn;
  assert(unit.AI_isAwaitingAnswer()==!busy);
  --GC.game.turn;
  // A ship lost en route releases the embarkation commitment immediately.
  group.target=NULL;unit.cargo=false;assert(!CvContractBroker::isTransportCommitted(&unit));
  // Upon real landing, ordinary idle units can answer contracts again.
  group.mission=NO_MISSIONAI;assert(!CvContractBroker::isTransportCommitted(&unit));
  ++tested;
 }
 printf("PASS %d production transport policy/contract entry cases, stale advertisers, role filtering, cargo targets, waiting states, missing ships and real landing; no mission mutation or path search\n",tested);
}
'''
compile_and_run(fixture, 'transport_contract_commitment')
