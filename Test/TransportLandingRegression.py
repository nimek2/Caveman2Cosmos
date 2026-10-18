"""Actual landing predicate and path helper against an independent destination oracle."""
import subprocess
from CityBuildingStatsRegression import ROOT, function, compile_and_run

old = subprocess.check_output(['git','show','dab41177c:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture = r'''
#include <vector>
#include <cassert>
#include <cstdio>
struct CvPlot;
struct Area {int cities;int getCitiesPerPlayer(int)const{return cities;}};
struct CvPlot {bool coastal,known,water,reachable;int owner,team,turns,remaining;Area region;std::vector<const CvPlot*> neighbors;
 bool isCoastalLand()const{return coastal;}bool isOwned()const{return owner>=0;}int getOwner()const{return owner;}int getTeam()const{return team;}
 bool isRevealed(int,bool)const{return known;}const Area* area()const{return &region;}const std::vector<const CvPlot*>& adjacent()const{return neighbors;}
 struct fn {struct Water{};static Water isWater(){return Water();}};
};
static int paths=0;
struct CvUnit {CvPlot* tile;bool npc;mutable const CvPlot* last;const CvPlot* plot()const{return tile;}
 bool isNPC()const{return npc;}int getTeam()const{return 0;}bool isPotentialEnemy(int team,const CvPlot*)const{return team==1;}
 bool generatePath(const CvPlot* p,int,bool,int* turns,int max)const{++paths;last=p;*turns=p->turns;return p->reachable&&p->turns<=max;}
 int getPathMovementRemaining()const{return last->remaining;}
};
struct WaterFilter {};
WaterFilter filtered(CvPlot::fn::Water){return WaterFilter();}
std::vector<const CvPlot*> operator|(const std::vector<const CvPlot*>& plots,WaterFilter){std::vector<const CvPlot*> result;
 for(size_t i=0;i<plots.size();++i)if(plots[i]->water)result.push_back(plots[i]);return result;}
struct Placeholder{} _1;
struct Binder {bool(*function)(const CvPlot*,const CvUnit*,int);const CvUnit* unit;int range;
 bool operator()(const CvPlot* p)const{return function(p,unit,range);}};
Binder bind(bool(*f)(const CvPlot*,const CvUnit*,int),Placeholder,const CvUnit* u,int r){Binder b={f,u,r};return b;}
namespace algo {template<class Range,class F>bool any_of(const Range& v,F f){for(size_t i=0;i<v.size();++i)if(f(v[i]))return true;return false;}}
'''
fixture += function(new,'bool canPathTo(')+'\n'
for source,name in ((old,'legacy'),(new,'updated')):
    fixture += function(source,'bool canTransportReachPlot(').replace('bool canTransportReachPlot(','bool '+name+'(')+'\n'
fixture += r'''
static unsigned state=17;int rnd(int n){state=state*1664525U+1013904223U;return (state>>8)%n;}
int main(){int cases=0,falsePositive=0,falseNegative=0;
 for(int trial=0;trial<32000;++trial){CvPlot landing,origin,originWater,water[8];CvUnit passenger,ship;
  passenger.tile=&origin;passenger.npc=rnd(4)==0;ship.tile=&originWater;ship.npc=false;
  origin.neighbors.push_back(&originWater);originWater.water=true;originWater.reachable=rnd(2)!=0;originWater.turns=rnd(9);originWater.remaining=rnd(2);
  landing.coastal=rnd(3)!=0;landing.known=rnd(3)!=0;landing.owner=rnd(3)-1;landing.team=rnd(3)-1;landing.region.cities=rnd(3);int range=rnd(8);
  for(int i=0;i<8;++i){water[i].water=rnd(2)!=0;water[i].reachable=rnd(3)!=0;water[i].turns=rnd(12);water[i].remaining=rnd(2);landing.neighbors.push_back(&water[i]);}
  bool expected=false;if(landing.coastal&&landing.known&&landing.owner>=0&&landing.team==1&&!passenger.npc&&landing.region.cities>0)
   for(int i=0;i<8;++i)if(water[i].water&&water[i].reachable&&water[i].turns+(water[i].remaining==0?1:0)<=range)expected=true;
  paths=0;bool result=updated(&landing,&passenger,&ship,range);assert(result==expected);
  if(!landing.known)assert(paths==0);
  bool previous=legacy(&landing,&passenger,&ship,range);if(previous&&!expected)++falsePositive;if(!previous&&expected)++falseNegative;++cases;
 }
 // Explicit origin/landing mismatch: a reachable origin coast proves nothing about the enemy coast.
 CvPlot landing,origin,home,enemy;CvUnit passenger,ship;passenger.tile=&origin;passenger.npc=false;ship.tile=&home;
 landing.coastal=landing.known=true;landing.owner=landing.team=1;landing.region.cities=1;origin.neighbors.push_back(&home);landing.neighbors.push_back(&enemy);
 home.water=enemy.water=true;home.turns=enemy.turns=1;home.remaining=enemy.remaining=1;home.reachable=true;enemy.reachable=false;
 assert(legacy(&landing,&passenger,&ship,3)&&!updated(&landing,&passenger,&ship,3));
 home.reachable=false;enemy.reachable=true;assert(!legacy(&landing,&passenger,&ship,3)&&updated(&landing,&passenger,&ship,3));
 printf("PASS %d actual landing decisions; correct coastal destination, visibility/NPC/ownership/city gates and movement exhaustion; legacy false positives %d, false negatives %d\n",cases,falsePositive,falseNegative);
}
'''
if __name__=='__main__':compile_and_run(fixture,'transport_landing')
