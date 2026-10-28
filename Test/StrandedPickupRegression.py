"""Actual rescue selector: corrected coast oracle, lazy flood and final orders."""
import subprocess
import re
from NativeRegression import ROOT, function, compile_and_run

BASE='fdb6a1322'
old=subprocess.check_output(['git','show',BASE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
original=function(old,'bool CvUnitAI::AI_pickupStranded(')
prior=function(subprocess.check_output(['git','show','aef01c623:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1'),'bool CvUnitAI::AI_pickupStranded(')
fixed=original.replace('&& stepDistance(plotY->getX(), plotY->getY(), getX(), getY()) > getMoves()\n\t\t\t\t\t\t|| !plotY->isVisibleEnemyUnit(this))',
    '&& (stepDistance(plotY->getX(), plotY->getY(), getX(), getY()) > getMoves()\n\t\t\t\t\t\t|| !plotY->isVisibleEnemyUnit(this)))')
assert fixed!=original
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <cstdlib>
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define PROFILE(x)
#define FErrorMsg(x)
#define FAssert(x) assert(x)
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int UnitAITypes;typedef int MissionAITypes;typedef int SpecialUnitTypes;typedef int DomainTypes;
enum {NO_UNITAI=-1,MISSIONAI_PICKUP=1,MISSION_SKIP=2,MISSION_MOVE_TO=3,MOVE_ALLOW_ADJACENT_COASTAL=4,GAMEOPTION_COMBAT_SIZE_MATTERS=5};
struct CvUnit;
struct CvPlot {int id,x,y,turns;bool coast,reachable,enemy,path;std::vector<CvPlot*> neighbours;
 int getX()const{return x;}int getY()const{return y;}bool isCoastalLand()const{return coast;}
 bool isVisibleEnemyUnit(const void*)const{return enemy;}const std::vector<CvPlot*>& adjacent()const{return neighbours;}};
struct Action {int mission,x,y,target;Action():mission(0),x(0),y(0),target(-1){}} action;
struct CvSelectionGroup {bool stranded,full;int cargo,count,volume;CvUnit* head;
 bool isStranded()const{return stranded;}bool AI_isFull()const{return full;}int getCargo()const{return cargo;}
 CvUnit* getHeadUnit(){return head;}int getNumUnitCargoVolumeTotal()const{return volume;}int getNumUnits()const{return count;}
 int getCargoSpaceAvailable(int,int)const{return 500;}
 void pushMission(int m,int x,int y,int,bool,bool,int,CvPlot* p){action.mission=m;action.x=x;action.y=y;action.target=p?p->id:-1;}
 bool pushMissionInternal(int m,int x,int y,int,bool,bool,int,CvPlot* p){pushMission(m,x,y,0,false,false,0,p);return true;}};
struct CvUnit {CvPlot* tile;int role,reservations;int AI_getUnitAIType()const{return role;}CvPlot* plot()const{return tile;}
 int getSpecialUnitType()const{return 0;}int getDomainType()const{return 0;}};
struct CvPlayerAI {std::vector<CvSelectionGroup*> all;const std::vector<CvSelectionGroup*>& groups()const{return all;}
 int AI_unitTargetMissionAIs(CvUnit* u,int*,int,CvSelectionGroup*,int)const{return u->reservations;}} player;
#define GET_PLAYER(x) ::player
struct Game {bool sm;bool isOption(int)const{return sm;}};
struct Globals {Game game;const Game& getGame()const{return game;}} GC;
static int floods=0,paths=0,queries=0;
struct CvReachablePlotSet {bool ready;CvReachablePlotSet(CvSelectionGroup*,int,int range):ready(range>=0){if(ready)++floods;}
 void Populate(int){++floods;ready=true;}int find(CvPlot* p){assert(ready);++queries;return p->reachable?0:1;}int end()const{return 1;}};
int stepDistance(int x,int y,int a,int b){return std::max(abs(x-a),abs(y-b));}
struct CvUnitAI:CvUnit {CvSelectionGroup group;bool npc,terrain;int moves;
 bool isNPC()const{return npc;}CvSelectionGroup* getGroup(){return &group;}int getOwner()const{return 0;}
 int AI_searchRange(int x)const{return x;}bool canMoveAllTerrain()const{return terrain;}bool atPlot(CvPlot* p)const{return p==tile;}
 int getX()const{return tile->x;}int getY()const{return tile->y;}int getMoves()const{return moves;}int cargoSpace()const{return 1;}
 bool generatePath(CvPlot* p,int,bool,int* turns,int limit){++paths;*turns=p->turns;return p->reachable&&p->path&&p->turns<=limit;}
 bool original(int,int);bool oracle(int,int);bool updated(int,int);bool prior(int,int);
};
'''
for body,name in ((original,'original'),(fixed,'oracle'),(prior,'prior'),(function(new,'bool CvUnitAI::AI_pickupStranded('),'updated')):
    body=re.sub(r'foreach_\(CvSelectionGroup \* groupX, player.groups\(\)\)\s*\{',
        'for(size_t gi=0;gi<player.groups().size();++gi){CvSelectionGroup* groupX=player.groups()[gi];',body)
    body=re.sub(r'foreach_\(CvPlot \* plotY, plotX->adjacent\(\)\)\s*\{',
        'for(size_t pi=0;pi<plotX->adjacent().size();++pi){CvPlot* plotY=plotX->adjacent()[pi];',body)
    fixture+=body.replace('CvUnitAI::AI_pickupStranded','CvUnitAI::'+name)+'\n'
fixture+=r'''
static unsigned rng=811;int rnd(int n){rng=rng*1664525U+1013904223U;return(rng>>8)%n;}
int main(){long bf=0,af=0,bp=0,ap=0,cf=0,cp=0;int changed=0,empty=0;
 for(int trial=0;trial<30000;++trial){std::vector<CvPlot> plots(40);std::vector<CvUnit> units(8);std::vector<CvSelectionGroup> groups(8);player.all.clear();
  for(int i=0;i<40;++i){CvPlot& p=plots[i];p.id=i;p.x=i%8;p.y=i/8;p.turns=rnd(15);p.coast=rnd(2)!=0;p.reachable=rnd(4)==0;p.enemy=rnd(4)==0;p.path=rnd(4)!=0;
   for(int k=1;k<=8;++k)p.neighbours.push_back(&plots[(i+k)%40]);}
  for(int i=0;i<8;++i){units[i].tile=&plots[rnd(40)];units[i].role=rnd(4);units[i].reservations=rnd(4);
   groups[i].stranded=rnd(4)==0;groups[i].count=1+rnd(8);groups[i].volume=groups[i].count*100;groups[i].head=rnd(8)?&units[i]:NULL;player.all.push_back(&groups[i]);}
  CvUnitAI u;u.tile=&plots[0];u.npc=rnd(10)==0;u.terrain=rnd(4)==0;u.moves=1+rnd(4);u.group.full=rnd(15)==0;u.group.cargo=rnd(2);
  GC.game.sm=rnd(2)!=0;int role=rnd(5)-1,range=1+rnd(20);
  action=Action();floods=paths=queries=0;bool a=u.oracle(role,range);Action expected=action;bf+=floods;bp+=paths;
  action=Action();floods=paths=queries=0;bool b=u.updated(role,range);af+=floods;ap+=paths;
  assert(a==b&&action.mission==expected.mission&&action.x==expected.x&&action.y==expected.y&&action.target==expected.target);
  if(floods==0)++empty;assert(floods<=1);
  action=Action();floods=paths=queries=0;bool priorResult=u.prior(role,range);cf+=floods;cp+=paths;assert(priorResult==a&&action.mission==expected.mission&&action.x==expected.x&&action.y==expected.y&&action.target==expected.target);
  action=Action();u.original(role,range);if(action.mission!=expected.mission||action.x!=expected.x||action.y!=expected.y||action.target!=expected.target)++changed;
 }
 assert(af<bf&&ap<bp&&changed>0);assert(af<cf&&ap<cp);
 printf("This patch: floods %ld -> %ld; path searches %ld -> %ld; exact selected missions unchanged.\n",cf,af,cp,ap);
 printf("PASS: 30000 actual rescue selectors match corrected coast oracle; exact paths %ld/%ld, floods %ld -> %ld; %d no-flood cases, %d original wrong-coast outcomes\n",bp,ap,bf,af,empty,changed);
 puts("PASS: NPC, full-cargo early exit source retained; null heads, role filters, coastal/all-terrain, SM volumes, reservations, range/turn bound, visible enemies and final missions");
}
'''
compile_and_run(fixture,'stranded_pickup')
