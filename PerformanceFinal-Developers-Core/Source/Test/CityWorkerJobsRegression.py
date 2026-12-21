"""Exercise production city job publication, ranking, claims and confirmation."""
from NativeRegression import ROOT, compile_and_run


fixture = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <map>
#include <set>
#include <vector>
#include "StagingPathSearch.h"
#define MAX_INT INT_MAX
#define AI_PERF_SCOPE(x)
#define foreach_(decl,vec) for(size_t index=0;index<(vec).size();++index) for(bool once=true;once;) for(decl=(vec)[index];once;once=false)
typedef int BuildTypes, ImprovementTypes, BonusTypes, FeatureTypes;
enum { NO_BUILD=-1, NO_IMPROVEMENT=-1, MISSIONAI_BUILD=2, MISSION_BUILD=3,
       UNITAI_WORKER=4, DOMAIN_LAND=5, PLAYEROPTION_SAFE_AUTOMATION=6,
       NO_TECH=-1, NO_BONUS=-1, NO_FEATURE=-1, PLAYEROPTION_LEAVE_FORESTS=7, NUM_YIELD_TYPES=3, YIELD_PRODUCTION=1,
       MOVE_SAFE_TERRITORY=8, MOVE_WITH_CAUTION=16, MOVE_NO_ENEMY_TERRITORY=32 };
struct CvUnitAI;
typedef CvUnitAI CvUnit;
struct CvCity;
struct CvPlot {
 int x, cost, owner;
 bool connected, wet, fresh, worked;
 int improvement;
 std::vector<const CvPlot*> neighbors;
 CvCity* city;
 CvPlot():x(0),cost(0),owner(0),connected(true),wet(false),fresh(false),worked(false),improvement(NO_IMPROVEMENT),city(NULL){}
 int getX() const {return x;}
 int getY() const {return 0;}
 int getOwner() const {return owner;}
 int getImprovementType() const {return improvement;}
 bool isWater() const {return false;}
 bool isCity() const {return false;}
 bool isBeingWorked() const {return worked;}
 bool isPotentialIrrigation() const {return improvement==1;}
 bool isIrrigationAvailable(bool ignoreSelf=false) const {
  if(fresh || (!ignoreSelf && wet))return true;
  for(size_t i=0;i<neighbors.size();++i)if(neighbors[i]->wet)return true;
  return false;
 }
 int getNonObsoleteBonusType(int) const {return NO_BONUS;}
 int getFeatureType() const {return NO_FEATURE;}
 const std::vector<const CvPlot*>& adjacent() const {return neighbors;}
 CvCity* getWorkingCity() const {return city;}
 bool isVisibleEnemyUnit(const CvUnit*) const {return false;}
};
struct CvCity {
 CvPlot* job;
 int build, value;
 CvCity():job(NULL),build(1),value(100){}
 int getX() const {return job->x;}
 int getY() const {return 0;}
 int getID() const {return 1;}
 int getOwner() const {return 0;}
 int getNumCityPlots() const {return 1;}
 int getCityPlotIndex(const CvPlot* p) const {return p==job?0:-1;}
 BuildTypes AI_getBestBuild(int) const {return build;}
 int AI_getBestBuildValue(int) const {return value;}
};
struct MissionData {int eMissionType;};
struct CvSelectionGroup {
 int id, calls, workers;
 bool route, ready;
 const CvPlot* target;
 CvSelectionGroup():id(0),calls(0),workers(1),route(true),ready(true),target(NULL){}
 int getLengthMissionQueue() const {return target!=NULL;}
 int AI_getMissionAIType() const {return target?MISSIONAI_BUILD:-1;}
 const CvPlot* AI_getMissionAIPlot() const {return target;}
 const MissionData* getMissionFromQueue(int) const {
  static const MissionData mission={MISSION_BUILD};return target?&mission:NULL;
 }
 bool canAllMove() const {return ready;}
 bool isBusy() const {return false;}
 int countNumUnitAIType(int) const {return workers;}
 bool generatePath(const CvPlot*,const CvPlot*,int flags,bool,int* turns,int cap,int,PathWorkBudget* budget){
  ++calls;*turns=1;
  assert(flags==(MOVE_SAFE_TERRITORY|MOVE_WITH_CAUTION|MOVE_NO_ENEMY_TERRITORY));
  assert(cap==6&&budget->available());
  return route;
 }
};
struct CvUnitAI {
 int id,needed;
 bool dead,movable,human,buildable;
 CvPlot* origin;
 CvSelectionGroup group;
 CvUnitAI():id(0),needed(5),dead(false),movable(true),human(false),buildable(true),origin(NULL){}
 bool isDelayedDeath() const {return dead;}
 bool canMove() const {return movable;}
 bool isHuman() const {return human;}
 bool isNPC() const {return false;}
 bool isCargo() const {return false;}
 bool isGroupHead() const {return true;}
 int getDomainType() const {return DOMAIN_LAND;}
 int AI_getUnitAIType() const {return UNITAI_WORKER;}
 int getOwner() const {return 0;}
 int getID() const {return id;}
 int getGroupID() const {return group.id;}
 int movesLeft() const {return 100;}
 int maxMoves() const {return 100;}
 int AI_calculatePlotWorkersNeeded(const CvPlot*,int) const {return needed;}
 bool hasBuild(int) const {return true;}
 bool canBuild(const CvPlot*,int) const {return buildable;}
 CvSelectionGroup* getGroup() {return &group;}
 const CvSelectionGroup* getGroup() const {return &group;}
 CvPlot* plot() const {return origin;}
 bool atPlot(const CvPlot* p) const {return origin==p;}
};
struct CvPlayerAI {
 std::vector<CvUnit*> workers;
 std::vector<CvCity*> towns;
 const std::vector<CvUnit*>& getUnitsByAIRole(int) const {return workers;}
 const std::vector<CvCity*>& cities() const {return towns;}
 int getID() const {return 0;}
 int getTeam() const {return 0;}
 bool isOption(int) const {return false;}
 bool canBuild(const CvPlot*,int,bool,bool) const {return true;}
 CvCity* getCity(int) const {return towns.empty()?NULL:towns[0];}
 CvUnit* getUnit(int id) const {return workers[id-1];}
} player;
#define GET_PLAYER(x) player
struct CvMap {
 CvPlot plots[8];
 int getType() const {return 0;}
 int plotNum(int x,int) const {return x;}
 CvPlot* plotByIndex(int x) const {return const_cast<CvPlot*>(&plots[x]);}
};
struct CvTeam {
 bool enabled;
 bool isIrrigation() const {return enabled;}
 bool isHasTech(int) const {return true;}
} irrigationTeam;
#define GET_TEAM(team) irrigationTeam
struct CvBuildInfo {
 int getImprovement() const {return 1;}
 int getTime() const {return 10;}
 int getTechPrereq() const {return NO_TECH;}
 int getObsoleteTech() const {return NO_TECH;}
 bool isDisabled() const {return false;}
 bool isFeatureRemove(int) const {return false;}
};
struct CvImprovementInfo {
 bool isCarriesIrrigation() const {return true;}
 bool isRequiresIrrigation() const {return false;}
 bool isImprovementBonusTrade(int) const {return false;}
 int getIrrigatedYieldChange(int yield) const {return yield==0?1:0;}
};
struct FeatureInfo { int getYieldChange(int) const {return 0;} };
struct Globals {
 CvBuildInfo build;
 CvImprovementInfo improvement;
 FeatureInfo feature;
 int getNumBuildInfos() const {return 1;}
 const CvBuildInfo& getBuildInfo(int) const {return build;}
 const CvImprovementInfo& getImprovementInfo(int) const {return improvement;}
 const FeatureInfo& getFeatureInfo(int) const {return feature;}
 CvMap map;
 int turn;
 CvMap& getMap() {return map;}
 const Globals& getGame() const {return *this;}
 int getGameTurn() const {return turn;}
 int getIMPROVEMENT_CITY_RUINS() const {return 0;}
} GC;
CvPlot* plotCity(int x,int,int){return GC.map.plotByIndex(x);}
namespace UnitTravelConnectivity {
 bool landUnitCanReach(const CvUnit* u,const CvPlot*){return u->origin->connected;}
}
namespace ContractTravel {
 bool mayArrive(const CvUnit*,const CvPlot*,int turns){return turns==6;}
}
int roadFields;
struct TenderRoadGeometry {
 explicit TenderRoadGeometry(int){}
 int id(const CvPlot* p) const {return p->x;}
 int estimate(const CvPlot* p,int,const void*,int,int&) const {return p->cost;}
};
struct TenderLandHops {
 void build(const TenderRoadGeometry&,int){++roadFields;}
};
struct CvWorkerService {
 static bool UsesCityJobs(const CvUnitAI&);
 static bool ReserveCityJob(CvUnitAI&,CvPlot*&,BuildTypes&);
 static void FinishCityJobAssignment(int,int,int,bool);
 static void ResetCityJobs();
};
std::vector<int>& roadUpgradeBoards(){static std::vector<int> boards;return boards;}
'''
fixture += (ROOT / 'Sources/CvCityWorkerJobs.inl').read_text(encoding='latin1') + '\n'
fixture += r'''
struct World {
 CvCity city;
 CvUnit workers[5];
 World(){
  CvWorkerService::ResetCityJobs();
  player.workers.clear();player.towns.clear();GC.turn=10;roadFields=0;irrigationTeam.enabled=false;
  for(int i=0;i<8;++i){
   GC.map.plots[i]=CvPlot();GC.map.plots[i].x=i;GC.map.plots[i].cost=i*10;
  }
  GC.map.plots[0].cost=90;
  GC.map.plots[4].connected=false;
  city.job=GC.map.plotByIndex(7);city.job->city=&city;
  player.towns.push_back(&city);
  for(int i=0;i<5;++i){
   workers[i].id=i+1;workers[i].group.id=i+1;
   workers[i].origin=GC.map.plotByIndex(i);player.workers.push_back(&workers[i]);
  }
 }
 bool take(int i,bool started=true){
  CvPlot* target=NULL;
  BuildTypes build=NO_BUILD;
  CvUnit& worker=workers[i];
  if(!CvWorkerService::ReserveCityJob(worker,target,build))return false;
  assert(target==city.job&&build==city.build);
  if(started)worker.group.target=target;
  CvWorkerService::FinishCityJobAssignment(0,0,worker.id,started);
  return true;
 }
};
int main(){
 {
  World w;
  assert(!w.take(0)&&!w.take(4)&&roadFields==1);
  assert(w.take(3)&&w.take(2)&&w.take(1));
  assert(!w.take(0)&&w.workers[0].group.calls==0);
  w.workers[1].group.target=NULL;w.workers[1].movable=false;
  assert(w.take(0)&&w.workers[0].group.calls==1);
  CvWorkerService::ResetCityJobs();++GC.turn;
  assert(!w.take(1));
 }
 {
  World w;
  w.workers[1].group.route=false;
  assert(!w.take(1)&&w.workers[1].group.calls==1);
  assert(w.take(0)&&w.take(2)&&w.take(3));
  assert(!w.take(1)&&w.workers[1].group.calls==1);
 }
 {
  World w;
  w.workers[1].needed=1;
  assert(!w.take(2)&&w.take(1,false));
  w.workers[1].dead=true;
  assert(w.take(2)&&w.workers[2].group.calls==1);
 }
 {
  World w;
  assert(!w.take(0));
  w.city.build=NO_BUILD;
  assert(!w.take(1)&&w.workers[1].group.calls==0);
 }
 {
  World w;
  w.workers[1].origin=w.city.job;
  w.workers[1].human=true;
  assert(!w.take(1)&&w.workers[1].group.calls==0);
  w.workers[2].origin=w.city.job;
  assert(w.take(2)&&w.workers[2].group.calls==0);
 }
 {
  World w;
  irrigationTeam.enabled=true;
  w.city.build=NO_BUILD;
  w.city.job->improvement=1;
  w.city.job->worked=true;
  for(int i=0;i<7;++i){
   GC.map.plots[i].neighbors.push_back(&GC.map.plots[i+1]);
   GC.map.plots[i+1].neighbors.push_back(&GC.map.plots[i]);
  }
  GC.map.plots[3].fresh=true;
  CvPlot* target=NULL;BuildTypes build=NO_BUILD;
  assert(!CvWorkerService::ReserveCityJob(w.workers[1],target,build)); // Four links is outside the search.
  GC.map.plots[4].fresh=true;++GC.turn;
  w.workers[1].needed=1;w.workers[0].needed=1;
  for(int link=4;link<=6;++link){
   assert(CvWorkerService::ReserveCityJob(w.workers[1],target,build));
   assert(target==&GC.map.plots[link] && build==0);
   w.workers[1].group.target=target;
   CvWorkerService::FinishCityJobAssignment(0,0,2,true);
   assert(!CvWorkerService::ReserveCityJob(w.workers[0],target,build));
   w.workers[1].group.target=NULL;
   GC.map.plots[link].improvement=1;
   GC.map.plots[link].wet=true;
   ++GC.turn;
  }
  assert(!CvWorkerService::ReserveCityJob(w.workers[1],target,build));
  GC.map.plots[6].improvement=2;GC.map.plots[6].wet=false;++GC.turn;
  assert(!CvWorkerService::ReserveCityJob(w.workers[1],target,build)); // Keep a useful improvement.
  GC.map.plots[6].improvement=NO_IMPROVEMENT;++GC.turn;
  assert(!CvWorkerService::ReserveCityJob(w.workers[0],target,build)); // Publishes a claim for worker 1.
  GC.map.plots[6].owner=1;
  int calls=w.workers[1].group.calls;
  assert(!CvWorkerService::ReserveCityJob(w.workers[1],target,build) && w.workers[1].group.calls==calls);
  puts("PASS irrigation demand: three-link bound, one buildable link at a time, completion, existing improvement, capture before A*");
 }
 puts("PASS city worker queue: nearest by road, cap of three, one exact confirmation, in-place builds, failures, completion, death and human exclusion");
}
'''
compile_and_run(fixture, 'city_worker_jobs')
