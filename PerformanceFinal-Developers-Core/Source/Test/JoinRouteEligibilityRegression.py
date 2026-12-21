"""Execute complete join selectors and native canJoin before/after lazy paths."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run
old = subprocess.check_output(['git','show','2dd1bbde9:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnitAI.cpp').read_text('latin1')
fixture = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#include <boost155/foreach.hpp>
#define foreach_ BOOST_155_FOREACH
#define PROFILE_FUNC()
#define MAX_INT INT_MAX
typedef int SpecialistTypes;
enum {NO_SPECIALIST=-1,MISSION_JOIN=1,MISSION_MOVE_TO=2,MISSION_SKIP=3,MOVE_WITH_CAUTION=4,MISSIONAI_WAIT_FOR_ESCORT=5};
struct CvCity;
struct CvPlot {int id;bool reachable,valid,route,safe;CvCity* city;CvCity*getPlotCity()const{return city;}int getX()const{return id;}int getY()const{return 0;}};
struct CvCity {CvPlot tile;int counts[8],values[8],threat;
 CvPlot*plot(){return &tile;}int getSpecialistCount(int i)const{return counts[i];}
 int AI_cityThreat()const{return threat;}int AI_specialistValue(int i,bool,bool)const{return values[i];}
 bool AI_avoidGrowth()const{return false;}int getTeam()const{return 0;}};
std::vector<CvCity*> cityList;
struct Player {int getNumCities()const{return int(cityList.size());}const std::vector<CvCity*>&cities()const{return cityList;}
 int AI_getTotalAreaCityThreat(int,void*)const{return int(cityList.size())*5;}}player;
#define GET_PLAYER(i) player
struct Game {unsigned seed;int draws;int getSorenRandNum(int n,const char*){++draws;seed=seed*1664525u+1013904223u;return(seed>>8)%n;}};
struct Globals {Game game;Game&getGame(){return game;}int getNumSpecialistInfos()const{return 8;}}GC;
struct UnitInfo {bool joins[8];bool getGreatPeoples(int i)const{return joins[i];}};
struct Group {int action,specialist,target;
 void pushMission(int mission,int type=-1,int=-1,int=0,bool=false,bool=false,int=0){action=mission;specialist=type;}
 bool pushMissionInternal(int mission,int x,int,int){action=mission;target=x;return true;}};
struct CvUnitAI {UnitInfo info;UnitInfo*m_pUnitInfo;Group group;int here;bool commander,commodore,dead;int paths;
 CvUnitAI():m_pUnitInfo(&info),here(-1),commander(false),commodore(false),dead(false),paths(0){group.action=group.specialist=group.target=-1;}
 int getOwner()const{return 0;}int getTeam()const{return 0;}int area()const{return 0;}
 bool isCommander()const{return commander;}bool isCommodore()const{return commodore;}bool isDelayedDeath()const{return dead;}
 bool AI_plotValid(const CvPlot*p)const{return p->valid;}
 bool generateIgnoreDangerPath(const CvPlot*p){++paths;return p->route;}
 bool generateSafePathforVulnerable(const CvPlot*p){end=p;return p->safe;}
 const CvPlot*end;const CvPlot*getPathEndTurnPlot()const{return end;}
 bool atPlot(const CvPlot*p)const{return p->id==here;}Group*getGroup(){return &group;}
 bool canJoin(const CvPlot*,SpecialistTypes)const;bool before(int);bool after(int);
};
namespace UnitTravelConnectivity {bool landUnitCanReach(const CvUnitAI*,const CvPlot*p){return p->reachable;}}
'''
fixture += function((ROOT/'Sources/CvUnit.cpp').read_text('latin1'),'bool CvUnit::canJoin(').replace('CvUnit::canJoin','CvUnitAI::canJoin')+'\n'
for text, name in [(old,'before'),(new,'after')]:
    fixture += function(text,'bool CvUnitAI::AI_join(').replace('CvUnitAI::AI_join','CvUnitAI::'+name)+'\n'
fixture += r'''
unsigned randomSeed=712;int rnd(int n){randomSeed=randomSeed*1664525u+1013904223u;return(randomSeed>>8)%n;}
int main(){CvCity cities[12];long beforePaths=0,afterPaths=0;int checked=0;
 for(int world=0;world<20000;++world){cityList.clear();int n=rnd(13);
  for(int i=0;i<n;++i){CvCity&c=cities[i];c.tile.id=i;c.tile.city=&c;c.tile.reachable=rnd(4)!=0;c.tile.valid=rnd(4)!=0;c.tile.route=rnd(4)!=0;c.tile.safe=rnd(4)!=0;c.threat=rnd(16);
   for(int s=0;s<8;++s){c.counts[s]=rnd(4);c.values[s]=rnd(20)-5;}cityList.push_back(&c);}
  CvUnitAI u;u.here=rnd(14)-1;u.commander=rnd(23)==0;u.commodore=rnd(23)==0;u.dead=rnd(23)==0;
  for(int s=0;s<8;++s)u.info.joins[s]=rnd(4)==0;
  int cap=world%4==3?MAX_INT:world%4;unsigned initial=world*131u+17;GC.game.seed=initial;GC.game.draws=0;
  bool expected=u.before(cap);Group expectedGroup=u.group;unsigned expectedSeed=GC.game.seed;int expectedDraws=GC.game.draws;beforePaths+=u.paths;
  u.paths=0;u.group.action=u.group.specialist=u.group.target=-1;GC.game.seed=initial;GC.game.draws=0;
  assert(u.after(cap)==expected);assert(u.group.action==expectedGroup.action&&u.group.specialist==expectedGroup.specialist&&u.group.target==expectedGroup.target);
  assert(GC.game.seed==expectedSeed&&GC.game.draws==expectedDraws);afterPaths+=u.paths;++checked;
 }
 assert(afterPaths<beforePaths);
 printf("PASS %d complete join selectors plus actual canJoin: identical targets, specialists, ties, orders and RNG under deterministic reads; routes %ld -> %ld, capped/full/empty/dead/commander and unreachable cities\n",checked,beforePaths,afterPaths);
}
'''
compile_and_run(fixture,'join_route_eligibility')
