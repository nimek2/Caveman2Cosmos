"""Actual advertisement, reservation/retrieval and typed execution integration."""
import ast
from NativeRegression import ROOT,function,compile_and_run
t=ast.parse((ROOT/'Test/DefenderDemandRegression.py').read_text())
def literal(name):return next(ast.literal_eval(n.value)for n in t.body if isinstance(n,ast.Assign)and any(isinstance(x,ast.Name)and x.id==name for x in n.targets))
prefix=literal('prefix');setup=literal('body').split('int main(){',1)[0]
prefix=prefix.replace('#include <vector>', '#include <vector>\n#include <boost155/dynamic_bitset.hpp>\n#define AI_PERF_SCOPE(x)\n#define AI_PERF_COUNT(x,y)')
prefix=prefix.replace('bool atPlot(const CvPlot* p)const{return tile==p;}','')
prefix=prefix.replace('#include "ReadOnlyPathFailures.h"','')
prefix=prefix.replace('typedef int PlayerTypes;','typedef int unitCapabilities;typedef int UnitAITypes;typedef int UnitValueFlags;\n#define PROFILE_FUNC()\n#define FAssert(x)\nint gUnitLogLevel=0;void logContractBroker(int,const char*,...){}\nstruct CvString{const wchar_t*GetCString()const{return L"";}};\nstruct CvContractBroker;extern CvContractBroker* activeBroker;\ntypedef int PlayerTypes;')
prefix=prefix.replace('MISSIONAI_CONTRACT=7,','MISSIONAI_CONTRACT=7,MISSIONAI_CONTRACT_UNIT=8,MISSION_SKIP=3,MISSION_MOVE_TO=0,MISSION_AIRLIFT=40,')
prefix=prefix.replace('bool isBusy()const{return busy;}', '''int getX()const;int getY()const;int getHeadUnitAI()const{return 10;}
 bool meetsUnitSelectionCriteria(const CvUnitSelectionCriteria*)const{return true;}
 int AI_getGenericValueTimes100(int)const;
 void AI_setAsGarrison(const CvCity*);
 void pushMission(int,int,int,int,bool,bool,int,const CvPlot*);
 bool pushMissionInternal(int,int,int,int,bool,bool,int,const CvPlot*);
 bool isBusy()const{return busy;}''')
prefix=prefix.replace('int pathCalls=0,', 'bool simulateArrival=false,simulateDeath=false,orderResult=true,keepDelayedLookup=false;int lastLimit=-1,lastOrder=-1;\nint pathCalls=0,')
prefix=prefix.replace('int getID()const{return id;}int getOwner()', 'CvString getDescription()const{return CvString();}bool atPlot(const CvPlot*p)const{return p==tile;}\n void AI_setAsGarrison(const CvCity*c){garrisonCity=c?c->id:-1;}int garrisonCity;\n int getID()const{return id;}int getOwner()')
prefix=prefix.replace('++pathCalls;', '++pathCalls;lastLimit=limit;')
prefix=prefix.replace('bool AI_isAvailableForDefenseDemand()const;', 'void contractFulfilled(){m_contractsLastEstablishedTurn=-1;m_contractualState=0;}\n bool AI_fulfillDefenseDemand(const CvPlot*,int);\n bool AI_isAvailableForDefenseDemand()const;')
prefix=prefix.replace('bool isNPC()const{return false;}', 'CvContractBroker&getContractBroker()const{return *activeBroker;}\n CvUnit*getUnit(int i)const{return i>=0&&i<8&&(!units[i].delayed||keepDelayedLookup)?&units[i]:NULL;}\n bool isNPC()const{return false;}')
prefix=prefix.replace('struct workRequest {int iAtX', 'struct workRequest {int eUnitFlags,eAIType;int iAtX')
prefix=prefix.replace('struct CvUnitSelectionCriteria{};', '''enum { UNITAI_PROPERTY_CONTROL=11, NO_PROPERTY=-1 };
struct CvUnitSelectionCriteria {
 bool m_bPropertyBeneficial; int m_eProperty,m_eUnitAI;
 CvUnitSelectionCriteria():m_bPropertyBeneficial(false),m_eProperty(NO_PROPERTY),m_eUnitAI(NO_UNITAI){}
};''')
prefix=prefix.replace('bool bDefenseDemand,bFulfilled;', 'bool bDefenseDemand,bFulfilled,bRoutineProperty;')
prefix=prefix.replace('struct workRequest {', 'typedef Global::Map CvMap;\nstruct workRequest {')
prefix=prefix.replace('int getID()const{return id;}int getOwner()', 'int AI_getUnitAIType()const{return UNITAI_CITY_DEFENSE;}\n int getID()const{return id;}int getOwner()')
prefix=prefix.replace('struct advertisingUnit {int iUnitId', 'struct advertisingUnit {int iMatchedToRequestSeqThisPlot,iMatchedToRequestSeqAnyPlot;int iUnitId')
prefix=prefix.replace('void setWorkRequestFulfilled(int index,bool value){m_workRequests[index].bFulfilled=value;}', 'void setWorkRequestFulfilled(int,bool);')
prefix=prefix.replace('CvContractBroker():m_pathFailurePhase(NULL){}', 'CvContractBroker():m_pathFailurePhase(NULL),m_dispatchRequestIndicesValid(false),m_openOrdinaryRequests(0){}')
start=prefix.index(' void advertiseWork(');end=prefix.index('\n};',start)
prefix=prefix[:start]+''' int m_iNextWorkRequestId,m_iEmployedUnits;const wchar_t*m_ownerName;std::map<int,bool>m_contractedUnits;
 int unitCapabilities2UnitValueFlags(int f)const{return f;}
 int lowerPartiallyFulfilledRequestPriority(int,int,int)const;
 workRequest*findWorkRequestByUnitId(int){return NULL;}
 const workRequest*findWorkRequest(int)const;
 advertisingUnit*findBestUnit(const workRequest&r,bool same,const std::vector<int>&,ReadOnlyPathFailures&f,bool needChecked=false){return r.bDefenseDemand?findDemandDefender(r,same,f,needChecked):NULL;}
 ContractPathSearch::Budget m_contractPathBudget;
 boost155::dynamic_bitset<> m_dispatchRequestIndices[4];
 bool m_dispatchRequestIndicesValid;
 int m_openOrdinaryRequests;
 const boost155::dynamic_bitset<>& dispatchRequestIndices(bool,bool);
 void updateDispatchRequestIndex(int,bool);
 void beginContractSearchTurn();
 bool makeContract(CvUnit*,int&,int&,CvUnit*&,bool,bool*,int*);
 void internalRemoveUnit(int);
 int groupDefenseReinforcements(CvUnit*,const CvPlot*,int){return 0;}
 void advertiseWork(int,unitCapabilities,int,int,const CvUnit*,UnitAITypes,int,const CvUnitSelectionCriteria*,int,bool,int=0);
'''+prefix[end:]
prefix+='''
#include "ReadOnlyPathFailures.h"
#include "ContractCandidateIndex.h"
CvContractBroker* activeBroker=NULL;
int CvSelectionGroup::getX()const{return getHeadUnit()->getX();}int CvSelectionGroup::getY()const{return getHeadUnit()->getY();}
int CvSelectionGroup::AI_getGenericValueTimes100(int)const{int n=0;for(size_t i=0;i<members.size();++i)n+=members[i]->strength*100;return n;}
void CvSelectionGroup::AI_setAsGarrison(const CvCity*c){const_cast<CvUnit*>(getHeadUnit())->AI_setAsGarrison(c);}
void CvSelectionGroup::pushMission(int kind,int,int,int,bool,bool,int ai,const CvPlot* goal){lastOrder=kind;mission=ai;target=const_cast<CvPlot*>(goal);CvUnit*u=const_cast<CvUnit*>(getHeadUnit());if(simulateArrival&&u){u->tile=target;}if(simulateDeath&&u)u->delayed=true;}
bool CvSelectionGroup::pushMissionInternal(int kind,int x,int y,int flags,bool append,bool manual,int ai,const CvPlot* goal){pushMission(kind,x,y,flags,append,manual,ai,goal);return orderResult;}
'''
setup=setup.replace('CvContractBroker b;b.m_eOwner=0;', 'CvContractBroker b;b.m_iNextWorkRequestId=b.m_iEmployedUnits=0;b.m_ownerName=L"";b.m_eOwner=0;')
setup=setup.replace('advertisingUnit a={i,-1,20,0};','advertisingUnit a={-1,-1,i,-1,20,0};')
source=(ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
unit=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
proximity=function(source,'struct ContractCandidate')+';\n'+literal('probes')
actual='\n'.join(function(source,sig)for sig in [
 'void CvContractBroker::advertiseWork(', 'void CvContractBroker::beginContractSearchTurn(',
 'void CvContractBroker::updateDispatchRequestIndex(', 'void CvContractBroker::setWorkRequestFulfilled(',
 'const boost155::dynamic_bitset<>& CvContractBroker::dispatchRequestIndices(',
 'bool CvContractBroker::makeContract(', 'const workRequest* CvContractBroker::findWorkRequest(',
 'int\tCvContractBroker::lowerPartiallyFulfilledRequestPriority(', 'void CvContractBroker::internalRemoveUnit('])
actual+='\n'+function(unit,'bool CvUnitAI::AI_isAvailableForDefenseDemand() const')+'\n'+function(unit,'int CvUnitAI::AI_defenderDemandForPlot(')+'\n'+function(unit,'bool CvUnitAI::AI_fulfillDefenseDemand(')
body=r'''
int main(){
 reset();CvContractBroker b=broker();activeBroker=&b;player.towns.push_back(&cities[2]);
 units[2].group.mission=MISSIONAI_GUARD_CITY;units[2].group.target=cities[2].plot();
 b.advertiseWork(500,1,0,3,NULL,10,20,NULL,17,false);assert(b.m_workRequests.empty());
 b=broker();activeBroker=&b;b.advertiseWork(500,1,0,3,NULL,10,40,NULL,17,false);assert(b.m_workRequests.size()==1&&b.m_workRequests[0].iRequiredStrengthTimes100==2000&&b.m_workRequests[0].bDefenseDemand);
 // Central count demand already subtracted incoming; never subtract twice.
 b=broker();activeBroker=&b;tiles[15].improvement=0;units[2].group.mission=MISSIONAI_GUARD_BONUS;units[2].group.target=&tiles[15];b.advertiseWork(201,1,3,3,NULL,-1,-1,NULL,4,true);assert(b.m_workRequests.size()==1);
 // An urgent city request passes the hard limit through matching and execution.
 reset();b=broker();activeBroker=&b;player.towns.push_back(&cities[2]);cities[2].danger=true;b.advertiseWork(500,1,0,3,NULL,10,-1,NULL,17,false);
 for(int i=0;i<4;++i)paths[i][12]=9;
 int x=-1,y=-1,limit=-1;bool defense=false;CvUnit*join=NULL;
 assert(b.makeContract(&units[0],x,y,join,false,&defense,&limit));assert(defense&&limit==10&&x==0&&y==3);
 simulateArrival=false;assert(units[0].AI_fulfillDefenseDemand(&tiles[12],limit));assert(lastLimit==10&&lastOrder==MISSION_MOVE_TO&&units[0].group.target==&tiles[12]&&units[0].group.mission==MISSIONAI_GUARD_CITY);
 // A blocked pool is rebuilt after a world/availability change between
 // actual makeContract calls; no negative eligibility leaks across calls.
 reset();b=broker();activeBroker=&b;tiles[15].improvement=0;player.posts.push_back(15);cities[0].minimumStrength=cities[1].minimumStrength=40;
 assert(!b.makeContract(&units[0],x,y,join,false,&defense,&limit));
 cities[0].minimumStrength=10;b.noteDefenderAvailability(&units[0]);
 assert(b.makeContract(&units[0],x,y,join,false,&defense,&limit)&&defense&&x==3&&y==3);
 b.m_pendingDefenders.insert(1);b.internalRemoveUnit(1);assert(b.m_pendingDefenders.count(1)==0);
 // Synchronous airlift arrival affirms a garrison only after moving.
 reset();b=broker();activeBroker=&b;player.towns.push_back(&cities[2]);lifts[0][12]=true;simulateArrival=true;simulateDeath=false;
 assert(units[0].AI_fulfillDefenseDemand(&tiles[12],10));assert(lastOrder==MISSION_AIRLIFT&&units[0].garrisonCity==2);
 // A synchronous death is handled through ID lookup, never stale unit access.
 reset();b=broker();activeBroker=&b;player.towns.push_back(&cities[2]);simulateArrival=false;simulateDeath=true;assert(units[0].AI_fulfillDefenseDemand(&tiles[12],10));assert(units[0].delayed);simulateDeath=false;
 reset();b=broker();activeBroker=&b;player.towns.push_back(&cities[2]);simulateDeath=true;keepDelayedLookup=true;assert(units[0].AI_fulfillDefenseDemand(&tiles[12],10));assert(units[0].delayed);simulateDeath=keepDelayedLookup=false;
 printf("PASS actual advertisement/makeContract/execution: existing orders, partial strength, matched path cap 10, final target/mission continuity, airlift arrival and synchronous unit death\n");
}
'''
# VC71 vector iterators are pointers; retain the same erase position with modern STL.
actual=actual.replace('m_advertisingUnits.erase(aUnit);', 'm_advertisingUnits.erase(m_advertisingUnits.begin()+(aUnit-&m_advertisingUnits[0]));')
if __name__=='__main__':
 compile_and_run(prefix+proximity+'\n'+actual+'\n'+(ROOT/'Sources/DefenderDemand.inl').read_text()+'\n'+setup+body,'defender_demand_flow')
