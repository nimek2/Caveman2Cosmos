"""Compare actual hurry selection and native production/legality formulas."""
from NativeRegression import ROOT, compile_and_run, function
import subprocess

current=(ROOT/'Sources/CvUnitAI.cpp').read_text('latin1')
previous=subprocess.check_output(['git','show','e98f8d094:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
unit=(ROOT/'Sources/CvUnit.cpp').read_text('latin1')
source=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
using std::max;using std::min;
#define PROFILE_FUNC()
#define foreach_(decl,range) for(decl:range)
enum{MISSION_HURRY,MISSION_MOVE_TO,MISSION_SKIP,MISSIONAI_HURRY,MISSIONAI_WAIT_FOR_ESCORT,MOVE_WITH_CAUTION};
struct CvPlot {int id;int getX()const{return id;}int getY()const{return 0;}const struct CvCity*getPlotCity()const;};
struct CvCity {CvPlot tile;int pop,left,turns,building;bool connected,valid,path;
 const CvPlot*plot()const{return &tile;}int getPopulation()const{return pop;}int productionLeft()const{return left;}
 bool isProductionBuilding()const{return building>=0;}int getProductionBuilding()const{return building;}
 int getProductionTurnsLeft()const{return turns;}int getTeam()const{return 0;}};
std::vector<CvCity> cities;
const CvCity*CvPlot::getPlotCity()const{return &cities[id];}
struct Info {int base,multiplier;int getBaseHurry()const{return base;}int getHurryMultiplier()const{return multiplier;}};
struct Speed {int getHammerCostPercent()const{return 135;}};
struct Game {int getGameSpeedType()const{return 0;}};
struct Globals {Game game;Game&getGame(){return game;}Speed getGameSpeedInfo(int)const{return Speed();}}GC;
struct CvPlayerAI {std::vector<const CvCity*> cities()const{std::vector<const CvCity*>r;for(size_t i=0;i<::cities.size();++i)r.push_back(&::cities[i]);return r;}
 int AI_plotTargetMissionAIs(const CvPlot*p,int,const void*)const{return p->id%3==0?1:0;}}player;
#define GET_PLAYER(x) player
bool isWorldWonder(int b){return b%2==0;}
struct Group {std::vector<int>events;
 void pushMission(int a,int b=0,int c=0,int d=0,bool e=false,bool f=false,int g=0,const CvPlot*p=0){events.push_back(a);events.push_back(b);events.push_back(c);events.push_back(g);events.push_back(p?p->id:-1);}
 bool pushMissionInternal(int a,int b,int c,int d,bool e,bool f,int g,const CvPlot*p){pushMission(a,b,c,d,e,f,g,p);return true;}};
struct State {Info info;const Info*m_pUnitInfo;bool dead;int origin;const CvPlot*end;Group group;
 State():m_pUnitInfo(&info),dead(false),origin(0),end(0){}
 int getOwner()const{return 0;}int getTeam()const{return 0;}bool isDelayedDeath()const{return dead;}
 bool AI_plotValid(const CvPlot*p)const{return cities[p->id].valid;}
 int getMaxHurryProduction(const CvCity*)const;int getHurryProduction(const CvPlot*)const;bool canHurry(const CvPlot*,bool=false)const;
 Group*getGroup(){return &group;}const CvPlot*getPathEndTurnPlot()const{return end;}
 bool atPlot(const CvPlot*p)const{return p->id==origin;}
 bool generateIgnoreDangerPath(const CvPlot*p,int*turns){end=p;*turns=p->id%6;return cities[p->id].path;}
 bool generateSafePathforVulnerable(const CvPlot*p){end=p;return cities[p->id].path;}};
long connectivityReads=0;
namespace UnitTravelConnectivity {bool landUnitCanReach(const State*,const CvPlot*p){++connectivityReads;return cities[p->id].connected;}}
struct Before:State {bool AI_hurry(bool);};struct After:State {bool AI_hurry(bool);};
'''
for sig in ('int CvUnit::getMaxHurryProduction(', 'int CvUnit::getHurryProduction(', 'bool CvUnit::canHurry('):
    source+=function(unit,sig).replace('CvUnit::','State::')+'\n'
source+=function(previous,'bool CvUnitAI::AI_hurry(').replace('CvUnitAI::','Before::')+'\n'
source+=function(current,'bool CvUnitAI::AI_hurry(').replace('CvUnitAI::','After::')+'\n'
source+=r'''
unsigned seed=77;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int main(){long skipped=0;
 for(int test=0;test<10000;++test){
  cities.resize(rnd(51));
  for(size_t i=0;i<cities.size();++i){CvCity& c=cities[i];c.tile.id=(int)i;c.pop=1+rnd(100);c.left=rnd(200);c.turns=rnd(50);c.building=rnd(10)-1;c.connected=rnd(2);c.valid=rnd(2);c.path=rnd(2);}
  Before a;After b;a.info.base=test%2?rnd(12)-2:0;a.info.multiplier=test%2?rnd(5)-1:0;
  b.info=a.info;a.dead=b.dead=rnd(10)==0;a.origin=b.origin=rnd(51);bool any=rnd(2)!=0;
  connectivityReads=0;bool old=a.AI_hurry(any);long before=connectivityReads;
  connectivityReads=0;bool now=b.AI_hurry(any);
  assert(old==now);assert(a.group.events==b.group.events);
  if(a.info.base==0&&a.info.multiplier==0){assert(connectivityReads==0);skipped+=before;}
 }
 assert(skipped>100000);printf("PASS hurry: 10000 actual selector/production/legality comparisons; %ld futile connectivity reads eliminated; identical missions and return values\n",skipped);
}
'''
if __name__=='__main__':compile_and_run(source,'hurry_capability')
