"""Actual full/ranged pillage selectors: score limits, ties and flood metadata."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
s=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','3b2c54516:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
baseline=subprocess.check_output(['git','show','af0276908:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define FAssert(x) assert(x)
enum{DOMAIN_LAND,DOMAIN_SEA,MISSION_MOVE_TO,MISSION_PILLAGE,MISSIONAI_PILLAGE,ACTIVITY_ID_PILLAGE,MODDEROPTION_AUTO_PILLAGE_AVOID_BARBARIAN_CITIES};
struct CvCity{};CvCity working,targetCity;struct CvArea;extern CvArea areaState;
struct CvPlot{int id,team,turns,minimumTurns,value,remaining;mutable int opaque;bool owned,enemyUnit,potential,npc,pillagable,reachable,unsafe,workingCity;
 CvArea*area()const{return &areaState;}bool isOwned()const{return owned;}int getTeam()const{return team;}
 CvCity*getWorkingCity()const{return workingCity?&working:NULL;}bool isRevealed(int,bool)const{return true;}
 bool isVisibleEnemyUnit(const void*)const{return enemyUnit;}bool isNPC()const{return npc;}
 int getX()const{return id;}int getY()const{return 0;}};
struct CvArea{CvCity*getTargetCity(int)const{return &targetCity;}} areaState;
struct Owner{bool avoid;bool isModderOption(int)const{return avoid;}
 int AI_plotTargetMissionAIs(CvPlot*p,int,void*,int=0)const{return p->id%11==0?1:0;}} owner;
#define GET_PLAYER(x) owner
struct Group{std::vector<CvPlot*>plots;int mission,selected,destination;Group():mission(-1),selected(-1),destination(-1){}
 bool canPillage(CvPlot*p)const{return p->pillagable;}
 bool pushMissionInternal(int m,int x,int,int=0,bool=false,bool=false,int=0,CvPlot*t=NULL){mission=m;selected=x;destination=t?t->id:-1;return true;}
 void pushMission(int m,int x,int y,int f,bool a,bool b,int ai,CvPlot*t){pushMissionInternal(m,x,y,f,a,b,ai,t);}
};
struct CvReachablePlotSet{Group*g;CvReachablePlotSet(Group*p,int,int):g(p){}
 struct const_iterator{Group*g;size_t i;const_iterator(Group*p,size_t n):g(p),i(n){}bool operator!=(const const_iterator&b)const{return i!=b.i;}
  void operator++(){++i;}CvPlot*plot()const{return g->plots[i];}
  int getOpaqueInfo(int)const{return plot()->opaque;}void setOpaqueInfo(int,int n)const{plot()->opaque=n;}};
 const_iterator begin()const{return const_iterator(g,0);}const_iterator end()const{return const_iterator(g,g->plots.size());}
};
struct Base{Group group;CvPlot origin;CvPlot*end;int calls,work;bool human;
 Base():end(NULL),calls(0),work(0),human(false){origin.id=99;origin.team=0;}
 Group*getGroup(){return &group;}int getOwner()const{return 0;}int getTeam()const{return 0;}CvPlot*plot(){return &origin;}
 int area()const{return 0;}CvArea*area(){return &areaState;}bool isHuman()const{return human;}int getDomainType()const{return DOMAIN_LAND;}
 bool isEnemy(int team,const CvPlot*=NULL)const{return team==1;}int getCombatOwner(int,const CvPlot*)const{return 0;}
 int AI_pillageValue(CvPlot*p,int threshold)const{return p->value>=threshold?p->value:0;}
 bool exposedToDanger(CvPlot*p,int)const{return p->unsafe;}bool atPlot(const CvPlot*p)const{return p==&origin;}
 bool potentialWarAction(CvPlot*p)const{return p->potential;}int AI_searchRange(int r)const{return r*3;}
 bool plotOpaqueInfoMatches(int x,int,int key)const{return x==key;}
 int getPathMovementRemaining()const{return end->remaining;}
 CvPlot*getPathEndTurnPlot()const{return end;}
 bool generatePath(CvPlot*p,int,bool,int*turns,int cap=MAX_INT){++calls;work+=std::min(p->turns,cap==MAX_INT?cap:cap+1);if(!p->reachable||p->turns>cap)return false;end=p;*turns=p->turns;return true;}
};
struct Old:Base{bool AI_pillage(int);bool AI_pillageRange(int,int);};
struct Before:Base{bool AI_pillage(int);bool AI_pillageRange(int,int);};
struct New:Base{bool AI_pillage(int);bool AI_pillageRange(int,int);};
namespace UnitTravelConnectivity {
 bool landUnitCanReach(const Base*,const CvPlot*,bool){return true;}
}
namespace ContractTravel {
 bool mayArrive(const Base* u,const CvPlot* p,int turns){return u->human||p->minimumTurns<=turns;}
}
unsigned randomState=1;int rnd(int n){randomState=randomState*1664525+1013904223;return (randomState>>8)%n;}
struct Data{std::vector<CvPlot>plots;Data(unsigned seed):plots(48){randomState=seed;for(int i=0;i<48;++i){CvPlot&p=plots[i];p.id=i;p.team=rnd(3);p.turns=rnd(25);p.minimumTurns=rnd(p.turns+1);p.value=rnd(40);p.remaining=rnd(3);p.opaque=rnd(4)==0?1:0;p.owned=rnd(5)!=0;p.enemyUnit=rnd(7)==0;p.potential=rnd(4)!=0;p.npc=rnd(3)==0;p.pillagable=rnd(5)!=0;p.reachable=rnd(5)!=0;p.unsafe=rnd(4)==0;p.workingCity=rnd(4)!=0;}}
 void assign(Base&b){for(size_t i=0;i<plots.size();++i)b.group.plots.push_back(&plots[i]);}};
'''.replace('const CvPlot*=NULL','const CvPlot* =NULL').replace('int area()const{return 0;}CvArea*area()','CvArea*area()')
fixture+=(ROOT/'Sources/NavalRefugePathLimit.h').read_text()
for label,text in [('Old',old),('Before',baseline),('New',s)]:
 for sig in ['bool CvUnitAI::AI_pillage(', 'bool CvUnitAI::AI_pillageRange(']:fixture+=function(text,sig).replace('CvUnitAI::',label+'::')+'\n'
fixture+=r'''
int main(){long oldCalls=0,newCalls=0,baseCalls[2]={0},afterCalls[2]={0};
 long long oldWork=0,newWork=0,baseWork[2]={0},afterWork[2]={0};unsigned cases=0;
 for(unsigned seed=1;seed<=40000;++seed){for(int ranged=0;ranged<2;++ranged){
  Data da(seed),db(seed),dc(seed);Old a;New b;Before c;
  da.assign(a);db.assign(b);dc.assign(c);a.human=b.human=c.human=seed%5==0;owner.avoid=seed%2!=0;
  int range=seed%15,threshold=(seed/7)%3;
  bool x=ranged?a.AI_pillageRange(range,threshold):a.AI_pillage(threshold);
  bool y=ranged?b.AI_pillageRange(range,threshold):b.AI_pillage(threshold);
  bool z=ranged?c.AI_pillageRange(range,threshold):c.AI_pillage(threshold);
  assert(x==y&&a.group.mission==b.group.mission&&a.group.selected==b.group.selected&&a.group.destination==b.group.destination);
  assert(y==z&&b.group.mission==c.group.mission&&b.group.selected==c.group.selected&&b.group.destination==c.group.destination);
  assert(b.calls<=c.calls);
  if(a.human)assert(a.calls==b.calls&&a.work==b.work);
  if(ranged)for(size_t i=0;i<da.plots.size();++i){
   // A stronger cap may only weaken the cached conclusion, never mark a
   // formerly unproven plot as searched. A failed bound remains retryable.
   assert(db.plots[i].opaque==da.plots[i].opaque||db.plots[i].opaque==0);
   assert(db.plots[i].opaque==dc.plots[i].opaque);
  }
  oldCalls+=a.calls;newCalls+=b.calls;oldWork+=a.work;newWork+=b.work;++cases;
  baseCalls[ranged]+=c.calls;afterCalls[ranged]+=b.calls;
  baseWork[ranged]+=c.work;afterWork[ranged]+=b.work;
 }}
 assert(newCalls<=oldCalls&&newWork<oldWork);
 printf("PASS %u actual full/ranged pillage selectors: identical selected mission, target and tie order; human calls unchanged; partial movement, unreachable/dangerous targets, NPC policy, cached-view exclusion and conservative failed-bound metadata.\n",cases);
 printf("CONTROLLED path calls %ld ->%ld; bounded search-work proxy %I64d ->%I64d (not game timings).\n",oldCalls,newCalls,oldWork,newWork);
 for(int ranged=0;ranged<2;++ranged){
  assert(afterCalls[ranged]<baseCalls[ranged]);
  printf("PREFLIGHT %s: path calls %ld -> %ld; search-work proxy %I64d -> %I64d; same mission and opaque cache\n",
    ranged?"range":"full",baseCalls[ranged],afterCalls[ranged],baseWork[ranged],afterWork[ranged]);
 }
}
'''
compile_and_run(fixture,'pillage_score_bound')
