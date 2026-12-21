"""Actual old/new blockade functions: identical decisions, fewer path queries."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

old = subprocess.check_output(['git','show','50b5f0340:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define PROFILE(x)
#define FAssert(x) assert(x)
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
enum {MAX_PC_PLAYERS=2,NO_WARPLAN=0,MISSIONAI_ASSAULT,MISSIONAI_BLOCKADE,MISSION_BOMBARD,MISSION_PLUNDER,MISSION_MOVE_TO};
typedef int PlayerTypes;typedef int TeamTypes;
struct CvCity;struct CvPlot {
 int id,steps,turns,remaining,team;bool visible,enemy,plunder,reserved,reachable,safe,war,bombard;
 const CvCity* city;std::vector<CvPlot*> near;
 const std::vector<CvPlot*>& adjacent()const{return near;}
 bool isRevealed(int,bool)const{return visible;}bool isVisibleEnemyUnit(const void*)const{return enemy;}
 const CvCity* getWorkingCity()const{return city;}int getTeam()const{return team;}
 int getX()const{return id;}int getY()const{return 0;}
};
struct CvCity {CvPlot center;int pop,water,attackers,assault;
 bool revealed,coastal;int getPopulation()const{return pop;}int countNumWaterPlots()const{return water;}
 const CvPlot* plot()const{return &center;}int getTeam()const{return center.team;}
 bool isRevealed(int,bool)const{return revealed;}bool isCoastal(int)const{return coastal;}
};
int cityQueries=0;
struct Player {bool alive;std::vector<const CvCity*> list;
 bool isAliveAndTeam(int,bool)const{return alive;}int getTeam()const{return 1;}
 const std::vector<const CvCity*>& cities()const{return list;}
 int AI_adjacentPotentialAttackers(const CvPlot* p)const{++cityQueries;return p->city->attackers;}
 int AI_plotTargetMissionAIs(const CvPlot* p,int type,const void*,int)const{return type==MISSIONAI_ASSAULT?p->city->assault:(p->reserved?1:0);}
} players[2];
#define GET_PLAYER(x) players[x]
struct Team {int AI_getWarPlan(int)const{return 1;}} team;
#define GET_TEAM(x) team
struct World {int getOceanMinAreaSize()const{return 1;}};
struct Map {int getWorldSize()const{return 0;}};
struct Globals {World world;Map map;const World& getWorldInfo(int)const{return world;}const Map& getMap()const{return map;}int getMOVE_DENOMINATOR()const{return 100;}} GC;
struct Group {int target,mission,queue;const CvPlot* here;
 bool canBombard(const CvPlot* p)const{return p->bombard;}int getLengthMissionQueue()const{return queue;}
 void groupDeclareWar(const CvPlot*,bool){}
 void pushMission(int m,int,int,int,bool,bool,int,const CvPlot* p){mission=m;target=p->id;++queue;}
 bool pushMissionInternal(int m,int x,int,int,bool,bool,int,const CvPlot*){mission=m;target=x;return true;}
};
struct CvReachablePlotSet {std::vector<CvPlot*> requested;static int floods,seeded;
 struct const_iterator {CvPlot* p;const_iterator(CvPlot* q=0):p(q){}bool operator==(const const_iterator& o)const{return p==o.p;}bool operator!=(const const_iterator& o)const{return p!=o.p;}int stepDistance()const{return p->steps;}};
 CvReachablePlotSet(Group*,int){}void PopulateForTargets(const std::vector<CvPlot*>& t){++floods;seeded+=(int)t.size();requested=t;}
 const_iterator find(CvPlot* p)const{return p->reachable?const_iterator(p):end();}const_iterator end()const{return const_iterator();}
};int CvReachablePlotSet::floods=0;int CvReachablePlotSet::seeded=0;
struct CvUnitAI {Group group;CvPlot* here;const CvPlot* endpoint;int paths,remaining;mutable long pathWork;
 CvUnitAI():paths(0),remaining(0),pathWork(0){}int getTeam()const{return 0;}int getOwner()const{return 0;}
 Group* getGroup(){return &group;}const Group* getGroup()const{return &group;}CvPlot* plot()const{return here;}
 bool isEnemy(int t,const CvPlot* =0)const{return t==1;}bool canPlunder(const CvPlot* p)const{return p->plunder;}
 bool potentialWarAction(const CvPlot* p)const{return p->war;}bool atPlot(const CvPlot* p)const{return here==p;}
 bool exposedToDanger(const CvPlot* p,int)const{return !p->safe;}
 bool generatePath(const CvPlot* p,int,bool,int* turns,int limit=INT_MAX)const{CvUnitAI* u=const_cast<CvUnitAI*>(this);++u->paths;pathWork+=std::min(p->turns,limit)+1;if(p->turns>limit)return false;u->endpoint=p;u->remaining=p->remaining;*turns=p->turns;return p->reachable;}
 int getPathMovementRemaining()const{return remaining;}CvPlot* getPathEndTurnPlot()const{return const_cast<CvPlot*>(endpoint);}
 bool before();bool after();int beforeValue(const CvPlot*,const CvCity*,CvPlot*&,int=0,int=-1)const;int afterValue(const CvPlot*,const CvCity*,CvPlot*&,int=0,int=-1)const;
};
'''
for text,label in [(old,'before'),(new,'after')]:
    for method,ret in [('AI_blockadeValue','int'),('AI_blockade','bool')]:
        body=function(text,ret+' CvUnitAI::'+method+'(')
        body=body.replace('AI_blockadeValue',label+'Value').replace('CvUnitAI::AI_blockade(', 'CvUnitAI::'+label+'(')
        fixture+=body+'\n'
fixture+=r'''
unsigned seed=42791;unsigned rnd(unsigned n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
int main(){long beforeWork=0,afterWork=0,beforePaths=0,afterPaths=0,beforeSeeds=0,afterSeeds=0,beforeCities=0,afterCities=0;int cases=0;
 for(int trial=0;trial<30000;++trial){CvCity cities[4];CvPlot tiles[32];players[0].list.clear();players[1].list.clear();players[0].alive=false;players[1].alive=true;
  for(int c=0;c<4;++c){CvCity& city=cities[c];city.center.city=&city;city.center.team=1;city.pop=rnd(100);city.water=rnd(30);city.attackers=rnd(8);city.assault=rnd(4);city.revealed=rnd(5)!=0;city.coastal=rnd(5)!=0;players[1].list.push_back(&city);
   for(int j=0;j<8;++j){CvPlot& p=tiles[c*8+j];p.id=c*8+j;p.city=&city;p.team=1;p.steps=1+rnd(20);p.turns=rnd(16);p.remaining=rnd(500);p.visible=rnd(6)!=0;p.enemy=rnd(9)==0;p.plunder=rnd(6)!=0;p.reserved=rnd(3)==0;p.reachable=rnd(4)!=0;p.safe=rnd(3)!=0;p.war=rnd(6)!=0;p.bombard=rnd(2)!=0;city.center.near.push_back(&p);}
  }
  CvUnitAI a,b;a.here=b.here=&tiles[rnd(32)];a.group.here=b.group.here=a.here;a.group.queue=b.group.queue=0;a.group.target=b.group.target=-1;a.group.mission=b.group.mission=-1;
  CvReachablePlotSet::seeded=0;cityQueries=0;bool x=a.before();beforeCities+=cityQueries;beforePaths+=a.paths;beforeSeeds+=CvReachablePlotSet::seeded;
  CvReachablePlotSet::seeded=0;cityQueries=0;bool y=b.after();afterCities+=cityQueries;afterPaths+=b.paths;afterSeeds+=CvReachablePlotSet::seeded;
  assert(x==y&&a.group.target==b.group.target&&a.group.mission==b.group.mission);assert(b.paths<=a.paths);beforeWork+=a.pathWork;afterWork+=b.pathWork;
  for(int j=0;j<32;++j){CvPlot *pa=0,*pb=0;int threshold=rnd(150000);int va=a.beforeValue(&tiles[j],tiles[j].city,pa);int vb=b.afterValue(&tiles[j],tiles[j].city,pb,threshold);assert(vb==va||(vb==0&&va<=threshold));}
  ++cases;
 }
 assert(afterWork<beforeWork);
 printf("PASS bounded path fixture work %ld -> %ld (not wall-clock prediction)\n",beforeWork,afterWork);
 printf("PASS %d actual old/new blockade selectors; paths %ld -> %ld; flood targets %ld -> %ld; city queries %ld -> %ld; bounds 960000 cases\n",cases,beforePaths,afterPaths,beforeSeeds,afterSeeds,beforeCities,afterCities);
}
'''
compile_and_run(fixture,'NavalBlockadeSelectionRegression')
