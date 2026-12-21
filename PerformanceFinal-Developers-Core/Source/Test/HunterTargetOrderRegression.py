"""Actual hunter selector versus the pre-experiment function; no world knowledge gain."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

old = subprocess.check_output(['git', 'show', 'c08741024:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define nullptr 0
#define FAssert(x) assert(x)
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
enum {UNITAI_HUNTER,UNITAI_OTHER,AUTOMATE_HUNT,AUTOMATE_BORDER_PATROL,AUTOMATE_NONE,MODDEROPTION_AUTO_HUNT_NO_CITY_CAPTURING,MODDEROPTION_AUTO_PATROL_NO_CITY_CAPTURING,NO_PLAYER=-1,MISSION_MOVE_TO=7,MOVE_DIRECT_ATTACK=8};
struct CvUnit {bool animal;bool isAnimal()const{return animal;}};
struct CvPlot {int id,owner,odds,threshold,turns,end;bool city,valid,visible,enter,reachable;std::vector<CvUnit*> occupants;std::vector<const CvPlot*> tiles;
 const std::vector<const CvPlot*>& rect(int,int)const{return tiles;}const std::vector<CvUnit*>& units()const{return occupants;}
 bool isCity()const{return city;}bool isVisibleEnemyUnit(void*)const{return visible;}int getOwner()const{return owner;}int getX()const{return id;}int getY()const{return 0;}};
struct Player {bool noCity;bool isModderOption(int)const{return noCity;}} player;
#define GET_PLAYER(x) player
static int paths,oddsCalls;
struct Group {int automate,order;bool accept;int getAutomateType()const{return automate;}bool canEnterPlot(const CvPlot* p,bool)const{return p->enter;}
 int AI_attackOdds(const CvPlot* p,bool){++oddsCalls;return p->odds;}
 bool pushMissionInternal(int,int x,int,int,bool,bool){order=x;return accept;}};
template<class T>T range(T x,T a,T b){return std::max(a,std::min(b,x));}
struct CvUnitAI {CvPlot origin;Group group;std::vector<CvPlot> ends;int role;bool human,animal;CvPlot* last;
 CvPlot* plot(){return &origin;}Group* getGroup(){return &group;}int AI_getUnitAIType()const{return role;}int getOwner()const{return 0;}
 bool isHuman()const{return human;}bool isAnimal()const{return animal;}bool atPlot(const CvPlot* p)const{return p==&origin;}
 bool AI_plotValid(const CvPlot* p)const{return p->valid;}int AI_finalOddsThreshold(const CvPlot* p,int t)const{return t+p->threshold;}
 bool generatePath(const CvPlot* p,int,bool,void*,int limit){++paths;last=&ends[p->end];return p->reachable&&p->turns<=limit;}
 CvPlot* getPathEndTurnPlot(){return last;}bool before(int,int,bool,int);bool after(int,int,bool,int);};
'''
for text,name in [(old,'before'),(new,'after')]:
    body = function(text,'bool CvUnitAI::AI_huntRange(').replace('CvUnitAI::AI_huntRange','CvUnitAI::'+name)
    # A real loop preserves break in the animal-membership check.
    body = body.replace('foreach_(CvUnit * pUnit, plotX->units())\n            {',
        'for(size_t member=0;member<plotX->units().size();++member)\n            {\n                CvUnit* pUnit=plotX->units()[member];')
    fixture += body+'\n'
fixture += r'''
static unsigned rng=419;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){long bp=0,ap=0;int successes=0;
 for(int trial=0;trial<100000;++trial){CvUnitAI u;u.role=rnd(2);u.human=rnd(2)!=0;u.animal=rnd(10)==0;u.group.automate=rnd(3);u.group.accept=rnd(6)!=0;player.noCity=rnd(2)!=0;
  CvUnit animal={true},person={false};std::vector<CvPlot> tiles(1+rnd(100));u.ends.resize(tiles.size());
  for(size_t i=0;i<tiles.size();++i){CvPlot& p=tiles[i];p.id=i+10;p.owner=rnd(3)-1;p.odds=rnd(101);p.threshold=rnd(21)-10;p.turns=1+rnd(10);p.end=i;
   p.city=rnd(8)==0;p.valid=rnd(5)!=0;p.visible=rnd(3)!=0;p.enter=rnd(5)!=0;p.reachable=rnd(3)!=0;
   u.ends[i].id=1000+i;if(rnd(2))p.occupants.push_back(&animal);if(rnd(2))p.occupants.push_back(&person);u.origin.tiles.push_back(&p);}
  int radius=1+rnd(12),threshold=rnd(130)-15,minValue=rnd(110)-5;bool borders=rnd(2)!=0;
  paths=0;u.group.order=-1;bool b=u.before(radius,threshold,borders,minValue);int target=u.group.order;bp+=paths;
  paths=0;u.group.order=-1;bool a=u.after(radius,threshold,borders,minValue);ap+=paths;
  assert(a==b&&u.group.order==target);if(a)++successes;
 }
 assert(ap<bp);printf("PASS 100000 real hunter selectors: same targets, success/rejection, borders, city options, visible/invisible, animals, mixed stacks, odds, ties, unreachable targets, human automation/escort; paths %ld -> %ld; successes %d\n",bp,ap,successes);
}
'''
compile_and_run(fixture,'hunter_target_order')
