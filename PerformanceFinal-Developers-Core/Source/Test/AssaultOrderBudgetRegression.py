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
struct CvPlot {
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
struct CvUnit {};
HEADER
int pathCalls;
struct CvSelectionGroup {
 int mission, size, actualTurns, lowerBound, work; bool allMove;
 CvPlot origin; const CvPlot* target; CvUnit head;
 int AI_getMissionAIType() const { return mission; }
 const CvPlot* AI_getMissionAIPlot() const { return target; }
 void AI_setMissionAI(int newMission, const CvPlot* plot, const CvUnit*) { mission=newMission;target=plot; }
 const CvPlot* plot() const { return &origin; }
 int getNumUnits() const { return size; }
 bool canAllMove() const { return allMove; }
 const CvUnit* getHeadUnit() const { return &head; }
 bool generatePath(const CvPlot*,const CvPlot*,int,bool,int* turns,int limit,int,PathWorkBudget* budget) const {
  ++pathCalls;
  if (budget && budget->stop(work,work)) return false;
  if (budget) budget->consume(work,work);
  *turns=actualTurns;
  return actualTurns<=limit;
 }
};
const CvSelectionGroup* observed;
namespace ContractTravel {
 bool mayArrive(const CvUnit* unit, const CvPlot*, int limit) {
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
