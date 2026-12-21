"""Execute production's queue check and building deadline gate with VC71."""
from NativeRegression import ROOT, function, compile_and_run

cpp = (ROOT / 'Sources/CvCityAI.cpp').read_text(encoding='latin1')
chooser = function(cpp, 'bool CvCityAI::AI_chooseBuilding(')
scorer = function(cpp, 'bool CvCityAI::AI_scoreBuildingsFromListThreshold(')
deadline = scorer[scorer.index('int iTurnsLeft = -1;'):scorer.index('int64_t iValue = 0;')]
assert scorer.index(deadline) < scorer.index('AI_buildingValueThreshold(')
source = r"""
#include <algorithm>
#include <climits>
#include <cassert>
#include <cstdio>
#include <vector>
#define MAX_INT INT_MAX
#define PROFILE_EXTRA_FUNC()
#define NB_MAX_BUILDINGS 2
#define NO_ADVISOR -1
#define ORDER_CONSTRUCT 0
typedef int BuildingTypes;
typedef int PropertyTypes;
struct CvPlayer { int getCurrentEra() const { return 0; } } fixturePlayer;
#define GET_PLAYER(owner) fixturePlayer
struct Globals {
 const Globals& getGameSpeedInfo(int) const { return *this; }
 const Globals& getGame() const { return *this; }
 int getGameSpeedType() const { return 0; }
 int getHammerCostPercent() const { return 100; }
 int getSorenRandNum(int, const char*) const { return 50; }
} GC;
struct ScoredBuilding {
 BuildingTypes building;
 explicit ScoredBuilding(int id) : building(id) {}
};

struct CvCityAI {
 int queue, calls, valued, turnChecks, rushChecks, built;
 std::vector<int> orders;
 CvCityAI(int queueTurns) : queue(queueTurns), calls(0), valued(0), turnChecks(0), rushChecks(0), built(0) {}
 int getOwner() const { return 0; }
 int getTotalProductionQueueTurnsLeft() const { return queue; }
 int getProductionTurnsLeft(int id, int) { ++turnChecks; return id == 3 ? 20 : 3; }
 bool AI_canRushBuildingConstruction(int id) { ++rushChecks; return id == 3 && canRush; }
 int getProgressOnBuilding(int) const { return 0; }
 bool canRush;
 void pushOrder(int, int id, int, bool, bool, bool) { ++built; orders.push_back(id); queue += 2; }
 bool AI_chooseBuilding(int, int, int, int, bool, PropertyTypes);
 std::vector<ScoredBuilding> AI_bestBuildingsThreshold(int, int iMaxTurns, int, bool, int, bool, PropertyTypes) {
  ++calls;
  std::vector<ScoredBuilding> best;
  for (int eBuilding = 3; eBuilding >= 1; --eBuilding) {
   DEADLINE
   ++valued;
   if (iTurnsLeft < 0) iTurnsLeft = getProductionTurnsLeft(eBuilding, 0);
   best.push_back(ScoredBuilding(eBuilding));
  }
  return best;
 }
};
CHOOSER

int main() {
 CvCityAI full(6); full.canRush = true;
 assert(!full.AI_chooseBuilding(0, 5, 0, -1, false, 0));
 assert(full.calls == 0 && full.valued == 0 && full.built == 0);

 CvCityAI shortDeadline(3); shortDeadline.canRush = false;
 assert(shortDeadline.AI_chooseBuilding(0, 3, 0, -1, false, 0));
 assert(shortDeadline.calls == 1 && shortDeadline.turnChecks == 3 && shortDeadline.rushChecks == 1);
 assert(shortDeadline.valued == 2 && shortDeadline.orders.size() == 1 && shortDeadline.orders[0] == 2);

 CvCityAI rush(0); rush.canRush = true;
 assert(rush.AI_chooseBuilding(0, 3, 0, -1, false, 0));
 assert(rush.valued == 3 && rush.rushChecks == 1 && rush.orders[0] == 3);

 CvCityAI noDeadline(0); noDeadline.canRush = false;
 assert(noDeadline.AI_chooseBuilding(0, MAX_INT, 0, -1, false, 0));
 assert(noDeadline.valued == 3 && noDeadline.rushChecks == 0 && noDeadline.orders[0] == 3);

 CvCityAI failedRoll(0); failedRoll.canRush = true;
 assert(!failedRoll.AI_chooseBuilding(0, 3, 0, 40, false, 0));
 assert(failedRoll.calls == 1 && failedRoll.built == 0);
 printf("PASS city production: full queue skips scoring, deadline rejects long build, rush and unrestricted builds survive, odds stop the queue\n");
}
"""
compile_and_run(source.replace('CHOOSER', chooser).replace('DEADLINE', deadline), 'city_production_deadline')
