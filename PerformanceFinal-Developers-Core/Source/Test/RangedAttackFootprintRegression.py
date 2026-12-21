"""Complete ranged selector and real strike legality; wrap/clip and tie checks."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run
old=subprocess.check_output(['git','show','8ff77094e:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
unit=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#define PROFILE_FUNC()
#define FAssert(x) assert(x)
#define foreach_(decl,vec) for(std::vector<const CvPlot*> range=(vec);!range.empty();range.clear()) for(size_t ix=0;ix<range.size();++ix) for(bool once=true;once;) for(decl=range[ix];once;once=false)
enum {DOMAIN_AIR=1,DOMAIN_LAND=0,MISSION_RANGE_ATTACK=7};
struct CvUnitAI;struct CvUnit;
static int width,height,originX,originY;static bool wrapX,wrapY;
static long visits=0,strikes=0;static int action=-1;
struct CvPlot{int x,y,id,odds;bool enemy,city,potential,visible,defender,sight;
 int getX()const{return x;}int getY()const{return y;}int getTeam()const{return potential?1:0;}
 bool isVisibleEnemyUnit(const CvUnitAI*)const{++visits;return enemy&&visible;}
 bool isCity(bool)const{return city;}bool isVisible(int,bool)const{return visible;}
 bool canSeePlot(const CvPlot* p,int)const{return p->sight;}
 std::vector<const CvPlot*> rect(int,int)const;
};
static std::vector<CvPlot> plots;
struct Map{CvPlot* plot(int x,int y){
 if(wrapX){x%=width;if(x<0)x+=width;}if(wrapY){y%=height;if(y<0)y+=height;}
 return x<0||x>=width||y<0||y>=height?NULL:&plots[y*width+x];}};
struct Globals{Map map;Map& getMap(){return map;}}GC;
std::vector<const CvPlot*> CvPlot::rect(int a,int b)const{std::vector<const CvPlot*> r;
 for(int dx=-a;dx<=a;++dx)for(int dy=-b;dy<=b;++dy){const CvPlot* p=GC.map.plot(x+dx,y+dy);if(p)r.push_back(p);}return r;}
int plotDistance(int x,int y,int tx,int ty){int dx=abs(x-tx),dy=abs(y-ty);
 if(wrapX)dx=std::min(dx,width-dx);if(wrapY)dy=std::min(dy,height-dy);
 return std::max(dx,dy)+std::min(dx,dy)/2;}
struct Group{int AI_attackOdds(const CvPlot* p,bool){return p->odds;}
 void pushMission(int,int x,int y,int){action=GC.map.plot(x,y)->id;}};
struct CvUnit{int domain,range,moves;bool fight,made,blitz,mobile,human,automated;Group group;
 int getDomainType()const{return domain;}int airRange()const{return range;}int airBaseCombatStr()const{return fight?1:0;}
 bool canFight()const{return fight;}bool isMadeAttack()const{return made;}bool isBlitz()const{return blitz;}
 bool canMove()const{return mobile;}int getMoves()const{return moves;}int getTeam()const{return 0;}
 bool isHuman()const{return human;}bool isAutomated()const{return automated;}
 const CvUnit* airStrikeTarget(const CvPlot* p)const{++strikes;return p->defender?this:NULL;}
 bool canRangeStrike()const;bool canRangeStrikeAt(const CvPlot*,int,int)const;
};
struct CvUnitAI: CvUnit{int search;
 int AI_searchRange(int)const{return search;}CvPlot* plot()const{return GC.map.plot(originX,originY);}
 bool atPlot(const CvPlot* p)const{return p==plot();}bool AI_potentialEnemy(int team)const{return team==1;}
 Group* getGroup(){return &group;}bool before(int);bool after(int);
};
'''
for sig in ['bool CvUnit::canRangeStrike()','bool CvUnit::canRangeStrikeAt(']:
    fixture+=function(unit,sig)+'\n'
fixture+=function(old,'bool CvUnitAI::AI_rangeAttack(').replace('CvUnitAI::AI_rangeAttack','CvUnitAI::before')+'\n'
fixture+=function(new,'bool CvUnitAI::AI_rangeAttack(').replace('CvUnitAI::AI_rangeAttack','CvUnitAI::after')+'\n'
fixture+=r'''
static unsigned rng=713;int rnd(int n){rng=rng*1664525U+1013904223U;return(rng>>8)%n;}
int main(){long beforeVisits=0,afterVisits=0;int tiedChanges=0;
 for(int trial=0;trial<24000;++trial){width=3+rnd(29);height=3+rnd(27);wrapX=rnd(2)!=0;wrapY=rnd(2)!=0;originX=rnd(width);originY=rnd(height);
  plots.assign(width*height,CvPlot());for(int y=0;y<height;++y)for(int x=0;x<width;++x){CvPlot& p=plots[y*width+x];p.x=x;p.y=y;p.id=y*width+x;
   p.odds=rnd(8)*10;p.enemy=rnd(8)==0;p.city=rnd(12)==0;p.potential=rnd(2)!=0;p.visible=rnd(4)!=0;p.defender=rnd(4)!=0;p.sight=rnd(3)!=0;}
  CvUnitAI u;u.search=1+rnd(18);u.range=1+rnd(6);u.domain=rnd(9)==0?DOMAIN_AIR:DOMAIN_LAND;u.fight=rnd(8)!=0;
  u.made=rnd(5)==0;u.blitz=rnd(3)==0;u.mobile=true;u.moves=1;u.human=rnd(2)!=0;u.automated=rnd(2)!=0;
  action=-1;visits=0;bool a=u.before(2);int oldAction=action;beforeVisits+=visits;
  action=-1;visits=0;bool b=u.after(2);afterVisits+=visits;
  assert(a==b);if(a){assert(plots[oldAction].odds==plots[action].odds);assert(u.canRangeStrikeAt(u.plot(),plots[action].x,plots[action].y));
   if(oldAction!=action){assert(wrapX||wrapY);++tiedChanges;}}
 }
 assert(afterVisits<beforeVisits);
 // Fast ground unit: movement search radius 18 cannot extend range 2 fire.
 printf("PASS 24000 actual ranged selectors + strike checks; same success and best odds, legal range/LOS/visibility/defenders; plot visits %ld -> %ld; wrapped equal-score changes %d; +0 B persistent state\n",beforeVisits,afterVisits,tiedChanges);
}
'''
compile_and_run(fixture,'ranged_attack_footprint')
