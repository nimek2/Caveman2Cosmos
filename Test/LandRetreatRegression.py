"""Exercise the production land refuge search with deterministic routes."""
from NativeRegression import ROOT, compile_and_run


fixture = r'''
#include <cassert>
#include <climits>
#include <cstdio>
#include <vector>
#include "NavalCommitment.h"
#include "StagingPathSearch.h"
#define MAX_INT INT_MAX
#define foreach_(decl,vec) for(size_t index=0;index<(vec).size();++index) for(bool once=true;once;) for(decl=(vec)[index];once;once=false)
typedef int PlayerTypes;
enum { NO_MISSIONAI=-1, MISSION_MOVE_TO=4, MOVE_IGNORE_DANGER=8 };
struct CvCity;
struct CvPlot {
 int x, cost, danger, turns, lower, work;
 bool connected, enemy, route, permissive, unsafe;
 CvCity* city;
 CvPlot():x(0),cost(100),danger(0),turns(1),lower(0),work(1),
  connected(true),enemy(false),route(true),permissive(false),unsafe(false),city(NULL){}
 int getX() const {return x;}
 int getY() const {return 0;}
 CvCity* getPlotCity() const {return city;}
 int getNumDefenders(int) const {return 4;}
 bool isVisibleEnemyUnit(const void*) const {return enemy;}
};
struct CvCity {
 CvPlot tile;
 int owner;
 bool primary;
 CvCity():owner(0),primary(true){tile.city=this;}
 const CvPlot* plot() const {return &tile;}
 int getOwner() const {return owner;}
 int getID() const {return tile.x;}
 bool area() const {return primary;}
};
struct CvMap {
 int type;
 std::vector<CvPlot*> plots;
 int getType() const {return type;}
 int plotNum(int x,int) const {return x;}
 CvPlot* plot(int x,int) const {return x>=0&&x<(int)plots.size()?plots[x]:NULL;}
};
struct Globals {
 CvMap map;
 int turn;
 const CvMap& getMap() const {return map;}
 const Globals& getGame() const {return *this;}
 int getGameTurn() const {return turn;}
} GC;
struct CvUnitAI;
typedef CvUnitAI CvUnit;
struct CvPlayerAI {
 std::vector<const CvCity*> towns;
 CvUnit* live;
 const std::vector<const CvCity*>& cities() const {return towns;}
 CvUnit* getUnit(int) const {return live;}
 bool AI_isPrimaryArea(bool value) const {return value;}
 int AI_getPlotDanger(const CvPlot* p) const {return p->danger;}
} player;
#define GET_PLAYER(x) ::player
struct PlotDangerCacheScope {explicit PlotDangerCacheScope(int){}};
int hopBuilds;
struct TenderLandHops;
struct TenderRoadGeometry {
 const TenderLandHops& workerHops(int,int) const;
 TenderRoadGeometry(int,int){}
 int estimate(const CvPlot* p,int,const void*,int,int&) const {return p->cost;}
};
struct TenderLandHops {
 enum { SEARCH_BUDGET=512 };
 void build(const TenderRoadGeometry&,int){++hopBuilds;}
};
const TenderLandHops& TenderRoadGeometry::workerHops(int p,int budget) const {
 assert(budget==TenderLandHops::SEARCH_BUDGET);static TenderLandHops h;h.build(*this,p);return h;
}
struct CvSelectionGroup {
 int calls,groupId,members,selected,flags;
 bool invisible,accept;
 CvPlot* end;
 std::vector<int> limits;
 CvSelectionGroup():calls(0),groupId(4),members(2),selected(-1),flags(0),invisible(false),accept(true),end(NULL){}
 int baseMoves() const {return 2;}
 int getNumUnits() const {return members;}
 int getCargo() const {return 0;}
 int AI_getMissionAIType() const {return NO_MISSIONAI;}
 bool alwaysInvisible() const {return invisible;}
 CvPlot* getPathFirstPlot() const {return end;}
 bool generatePath(const CvPlot*,const CvPlot* p,int flags,bool,int* turns,int limit,int,PathWorkBudget* budget){
  ++calls;limits.push_back(limit);
  if(budget->stop(p->work,p->work))return false;
  budget->consume(p->work,p->work);
  end=const_cast<CvPlot*>(p);
  *turns=p->turns;
  return (p->route||(flags==MOVE_IGNORE_DANGER&&p->permissive))&&*turns<=limit;
 }
 bool pushMissionInternal(int mission,int x,int,int f){
  assert(mission==MISSION_MOVE_TO);selected=x;flags=f;return accept;
 }
};
struct CvUnitAI {
 CvSelectionGroup group;
 CvPlot* origin;
 int m_aiNavalCommitment[NavalCommitment::COUNT];
 CvUnitAI():origin(NULL){std::fill(m_aiNavalCommitment,m_aiNavalCommitment+NavalCommitment::COUNT,0);}
 int getOwner() const {return 0;}
 int getTeam() const {return 0;}
 int getID() const {return 1;}
 int getX() const {return origin->x;}
 int getY() const {return 0;}
 int getGroupID() const {return group.groupId;}
 int AI_getUnitAIType() const {return 5;}
 bool isDelayedDeath() const {return false;}
 CvPlot* plot() const {return origin;}
 bool atPlot(const CvPlot* p) const {return p==origin;}
 CvSelectionGroup* getGroup() {return &group;}
 CvPlot* getPathEndTurnPlot() const {return group.end;}
 bool exposedToDanger(const CvPlot* p,int) const {return p->unsafe;}
 void AI_rememberNavalCommitment(int kind,const CvPlot* p,int flags){
  using namespace NavalCommitment;
  int* order=m_aiNavalCommitment;
  order[KIND]=kind;order[X]=p->x;order[Y]=0;order[MAP]=GC.map.type;
  order[ROLE]=AI_getUnitAIType();order[GROUP]=group.groupId;order[MEMBERS]=group.members;order[CARGO]=0;
  order[FLAGS]=flags;order[LAST_PLOT]=origin->x;order[PROGRESS_TURN]=GC.turn;
 }
 CvPlot* AI_landRetreatStep(const CvPlot*,int,int,PathWorkBudget&);
 bool AI_issueLandRetreat(const CvPlot*,int);
 bool AI_landRetreatToCity(bool,int,int,const CvCity*);
};
namespace ContractTravel {
 bool mayArrive(const CvUnitAI*,const CvPlot* p,int turns){return p->lower<=turns;}
}
namespace UnitTravelConnectivity {
 bool landUnitCanReach(const CvUnitAI*,const CvPlot* p){return p->connected;}
}
'''
fixture += (ROOT / 'Sources/CvLandRetreat.inl').read_text(encoding='latin1') + '\n'
fixture += r'''
struct World {
 CvPlot origin;
 CvCity cities[6];
 CvUnitAI unit;
 World(){
  player.towns.clear();player.live=&unit;hopBuilds=0;
  GC.map.plots.clear();GC.map.type=0;GC.turn=10;
  GC.map.plots.push_back(&origin);unit.origin=&origin;
  for(int i=0;i<6;++i){
   cities[i].tile.x=i+1;
   cities[i].tile.cost=(i+1)*100;
   GC.map.plots.push_back(&cities[i].tile);
   player.towns.push_back(&cities[i]);
  }
 }
 bool retreat(int limit=MAX_INT){return unit.AI_landRetreatToCity(false,limit,20,NULL);}
};
int main(){
 using namespace NavalCommitment;
 {
  World w;
  w.cities[0].tile.connected=false;
  w.cities[1].tile.danger=3;
  w.cities[4].tile.cost=10;
  assert(w.retreat()&&w.unit.group.selected==5&&w.unit.group.calls==1&&hopBuilds==1);
  assert(w.unit.m_aiNavalCommitment[KIND]==LAND_REFUGE);
  w.cities[2].tile.cost=1;
  assert(w.retreat()&&w.unit.group.selected==5&&w.unit.group.calls==2&&hopBuilds==1);
  w.cities[4].tile.danger=20;
  assert(w.retreat()&&w.unit.group.selected==3&&hopBuilds==2);
 }
 {
  World w;
  for(int i=0;i<6;++i){w.cities[i].tile.lower=4;w.cities[i].tile.turns=4;}
  assert(!w.retreat(1)&&w.unit.group.calls==0);
  assert(w.retreat()&&w.unit.group.calls==1&&w.unit.group.limits.back()==6);
 }
 {
  World w;
  for(int i=0;i<6;++i)w.cities[i].tile.route=false;
  w.cities[0].tile.permissive=true;
  assert(w.retreat(1)&&w.unit.group.flags==MOVE_IGNORE_DANGER&&w.unit.group.calls==3);
 }
 {
  World w;
  for(int i=0;i<6;++i)w.cities[i].tile.route=false;
  assert(!w.retreat()&&w.unit.group.calls==6);
  w.unit.group.calls=0;
  w.cities[0].tile.work=4001;
  assert(!w.retreat()&&w.unit.group.calls==1);
 }
 {
  World w;
  assert(w.retreat());
  w.cities[0].tile.work=4001;
  assert(!w.retreat()&&w.unit.m_aiNavalCommitment[KIND]==LAND_REFUGE);
  w.cities[0].tile.work=1;
  GC.turn+=3;
  w.cities[1].tile.cost=1;
  assert(w.retreat()&&w.unit.group.selected==2);
  w.unit.group.accept=false;
  assert(!w.retreat()&&w.unit.m_aiNavalCommitment[KIND]==NONE);
 }
 puts("PASS land refuge: hop ranking, disconnected and unsafe targets, cached order, route caps, emergency, shared work budget and stalled order");
}
'''
compile_and_run(fixture, 'land_retreat')
