"""Execute actual blockade dispatch and lazy reachable helper against their baseline."""
import subprocess,re
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','fb9452f94:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
def blockade(source,name):
 s=function(source,'bool CvUnitAI::AI_blockade(')
 s=s[:s.index('\n\tif (pBestPlot != NULL && pBestBlockadePlot != NULL)')]+ '\n chosen=pBestBlockadePlot?pBestBlockadePlot->id:-1;return chosen>=0;\n}'
 s=s.replace('CvUnitAI::AI_blockade(', 'CvUnitAI::'+name+'(')
 s=s.replace('foreach_(const CvCity * pCity, GET_PLAYER((PlayerTypes)iI).cities())',
 'for(size_t ci=0;ci<players[iI].cs.size();++ci)if(const CvCity* pCity=players[iI].cs[ci])')
 s=s.replace('foreach_(CvPlot * plotX, pCity->plot()->adjacent())',
 'for(size_t pi=0;pi<pCity->plot()->adj.size();++pi)if(CvPlot* plotX=pCity->plot()->adj[pi])')
 return s
helper=function((ROOT/'Sources/CvReachablePlotSet.cpp').read_text(encoding='latin1'),'bool CvReachablePlotSet::containsWithinRange(')
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <climits>
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define PROFILE(x)
#define MAX_PC_PLAYERS 4
#define MISSIONAI_BLOCKADE 0
#define GET_PLAYER(x) players[x]
#define GET_TEAM(x) teams[x]
typedef int TeamTypes;typedef int PlayerTypes;
enum {NO_WARPLAN=0};
struct CvCity;struct CvUnitAI;
struct CvPlot{int id,team,value,dist;bool revealed,enemy,plunder,danger,reachable,war;CvCity* city;std::vector<CvPlot*> adj;
 bool isRevealed(int,bool)const{return revealed;}CvCity* getWorkingCity()const{return city;}
 bool isVisibleEnemyUnit(const CvUnitAI*)const{return enemy;}int getTeam()const{return team;}};
struct CvCity{CvPlot* p;bool revealed,coast;CvPlot* plot()const{return p;}bool isRevealed(int,bool)const{return revealed;}bool isCoastal(int)const{return coast;}};
struct Team{int plan;int AI_getWarPlan(int)const{return plan;}}teams[4];
struct Player{bool alive;std::vector<CvCity*> cs;bool isAliveAndTeam(int,bool)const{return alive;}int getTeam()const{return 1;}
 int AI_plotTargetMissionAIs(CvPlot* p,int,void*,int){return p->id%7==0;}}players[4];
struct Info{int getOceanMinAreaSize()const{return 1;}};
struct Globals{int getWorldSize()const{return 0;}Globals& getMap(){return *this;}Info getWorldInfo(int){return Info();}}GC;
int populates=0,chosen=-1;
struct CvReachablePlotSet{
 int m_iRange;struct It{CvPlot* p;bool operator!=(const It& r)const{return p!=r.p;}int stepDistance()const{return p->dist;}};typedef It const_iterator;
 CvReachablePlotSet(void*,int,int r=-1):m_iRange(-1){if(r>=0)Populate(r);}
 void PopulateForTargets(const std::vector<CvPlot*>& t){m_iRange=0;if(!t.empty())Populate(INT_MAX);}
 void Populate(int r){++populates;m_iRange=r;}It find(CvPlot* p){It i={m_iRange>=0&&p->reachable?p:NULL};return i;}
 It end(){It i={NULL};return i;}bool containsWithinRange(CvPlot*,int);
};
struct CvUnitAI{
 bool enemy;int getTeam()const{return 0;}int getOwner()const{return 0;}void* getGroup(){return this;}
 bool isEnemy(int)const{return enemy;}bool canPlunder(CvPlot* p){return p->plunder;}bool potentialWarAction(CvPlot* p){return p->war;}
 int AI_blockadeValue(CvPlot* p,const CvCity*,CvPlot*& end){end=p;return p->value;}bool exposedToDanger(CvPlot* p,int){return p->danger;}
 bool before();bool after();
};
HELPER
BEFORE
AFTER
unsigned seed=71;unsigned rnd(unsigned n){seed=1664525*seed+1013904223;return (seed>>16)%n;}
int main(){int saved=0,selected=0;CvUnitAI u;CvPlot plots[17];CvCity cities[4];
 for(int trial=0;trial<30000;++trial){
  for(int j=0;j<4;++j){players[j].cs.clear();players[j].alive=rnd(2)!=0;teams[j].plan=rnd(2);cities[j].p=&plots[j];cities[j].coast=rnd(2)!=0;cities[j].revealed=rnd(2)!=0;players[j].cs.push_back(&cities[j]);}
  for(int j=0;j<17;++j){CvPlot& p=plots[j];p.adj.clear();p.id=j;p.team=1;p.value=rnd(100);p.dist=rnd(40);p.city=&cities[j%4];p.revealed=rnd(2)!=0;p.enemy=rnd(2)!=0;p.plunder=rnd(2)!=0;p.danger=rnd(2)!=0;p.reachable=rnd(2)!=0;p.war=rnd(2)!=0;}
  for(int j=0;j<4;++j)for(int k=0;k<8;++k)plots[j].adj.push_back(&plots[(j+k)%17]);
  u.enemy=rnd(2)!=0;populates=0;bool b=u.before();int expected=chosen,oldCount=populates;selected+=b;
  populates=0;bool a=u.after();assert(a==b&&chosen==expected);assert(populates<=oldCount);saved+=oldCount-populates;
 }
 assert(saved>0&&saved<30000&&selected>0);printf("PASS: 30000 actual blockade evaluations; identical targets, %d unnecessary floods avoided\n",saved);
 CvReachablePlotSet s(&u,0);populates=0;plots[0].reachable=true;assert(s.containsWithinRange(&plots[0],2));assert(s.containsWithinRange(&plots[0],1));assert(populates==1);s.containsWithinRange(&plots[0],8);assert(populates==2);
}
'''
fixture=fixture.replace('HELPER',helper).replace('BEFORE',blockade(old,'before')).replace('AFTER',blockade(new,'after'))
compile_and_run(fixture,'ReachableDemandRegression')
# Other consumers retain their range/flags. Grouping has a separate executable
# contract-side-effect regression in GroupReachabilityContractsRegression.py.
for sig in ['bool CvUnitAI::AI_group(', 'bool CvUnitAI::AI_retreatToCity(', 'bool CvUnitAI::AI_moveToStagingCity(']:
 s=function(new,sig);assert 'containsWithinRange(' in s or 'PopulateForTargets(' in s
assert 'if (bPrimary' in function(new,'bool CvUnitAI::AI_retreatToCity(')
