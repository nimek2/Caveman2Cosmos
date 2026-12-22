"""Execute the retained-order and incoming-army checks from the AI."""
from pathlib import Path
from NativeRegression import function, compile_and_run

root = Path(__file__).resolve().parents[1]
unit = (root / "Sources/CvUnitAI.cpp").read_text(encoding="latin1")
player = (root / "Sources/CvPlayerAI.cpp").read_text(encoding="latin1")
group = (root / "Sources/CvSelectionGroup.cpp").read_text(encoding="latin1")
header = (root / "Sources/StagingPathSearch.h").read_text().replace("#pragma once", "")

attack = function(unit, "void CvUnitAI::AI_attackCityMove()")
start = attack.index("if (pTargetCity == NULL && !isNPC()")
end = attack.index("\n\tif (pTargetCity != NULL)", start)
assert "remember ? pTargetCity->plot() : NULL" in function(unit, "bool CvUnitAI::AI_goToTargetCity(")
assert "AI_setMissionAI(NO_MISSIONAI, NULL, NULL);" in function(group, "bool CvSelectionGroup::continueMission(")

fixture = r"""
#include <vector>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#define PROFILE_FUNC()
enum {DOMAIN_LAND, MISSIONAI_ASSAULT, MISSIONAI_LOAD_ASSAULT, NO_MISSIONAI, MOVE_THROUGH_ENEMY, MAX_INT=2147483647};
struct CvCity;
struct UnitMovementProfile {};
enum { NO_ROUTE=-1 };
int costs=0;
struct CvUnit {
 int bonus=0;
 int maxMoves() const {return 2;}
 bool hasSamePathCostTraits(const CvUnit& other) const {return bonus==other.bonus;}
};
struct CvPlot {
 int occupants=0, cost=1, rail=NO_ROUTE;
 int getRailRouteType() const {return rail;}
 int getNumUnits() const {return occupants;}
 static void NextCachePathEpoch() {}
 int movementCost(const CvUnit* u,const CvPlot*) const {++costs;return cost+u->bonus;}
 int x; CvCity* city;
 int getX() const { return x; }
 int getY() const { return 0; }
 CvCity* getPlotCity() const { return city; }
};
struct CvCity {
 CvPlot tile;
 bool valid;
 int getX() const { return tile.x; }
 int getY() const { return 0; }
};
struct CvPath {
 std::vector<const CvPlot*> nodes;
 struct const_iterator {
  const CvPlot* const* p;
  const CvPlot* plot() const {return *p;}
  void operator++(){++p;}
  bool operator!=(const const_iterator& other)const{return p!=other.p;}
 };
 const_iterator begin()const{return {nodes.data()};}
 const_iterator end()const{return {nodes.data()+nodes.size()};}
 const CvPlot* lastPlot()const{return nodes.back();}
};
HEADER
int pathCalls;
struct CvSelectionGroup {
 int mission, size, actualTurns, lowerBound, work; bool allMove;
 CvPlot origin; const CvPlot* target; CvUnit head;
 int AI_getMissionAIType() const { return mission; }
 const CvPlot* AI_getMissionAIPlot() const { return target; }
 void AI_setMissionAI(int newMission, const CvPlot* plot, const CvUnit*) { mission=newMission;target=plot; }
 const CvPlot* shared=NULL;
 const CvPlot* middle=NULL;
 const UnitMovementProfile* profile=NULL;
 int remaining=2;
 bool blocked=false, stop=false, war=false, human=false;
 mutable CvPath path;
 const CvPlot* plot() const { return shared ? shared : &origin; }
 const CvPath& getPath()const{return path;}
 int getDomainType() const {return DOMAIN_LAND;}
 bool isHuman() const {return human;}
 const UnitMovementProfile* uniformMovementProfile()const{return profile;}
 int movesLeft()const{return remaining;}
 std::vector<const CvUnit*> units()const{return {&head};}
 int getNumUnits() const { return size; }
 bool canAllMove() const { return allMove; }
 const CvUnit* getHeadUnit() const { return &head; }
 bool generatePath(const CvPlot*,const CvPlot*,int,bool,int* turns,int limit,int,PathWorkBudget* budget) const {
  ++pathCalls;
  if (budget && budget->stop(work,work)) return false;
  if (budget) budget->consume(work,work);
  if (middle) path.nodes={plot(),middle,target};
  *turns=actualTurns;
  return actualTurns<=limit;
 }
};
int checks=0;
bool NewPathDestValid(const CvSelectionGroup* group,int,int,int,bool& war){war=group->war;return true;}
bool NewPathTurnEndValidityCheckRequired(const CvSelectionGroup* group,int){return group->stop;}
bool NewPathValidFunc(const CvSelectionGroup* g,int,int,int,int,int,bool,bool end,int,bool&){
 ++checks;return !g->blocked && !(g->stop && end);
}
#define foreach_(item, range) for(item : range)
#include "IncomingPaths.h"
const CvSelectionGroup* observed;
namespace ContractTravel {
 bool mayArrive(const CvUnit* unit, const CvPlot*, int limit) {
  if(!observed)return true;
  assert(unit==observed->getHeadUnit());
  return observed->lowerBound<=limit;
 }
}
int stepDistance(int x,int,int other,int) { return abs(x-other); }
struct CvPlayerAI {
 std::vector<const CvSelectionGroup*> list;
 const std::vector<const CvSelectionGroup*>& groups() const { return list; }
 int AI_cityTargetUnitsByPath(const CvCity*, const CvSelectionGroup*, int, int, PathWorkBudget*) const;
};
struct CvUnitAI {
 CvSelectionGroup group;
 CvCity* replacement;
 int picks;
 bool cargo;
 bool isCargo() const { return cargo; }
 bool isNPC() const { return false; }
 bool isHuman() const { return false; }
 int getDomainType() const { return DOMAIN_LAND; }
 CvSelectionGroup* getGroup() { return &group; }
 bool AI_isCachedTargetCityValid(CvCity* city,bool) { return city && city->valid; }
 CvCity* AI_pickTargetCity(int,int,bool) { ++picks;return replacement; }
 CvCity* choose(CvCity* pTargetCity, bool bHuntBarbs) {
  RETAIN
  return pTargetCity;
 }
};
METHOD
int main() {
 CvCity first, second;
 first.tile.x=0; first.tile.city=&first; first.valid=true;
 second.tile.x=1; second.tile.city=&second; second.valid=true;
 CvUnitAI actor; actor.replacement=&second; actor.picks=0; actor.cargo=false;
 actor.group.AI_setMissionAI(MISSIONAI_ASSAULT,&first.tile,NULL);
 for(int i=0;i<10000;++i) assert(actor.choose(NULL,false)==&first);
 assert(actor.picks==0);
 assert(actor.choose(&second,false)==&second && actor.picks==0);
 first.valid=false;
 assert(actor.choose(NULL,false)==&second && actor.picks==1);
 assert(actor.group.target==NULL && actor.group.mission==NO_MISSIONAI);
 first.valid=true;
 actor.group.AI_setMissionAI(MISSIONAI_LOAD_ASSAULT,&first.tile,NULL);
 assert(actor.choose(NULL,false)==&first && actor.picks==1);
 actor.cargo=true;
 assert(actor.choose(NULL,false)==&second && actor.picks==2);

 CvPlayerAI player;
 CvSelectionGroup incoming;
 incoming.size=9; incoming.allMove=true;incoming.actualTurns=3;incoming.lowerBound=3;incoming.work=4;
 incoming.target=&second.tile; observed=&incoming;
 for(int i=0;i<12;++i) player.list.push_back(&incoming);
 pathCalls=0;
 assert(player.AI_cityTargetUnitsByPath(&first,NULL,3,12,NULL)==18 && pathCalls==2);
 incoming.allMove=false;pathCalls=0;
 assert(player.AI_cityTargetUnitsByPath(&first,NULL,3,12,NULL)==0 && pathCalls==0);
 incoming.allMove=true;pathCalls=0;
 PathWorkBudget budget(6,6);
 assert(player.AI_cityTargetUnitsByPath(&first,NULL,3,12,&budget)==9 && !budget.available() && pathCalls==2);
 observed=NULL;
 CvPlot startTile,mid; startTile.x=3;startTile.occupants=100;mid.x=2;
 UnitMovementProfile profiles[3];
 incoming.size=1;incoming.shared=&startTile;incoming.middle=&mid;incoming.actualTurns=0;
 std::vector<CvSelectionGroup> army(100,incoming);
 player.list.clear();
 for(int i=0;i<100;++i){army[i].profile=profiles;player.list.push_back(&army[i]);}
 for(int kinds=1;kinds<=3;kinds+=2){
  for(int i=0;i<100;++i)army[i].profile=&profiles[i%kinds];
  pathCalls=checks=costs=0;
  assert(player.AI_cityTargetUnitsByPath(&first,NULL,0,100,NULL)==100);
  assert(pathCalls==kinds && checks==2*(100-kinds));
  assert(costs==2*kinds);
  printf("PASS 100 groups, profiles=%d searches=%d edge validations=%d replay cost calls=%d\n",kinds,pathCalls,checks,costs);
 }
 player.list.resize(3);
 army[1]=army[2]=army[0];
 startTile.rail=mid.rail=1;
 costs=pathCalls=0;
 assert(player.AI_cityTargetUnitsByPath(&first,NULL,0,100,NULL)==3 && costs==3 && pathCalls==1);
 startTile.rail=mid.rail=NO_ROUTE;
 army[2].head.bonus=1;army[2].actualTurns=9;
 costs=pathCalls=0;
 assert(player.AI_cityTargetUnitsByPath(&first,NULL,0,100,NULL)==2 && costs==3 && pathCalls==2);
 player.list.resize(2);
 for(int mode=0;mode<8;++mode){
  pathCalls=0;
  CvSelectionGroup& secondGroup=army[1];
  secondGroup=army[0];secondGroup.actualTurns=9;
  if(mode==0)secondGroup.blocked=true;
  if(mode==1)secondGroup.war=true;
  if(mode==2)secondGroup.remaining=1;
  if(mode==3)secondGroup.profile=NULL;
  if(mode==4)secondGroup.human=true;
  if(mode==5)secondGroup.stop=true;
  if(mode==6)mid.cost=2;
  if(mode==7)secondGroup.shared=&mid;
  assert(player.AI_cityTargetUnitsByPath(&first,NULL,0,100,NULL)==1 && pathCalls==2);
  mid.cost=1;
 }
 army[1]=army[0];
 army[0].actualTurns=9;
 pathCalls=0;
 assert(player.AI_cityTargetUnitsByPath(&first,NULL,0,100,NULL)==1 && pathCalls==2);
 army[0].actualTurns=0;
 PathWorkBudget tight(5,5);pathCalls=0;
 assert(player.AI_cityTargetUnitsByPath(&first,NULL,0,100,&tight)==1 && pathCalls==1 && !tight.available());
 puts("PASS retained assault objective, invalidation, arrival bounds, threshold stop and shared search budget");
}
"""
fixture = fixture.replace("HEADER", header).replace("RETAIN", attack[start:end])
method = function(player, "int CvPlayerAI::AI_cityTargetUnitsByPath(").replace(
    "foreach_(const CvSelectionGroup * pLoopSelectionGroup, groups())\n\t{",
    "for (size_t i=0; i<groups().size(); ++i)\n\t{\n\t\tconst CvSelectionGroup* pLoopSelectionGroup = groups()[i];")
assert "foreach_" not in method
fixture = fixture.replace("METHOD", method)
compile_and_run(fixture, "assault_order_budget")
