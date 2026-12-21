"""Actual minimum-city/fort selection, native VC71, against the preceding commit."""
import re
import subprocess
from PerformancePortTestSupport import ROOT, function, compile_and_run

BASE='5b2b72bb5'
old=subprocess.check_output(['git','show',BASE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
old=old.replace("getMilitaryImprovementType","getImprovementType")
cpp=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')

def extract(text,signature,name):
    s=function(text,signature).replace(signature,signature.replace(signature.split('::')[1].split('(')[0],name))
    return re.sub(r'foreach_\(const CvCity \* pLoopCity, GET_PLAYER\(getOwner\(\)\).cities\(\)\)\s*\{',
                  'for(size_t ci=0;ci<player.cities().size();++ci){const CvCity* pLoopCity=player.cities()[ci];',s)

fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#include "HEADER"
#include "POSTHEADER"
#define CURRENT_MAP 0
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define FAssert(x) assert(x)
#define PATH_OPP_DEFENDER_REASON(a,b)
#define PATH_OPP_DEFENSE(a,b)
#define PATH_OPP_DEFENDER_OUTCOME(a)
#define PATH_OPP_DEFENDER_CHECK(a,b) (b)
enum {NO_IMPROVEMENT=-1,DOMAIN_LAND=1,DOMAIN_SEA=2,PUF_isUnitAIType=3,UNITAI_CITY_DEFENSE=4,PUF_isCityAIType=5,
 MISSIONAI_GUARD_CITY=6,MISSIONAI_GUARD_BONUS=7,MISSION_SKIP=8,MISSION_MOVE_TO=9,NO_TEAM=-1};
typedef int ImprovementTypes;
struct CvCity;struct CvUnitAI;
static long validCalls=0,pathCalls=0,countCalls=0,repairs=0;
struct CvPlot {
 int id,x,y,owner,improvement,defenders,targets,otherDistance,turns;bool valid,enemy,reachable;mutable bool missingRole;
 CvCity* city;void* land;
 int getOwner()const{return owner;}int getImprovementType()const{return improvement;}
 int getX()const{return x;}int getY()const{return y;}CvCity* getPlotCity()const{return city;}
 bool isVisibleEnemyUnit(const CvUnitAI*)const{return enemy;}
 int plotCount(int,int,int,void*,int)const{++countCalls;if(missingRole){missingRole=false;++repairs;}return defenders;}
};
struct CvCity {
 CvPlot* tile;int needed,acquired;bool occupation;
 CvPlot* plot()const{return tile;}int getOwner()const{return tile->owner;}int AI_minDefenders()const{return needed;}
 int getX()const{return tile->x;}int getY()const{return tile->y;}void* area()const{return tile->land;}
 int getGameTurnAcquired()const{return acquired;}bool isOccupation()const{return occupation;}
};
struct Group {
 int mission,target,destination,garrison;bool allTerrain,accept;
 void pushMission(int m,int=-1,int=-1,int=0,bool=false,bool=false,int=-1,const CvPlot* p=NULL){mission=m;target=p?p->id:-1;destination=-1;}
 bool pushMissionInternal(int m,int x,int y,int,bool,bool,int,const CvPlot* p){mission=m;target=p?p->id:-1;destination=x*10000+y;return accept;}
 void AI_setAsGarrison(const CvCity* c){garrison=c->tile->id;}
 bool canMoveAllTerrain()const{return allTerrain;}
 bool operator==(const Group& b)const{return mission==b.mission&&target==b.target&&destination==b.destination&&garrison==b.garrison;}
};
struct Player {
 std::vector<const CvCity*> towns;const std::vector<const CvCity*>& cities()const{return towns;}
 int owner;mutable AIPlotCandidateIndex m_defensivePostCandidates;
 const std::vector<int>& getDefensivePostPlotIndices()const;
 std::vector<int> improvementCounts;int getImprovementCount(int i)const{return improvementCounts[i];}
 int AI_plotTargetMissionAIs(const CvPlot* p,int,const Group*,int=0,int* d=NULL)const{if(d)*d=p->otherDistance;return p->targets;}
}player;
#define GET_PLAYER(x) ::player
struct Improvement {bool military,fortify;bool isMilitaryStructure()const{return military;}bool isUpgradeRequiresFortify()const{return fortify;}};
static long mapVisits=0;
struct Map {std::vector<CvPlot> plots;int numPlots()const{return plots.size();}CvPlot* plotByIndex(int i)const{++mapVisits;return const_cast<CvPlot*>(&plots[i]);}};
struct Game {int turn;int getGameTurn()const{return turn;}};
struct Globals {Map map;Game game;std::vector<Improvement> improvements;int getNumImprovementInfos()const{return improvements.size();}Map& getMap(){return map;}Game& getGame(){return game;}const Improvement& getImprovementInfo(int i)const{return improvements[i];}}GC;
int stepDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
struct CvUnitAI {
 CvPlot* origin;mutable CvPlot ends[60];mutable CvPlot* end;Group group;int owner,domain;bool npc;
 int getOwner()const{return owner;}CvPlot* plot()const{return origin;}Group* getGroup(){return &group;}
 int getDomainType()const{return domain;}void* area()const{return origin->land;}bool isNPC()const{return npc;}
 int getX()const{return origin->x;}int getY()const{return origin->y;}bool atPlot(const CvPlot* p)const{return p==origin;}
 bool AI_plotValid(const CvPlot* p)const{++validCalls;return p->valid;}
 bool generatePath(const CvPlot* p,int flags,bool reuse,int* t,int maxTurns=INT_MAX)const{
  assert(flags==0&&reuse);++pathCalls;*t=p->turns;end=&ends[p->id];end->id=1000+p->id;end->x=1000+p->id;end->y=0;
  return p->reachable&&p->turns<=maxTurns;
 }
 const CvPlot* getPathEndTurnPlot()const{return end;}
 bool cityBefore(bool);bool cityAfter(bool);bool fortBefore(bool);bool fortAfter(bool);
};
FUNCTIONS
unsigned seed=444;
int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
void clearResults(CvUnitAI& u){u.group.mission=u.group.target=u.group.destination=u.group.garrison=-1;}
void resetRoles(){for(size_t i=0;i<GC.map.plots.size();++i)GC.map.plots[i].missingRole=true;}
typedef bool(CvUnitAI::*Select)(bool);
void compare(CvUnitAI& u,Select before,Select after,bool search,long& oldValid,long& newValid,long& oldPaths,long& newPaths){
 player.owner=u.owner;player.m_defensivePostCandidates.invalidate();
 clearResults(u);resetRoles();validCalls=pathCalls=countCalls=repairs=0;bool a=(u.*before)(search);Group g=u.group;
 long oldCounts=countCalls,oldRepairs=repairs;oldValid+=validCalls;oldPaths+=pathCalls;
 clearResults(u);resetRoles();validCalls=pathCalls=countCalls=repairs=0;bool b=(u.*after)(search);
 assert(a==b&&g==u.group);assert(oldCounts==countCalls&&oldRepairs==repairs);newValid+=validCalls;newPaths+=pathCalls;
}
int main(){
 GC.improvements.resize(6);for(int i=0;i<6;++i){GC.improvements[i].military=i%3==1;GC.improvements[i].fortify=i%3==2;}
 long cityOldV=0,cityNewV=0,cityOldP=0,cityNewP=0,fortOldV=0,fortNewV=0,fortOldP=0,fortNewP=0;
 for(int trial=0;trial<24000;++trial){
  GC.map.plots.resize(60);GC.game.turn=200;std::vector<CvCity> cities(1+rnd(35));player.towns.clear();
  for(int i=0;i<60;++i){CvPlot& p=GC.map.plots[i];p.id=i;p.x=i;p.y=0;p.owner=rnd(4);p.improvement=rnd(10)-4;if(p.improvement<0)p.improvement=-1;
   p.defenders=rnd(5);p.targets=rnd(5);p.otherDistance=rnd(80);p.turns=rnd(35);p.valid=rnd(5)!=0;p.enemy=rnd(15)==0;p.reachable=rnd(5)!=0;p.land=(void*)(1+rnd(3));p.city=NULL;}
  for(size_t i=0;i<cities.size();++i){CvCity& c=cities[i];c.tile=&GC.map.plots[i];c.tile->city=&c;c.needed=rnd(6);c.acquired=190-rnd(45);c.occupation=rnd(3)==0;player.towns.push_back(&c);}
  CvUnitAI u;u.owner=rnd(4);u.domain=rnd(2)?DOMAIN_LAND:DOMAIN_SEA;u.npc=rnd(4)==0;u.origin=&GC.map.plots[rnd(60)];u.group.allTerrain=rnd(5)==0;u.group.accept=rnd(5)!=0;
  player.improvementCounts.assign(6,0);for(int i=0;i<60;++i)if(GC.map.plots[i].owner==u.owner&&GC.map.plots[i].improvement>=0)++player.improvementCounts[GC.map.plots[i].improvement];
  bool search=rnd(4)!=0;
  compare(u,&CvUnitAI::cityBefore,&CvUnitAI::cityAfter,search,cityOldV,cityNewV,cityOldP,cityNewP);
  compare(u,&CvUnitAI::fortBefore,&CvUnitAI::fortAfter,search,fortOldV,fortNewV,fortOldP,fortNewP);
 }
 assert(cityNewP<cityOldP&&fortNewV<fortOldV);
 printf("PASS: 24000 actual city and 24000 actual fort decisions; identical results, orders, targets, failed missions, garrison marking, full counts and missing-role repair side effects\n");
 printf("City candidate paths %ld -> %ld; fort candidate paths %ld -> %ld; fort movement/reveal legality checks %ld -> %ld\n",cityOldP,cityNewP,fortOldP,fortNewP,fortOldV,fortNewV);
 // A new XML post type and live ownership/build/destruction invalidations
 // are observed immediately, even within the same turn and same unit decision.
 GC.improvements.resize(129);GC.improvements[128].military=false;GC.improvements[128].fortify=true;
 CvUnitAI u;u.owner=0;u.origin=&GC.map.plots[0];u.domain=DOMAIN_LAND;u.npc=false;u.group.allTerrain=false;u.group.accept=true;
 for(int i=0;i<60;++i){CvPlot& p=GC.map.plots[i];p.owner=1;p.improvement=-1;p.valid=p.reachable=true;p.enemy=false;p.defenders=0;p.targets=0;p.turns=2;}
 for(int state=0;state<4;++state){
  GC.map.plots[1].owner=(state==1||state==2)?0:1;GC.map.plots[1].improvement=(state==1||state==3)?128:-1;
  player.improvementCounts.assign(129,0);
  if(GC.map.plots[1].owner==0&&GC.map.plots[1].improvement==128)player.improvementCounts[128]=1;
  compare(u,&CvUnitAI::fortBefore,&CvUnitAI::fortAfter,true,fortOldV,fortNewV,fortOldP,fortNewP);
  mapVisits=0;clearResults(u);u.fortAfter(true);
  if(state!=1)assert(mapVisits==0);else assert(mapVisits>0);
 }
 puts("PASS: empty empire avoids all map visits; build, destroy, capture and new XML fortify-only type 128 observed without save schema changes");
 // Near high-index post first; a farther low-index post in the same integer
 // score bucket must still win the legacy traversal-order tie.
 for(int longPath=0;longPath<2;++longPath){
  for(int i=0;i<60;++i){GC.map.plots[i].owner=1;GC.map.plots[i].improvement=-1;}
  for(int i=1;i<=2;++i){CvPlot& p=GC.map.plots[i];p.owner=0;p.improvement=128;p.x=i==1?20:1;p.y=0;p.turns=longPath?(i==1?81:80):3;}
  u.origin=&GC.map.plots[0];u.origin->x=u.origin->y=0;player.improvementCounts[128]=2;
  compare(u,&CvUnitAI::fortBefore,&CvUnitAI::fortAfter,true,fortOldV,fortNewV,fortOldP,fortNewP);
  assert(u.group.target==1);
 }
 printf("PASS: reordered forts preserve earlier map-index ties, including floor score 12 for 80/81 turns; temporary vector header=%u B, entry=%u B\n",(unsigned)sizeof(std::vector<std::pair<int,int> >),(unsigned)sizeof(std::pair<int,int>));
 player.owner=0;player.m_defensivePostCandidates.invalidate();
 long warmReads=0;
 for(int event=0;event<12000;++event){
  if(event%17==0){int index=rnd(60);GC.map.plots[index].owner=rnd(2);GC.map.plots[index].improvement=rnd(129)-1;player.m_defensivePostCandidates.invalidate();}
  std::vector<int> expected;
  for(int i=0;i<60;++i){const CvPlot& p=GC.map.plots[i];if(p.owner==0&&p.improvement>=0&&(GC.improvements[p.improvement].military||GC.improvements[p.improvement].fortify))expected.push_back(i);}
  assert(player.getDefensivePostPlotIndices()==expected);
  long visits=mapVisits;
  assert(player.getDefensivePostPlotIndices()==expected&&visits==mapVisits);++warmReads;
 }
 printf("PASS: %ld warm post-index lookups without map scan; event updates keep order, new XML types and live ownership\n",warmReads);

}
'''
functions=[]
for signature,names in [('bool CvUnitAI::AI_guardCityMinDefender(',('cityBefore','cityAfter')),
                        ('bool CvUnitAI::AI_guardFortMinDefender(',('fortBefore','fortAfter'))]:
    functions += [extract(old,signature,names[0]),extract(cpp,signature,names[1])]
player_source=(ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
getter=function(player_source,'const std::vector<int>& CvPlayer::getDefensivePostPlotIndices(').replace('CvPlayer::','Player::').replace('getID()','owner')
fixture=fixture.replace('POSTHEADER',str(ROOT/'Sources/AIPlotCandidateIndex.h').replace('\\','/')).replace('HEADER',str(ROOT/'Sources/DefenderPathLimit.h').replace('\\','/')).replace('FUNCTIONS',getter+'\n'+'\n'.join(functions))
compile_and_run(fixture,'defender_candidate_selection')


for sig in ("void CvPlayer::uninit(", "void CvPlayer::read(", "void CvPlayer::recalculateModifiers(", "void CvPlayer::changeImprovementCount("):
    assert "invalidateDefensivePostCandidates();" in function(player_source,sig)

game=(ROOT/"Sources/CvGame.cpp").read_text(encoding="latin1")
option=function(game,"void CvGame::setOption(")
assert "changed && isFinalInitialized()" in option and "invalidateDefensivePostCandidates();" in option
print("PASS: live game-option changes invalidate post membership")
