"""Real preflight must retain every reachable old eligible pillage plot."""
from NativeRegression import ROOT,function,compile_and_run
body=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_pillageRange(')
assert body.index('tryPopulateFromCache')<body.index('hasPotentialPillageTarget')<body.index('plotSet.Populate')
prefix=body[:body.index('\tfor (CvReachablePlotSet::const_iterator')].replace('CvUnitAI::AI_pillageRange','CvUnitAI::probe')+'return true;\n}'
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix)for(bool once=true;once;)for(decl=(vec)[ix];once;once=false)
enum{MODDEROPTION_AUTO_PILLAGE_AVOID_BARBARIAN_CITIES=0};
long potentialChecks=0;struct CvUnit;struct CvCity{int id;};
struct CvPlot{
 int x,y;bool npc,war,pillage,enemy,reachable;CvCity* city;std::vector<CvPlot*> nearby;
 bool isNPC()const{return npc;}CvCity* getWorkingCity()const{return city;}
 bool isVisibleEnemyUnit(const CvUnit*)const{return enemy;}
 std::vector<CvPlot*> rect(int r,int)const;
};
int width,height;bool wrapX,wrapY;
int dist(const CvPlot* a,const CvPlot* b){int dx=abs(a->x-b->x),dy=abs(a->y-b->y);if(wrapX)dx=std::min(dx,width-dx);if(wrapY)dy=std::min(dy,height-dy);return std::max(dx,dy);}
std::vector<CvPlot*> CvPlot::rect(int r,int)const{std::vector<CvPlot*> v;for(size_t i=0;i<nearby.size();++i)if(dist(this,nearby[i])<=r)v.push_back(nearby[i]);return v;}
struct Area{CvCity* target;CvCity* getTargetCity(int)const{return target;}};
struct Group{bool canPillage(const CvPlot* p)const{return p->pillage;}};
struct CvUnit{CvPlot* at;Area region;Group group;
 const CvPlot* plot()const{return at;}const Area* area()const{return &region;}int getOwner()const{return 0;}
 const Group* getGroup()const{return &group;}bool potentialWarAction(const CvPlot* p)const{++potentialChecks;return p->war;}
};
struct Player{bool avoid;bool isModderOption(int)const{return avoid;}}player;
#define GET_PLAYER(i) player
#include "PillageTargets.h"
bool cached=false;int floodCalls=0;
struct CvReachablePlotSet{CvReachablePlotSet(const Group*,int){}bool tryPopulateFromCache(int){return cached;}void Populate(int){++floodCalls;}};
struct CvUnitAI: CvUnit{int AI_searchRange(int r){return r;}bool probe(int,int);};
'''+prefix+r'''
unsigned rng=6263;int rnd(int n){rng=rng*1664525U+1013904223U;return(rng>>8)%n;}
int main(){long reject=0,oldCandidates=0;CvCity cities[3];
 for(int trial=0;trial<16000;++trial){width=4+rnd(16);height=4+rnd(16);wrapX=rnd(2)!=0;wrapY=rnd(2)!=0;
  std::vector<CvPlot> plots(width*height);CvUnit u;u.at=&plots[rnd(width*height)];u.region.target=rnd(2)?&cities[rnd(3)]:0;player.avoid=rnd(2)!=0;
  for(int i=0;i<width*height;++i){CvPlot& p=plots[i];p.x=i%width;p.y=i/width;p.npc=rnd(4)==0;p.war=rnd(3)==0;p.pillage=rnd(4)==0;p.enemy=rnd(5)==0;p.reachable=rnd(2)!=0;p.city=rnd(3)?&cities[rnd(3)]:0;u.at->nearby.push_back(&p);}
  for(int range=0;range<6;++range){bool possible=hasPotentialPillageTarget(u,range);reject+=!possible;
   CvUnitAI ai;static_cast<CvUnit&>(ai)=u;cached=(trial+range)%2!=0;floodCalls=0;potentialChecks=0;
   assert(ai.probe(range,0)==(cached||possible));assert(floodCalls==(!cached&&possible?1:0));if(cached)assert(potentialChecks==0);
   for(int i=0;i<width*height;++i){CvPlot& p=plots[i];
    if(dist(u.at,&p)<=range&&p.reachable&&(!p.isNPC()||!player.avoid)&&u.potentialWarAction(&p)&&p.getWorkingCity()&&p.getWorkingCity()!=u.area()->getTargetCity(u.getOwner())&&u.getGroup()->canPillage(&p)&&!p.isVisibleEnemyUnit(&u)){assert(possible);++oldCandidates;}
   }
  }
  assert(hasPotentialPillageTarget(u,-1)&&hasPotentialPillageTarget(u,MAX_INT));
 }
 assert(reject&&oldCandidates);printf("PASS 96000 actual preflights and 96000 actual cached/cold entry prefixes: no lost old eligible reachable target; %ld rejects, %ld eligible targets; cache hits do not scan; wrapped maps, area target, NPC, visibility, working city, group pillage, sentinel ranges\n",reject,oldCandidates);
}
'''
compile_and_run(fixture,'pillage_preflight')
