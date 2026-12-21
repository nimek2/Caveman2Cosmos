"""Actual merchant selectors: exact winner with bounded competitive routes."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','efa5e31f1:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
code=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <climits>
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix)for(bool once=true;once;)for(decl=(vec)[ix];once;once=false)
typedef int PlayerTypes;enum{MAX_PLAYERS=5,MOVE_IGNORE_DANGER=1,MISSION_TRADE=2,MISSION_MOVE_TO=3,MOVE_WITH_CAUTION=4,MISSION_SKIP=5,MISSIONAI_WAIT_FOR_ESCORT=6};
struct CvPlot{int id,gold,turns;bool valid,legal,reachable,safe;int getX()const{return id;}int getY()const{return 0;}};
struct CvCity{CvPlot tile;const CvPlot*plot()const{return &tile;}};
struct Player{bool alive,foreign;std::vector<CvCity*>list;bool isAliveAndTeam(int,bool)const{return alive&&foreign;}const std::vector<CvCity*>&cities()const{return list;}}players[MAX_PLAYERS];
#define GET_PLAYER(p) players[p]
struct Group{int action,target;bool pushMissionInternal(int a,int x,int=0,int=0){action=a;target=x;return true;}void pushMission(int a,int=-1,int=-1,int=0,bool=false,bool=false,int=-1){action=a;target=-1;}};
struct CvUnitAI{int origin;mutable int paths;Group group;
 int getTeam()const{return 0;}bool AI_plotValid(const CvPlot*p)const{return p->valid;}
 int getTradeGold(const CvPlot*p)const{return p->gold;}bool canTrade(const CvPlot*p,bool)const{return p->legal;}
 bool generatePath(const CvPlot*p,int flags,bool,int* turns,int max=INT_MAX)const{assert(flags==MOVE_IGNORE_DANGER);++paths;*turns=p->turns;return p->reachable&&p->turns<=max;}
 bool generateIgnoreDangerPath(const CvPlot*p,int* turns)const{return generatePath(p,MOVE_IGNORE_DANGER,true,turns);}
 bool generateSafePathforVulnerable(const CvPlot*p)const{return p->safe;}
 bool atPlot(const CvPlot*p)const{return p->id==origin;}Group*getGroup(){return &group;}
 bool before(int);bool AI_trade(int);
};
'''
code+=function(old,'bool CvUnitAI::AI_trade(').replace('CvUnitAI::AI_trade','CvUnitAI::before')+'\n'
code+=function(new,'bool CvUnitAI::AI_trade(')+r'''
unsigned seed=719;int rnd(int n){seed=seed*1664525u+1013904223u;return(seed>>8)%n;}
int main(){long oldPaths=0,newPaths=0;int cases=0;CvCity cities[80];
 for(int p=0;p<MAX_PLAYERS;++p)for(int c=p;c<80;c+=MAX_PLAYERS)players[p].list.push_back(&cities[c]);
 for(int trial=0;trial<20000;++trial){
  for(int p=0;p<MAX_PLAYERS;++p){players[p].alive=rnd(6)!=0;players[p].foreign=rnd(4)!=0;}
  for(int c=0;c<80;++c){CvPlot&t=cities[c].tile;t.id=c;t.gold=rnd(10000);if(rnd(100)==0)t.gold=INT_MAX;t.turns=rnd(300);t.valid=rnd(5)!=0;t.legal=rnd(5)!=0;t.reachable=rnd(4)!=0;t.safe=rnd(4)!=0;}
  CvUnitAI a,b;a.origin=b.origin=rnd(90);a.paths=b.paths=0;a.group.action=b.group.action=-1;a.group.target=b.group.target=-1;
  int threshold=rnd(10000);bool x=a.before(threshold),y=b.AI_trade(threshold);
  assert(x==y&&a.group.action==b.group.action&&a.group.target==b.group.target);oldPaths+=a.paths;newPaths+=b.paths;++cases;
 }
 for(int raw=1;raw<1000;raw+=3)for(int best=0;best<250;best+=3)for(int turns=0;turns<150;turns+=2){
  bool wins=raw/(4+turns)>best;
  bool admitted=raw/4>best&&turns<=raw/(best+1)-4;
  assert(wins==admitted);
 }
 assert(newPaths<oldPaths);
 printf("PASS %d complete merchant selectors: exact values, tie order, arrivals, unsafe/unreachable cities and large gold; route queries %ld -> %ld\n",cases,oldPaths,newPaths);
}
'''
compile_and_run(code,'merchant_trade_bound')
