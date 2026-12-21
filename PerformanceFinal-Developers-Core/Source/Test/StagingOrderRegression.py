"""Run the production staging selector and exercise saved order invalidation."""
import subprocess

from NativeRegression import ROOT, compile_and_run, function


text = (ROOT / 'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
baseline = subprocess.check_output(
    ['git', 'show', '651c7a932:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
assert 'WRAPPER_READ_ARRAY(wrapper, "CvUnitAI", StagingPathSearch::ORDER_FIELDS, m_aiStagingOrder)' in text
assert 'WRAPPER_WRITE_ARRAY(wrapper, "CvUnitAI", StagingPathSearch::ORDER_FIELDS, m_aiStagingOrder)' in text

fixture = r'''
#include <cassert>
#include <climits>
#include <cstdio>
#include <map>
#include <vector>
#include "StagingPathSearch.h"
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define PROFILE(x)
#define OutputDebugString(x)
#define foreach_(decl,vec) for(size_t i=0;i<(vec).size();++i) for(bool once=true;once;) for(decl=(vec)[i];once;once=false)
typedef int PlayerTypes;
typedef int TeamTypes;
typedef int AreaAITypes;
enum { NO_TEAM=-1, NO_WARPLAN=-1, MAX_TEAMS=3, DOMAIN_LAND=0, DOMAIN_SEA=1,
       AREAAI_ASSAULT, AREAAI_ASSAULT_MASSING, UNITAI_ATTACK_CITY, UNITAI_ASSAULT_SEA,
       UNITAI_ESCORT_SEA, MISSION_MOVE_TO, MISSION_SKIP, MISSIONAI_GROUP, MISSIONAI_PICKUP,
       MOVE_IGNORE_DANGER, GAMEOPTION_COMBAT_SIZE_MATTERS };
int PUF_isAvailableUnitAITypeGroupie, PUF_isUnitAIType;
struct CvCity;
struct CvArea {
 int posture;
 CvArea():posture(0){}
 int getAreaAIType(int) const { return posture; }
} areaState;
struct CvPlot {
 int x, owner, turns;
 bool enemy, connected, safe, route;
 CvCity* city;
 CvPlot():x(0),owner(0),turns(1),enemy(false),connected(true),safe(true),route(true),city(NULL){}
 int getX() const { return x; }
 int getY() const { return 0; }
 int getOwner() const { return owner; }
 CvCity* getPlotCity() const { return city; }
 bool isVisibleEnemyUnit(const void*) const { return enemy; }
 int plotCount(int,int,int,void*,int) const { return 0; }
};
struct CvCity {
 CvPlot tile;
 int value;
 bool dangerous, visible;
 CvCity():value(100),dangerous(false),visible(false){tile.city=this;}
 int getID() const { return tile.x; }
 int getOwner() const { return tile.owner; }
 CvPlot* plot() { return &tile; }
 const CvPlot* plot() const { return &tile; }
 bool AI_isDanger() const { return dangerous; }
 bool isVisible(int,bool) const { return visible; }
 int AI_cityThreat(int) const { return value; }
 CvArea* area() const { return &areaState; }
 CvArea* waterArea() const { return NULL; }
};
struct CvTeamAI {
 int enemy,plan;
 bool war;
 CvTeamAI():enemy(NO_TEAM),plan(0),war(false){}
 bool isAlive() const { return true; }
 bool isAtWar() const { return war; }
 bool AI_isSneakAttackPreparing(int t) const { return t==enemy; }
 int AI_getWarPlan(int) const { return plan; }
 bool AI_isWaterAreaRelevant(CvArea*) const { return true; }
} team;
typedef CvTeamAI CvTeam;
#define GET_TEAM(x) team
struct CvUnitAI;
typedef CvUnitAI CvUnit;
struct Player {
 std::vector<CvCity*> owned;
 CvUnit* unit;
 const std::vector<CvCity*>& cities() const { return owned; }
 int AI_plotTargetMissionAIs(const CvPlot*,int) const { return 0; }
 int AI_plotTargetMissionAIsinCargoVolume(const CvPlot*,int) const { return 0; }
 CvUnit* getUnit(int) const { return unit; }
} player;
#define GET_PLAYER(x) player
struct Globals {
 int map,turn;
 const Globals& getMap() const { return *this; }
 const Globals& getGame() const { return *this; }
 int getType() const { return map; }
 int getGameTurn() const { return turn; }
 int plotNum(int x,int) const { return x; }
 bool isOption(int) const { return false; }
} GC;
struct CvSelectionGroup {
 int mission,groupId,members,issued,paths,floods;
 bool ready,accept;
 const CvPlot *target,*end,*step;
 CvSelectionGroup():mission(-1),groupId(7),members(4),issued(-1),paths(0),floods(0),
  ready(true),accept(true),target(NULL),end(NULL),step(NULL){}
 int getNumUnits() const { return members; }
 int AI_getMissionAIType() const { return mission; }
 const CvPlot* AI_getMissionAIPlot() const { return target; }
 CvUnit* AI_getMissionAIUnit() const { return NULL; }
 bool canAllMove() const { return ready; }
 bool generatePath(const CvPlot*,const CvPlot* p,int flags,bool reuse,int* turns,int limit,int,PathWorkBudget*){
  assert(flags==MOVE_IGNORE_DANGER&&reuse);
  ++paths;
  *turns=p->turns;
  end=step;
  return p->route&&*turns<=limit;
 }
 void pushMission(int type,int=-1,int=-1,int=0,bool=false,bool=false,int ai=-1,const CvPlot* p=NULL){
  issued=type;mission=ai;target=p;
 }
 bool pushMissionInternal(int type,int,int,int flags,bool,bool,int ai,const CvPlot* p){
  assert(flags==0);
  pushMission(type,-1,-1,0,false,false,ai,p);
  return accept;
 }
};
struct CvReachablePlotSet {
 CvSelectionGroup* group;
 CvReachablePlotSet(CvSelectionGroup* g,int):group(g){}
 void PopulateForTargets(const std::vector<CvPlot*>&) { ++group->floods; }
 struct const_iterator {
  const CvPlot* tile;
  explicit const_iterator(const CvPlot* p):tile(p){}
  bool operator!=(const const_iterator& rhs) const { return tile!=rhs.tile; }
  int stepDistance() const { return tile->turns; }
 };
 const_iterator find(CvPlot* p) const { return const_iterator(p->connected?p:NULL); }
 const_iterator end() const { return const_iterator(NULL); }
};
struct CvUnitAI {
 CvSelectionGroup group;
 CvPlot* position;
 int role,domain;
 bool human,cargo,npc,head;
 int m_aiStagingOrder[StagingPathSearch::ORDER_FIELDS];
 CvUnitAI():position(NULL),role(UNITAI_ATTACK_CITY),domain(DOMAIN_LAND),
  human(false),cargo(false),npc(false),head(true){
  std::fill(m_aiStagingOrder,m_aiStagingOrder+StagingPathSearch::ORDER_FIELDS,-1);
 }
 bool AI_issueStagingMission(const CvPlot*,const CvPlot*,bool);
 bool AI_moveToStagingCity();
 bool baseline();
 int getOwner() const { return 0; }
 int getID() const { return 1; }
 int getTeam() const { return 0; }
 int getX() const { return position->getX(); }
 int getY() const { return position->getY(); }
 int getGroupID() const { return group.groupId; }
 int getDomainType() const { return domain; }
 int AI_getUnitAIType() const { return role; }
 bool isHuman() const { return human; }
 bool isCargo() const { return cargo; }
 bool isNPC() const { return npc; }
 bool isGroupHead() const { return head; }
 bool atPlot(const CvPlot* p) const { return p==position; }
 CvPlot* plot() const { return position; }
 CvArea* area() const { return &areaState; }
 CvSelectionGroup* getGroup() { return &group; }
 CvPlot* getPathEndTurnPlot() { return const_cast<CvPlot*>(group.end); }
 bool exposedToDanger(const CvPlot* p,int) const { return !p->safe; }
};
namespace UnitTravelConnectivity {
 bool landUnitCanReach(const CvUnitAI*,const CvPlot* p,bool){return p->connected;}
}
namespace ContractTravel {
 bool mayArrive(const CvUnitAI*,const CvPlot* p,int turns){return p->turns<=turns;}
}
'''
fixture += function(text, 'bool CvUnitAI::AI_issueStagingMission(') + '\n'
fixture += function(text, 'bool CvUnitAI::AI_moveToStagingCity(') + '\n'
fixture += function(baseline, 'bool CvUnitAI::AI_moveToStagingCity(').replace(
    'CvUnitAI::AI_moveToStagingCity', 'CvUnitAI::baseline') + '\n'
fixture += r'''
struct World {
 CvUnitAI unit;
 CvPlot origin, step;
 CvCity first, second;
 World(){
  player.owned.clear();
  player.unit=&unit;
  GC.map=GC.turn=0;
  team=CvTeamAI();
  areaState=CvArea();
  unit.position=&origin;
  unit.group.step=&step;
  first.tile.x=11;first.value=200;
  second.tile.x=12;second.value=100;
  player.owned.push_back(&first);
  player.owned.push_back(&second);
 }
 void prime(){
  assert(unit.AI_moveToStagingCity());
  assert(unit.group.target==first.plot()&&unit.group.floods==1);
 }
};
int main(){
 int beforePaths=0, beforeFloods=0, beforeTarget=-1;
 {
  World control;
  control.second.value=control.first.value;
  for(int i=0;i<20;++i)assert(control.unit.baseline());
  beforePaths=control.unit.group.paths;
  beforeFloods=control.unit.group.floods;
  beforeTarget=control.unit.group.target->getX();
  assert(beforePaths==40&&beforeFloods==20);
 }
 {
  World candidate;
  candidate.second.value=candidate.first.value;
  for(int i=0;i<20;++i)assert(candidate.unit.AI_moveToStagingCity());
  assert(candidate.unit.group.target->getX()==beforeTarget);
  assert(candidate.unit.group.paths==21&&candidate.unit.group.floods==1);
  printf("Stable simulated order: exact probes %d -> %d; floods %d -> %d\n",
   beforePaths,candidate.unit.group.paths,beforeFloods,candidate.unit.group.floods);
 }
 {
  World world;
  world.prime();
  CvSelectionGroup& group=world.unit.group;
  const int initialPaths=group.paths;
  world.second.value=400;
  group.ready=false;
  assert(world.unit.AI_moveToStagingCity());
  assert(group.target==world.first.plot()&&group.issued==MISSION_SKIP&&group.paths==initialPaths);
  group.ready=true;
  for(int i=0;i<10;++i)assert(world.unit.AI_moveToStagingCity());
  assert(group.target==world.first.plot()&&group.floods==1&&group.paths==initialPaths+10);
  world.unit.position=world.first.plot();
  for(int i=0;i<10;++i)assert(world.unit.AI_moveToStagingCity());
  assert(group.target==world.first.plot()&&group.issued==MISSION_SKIP);
  assert(group.floods==1&&group.paths==initialPaths+10);
 }
 for(int change=0;change<13;++change){
  World world;
  world.prime();
  CvUnitAI& unit=world.unit;
  world.second.value=400;
  switch(change){
   case 0: ++unit.group.groupId; break;
   case 1: ++unit.group.members; break;
   case 2: ++unit.role; break;
   case 3: team.enemy=1; break;
   case 4: team.war=true; break;
   case 5: world.first.dangerous=true; break;
   case 6: world.first.visible=true; break;
   case 7: world.first.tile.connected=false; break;
   case 8: world.first.tile.route=false; break;
   case 9: world.first.tile.owner=1; player.owned.erase(player.owned.begin()); break;
   case 10: unit.group.mission=MISSIONAI_PICKUP; break;
   case 11: ++GC.map; break;
   case 12: GC.turn=3; break;
  }
  assert(unit.AI_moveToStagingCity());
  assert(unit.group.target==world.second.plot()&&unit.group.floods==2);
 }
 {
  World world;
  world.prime();
  world.unit.group.accept=false;
  assert(!world.unit.AI_moveToStagingCity());
  assert(world.unit.m_aiStagingOrder[StagingPathSearch::CITY]<0);
  world.unit.group.accept=true;
  assert(world.unit.AI_moveToStagingCity()&&world.unit.group.floods==2);
 }
 {
  World world;
  world.unit.human=true;
  world.prime();
  world.second.value=400;
  assert(world.unit.AI_moveToStagingCity());
  assert(world.unit.group.target==world.second.plot()&&world.unit.group.floods==2);
 }
 puts("PASS actual staging order: keep chosen city, one probe in transit, no probe at destination, 13 invalidations, failed order, human parity");
}
'''
compile_and_run(fixture, 'staging_order')
