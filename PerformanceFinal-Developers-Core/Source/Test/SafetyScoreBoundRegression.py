"""Actual safety selectors; fixed per-target random draws isolate safe score pruning."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

old = subprocess.check_output(['git','show','dab41177c:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture = r'''
#include <algorithm>
#include <vector>
#include <cassert>
#include <cstdio>
#define AI_PERF_SCOPE(x)
#define AI_PERF_COUNT(x,y)
#define AI_PERF_SAFETY_QUERY(x,y)
#define FAssert(x) assert(x)
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
enum {NO_PLAYER=-1,MOVE_IGNORE_DANGER=1};
struct CvPlot;struct CvUnit;
struct Group {CvUnit* head;CvUnit* getHeadUnit()const{return head;}};
struct CvUnit {Group* group;int owner;bool defend,waiting,movable;int getOwner()const{return owner;}bool canDefend()const{return defend;}
 Group* getGroup()const{return group;}bool isWaiting()const{return waiting;}bool canMove()const{return movable;}};
static int paths=0,damage=0,draw=0;
struct CvPlot {int id,owner,defense,terrain,turns;bool enemy,reachable,danger;std::vector<const CvUnit*> friends;
 bool isVisibleEnemyUnit(const CvUnit*)const{return enemy;}int getOwner()const{return owner;}int getTeam()const{return owner;}
 int defenseModifier(int,bool)const{return defense;}int getTotalTurnDamage(Group*)const{return terrain;}
 const std::vector<const CvUnit*>& units()const{return friends;}};
struct Player {bool AI_getAnyPlotDanger(const CvPlot* p,int,bool)const{return p->danger;}} player;
#define GET_PLAYER(x) player
struct Game {int getSorenRandNum(int n,const char*){return draw%n;}};
struct Globals {Game game;Game& getGame(){return game;}} GC;
bool atWar(int a,int b){return a!=b;}
struct CvUnitAI: CvUnit {CvPlot* origin;CvPlot* end;
 CvPlot* plot()const{return origin;}bool atPlot(const CvPlot* p)const{return p==origin;}int getTeam()const{return owner;}
 int getDamagePercent()const{return damage;}
 bool generatePath(const CvPlot* p,int,bool,int* turns,int limit){++paths;*turns=p->turns;end=const_cast<CvPlot*>(p);return p->reachable&&p->turns<=limit;}
 CvPlot* getPathEndTurnPlot(){return end;}
 void legacy(const CvPlot*,int,int,bool,int&,const CvPlot**);
 void updated(const CvPlot*,int,int,bool,int&,const CvPlot**);
};
'''
fixture += (ROOT/'Sources/NavalRefugePathLimit.h').read_text().replace('#pragma once','')+'\n'
for source,name in ((old,'legacy'),(new,'updated')):
    fixture += function(source,'void CvUnitAI::AI_safetyEval(').replace('CvUnitAI::AI_safetyEval','CvUnitAI::'+name)+'\n'
fixture += r'''
static unsigned state=19;int rnd(int n){state=state*1664525U+1013904223U;return (state>>8)%n;}
int main(){long oldPaths=0,newPaths=0;int cases=0;
 for(int trial=0;trial<25000;++trial){
  CvPlot plots[20];CvUnit units[20];Group groups[20],main;CvUnitAI u;u.owner=0;u.group=&main;main.head=&u;u.origin=&plots[0];damage=rnd(130);
  int draws[20];
  for(int i=0;i<20;++i){CvPlot& p=plots[i];p.id=i;p.owner=rnd(3)-1;p.defense=rnd(250)-100;p.terrain=rnd(80)-10;p.turns=rnd(6);p.enemy=rnd(20)==0;p.reachable=rnd(4)!=0;p.danger=rnd(2)!=0;draws[i]=rnd(50);
   units[i].group=&groups[i];groups[i].head=&units[i];units[i].owner=rnd(2);units[i].defend=rnd(2)!=0;units[i].waiting=rnd(2)!=0;units[i].movable=rnd(2)!=0;
   for(int j=0;j<i;++j)if(rnd(6)==0)p.friends.push_back(&units[j]);}
  int before=0,after=0,range=rnd(5),pass=rnd(2);bool animals=rnd(2)!=0;const CvPlot *a=NULL,*b=NULL;
  for(int i=0;i<20;++i){draw=draws[i];paths=0;u.legacy(&plots[i],pass,range,animals,before,&a);oldPaths+=paths;
   draw=draws[i];paths=0;u.updated(&plots[i],pass,range,animals,after,&b);newPaths+=paths;
   assert(before==after&&a==b);++cases;}
 }
 printf("PASS %d actual safety evaluations: same score/target with fixed target draws; terrain damage, garrisons, animals, danger, current tile, paths; path calls %ld -> %ld\n",cases,oldPaths,newPaths);
}
'''
if __name__=='__main__':compile_and_run(fixture,'safety_score_bound')
