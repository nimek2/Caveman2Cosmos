"""Prove the real city preflight never excludes an old bombard target."""
from NativeRegression import ROOT,function,compile_and_run
text=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
body=function(text,'bool CvUnitAI::AI_seaBombardRange(')
assert body.index('hasPotentialNavalBombardCity')<body.index('CvReachablePlotSet plotSet')
original=function((ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1'),'CvCity* CvUnit::bombardTarget(')
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <climits>
#define MAX_INT INT_MAX
#include "NavalDecisionDiagnostics.h"
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int PlayerTypes;enum {MAX_PLAYERS=5};
int width=12,height=12;bool wrapX=false,wrapY=false;
int stepDistance(int x,int y,int a,int b){int dx=abs(x-a),dy=abs(y-b);if(wrapX)dx=std::min(dx,width-dx);if(wrapY)dy=std::min(dy,height-dy);return std::max(dx,dy);}
struct CvUnit;struct CvCity;
struct CvPlot{
 int x,y;CvCity* city;bool radius;std::vector<CvPlot*> neighbours;
 bool isCityRadius()const{return radius;}const std::vector<CvPlot*>& adjacent()const{return neighbours;}
 CvCity* getPlotCity()const{return city;}int getX()const{return x;}int getY()const{return y;}
};
struct CvCity{
 int x,y,team,damage;bool defense;
 int getX()const{return x;}int getY()const{return y;}int getTeam()const{return team;}int getDefenseDamage()const{return damage;}
 bool isBombardable(const CvUnit*)const;
};
struct CvUnit{
 int x,y;unsigned enemies;
 int getX()const{return x;}int getY()const{return y;}
 bool isEnemy(int team,const CvPlot* plot=0)const{return ((enemies>>team)&1)!=0;}
 CvCity* bombardTarget(const CvPlot*)const;
};
bool CvCity::isBombardable(const CvUnit* u)const{return defense&&u->isEnemy(team);}
struct CvPlayer{std::vector<CvCity*> list;const std::vector<CvCity*>& cities()const{return list;}};
CvPlayer players[MAX_PLAYERS];
#define GET_PLAYER(i) players[i]
'''+original+'\n#include "NavalBombardTargets.h"\n'+r'''
unsigned rng=937;int rnd(int n){rng=rng*1664525U+1013904223U;return(rng>>8)%n;}
int main(){long examined=0,rejects=0;CvUnit unit;
 for(int trial=0;trial<12000;++trial){
  width=6+rnd(12);height=6+rnd(12);wrapX=rnd(2)!=0;wrapY=rnd(2)!=0;
  std::vector<CvPlot> plots(width*height);std::vector<CvCity> cities(20);
  for(int p=0;p<MAX_PLAYERS;++p)players[p].list.clear();
  for(int i=0;i<width*height;++i){plots[i].x=i%width;plots[i].y=i/width;plots[i].city=0;plots[i].radius=false;}
  for(int i=0;i<20;++i){CvCity& c=cities[i];c.x=rnd(width);c.y=rnd(height);c.team=rnd(MAX_PLAYERS);c.damage=rnd(101);c.defense=rnd(3)!=0;
   players[c.team].list.push_back(&c);plots[c.y*width+c.x].city=&c;}
  for(int i=0;i<width*height;++i){CvPlot& p=plots[i];
   for(int dx=-1;dx<=1;++dx)for(int dy=-1;dy<=1;++dy){if(!dx&&!dy)continue;int x=p.x+dx,y=p.y+dy;
    if(wrapX)x=(x+width)%width;if(wrapY)y=(y+height)%height;if(x<0||y<0||x>=width||y>=height)continue;
    CvPlot* n=&plots[y*width+x];p.neighbours.push_back(n);p.radius=p.radius||n->city!=0;}
  }
  unit.x=rnd(width);unit.y=rnd(height);unit.enemies=rnd(32);
  for(int range=0;range<=6;++range){bool possible=hasPotentialNavalBombardCity(unit,range);rejects+=!possible;
   // Every flood candidate is a subset of this wrapped step-radius envelope.
   // The old fallback rect has the same bound. Execute the real bombardTarget.
   for(int i=0;i<width*height;++i)if(stepDistance(unit.x,unit.y,plots[i].x,plots[i].y)<=range){
    CvCity* target=unit.bombardTarget(&plots[i]);if(target&&unit.isEnemy(target->getTeam(),&plots[i]))assert(possible);++examined;
   }
  }
  assert(hasPotentialNavalBombardCity(unit,-1));assert(hasPotentialNavalBombardCity(unit,MAX_INT));
  // Zero defense merely gives a conservative false positive, never a lost target.
 }
 assert(rejects>0);printf("PASS 84000 preflights, %ld actual old target queries, %ld empty envelopes rejected: wrapping, borders, enemy teams, defense/damage, overflow sentinels\n",examined,rejects);
}
'''
compile_and_run(fixture,'naval_bombard_preflight')
