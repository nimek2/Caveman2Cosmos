"""Compare actual AI selectors against the immediate performance baseline."""
import ast
import subprocess
from NativeRegression import ROOT, compile_and_run, function

before = subprocess.check_output(
    ['git', 'show', 'af0276908:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
after = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')

tree = ast.parse((ROOT/'Test/PropertyConstructPathRegression.py').read_text())
construct = next(ast.literal_eval(node.value) for node in tree.body
                 if isinstance(node, ast.Assign) and any(
                     isinstance(t, ast.Name) and t.id == 'fixture' for t in node.targets))
construct = construct.replace(
    'int legacy(int,int,int,int,bool,CvPlot*&,CvPlot*&,CvUnitAI*&,BuildingTypes&);',
    'int legacy(int,int,int,int,bool,CvPlot*&,CvPlot*&,CvUnitAI*&,BuildingTypes&,bool);')
construct = construct.replace(
    'int roll;int getSorenRandNum(int,const char*)const{return roll;}',
    'int roll;mutable int reads;int getSorenRandNum(int,const char*)const{++reads;return roll;}')
# The comparison baseline still has optional doctrines. Exercise the common
# construction policy with that feature disabled.
construct += '''
namespace DoctrinePromotions {
 bool isFoundation(BuildingTypes){return false;}
 int foundingValue(const CvUnitAI&,BuildingTypes){assert(false);return 0;}
}
'''
for source, name in ((before, 'legacy'), (after, 'updated')):
    construct += function(source, 'int CvUnitAI::getBestConstructValue(').replace(
        'CvUnitAI::getBestConstructValue', 'CvUnitAI::'+name).replace('stdext::hash_map','std::map')+'\n'
construct += r'''
static unsigned state=13941;
int rnd(int n){state=state*1664525U+1013904223U;return (state>>8)%n;}
int main(){
 long beforePaths=0,afterPaths=0;int missions=0,savedCases=0;
 for(int trial=0;trial<40000;++trial){
  std::vector<CvCity> cities(1+rnd(28));player.towns.clear();planned.clear();
  for(size_t i=0;i<cities.size();++i){
   CvCity& c=cities[i];c.tile.id=i;c.tile.owner=rnd(2);c.tile.turns=rnd(40);
   c.tile.minimumTurns=rnd(c.tile.turns+1);c.tile.enemy=rnd(20)==0;c.tile.reachable=rnd(4)!=0;
   c.pop=1+rnd(100);
   for(int b=0;b<8;++b){c.built[b]=rnd(3)==0;c.legal[b]=rnd(4)!=0;c.values[b]=rnd(150)-20;}
   player.towns.push_back(&c);
  }
  cities[0].tile.turns=cities[0].tile.minimumTurns=0;
  for(int b=0;b<8;++b){
   player.legal[b]=rnd(4)!=0;player.needed[b]=rnd(5);player.count[b]=rnd(5);
  }
  CvUnitAI u,reserved;u.location=cities[0].plot();reserved.location=cities.back().plot();
  u.role=rnd(2)?UNITAI_SUBDUED_ANIMAL:rnd(4);u.domain=u.role==UNITAI_SUBDUED_ANIMAL?DOMAIN_LAND:rnd(2);
  u.local=rnd(2)!=0;
  for(int b=0;b<8;++b)if(rnd(2))u.info.buildings.push_back(b);
  for(size_t i=0;i<cities.size();++i)for(int b=0;b<8;++b)
   if(rnd(20)==0)planned[CityConstruct(cities[i].plot(),b)]=&reserved;
  int maxCount=1+rnd(15),single=1+rnd(7),decay=rnd(2)?0:50,threshold=rnd(75);
  bool same=rnd(2)!=0;GC.game.roll=rnd(100);
  CvPlot *ac=NULL,*ae=NULL,*bc=NULL,*be=NULL;CvUnitAI *au=NULL,*bu=NULL;int ab=-1,bb=-1;
  paths=orders=GC.game.reads=0;
  int av=u.legacy(maxCount,single,decay,threshold,same,ac,ae,au,ab,false);
  const int basePaths=paths,baseOrders=orders,baseReads=GC.game.reads;
  paths=orders=GC.game.reads=0;
  int bv=u.updated(maxCount,single,decay,threshold,same,bc,be,bu,bb);
  assert(av==bv&&ac==bc&&ae==be&&au==bu&&ab==bb);
  assert(orders==baseOrders&&GC.game.reads==baseReads&&paths<=basePaths);
  if(u.domain!=DOMAIN_LAND)assert(paths==basePaths);
  missions+=av>0;savedCases+=paths<basePaths;beforePaths+=basePaths;afterPaths+=paths;
 }
 assert(missions>0&&savedCases>0);
 printf("PASS 40000 construction selectors, %d choices; same building/city/score/step/reservation/RNG reads; path calls %ld -> %ld\n",
    missions,beforePaths,afterPaths);
}
'''
compile_and_run(construct, 'construction_preflight')

retreat = r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <climits>
#include "NavalRefugePathLimit.h"
#define PROFILE_FUNC()
#define AI_PERF_SCOPE(x)
#define FAssert(x) assert(x)
#define MAX_INT INT_MAX
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
enum {DOMAIN_LAND,DOMAIN_SEA,UNITAI_GENERAL,UNITAI_SETTLE,UNITAI_SETTLER_SEA,
      MISSION_SKIP,MISSION_MOVE_TO,MOVE_IGNORE_DANGER=8};
struct CvCity;
struct CvPlot {
 int id,danger,turns,minimumTurns; bool enemy,connected,cautious,permissive,unsafe;
 CvPlot *end;
 CvCity* city;
 CvCity* getPlotCity() const{return city;}
 bool isVisibleEnemyUnit(const void*) const{return enemy;}
 int getNumDefenders(int) const{return 2;}
 int getX() const{return id;}int getY() const{return 0;}
};
struct CvCity {
 CvPlot tile;bool owned,primary,airlift;int settlers,transports;
 CvPlot* plot() const{return const_cast<CvPlot*>(&tile);}
 int getOwner() const{return owned?0:1;}int getTeam() const{return getOwner();}
 const CvCity* area() const{return this;}
 int getMaxAirlift() const{return airlift?1:0;}
};
struct Player {
 std::vector<const CvCity*> towns;
 const std::vector<const CvCity*>& cities() const{return towns;}
 bool AI_isPrimaryArea(const CvCity* city) const{return city->primary;}
 int AI_getPlotDanger(const CvPlot* p) const{return p->danger;}
 int AI_totalAreaUnitAIs(const CvCity* city,int ai) const{return ai==UNITAI_SETTLE?city->settlers:city->transports;}
} player;
#define GET_PLAYER(x) player
struct Group {
 bool allTerrain,defend,invisible;CvPlot* first;int mission,x,flags;
 Group():first(NULL),mission(-1),x(-1),flags(0){}
 bool canDefend() const{return defend;}bool canMoveAllTerrain() const{return allTerrain;}
 bool alwaysInvisible() const{return invisible;}CvPlot* getPathFirstPlot() const{return first;}
 bool pushMissionInternal(int m,int px,int,int f){mission=m;x=px;flags=f;return true;}
 void pushMission(int m){mission=m;}
};
struct CvReachablePlotSet {
 bool permissive;
 CvReachablePlotSet(Group*,int f):permissive(f!=0){}
 void PopulateForTargets(const std::vector<CvPlot*>&,int){}
 int find(const CvPlot* p) const{return (permissive?p->permissive:p->cautious)?1:0;}
 int end() const{return 0;}
};
#include "NavalCommitment.h"
struct Unit {
 Group group;CvPlot* origin;CvPlot* end;int calls,work,domain,role,commitment,commitFlags,detached;
 int m_aiNavalCommitment[NavalCommitment::COUNT];
 bool human,defend;
 Unit():origin(NULL),end(NULL),calls(0),work(0),commitment(-1),commitFlags(0),detached(0){
  std::fill(m_aiNavalCommitment,m_aiNavalCommitment+NavalCommitment::COUNT,NavalCommitment::NONE);
 }
 CvPlot* plot() const{return origin;}int getOwner() const{return 0;}int getTeam() const{return 0;}
 int getDomainType() const{return domain;}int AI_getUnitAIType() const{return role;}
 bool isHuman() const{return human;}bool canDefend() const{return defend;}
 // Exercise the unchanged fallback; LandRetreatRegression covers standard AI.
 bool isNPC() const{return true;}bool isCargo() const{return false;}bool isGroupHead() const{return true;}
 bool AI_landRetreatToCity(bool,int,int,const CvCity*){assert(false);return false;}
 Group* getGroup(){return &group;}bool atPlot(const CvPlot* p) const{return p==origin;}
 bool exposedToDanger(const CvPlot* p,int) const{return p->unsafe;}
 void AI_rememberNavalCommitment(int,const CvPlot* p,int f){commitment=p->id;commitFlags=f;}
 void joinGroup(Group*){++detached;}
 int AI_searchRange(int turns) const{return turns;}
 bool generatePath(CvPlot* p,int flags,bool,int* turns,int cap){
  ++calls;work+=1+std::min(p->turns,cap);
  if(!p->connected||!(flags?p->permissive:p->cautious)||p->turns>cap)return false;
  *turns=p->turns;end=p->end;group.first=p;return true;
 }
 CvPlot* getPathEndTurnPlot() const{return end;}
 bool before(bool,bool,int);
 bool after(bool,bool,int);
};
namespace UnitTravelConnectivity {
 bool landUnitCanReach(const Unit*,const CvPlot* p){return p->connected;}
 bool seaUnitCanReach(const Unit* u,const CvPlot* p){return u->domain!=DOMAIN_SEA||p->connected;}
}
namespace ContractTravel {
 bool mayArrive(const Unit* u,const CvPlot* p,int cap){
  return u->human||u->domain!=DOMAIN_LAND||u->group.allTerrain||p->minimumTurns<=cap;
 }
}
'''
for source, name in ((before, 'before'), (after, 'after')):
    retreat += function(source, 'bool CvUnitAI::AI_retreatToCity(').replace(
        'CvUnitAI::AI_retreatToCity', 'Unit::'+name)+'\n'
retreat += r'''
static unsigned state=8841;
int rnd(int n){state=state*1664525U+1013904223U;return (state>>8)%n;}
int main(){
 long callsA=0,callsB=0,workA=0,workB=0;int missions=0;
 for(int trial=0;trial<40000;++trial){
  std::vector<CvCity> cities(1+rnd(42));player.towns.clear();Unit a;
  a.human=rnd(8)==0;a.domain=rnd(4)?DOMAIN_LAND:DOMAIN_SEA;a.role=rnd(4)?UNITAI_GENERAL:UNITAI_SETTLER_SEA;
  a.group.defend=rnd(2)!=0;a.group.invisible=rnd(8)==0;a.group.allTerrain=rnd(12)==0;a.defend=rnd(2)!=0;
  for(size_t i=0;i<cities.size();++i){
   CvCity& c=cities[i];CvPlot& p=c.tile;p.id=i;p.danger=rnd(30)-6;p.turns=rnd(20);
   p.minimumTurns=rnd(p.turns+1);p.enemy=rnd(10)==0;p.connected=rnd(5)!=0;
   p.cautious=rnd(3)!=0;p.permissive=p.cautious||rnd(3)!=0;p.unsafe=rnd(3)==0;
   p.end=rnd(2)?&p:&cities[rnd(cities.size())].tile;p.city=&c;
   c.primary=rnd(2)!=0;c.airlift=rnd(2)!=0;c.owned=true;c.settlers=rnd(4);c.transports=rnd(4);
   player.towns.push_back(&c);
  }
  a.origin=cities[0].plot();
  a.origin->city=rnd(5)==0?&cities[0]:NULL;
  if(a.origin->city)a.origin->city->owned=rnd(5)!=0;
  Unit b=a;
  bool primary=rnd(2)!=0,airlift=rnd(2)!=0;int limit=rnd(10)==0?MAX_INT:rnd(14);
  bool x=a.before(primary,airlift,limit),y=b.after(primary,airlift,limit);
  assert(x==y&&a.group.mission==b.group.mission&&a.group.x==b.group.x&&a.group.flags==b.group.flags);
  assert(a.commitment==b.commitment&&a.commitFlags==b.commitFlags&&a.detached==b.detached);
  assert(b.calls<=a.calls);if(a.human||a.domain==DOMAIN_SEA||a.group.allTerrain)assert(a.calls==b.calls);
  missions+=x;callsA+=a.calls;callsB+=b.calls;workA+=a.work;workB+=b.work;
 }
 assert(missions>0&&callsB<callsA&&workB<workA);
 printf("PASS 40000 retreat selectors, %d missions; same target/step/danger flags/escort; path calls %ld -> %ld; search-work proxy %ld -> %ld\n",
     missions,callsA,callsB,workA,workB);
}
'''
compile_and_run(retreat, 'retreat_preflight')
