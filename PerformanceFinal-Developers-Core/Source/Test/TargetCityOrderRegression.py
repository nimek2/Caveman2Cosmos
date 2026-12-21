"""Execute actual target-verification loops; skip dominated later path searches."""
from NativeRegression import ROOT,function,compile_and_run
import subprocess
old=subprocess.check_output(['git','show','91dd97eb9:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
sig='for (std::multimap<int, targetInfo>::const_iterator itr = possibleTargets.begin();'
def loop(s):return function(function(s,'CvCity* CvUnitAI::AI_pickTargetCity('),sig)
fixture=r'''
#include <map>
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#include <cstdlib>
#include "StagingPathSearch.h"
#define PROFILE(x)
#define MAX_INT INT_MAX
int dist(int a,int b){return abs(a-b);}
int stepDistance(int a,int b,int c,int d){return std::max(dist(a,c),dist(b,d));}
struct CvPlot;
struct Group{
 int n,queries,lastOptimization;
 bool canBombard(const void*,bool)const{return false;}
 int getNumUnits()const{return n;}
 bool generatePath(const CvPlot*,const CvPlot*,int,bool,int*,int,int,PathWorkBudget*);
};
struct CvPlot{int x,y;int getX()const{return x;}int getY()const{return y;}int getNumVisiblePotentialEnemyDefenders(const void*)const{return 2;}};
struct CvCity{int id,turns;bool reachable,visible,strong,enough,claimed;CvPlot tile;int getX()const{return tile.x;}int getY()const{return tile.y;}
 CvPlot* plot(){return &tile;}bool isVisible(int,bool)const{return visible;}};
struct targetInfo{int iValue;CvCity* pCity;};
struct Team{mutable bool enough;int AI_getOurPlotStrength(CvPlot*p,int r,bool,bool,bool)const{return r==2?0:(p->x==0?100:100);}}team;
struct Player{CvCity*current;int AI_getEnemyPlotStrength(CvPlot*p,int,bool,bool)const{return current->strong?10000:1;}
 int AI_cityTargetUnitsByPath(CvCity*c,Group*,int,int=INT_MAX,PathWorkBudget* budget=NULL)const{
  if(budget)budget->consume(1,1);
  return c->claimed?10000:0;
 }}player;
bool Group::generatePath(const CvPlot*,const CvPlot*,int,bool,int*t,int cap,int optimization,PathWorkBudget* budget){
 ++queries;lastOptimization=optimization;*t=player.current->turns;
 if(budget)budget->consume(1,1);
 return player.current->reachable&&*t<=cap;
}
#define GET_TEAM(x) team
#define GET_PLAYER(x) player
struct Globals{int getBBAI_SKIP_BOMBARD_BASE_STACK_RATIO()const{return 2;}}GC;
struct Actor{bool npc;CvPlot origin;Group group;int getTeam()const{return 0;}int getOwner()const{return 0;}
 int getX()const{return 0;}int getY()const{return 0;}CvPlot*plot(){return &origin;}Group*getGroup(){return &group;}bool isNPC()const{return npc;}
 bool generatePath(CvPlot*p,int flags,bool reuse,int*t,int cap){return group.generatePath(plot(),p,flags,reuse,t,cap,-1,NULL);}
 struct Reachability {} pathFeasibility;
 struct ReadOnlyUnitPathFilter {
  static bool path(Actor*a,CvPlot*p,int flags,int*t,int cap,Reachability&){
   return a->generatePath(p,flags,true,t,cap);
  }
 };
 CvCity* run(std::multimap<int,targetInfo>&possibleTargets,int iMaxPathTurns,int iFlags,bool after,bool bBoundAssault=false){
 CvCity*pBestCity=NULL;int iBestValue=0;
 const int iPathLimit=bBoundAssault?8:iMaxPathTurns;
 int iProbesLeft=3;
 PathWorkBudget assaultBudget(12000,std::max(2048,60000/std::max(1,group.n/64)));
 PathWorkBudget* const workBudget=bBoundAssault?&assaultBudget:NULL;
 if(after){NEW}else{OLD}return pBestCity;}
};
unsigned rng=77;int rnd(int n){rng=rng*1664525U+1013904223U;return(rng>>1)%n;}
int main(){long before=0,after=0;int worlds=50000;
 for(int w=0;w<worlds;++w){Actor a;a.npc=rnd(4)==0;a.group.n=1+rnd(30);a.origin.x=a.origin.y=0;
  CvCity cities[24];std::multimap<int,targetInfo> candidates;
  for(int i=0;i<24;++i){CvCity&c=cities[i];c.id=i;c.turns=1+rnd(20);c.reachable=rnd(4)!=0;c.visible=rnd(2)!=0;c.strong=rnd(4)==0;c.claimed=rnd(4)==0;
   c.tile.x=3+rnd(30);c.tile.y=rnd(30);targetInfo t;t.iValue=1+rnd(8);t.pCity=&c;candidates.insert(std::make_pair(-t.iValue,t));}
  int cap=(w%8==0)?MAX_INT:rnd(22);a.group.queries=0;CvCity*b=a.run(candidates,cap,0,false);before+=a.group.queries;
  a.group.queries=0;CvCity*c=a.run(candidates,cap,0,true);after+=a.group.queries;assert(b==c);
 }
 Actor actor;actor.npc=false;actor.group.n=10;actor.origin.x=actor.origin.y=0;
 CvCity cities[4];std::multimap<int,targetInfo> choices;
 for(int i=0;i<4;++i){
  CvCity& c=cities[i];c.id=i;c.turns=3;c.reachable=true;c.visible=true;c.strong=false;c.claimed=false;
  c.tile.x=3+i;c.tile.y=0;targetInfo t;t.iValue=10-i;t.pCity=&c;choices.insert(std::make_pair(-t.iValue,t));
 }
 cities[0].turns=9; cities[1].claimed=true;
 actor.group.queries=0;assert(actor.run(choices,MAX_INT,0,true,true)==&cities[2]);
 assert(actor.group.queries==3 && actor.group.lastOptimization==0);
 cities[2].reachable=false;
 actor.group.queries=0;assert(actor.run(choices,MAX_INT,0,true,true)==NULL);assert(actor.group.queries==3);
 actor.group.queries=0;assert(actor.run(choices,MAX_INT,0,true)==&cities[0]);
 assert(actor.group.queries==1 && actor.group.lastOptimization==-1);
 printf("PASS bounded assault: reject 9 turns, reject assigned target, accept third; at most 3 probes, ordinary search unchanged\n");
 assert(after<before);printf("PASS %d actual old/new target loops: exact city and first-on-tie, unreachable targets, path cap, visible strength/assignments and NPC group thresholds; path queries %ld -> %ld; no persistent cache\n",worlds,before,after);
}
'''
# The controlled backend sets its current city at the same per-candidate point.
insert='CvCity* pLoopCity = itr->second.pCity;'
a=loop(old).replace(insert,insert+'\n player.current=pLoopCity;',1)
b=loop(new).replace(insert,insert+'\n player.current=pLoopCity;',1)
fixture=fixture.replace('NEW',b).replace('OLD',a)
compile_and_run(fixture,'target_city_order')
