"""Run the actual blockade selector: score, safe field, stable ties, path work."""
import os
import subprocess
from pathlib import Path
from NativeRegression import ROOT, function, compile_and_run

body = function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),
                'bool CvUnitAI::AI_choke(')
boost = ROOT/'Build/deps/Boost-1.55.0/include'
if not boost.exists():
    common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
    if not common.is_absolute():common=ROOT/common
    boost=common.resolve().parent/'Build/deps/Boost-1.55.0/include'
os.environ['INCLUDE']=str(boost)+os.pathsep+os.environ.get('INCLUDE','')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <algorithm>
#include <boost155/foreach.hpp>
#define foreach_ BOOST_155_FOREACH
#define PROFILE_FUNC()
typedef int BonusTypes;
enum {NO_BONUS=-1,YIELD_PRODUCTION,YIELD_FOOD,YIELD_COMMERCE,MISSION_SKIP,MISSION_MOVE_TO};
struct CvUnit {bool noDef;bool noDefensiveBonus()const{return noDef;}};
struct CvCity {int getTeam()const{return 1;}} city;
struct CvPlot;
struct Group {
 std::vector<CvUnit*> members;int mission;const CvPlot* goal;
 Group():mission(-1),goal(NULL){}
 int getNumUnits()const{return (int)members.size();}
 const std::vector<CvUnit*>& units()const{return members;}
 void pushMission(int m){mission=m;}
 bool pushMissionInternal(int,int x,int y);
};
struct CvPlot {
 int id,def,food,hammers,commerce,unitCount,terrain,feature;bool enemy,visible,working,reachable,safe;
 std::vector<const CvPlot*> neighborhood;std::vector<BonusTypes> resources;
 int getTeam()const{return enemy?1:0;}int getOwner()const{return 1;}
 int getX()const{return id;}int getY()const{return 0;}
 int defenseModifier(int,bool)const{return def;}
 const std::vector<const CvPlot*>& rect(int,int)const{return neighborhood;}
 const CvCity* getWorkingCity()const{return working?&city:NULL;}
 bool isVisibleEnemyUnit(const CvUnit*)const{return visible;}
 int getTotalTurnDamage(const Group*)const{return terrain;}
 int getFeatureTurnDamage()const{return feature;}
 const std::vector<BonusTypes>& getMapResources(int)const{return resources;}
 BonusTypes getBonusType(int=-1)const{return resources.empty()?NO_BONUS:0;}
 int getYield(int y)const{return y==YIELD_PRODUCTION?hammers:y==YIELD_FOOD?food:commerce;}
 int getNumDefenders(int)const{return unitCount;}
};
CvPlot plots[6];
bool Group::pushMissionInternal(int m,int x,int){mission=m;goal=&plots[x];return true;}
struct Player {int AI_bonusVal(int,int)const{return 7;}} player;
#define GET_PLAYER(X) player
struct Game {int getBestLandUnitCombat()const{return 100;}} game;
struct Global {const Game& getGame()const{return game;}} GC;
struct CvUnitAI: CvUnit {
 Group group;CvPlot* here;const CvPlot* endpoint;int paths,exposure;
 CvUnitAI():here(NULL),endpoint(NULL),paths(0),exposure(0){noDef=false;group.members.push_back(this);}
 CvPlot* plot()const{return here;}int getTeam()const{return 0;}int getOwner()const{return 0;}
 bool isEnemy(int team)const{return team==1;}int baseCombatStrNonGranular()const{return 5;}
 Group* getGroup(){return &group;}bool atPlot(const CvPlot* p)const{return p==here;}
 bool generatePath(const CvPlot* p,int,bool,void*,int){++paths;endpoint=p;return p->reachable;}
 const CvPlot* getPathEndTurnPlot()const{return endpoint;}
 bool exposedToDanger(const CvPlot* p,int){++exposure;return !p->safe;}
 bool isInGroup()const{return true;}void joinGroup(void*,bool){}
 bool AI_choke(int,bool);
};
''' + body + r'''
unsigned seed=713;
unsigned next(){seed=1664525*seed+1013904223;return seed;}
int score(const CvPlot& p,bool defensive,bool noDef,bool current,int groupSize){
 int v=(defensive?p.def:-15)+7*(int)p.resources.size()+p.hammers*10+p.food*10+p.commerce*5;
 v*=noDef?std::max(0,5*120-100):p.def;
 if(!defensive)v=v*10/std::max(1,p.unitCount+(current?0:groupSize));
 return v;
}
int main(){int cases=0,pathTotal=0,eligibleTotal=0;
 for(int run=0;run<30000;++run){
  CvUnitAI u;u.here=&plots[next()%6];u.noDef=(next()&1)!=0;
  bool defensive=(next()&1)!=0;int best=0;const CvPlot* expected=NULL;
  for(int i=0;i<6;++i){CvPlot& p=plots[i];p.id=i;p.def=next()%80;
   p.food=next()%6;p.hammers=next()%6;p.commerce=next()%6;p.unitCount=next()%4+(u.here==&p?1:0);
   p.terrain=next()%8==0?4:0;p.feature=next()%9==0?3:0;p.enemy=next()%8!=0;
   p.working=next()%9!=0;p.visible=next()%10==0;p.safe=next()%5!=0;p.reachable=next()%6!=0;
   p.resources.assign(next()%RESOURCE_VARIANTS,0);p.neighborhood.clear();
  }
  // Current position can occur anywhere in the iteration, including on a tie.
  for(int k=0;k<6;++k)u.here->neighborhood.push_back(&plots[(k+run)%6]);
  for(int k=0;k<6;++k){const CvPlot* p=u.here->neighborhood[k];
   if(!p->enemy||p->visible||!p->working||p->terrain>0||p->feature>0)continue;
   int v=score(*p,defensive,u.noDef,p==u.here,1);if(v<=0)continue;
   ++eligibleTotal;
   if(!p->reachable||!p->safe)continue;
   if(v>best||(v==best&&p==u.here)){best=v;expected=p;}
  }
  bool result=u.AI_choke(1,defensive);assert(result==(expected!=NULL));
  if(expected){assert(u.group.mission==(expected==u.here?MISSION_SKIP:MISSION_MOVE_TO));
   if(expected!=u.here)assert(u.group.goal==expected);}
  pathTotal+=u.paths;assert(u.exposure<=u.paths);++cases;
 }
 // Equal useful fields must not cause an endless two-field shuffle.
 CvUnitAI u;u.here=&plots[1];u.noDef=false;
 for(int i=0;i<2;++i){CvPlot& p=plots[i];p.id=i;p.def=50;p.food=3;p.hammers=p.commerce=0;
  p.unitCount=i==1?1:0;p.terrain=p.feature=0;p.enemy=p.working=p.safe=p.reachable=true;
  p.visible=false;p.resources.clear();}
 plots[1].neighborhood.clear();plots[1].neighborhood.push_back(&plots[0]);plots[1].neighborhood.push_back(&plots[1]);
 assert(u.AI_choke(1,false));assert(u.group.mission==MISSION_SKIP);
 // A damaged departure field cannot disqualify a healthy target (and vice versa).
 plots[1].terrain=9;assert(u.AI_choke(1,false));assert(u.group.mission==MISSION_MOVE_TO&&u.group.goal==&plots[0]);
 plots[0].feature=3;assert(!u.AI_choke(1,false));
 assert(pathTotal<eligibleTotal);
 printf("PASS actual choke selector: %d cases, safe stable ties/damage; path queries %d vs %d eligible (%.1f%% fewer)\n",
  cases,pathTotal,eligibleTotal,100.0*(eligibleTotal-pathTotal)/eligibleTotal);
}
'''
fixture=fixture.replace('RESOURCE_VARIANTS','3' if 'getMapResources(' in body else '2')
compile_and_run(fixture,'ChokeTargetRegression')
