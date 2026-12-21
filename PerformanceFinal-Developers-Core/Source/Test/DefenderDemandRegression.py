"""Execute the actual unified demand/matching methods with VC71 engine doubles."""
import re
from NativeRegression import ROOT,function,compile_and_run
unit=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
planner=(ROOT/'Sources/DefenderDemand.inl').read_text()
prefix=r'''
#include <vector>
#include <map>
#include <set>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#define C2C_DEFENSE_NEED_CACHE 0
#include "DefenseDemandPerf.h"
#include "DefenseNeedCache.h"
#include "ContractPathSearch.h"
#include "DefenderProximity.h"
#include "AssignmentSearchPerf.h"
#define MAX_INT INT_MAX
#define JOIN2(a,b) a##b
#define JOIN(a,b) JOIN2(a,b)
#define foreach_(item,seq) for(size_t JOIN(ix,__LINE__)=0,JOIN(live,__LINE__)=1;JOIN(live,__LINE__)&&JOIN(ix,__LINE__)<(seq).size();++JOIN(ix,__LINE__)) for(bool JOIN(once,__LINE__)=true;JOIN(once,__LINE__);JOIN(live,__LINE__)=JOIN(once,__LINE__)?0:1,JOIN(once,__LINE__)=false) for(item=(seq)[JOIN(ix,__LINE__)];JOIN(once,__LINE__);JOIN(once,__LINE__)=false)
typedef int PlayerTypes;typedef int ImprovementTypes;typedef int MissionAITypes;
enum {NO_IMPROVEMENT=-1,DOMAIN_LAND=2,UNITAI_CITY_DEFENSE=10,UNITVALUE_FLAGS_DEFENSIVE=1,
 MISSIONAI_GUARD_BONUS=5,MISSIONAI_GUARD_CITY=6,MISSIONAI_CONTRACT=7,NO_UNITAI=-1,DEFENSIVE_UNITCAPABILITIES=1,
 FLOATING_DEFENDER_REQUEST_PRIORITY_MAX=200,MINIMUM_CITY_DEFENDER_PRIORITY=500,MINIMUM_CAPITAL_DEFENDER_PRIORITY=800,
 MOVE_NO_ENEMY_TERRITORY=1,MOVE_AVOID_ENEMY_UNITS=2,CONTRACTUAL_STATE_AWAITING_WORK=1,CONTRACTUAL_STATE_NO_WORK_FOUND=2};
struct CvPlotGroup{};CvPlotGroup plotGroup;bool postLinked=true;
struct CvCity;struct CvUnit;struct CvUnitAI;struct CvSelectionGroup;
struct CvArea{int id;int getID()const{return id;}}regions[3];
struct CvUnitSelectionCriteria{};class ContractPropertyValues;
struct CvPlot {
 int id,owner,improvement,desired,land;CvCity* city;std::vector<const CvUnit*> occupants;
 CvArea* area()const{return &regions[land];}
 int getX()const{return id%4;}int getY()const{return id/4;}int getOwner()const{return owner;}
 int getImprovementType()const{return improvement;}CvCity* getPlotCity()const{return city;}
 CvCity* getWorkingCity()const{return city;}
 CvPlotGroup*getPlotGroup(int)const{return postLinked?&plotGroup:NULL;}
 bool isConnectedTo(const CvCity*)const{return postLinked;}
 int plotCount(int,int,int,const void*,int)const;bool isVisibleEnemyUnit(const CvUnit*)const{return false;}
};
enum {PUF_isCityAIType=0};CvPlot tiles[16];
struct CvCity {int id,owner,minimum,minimumStrength,happy;bool danger;CvPlot* tile;
 int getOwner()const{return owner;}int getID()const{return id;}int getTransportMapID()const{return 0;}
 int getX()const{return tile->getX();}int getY()const{return tile->getY();}CvPlot* plot()const{return tile;}
 bool AI_isDanger()const{return danger;}
 int AI_minDefenders()const{return minimum;}bool isCapital()const{return id==0;}
 bool AI_isAdequateHappinessMilitary(int extra=0)const;
 bool AI_isDefended(int extra=0,bool any=true);
 int getGarrisonStrength(bool any=true)const;int AI_neededDefenseStrength(){return minimumStrength;}
};
typedef CvCity CvCityAI;
struct CvSelectionGroup {int id,mission;bool busy;CvPlot* target;std::vector<const CvUnit*> members;
 int getID()const{return id;}CvPlot* AI_getMissionAIPlot()const{return target;}int AI_getMissionAIType()const{return mission;}
 bool atPlot(const CvPlot*)const;int getNumUnits()const{return (int)members.size();}const CvUnit* getHeadUnit()const{return members.empty()?NULL:members[0];}
 bool isBusy()const{return busy;}const std::vector<const CvUnit*>& units()const{return members;}
 bool AI_isCityGarrison(const CvCity*)const;
};
int pathCalls=0,releaseChecks=0;int paths[8][16];bool lifts[8][16];
struct CvUnit {int id,owner,strength;bool cityAI,defends,movable,transport,garrison,delayed,bonusless;CvPlot* tile;CvSelectionGroup group;
 int getID()const{return id;}int getOwner()const{return owner;}int getTeam()const{return owner;}
 int getGameTurnCreated()const{return 0;}int getMoves()const{return movable?0:1;}bool atPlot(const CvPlot* p)const{return tile==p;}bool isTempUnit()const{return false;}
 int getX()const{return tile->getX();}int getY()const{return tile->getY();}CvPlot* plot()const{return tile;}
 bool AI_isCityAIType()const{return cityAI;}bool canDefend()const{return defends;}int getDomainType()const{return DOMAIN_LAND;}
 bool noDefensiveBonus()const{return bonusless;}
 CvSelectionGroup* getGroup()const{return const_cast<CvSelectionGroup*>(&group);}bool canMove()const{return movable;}
 bool isMilitaryHappiness()const{return true;}bool AI_isCityGarrison(const CvCity*)const{return garrison;}
 int AI_genericUnitValueTimes100(int)const{return strength*100;}bool isDelayedDeath()const{return delayed;}
 bool meetsUnitSelectionCriteria(const CvUnitSelectionCriteria*,ContractPropertyValues* memo)const{return memo!=NULL;}
 bool canAirliftAt(const CvPlot*,int x,int y)const{return lifts[id][y*4+x];}
 bool generatePath(const CvPlot* target,int flags,bool reuse,int* turns,int limit)const{
  assert(flags==(MOVE_NO_ENEMY_TERRITORY|MOVE_AVOID_ENEMY_UNITS)&&reuse);++pathCalls;
  const int distance=paths[id][target->id];if(turns)*turns=distance;return distance>=0&&distance<=limit;}
};
bool CvSelectionGroup::atPlot(const CvPlot* p)const{return getHeadUnit()&&getHeadUnit()->plot()==p;}
bool CvSelectionGroup::AI_isCityGarrison(const CvCity* c)const{return getHeadUnit()&&getHeadUnit()->AI_isCityGarrison(c);}
int CvPlot::plotCount(int,int,int,const void*,int owner)const{int n=0;for(size_t i=0;i<occupants.size();++i)if(occupants[i]->owner==owner&&occupants[i]->cityAI)++n;return n;}
bool CvCity::AI_isAdequateHappinessMilitary(int extra)const{return tile->plotCount(0,0,0,NULL,owner)+extra>=happy;}
int CvCity::getGarrisonStrength(bool any)const{int strength=0;for(size_t i=0;i<tile->occupants.size();++i)if(tile->occupants[i]->getGroup()->AI_isCityGarrison(this)&&(any||!tile->occupants[i]->noDefensiveBonus()))strength+=tile->occupants[i]->strength;return strength;}
bool CvCity::AI_isDefended(int extra,bool any){return getGarrisonStrength(any)+extra>=AI_neededDefenseStrength();}
struct CvUnitAI: CvUnit {int m_contractsLastEstablishedTurn,m_contractualState;
 bool AI_isAvailableForDefenseDemand()const;int AI_defenderDemandForPlot(const CvPlot*)const;
 int AI_getPlotDefendersNeeded(const CvPlot* p,int)const{return p->desired;}
};CvUnitAI units[8];CvCity cities[3];
struct RouteReachAccess {int matrix[3][3];int slot(int city)const{return city>=0&&city<3?city:-1;}
 int unitLandDistance(int a,int b)const{return a>=0&&b>=0?matrix[a][b]:-1;}}reach;
struct Player {std::vector<CvCity*> towns;std::vector<const CvSelectionGroup*> formations;std::vector<CvUnit*> defenders;std::vector<int> posts;
 bool isNPC()const{return false;}const std::vector<CvCity*>& cities()const{return towns;}
 const CvSelectionGroup*getSelectionGroup(int id)const{for(size_t i=0;i<formations.size();++i)if(formations[i]->id==id)return formations[i];return NULL;}
 const std::vector<const CvSelectionGroup*>& groups()const{return formations;}
 const std::vector<CvUnit*>&getUnitsByAIRole(int)const{return defenders;}
 const std::vector<int>&getDefensivePostPlotIndices()const{return posts;}
 const RouteReachAccess*getCachedRouteReachForAssignments()const{return &reach;}}player;
#define GET_PLAYER(x) player
struct Global {int turn;struct Map {CvPlot*plot(int x,int y)const{return &tiles[y*4+x];}CvPlot*plotByIndex(int i)const{return &tiles[i];}int plotNum(int x,int y)const{return y*4+x;}int getType()const{return 0;}}map;
 struct Improvement {int id;bool isMilitaryStructure()const{return id==0;}bool isUpgradeRequiresFortify()const{return id==1;}bool isActsAsCity()const{return id==2;}}info[3];
 Global&getGame(){return *this;}int getGameTurn()const{return turn;}Map&getMap(){return map;}const Improvement&getImprovementInfo(int i)const{return info[i];}}GC;
int stepDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
struct workRequest {int iAtX,iAtY,iMaxPath,iPriority,iUnitId,iWorkRequestId,iDefenseCount;int iRequiredStrengthTimes100;bool bDefenseDemand,bFulfilled;mutable int iDefenseAttemptEpoch;CvUnitSelectionCriteria criteria;};
struct advertisingUnit {int iUnitId,iContractedWorkRequest,iDefensiveValue,iMinPriority;};
class ReadOnlyPathFailures;class ReadOnlyPathFailurePhase;
struct CvContractBroker {
 ReadOnlyPathFailurePhase*m_pathFailurePhase;CvContractBroker():m_pathFailurePhase(NULL){}
 int m_eOwner,m_defenseAvailabilityEpoch,m_defenseDemandTurn;std::set<int>m_pendingDefenders;std::map<int,int>m_defenseRequirements;
 bool m_defenseCandidatesReady;std::vector<int>m_defenseCandidates;
 mutable DefenseNeedCache m_defenseNeedCache;DefenseCommitments m_defenseCommitments;DefenseFortRetries m_defenseFortRetries;
 std::map<int,std::pair<int,int> >m_defenseReservations;void cancelDefenseAssignment(int);
 std::vector<workRequest>m_workRequests;std::vector<advertisingUnit>m_advertisingUnits;
 static bool isTransportCommitted(const CvUnit* u){return u->transport;}
 CvUnit*findUnit(int id)const{return id>=0&&id<8?&units[id]:NULL;}
 void noteDefenderAvailability(const CvUnit*);bool defenseNeedsDefender(const CvPlot*);
 void refreshDefenseCommitments();void noteDefenseGroupChanged(const CvSelectionGroup*);
 int defenseStationed(const CvPlot*)const;bool defenseCityDefended(CvCity*,int,bool)const;bool defenseCityHappy(const CvCity*,int)const;
 int defensePostRequirement(const CvUnit*,const CvPlot*)const;
 bool defenseCacheLookup(const CvPlot*,int,int,int,int&)const;void defenseCacheRemember(const CvPlot*,int,int,int,int)const;
 void refreshDefenderRequests();bool canReleaseDefender(const CvUnit*)const;
 int contractArrivalEstimate(const workRequest&,const CvUnit*,const CvPlot*,int,int,ReadOnlyPathFailures&);
 ContractPathSearch::Result probeContract(const workRequest&,const CvUnit*,const CvPlot*,int,int,ReadOnlyPathFailures&);
 advertisingUnit*findDemandDefender(const workRequest&,bool,ReadOnlyPathFailures&,bool=false);
 void setWorkRequestFulfilled(int index,bool value){m_workRequests[index].bFulfilled=value;}
 void advertiseWork(int priority,int,int x,int y,const CvUnit*,int,int,const void*,int limit,bool demand,int count=0){
  workRequest r;r.iAtX=x;r.iAtY=y;r.iMaxPath=limit;r.iPriority=priority;r.iUnitId=-1;r.iWorkRequestId=(int)m_workRequests.size();r.iDefenseCount=count;r.iRequiredStrengthTimes100=-1;r.bDefenseDemand=demand;r.bFulfilled=false;r.iDefenseAttemptEpoch=-1;m_workRequests.push_back(r);}
};
#include "ReadOnlyPathFailures.h"
#include "ReadOnlyPathFailurePhase.h"
#include "CitySupportSearch.h"
namespace UnitTravelConnectivity {
 bool land(int,const CvPlot* a,const CvPlot* b,bool){return a->land==b->land;}
 bool landUnitCanReach(const CvUnit* u,const CvPlot* p,bool){return u->tile->land==p->land;}
}
#include "ReadOnlyUnitPathFilter.h"
#define HIGH_PRIORITY_ESCORT_PRIORITY 400
namespace ReadOnlyUnitPathFilter {bool couldConnect(const CvUnit*u,const CvPlot*p,int,ReadOnlyLandReachability&){return u->tile->land==p->land;}}
namespace ContractTravel {bool mayArrive(const CvUnit*,const CvPlot*,int){return true;}}
'''
probes=r'''
int CvContractBroker::contractArrivalEstimate(const workRequest&,const CvUnit* unit,const CvPlot* target,int,int,ReadOnlyPathFailures&){
 return stepDistance(unit->getX(),unit->getY(),target->getX(),target->getY());
}
ContractPathSearch::Result CvContractBroker::probeContract(const workRequest&,const CvUnit* unit,const CvPlot* target,int flags,int turns,ReadOnlyPathFailures& paths){
 ReadOnlyUnitPathFilter::ContractGuard guard(unit,target,flags,turns,paths.landReachability());
 return paths.canReach(unit,target,flags,turns,guard) ? ContractPathSearch::REACHABLE : ContractPathSearch::NO_PATH;
}
'''
broker=(ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
proximity=function(broker,'struct ContractCandidate')+';\n'+probes
body=r'''
void reset(){player.towns.clear();player.formations.clear();player.defenders.clear();player.posts.clear();GC.turn=100;pathCalls=0;
 for(int i=0;i<3;++i){regions[i].id=i;GC.info[i].id=i;for(int j=0;j<3;++j)reach.matrix[i][j]=i==j?0:2;}
 for(int i=0;i<16;++i){tiles[i].id=i;tiles[i].owner=0;tiles[i].improvement=-1;tiles[i].desired=1;tiles[i].land=0;tiles[i].city=NULL;tiles[i].occupants.clear();}
 for(int i=0;i<3;++i){cities[i].id=i;cities[i].owner=0;cities[i].danger=false;cities[i].minimum=1;cities[i].minimumStrength=10;cities[i].happy=1;cities[i].tile=&tiles[i==0?0:i==1?7:12];cities[i].tile->city=&cities[i];if(i<2)player.towns.push_back(&cities[i]);}
 for(int i=0;i<8;++i){CvUnitAI& u=units[i];u.id=i;u.owner=0;u.strength=20;u.cityAI=u.defends=u.movable=u.garrison=true;u.delayed=u.transport=u.bonusless=false;u.tile=cities[i<2?0:1].tile;u.m_contractsLastEstablishedTurn=100;u.m_contractualState=CONTRACTUAL_STATE_NO_WORK_FOUND;u.group.id=i;u.group.mission=0;u.group.busy=false;u.group.target=NULL;u.group.members.clear();u.group.members.push_back(&u);for(int j=0;j<16;++j){paths[i][j]=2;lifts[i][j]=false;}if(i<4){u.tile->occupants.push_back(&u);player.formations.push_back(&u.group);player.defenders.push_back(&u);}}
}
CvContractBroker broker(){CvContractBroker b;b.m_eOwner=0;b.m_defenseCandidatesReady=false;b.m_defenseDemandTurn=-1;b.m_defenseAvailabilityEpoch=1;for(int i=0;i<4;++i){advertisingUnit a={i,-1,20,0};b.m_advertisingUnits.push_back(a);}return b;}
int main(){
 reset();CvContractBroker b=broker();tiles[15].improvement=2;tiles[15].desired=2;player.posts.push_back(15);
 b.refreshDefenderRequests();assert(b.m_workRequests.size()==1&&b.m_workRequests[0].iDefenseCount==2&&b.m_defenseRequirements[15]==2);b.refreshDefenderRequests();assert(b.m_workRequests.size()==1);
 ReadOnlyPathFailures failures;advertisingUnit* a=b.findDemandDefender(b.m_workRequests[0],false,failures);assert(a&&a->iUnitId==2);a->iContractedWorkRequest=0;b.m_pendingDefenders.insert(2);
 b.m_workRequests[0].iDefenseAttemptEpoch=-1;advertisingUnit* c=b.findDemandDefender(b.m_workRequests[0],false,failures);assert(c&&c->iUnitId<2);assert(!b.canReleaseDefender(&units[3]));
 // Live garrison counts, happiness, pending strength, transport and groups.
 b.m_pendingDefenders.clear();cities[1].minimumStrength=40;assert(!b.canReleaseDefender(&units[2]));cities[1].minimumStrength=10;cities[1].happy=2;assert(!b.canReleaseDefender(&units[2]));cities[1].happy=1;
 units[2].transport=true;assert(!b.canReleaseDefender(&units[2]));units[2].transport=false;units[2].group.members.push_back(&units[3]);assert(!b.canReleaseDefender(&units[2]));units[2].group.members.pop_back();
 units[2].m_contractsLastEstablishedTurn=99;assert(!b.canReleaseDefender(&units[2]));units[2].m_contractsLastEstablishedTurn=100;
 // Every incoming city-role member counts against the target's shortfall.
 reset();b=broker();tiles[15].improvement=0;tiles[15].desired=2;player.posts.push_back(15);units[2].group.mission=MISSIONAI_GUARD_BONUS;units[2].group.target=&tiles[15];b.refreshDefenderRequests();assert(b.m_workRequests.size()==1);
 // City minimums publish requests; an existing city-strength request covers it.
 reset();b=broker();player.towns.push_back(&cities[2]);b.refreshDefenderRequests();assert(b.m_workRequests.size()==1&&b.m_workRequests[0].iMaxPath==10);
 b=broker();b.advertiseWork(500,1,0,3,NULL,10,-1,NULL,10,true);b.refreshDefenderRequests();assert(b.m_workRequests.size()==1);
 // Real path failure falls through; an unchanged pool is not searched again.
 reset();b=broker();tiles[15].improvement=0;player.posts.push_back(15);b.refreshDefenderRequests();for(int i=0;i<4;++i)paths[i][15]=-1;
 ReadOnlyPathFailures f2;assert(!b.findDemandDefender(b.m_workRequests[0],false,f2));int before=pathCalls;assert(!b.findDemandDefender(b.m_workRequests[0],false,f2)&&pathCalls==before);
 b.noteDefenderAvailability(&units[0]);assert(!b.findDemandDefender(b.m_workRequests[0],false,f2));
 // One read-only matching pass shares eligibility across destinations.
 // Twenty requests must not repeat all four origin-garrison checks.
 reset();b=broker();tiles[15].improvement=0;player.posts.push_back(15);b.refreshDefenderRequests();ReadOnlyPathFailures pooled;
 int checks=releaseChecks;
 for(int r=0;r<20;++r){workRequest request=b.m_workRequests[0];request.iDefenseAttemptEpoch=-1;assert(b.findDemandDefender(request,false,pooled));}
 assert(releaseChecks-checks==24);
 // A valid airlift answers a CITY request without a land route search.
 reset();b=broker();player.towns.push_back(&cities[2]);tiles[12].land=1;lifts[0][12]=true;b.refreshDefenderRequests();ReadOnlyPathFailures f3;before=pathCalls;a=b.findDemandDefender(b.m_workRequests[0],false,f3);assert(a&&a->iUnitId==0&&pathCalls==before);
 tiles[12].owner=1;assert(!b.defenseNeedsDefender(&tiles[12]));
 // A plausible route-cache hint or mocked successful path does not permit
 // ground dispatch from a different landmass, even when geographically near.
 reset();b=broker();tiles[15].land=1;tiles[15].improvement=0;player.posts.push_back(15);b.refreshDefenderRequests();ReadOnlyPathFailures islands;
 assert(b.m_workRequests.empty()&&pathCalls==0);
 // Retain closest-first selection among same-landmass donors; skip the closer
 // foreign island before it reaches the native path finder.
 reset();b=broker();tiles[15].land=1;tiles[0].land=1;tiles[15].improvement=0;player.posts.push_back(15);b.refreshDefenderRequests();ReadOnlyPathFailures local;
 a=b.findDemandDefender(b.m_workRequests[0],false,local);assert(a&&a->iUnitId<2&&pathCalls==1);
 // A failed nearest local candidate still permits the next local candidate.
 reset();b=broker();tiles[15].improvement=0;player.posts.push_back(15);paths[2][15]=-1;b.refreshDefenderRequests();ReadOnlyPathFailures nextLocal;
 a=b.findDemandDefender(b.m_workRequests[0],false,nextLocal);assert(a&&a->iUnitId==3&&pathCalls==2);
 printf("PASS actual demand generation/matching: cities, forts, acts-as-city, dynamic requirements, incoming defenders, duplicate suppression, protected city strength/happiness/minima, pending departures, transport/mixed groups, fresh availability, real path failures, unchanged-pool skips, airlift and ownership changes\n");
}
'''
planner=planner.replace('bool CvContractBroker::canReleaseDefender(const CvUnit* unit) const\n{','bool CvContractBroker::canReleaseDefender(const CvUnit* unit) const\n{\n ++releaseChecks;',1)
compile_and_run(prefix+proximity+'\n'+function(unit,'bool CvUnitAI::AI_isAvailableForDefenseDemand() const')+'\n'+function(unit,'int CvUnitAI::AI_defenderDemandForPlot(')+'\n'+planner+'\n'+body,'defender_demand')
