"""Exercise the actual ranged merge selector with a counted path backend."""
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT / 'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
selector = function(source, 'bool CvUnitAI::AI_groupMergeRange(')
fixture = r"""
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include "StackPromotionMath.h"

#define PROFILE_FUNC()
#define foreach_(decl, values) for(size_t ix=0; ix<(values).size(); ++ix) for(bool once=true; once;) for(decl=(values)[ix]; once; once=false)
#define LOG_UNIT_BLOCK(level, body)
#define MAX_INT INT_MAX
typedef int UnitAITypes;
typedef int MissionAITypes;
enum { DOMAIN_LAND, DOMAIN_SEA, UNITAI_ATTACK, UNITAI_ATTACK_CITY, UNITAI_SETTLE,
       UNITAI_WORKER, NO_MISSIONAI, MISSIONAI_GROUP, MISSIONAI_WAIT_FOR_ESCORT,
       MISSION_MOVE_TO_UNIT, MISSION_SKIP };

int stepDistance(int x1, int y1, int x2, int y2) {
 return std::max(abs(x1-x2), abs(y1-y2));
}
int plotDistance(int x1, int y1, int x2, int y2) {
 return stepDistance(x1,y1,x2,y2);
}

struct CvUnit;
struct CvPlot;
std::vector<const CvPlot*> plots;
struct CvSelectionGroup {
 int size, speed, mission, issued, aidPreference;
 const CvUnit* previous;
 CvSelectionGroup(int n=2) : size(n), speed(2), mission(NO_MISSIONAI), issued(-1),
     aidPreference(0), previous(NULL) {}
 int getNumUnits() const { return size; }
 int baseMoves() const { return speed; }
 int AI_getMissionAIType() const { return mission; }
 const CvUnit* AI_getMissionAIUnit() const { return previous; }
 void pushMission(int, int, int, int, bool, bool, int) {}
 bool pushMissionInternal(int, int, int id, int, bool, bool, int, const CvPlot*, const CvUnit*, bool=false) {
  issued=id;
  return true;
 }
 void mergeIntoGroup(CvSelectionGroup* group) { issued=1000+group->size; }
};
struct CvPlot {
 int x, id, turns, land;
 bool connected, estimate, route;
 std::vector<const CvUnit*> members;
 CvPlot(int px, int pid, int t=1) : x(px), id(pid), turns(t), land(0),
     connected(true), estimate(true), route(true) { plots.push_back(this); }
 int getX() const { return x; }
 int getY() const { return 0; }
 int getArea() const { return land; }
 const std::vector<const CvUnit*>& units() const { return members; }
 std::vector<const CvPlot*> rect(int range, int) const {
  std::vector<const CvPlot*> result;
  for (size_t i=0;i<plots.size();++i)
   if (abs(plots[i]->x-x)<=range) result.push_back(plots[i]);
  return result;
 }
};
struct CvUnit {
 int id, owner, role;
 bool dead, allowed;
 CvPlot* tile;
 mutable CvSelectionGroup group;
 CvUnit(CvPlot& p, int i, int size) : id(i), owner(0), role(UNITAI_ATTACK_CITY),
     dead(false), allowed(true), tile(&p), group(size) { p.members.push_back(this); }
 int getOwner() const { return owner; }
 int getID() const { return id; }
 int AI_getUnitAIType() const { return role; }
 int getX() const { return tile->x; }
 int getY() const { return 0; }
 bool isDead() const { return dead; }
 const CvPlot* plot() const { return tile; }
 CvSelectionGroup* getGroup() const { return &group; }
};
struct Area { int getNumAIUnits(int, int) const { return 1; } } region;
struct CvUnitAI : CvUnit {
 int domain, probes[10], lastCap;
 bool human, aid;
 CvUnitAI(CvPlot& p) : CvUnit(p,0,2), domain(DOMAIN_LAND), lastCap(-1),
      human(false), aid(false) {
  role=UNITAI_ATTACK;
  for (int i=0;i<10;++i) probes[i]=0;
 }
 bool isCargo() const { return false; }
 bool isHuman() const { return human; }
 bool canMoveAllTerrain() const { return false; }
 int getDomainType() const { return domain; }
 const Area* area() const { return &region; }
 int baseMoves() const { return group.speed; }
 bool AI_canGroupWithAIType(int) const { return true; }
 bool AI_plotValid(const CvPlot*) const { return true; }
 bool AI_allowGroup(const CvUnit* unit, int wantRole, bool) const {
  return unit!=this && unit->owner==owner && !unit->dead && unit->allowed && unit->role==wantRole;
 }
 bool atPlot(const CvPlot* target) const { return target==tile; }
 bool generatePath(const CvPlot* target, int, bool, int* turns, int cap) {
  ++probes[target->id];
  lastCap=cap;
  *turns=target->turns;
  return target->route;
 }
 bool AI_groupMergeRange(int, int, bool, bool, bool);
};
namespace OffensiveStackBalance { bool offensive(int role) { return role==UNITAI_ATTACK; } }
namespace StackPromotions {
 bool eligible(const CvUnitAI& unit) { return unit.aid; }
 int mergePreference(const CvUnitAI& unit, const CvSelectionGroup& group, bool) {
  return eligible(unit) ? group.aidPreference : 0;
 }
}
namespace UnitTravelConnectivity {
 bool landUnitCanReach(const CvUnit*, const CvPlot* target) { return target->connected; }
}
namespace ContractTravel {
 bool mayArrive(const CvUnit*, const CvPlot* target, int) { return target->estimate; }
}
SELECTOR
int main() {
 {
  CvPlot home(0,0), remote(1,1);
  CvUnitAI actor(home);
  CvUnit local(home,1,3), large(remote,2,50);
  assert(actor.AI_groupMergeRange(UNITAI_ATTACK_CITY,5,true,true,false));
  assert(actor.group.issued==1003 && actor.probes[0]==0 && actor.probes[1]==0);
 }
 plots.clear();
 {
  CvPlot home(0,0), close(1,1), previous(3,2);
  CvUnitAI actor(home);
  CvUnit near(close,1,3), known(previous,2,4);
  actor.group.previous=&known;
  actor.group.mission=MISSIONAI_GROUP;
  assert(actor.AI_groupMergeRange(UNITAI_ATTACK_CITY,5,true,true,false));
  assert(actor.group.issued==2 && actor.probes[2]==1 && actor.probes[1]==0 && actor.lastCap==3);
  known.dead=true;
  assert(actor.AI_groupMergeRange(UNITAI_ATTACK_CITY,5,true,true,false));
  assert(actor.group.issued==1 && actor.probes[2]==1 && actor.probes[1]==1);
  known.dead=false;
  known.tile=NULL;
  assert(actor.AI_groupMergeRange(UNITAI_ATTACK_CITY,5,true,true,false));
  assert(actor.group.issued==1 && actor.probes[2]==1 && actor.probes[1]==2);
 }
 plots.clear();
 {
  CvPlot home(0,0), blocked(1,1), isolated(-1,2), slow(2,3), late(-2,4), good(3,5), far(4,6);
  CvUnitAI actor(home);
  blocked.route=false;
  isolated.connected=false;
  slow.estimate=false;
  late.turns=4;
  CvUnit old(blocked,1,3), duplicate(blocked,2,5), unreachable(isolated,3,6), tooSlow(slow,4,9),
      tooLate(late,5,10), first(good,6,8), best(good,7,10), tied(good,8,10), farther(far,9,50);
  actor.group.previous=&old;
  actor.group.mission=MISSIONAI_GROUP;
  assert(actor.AI_groupMergeRange(UNITAI_ATTACK_CITY,5,true,true,false));
  assert(actor.group.issued==7 && actor.lastCap==3);
  assert(actor.probes[1]==1 && actor.probes[2]==0 && actor.probes[3]==0 && actor.probes[4]==1);
  assert(actor.probes[5]==1 && actor.probes[6]==0);
 }
 plots.clear();
 {
  CvPlot home(0,0), remote(5,1,5);
  CvUnitAI actor(home);
  actor.role=UNITAI_WORKER;
  CvUnit close(home,1,3), bigger(remote,2,30), tied(remote,3,30);
  assert(actor.AI_groupMergeRange(UNITAI_ATTACK_CITY,5,true,true,false));
  assert(actor.group.issued==2 && actor.lastCap==7 && actor.probes[1]==1);
  const int localProbes=actor.probes[0], remoteProbes=actor.probes[1];
  actor.aid=true;
  assert(actor.AI_groupMergeRange(UNITAI_ATTACK_CITY,5,true,true,false));
  assert(actor.group.issued==1003 && actor.probes[0]==localProbes && actor.probes[1]==remoteProbes);
 }
 plots.clear();
 {
  CvPlot home(0,0), remote(1,1);
  CvUnitAI actor(home);
  CvUnit bigger(remote,1,4), supported(remote,2,3);
  supported.group.aidPreference=50;
  assert(actor.AI_groupMergeRange(UNITAI_ATTACK_CITY,5,true,true,false));
  assert(actor.group.issued==1 && actor.probes[1]==1);
  actor.aid=true;
  assert(actor.AI_groupMergeRange(UNITAI_ATTACK_CITY,5,true,true,false));
  assert(actor.group.issued==2 && actor.probes[1]==2);
 }
 puts("PASS actual merge selector: local first, retained/stale goal, filters before path, one probe per tile, score/ties, legacy range and Stack Promotions");
}
"""
compile_and_run(fixture.replace('SELECTOR', selector), 'group_merge_range')
