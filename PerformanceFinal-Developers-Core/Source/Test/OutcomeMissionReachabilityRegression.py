"""Actual outcome mission selectors, including empty/zero-value destinations."""
import subprocess
import re
from NativeRegression import ROOT, function, compile_and_run

BASE='0d6379c0d'
old=subprocess.check_output(['git','show',BASE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture=r'''
#include <vector>
#include <map>
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include "SubduedAnimalPolicy.h"
#define PROFILE_FUNC()
#define AI_PERF_SCOPE(x)
#define MAX_INT INT_MAX
#define FAssert(x) assert(x)
typedef int MissionTypes;typedef int UnitCombatTypes;
enum {NO_MISSION=-1,NO_TEAM=-1,NO_MISSIONAI=0,UNITAI_SUBDUED_ANIMAL=4,MISSION_HEAL=1,MISSION_MOVE_TO=2,MOVE_NO_ENEMY_TERRITORY=4,MOVE_WITH_CAUTION=8,MOVE_AVOID_ENEMY_UNITS=16};
struct CvCity;struct CvUnitAI;
struct CvPlot {int id,owner,turns;bool reachable,path;CvCity* city;CvPlot* routeEnd;
 int getX()const{return id;}int getY()const{return 0;}int getOwner()const{return owner;}CvCity* getPlotCity()const{return city;}};
struct CvCity {CvPlot* tile;CvPlot* plot()const{return tile;}};
struct CvOutcomeList {bool somewhere;std::vector<bool> possible;std::vector<int> values;
 bool isPossibleSomewhere(const CvUnitAI&)const{return somewhere;}
 bool isPossibleInPlot(const CvUnitAI&,const CvPlot& p)const{return possible[p.id];}
 int AI_getValueInPlot(const CvUnitAI&,const CvPlot& p)const{return values[p.id];}};
struct CvUnitInfo {std::vector<std::pair<int,const CvOutcomeList*> > missions;
 int getNumActionOutcomes()const{return missions.size();}int getActionOutcomeMission(int i)const{return missions[i].first;}
 const CvOutcomeList* getActionOutcomeList(int i)const{return missions[i].second;}};
typedef CvUnitInfo CvUnitCombatInfo;
struct UnitCombatKeyedInfo {bool m_bHasUnitCombat;};
struct Player {std::vector<CvCity*> towns;const std::vector<CvCity*>& cities()const{return towns;}}player;
#define GET_PLAYER(x) ::player
struct Map {CvCity* closest;CvCity* findCity(int,int,int,int,bool,bool)const{return closest;}};
struct Globals {Map map;std::vector<CvUnitCombatInfo> combats;Map& getMap(){return map;}
 const CvUnitCombatInfo& getUnitCombatInfo(int i)const{return combats[i];}} GC;
struct Action {int mission,x,y,flags,goal;bool operator==(const Action& o)const{return mission==o.mission&&x==o.x&&y==o.y&&flags==o.flags&&goal==o.goal;}};
static std::vector<Action> actions;static int floods=0,paths=0;static CvPlot* origin;
struct Group {bool accepts;bool pushMissionInternal(int m,int x=-1,int y=-1,int flags=0,bool=false,bool=false,int=0,const CvPlot* goal=NULL){Action a={m,x,y,flags,goal?goal->id:-1};actions.push_back(a);return accepts;}};
struct CvReachablePlotSet {bool ready;CvReachablePlotSet(Group*,int,int range):ready(range>=0){if(ready)++floods;}
 void Populate(int){++floods;ready=true;}int find(const CvPlot* p){assert(ready);return p==origin||p->reachable?0:1;}int end()const{return 1;}};
struct CvUnitAI {CvUnitInfo info;std::map<int,UnitCombatKeyedInfo> m_unitCombatKeyedInfo;CvPlot* tile;CvPlot* lastEnd;int damage,role;Group group;
 CvUnitAI():role(0){}int AI_getUnitAIType()const{return role;}
 const CvUnitInfo& getUnitInfo()const{return info;}CvPlot* plot()const{return tile;}int getX()const{return tile->id;}int getY()const{return 0;}
 int getOwner()const{return 0;}int getDamage()const{return damage;}Group* getGroup(){return &group;}bool atPlot(const CvPlot* p)const{return p==tile;}
 bool generatePath(CvPlot* p,int,bool,int* turns=NULL,int limit=MAX_INT){++paths;lastEnd=p==tile?p:p->routeEnd;if(turns)*turns=p==tile?0:p->turns;return p==tile||(p->path&&p->turns<=limit);}CvPlot* getPathEndTurnPlot()const{return lastEnd;}
 bool legacy();bool updated();
};
'''
for source,name in ((old,'legacy'),(new,'updated')):
    body=function(source,'bool CvUnitAI::AI_outcomeMission(')
    body=body.replace(function(body,'if (gUnitLogLevel >= 2)'), '')
    body=re.sub(r'foreach_\(const CvCity \* pLoopCity, GET_PLAYER\(getOwner\(\)\).cities\(\)\)\s*\{',
        'for(size_t ci=0;ci<player.towns.size();++ci){const CvCity* pLoopCity=player.towns[ci];',body)
    fixture+=body.replace('CvUnitAI::AI_outcomeMission','CvUnitAI::'+name)+'\n'
fixture+=r'''
static unsigned rng=819;int rnd(int n){rng=rng*1664525U+1013904223U;return(rng>>8)%n;}
int main(){long bf=0,af=0,bp=0,ap=0;int empty=0;
 for(int trial=0;trial<30000;++trial){std::vector<CvPlot> plots(16);std::vector<CvCity> towns(rnd(12));std::vector<CvOutcomeList> outcomes(5);
  player.towns.clear();for(int i=0;i<16;++i){plots[i].id=i;plots[i].owner=rnd(2);plots[i].turns=0;plots[i].reachable=rnd(3)!=0;plots[i].path=rnd(3)!=0;plots[i].city=NULL;plots[i].routeEnd=&plots[15];}
  for(size_t i=0;i<towns.size();++i){towns[i].tile=&plots[i];plots[i].city=&towns[i];player.towns.push_back(&towns[i]);}
  GC.map.closest=towns.empty()?NULL:&towns[0];GC.combats.assign(2,CvUnitCombatInfo());
  CvUnitAI unit;unit.tile=&plots[rnd(14)];unit.lastEnd=unit.tile;unit.damage=rnd(2)*20;unit.group.accepts=rnd(5)!=0;origin=unit.tile;
  for(int i=0;i<5;++i){outcomes[i].somewhere=rnd(3)!=0;for(int p=0;p<16;++p){outcomes[i].possible.push_back(rnd(3)==0);outcomes[i].values.push_back(rnd(8)==0?rnd(80):0);}}
  for(int i=0,n=rnd(5);i<n;++i)unit.info.missions.push_back(std::make_pair(rnd(6)-1,&outcomes[rnd(5)]));
  for(int c=0;c<2;++c){unit.m_unitCombatKeyedInfo[c].m_bHasUnitCombat=rnd(2)!=0;for(int i=0,n=rnd(3);i<n;++i)GC.combats[c].missions.push_back(std::make_pair(rnd(6)-1,&outcomes[rnd(5)]));}
  floods=paths=0;actions.clear();bool a=unit.legacy();std::vector<Action> expected=actions;bf+=floods;bp+=paths;
  unit.lastEnd=unit.tile;floods=paths=0;actions.clear();bool b=unit.updated();af+=floods;ap+=paths;
  assert(a==b&&actions==expected);assert(floods<=1);if(floods==0)++empty;
 }
 assert(af<bf&&bp==ap);
 printf("PASS: 30000 actual outcome selectors; identical missions/flags/destinations/healing/failure behavior; paths %ld/%ld, floods %ld -> %ld (%d no-flood cases)\n",bp,ap,bf,af,empty);
 puts("PASS: unit/combat outcome lists, no cities, local/remote, unavailable and zero-value outcomes, unreachable coasts and exact path failure");
}
'''
compile_and_run(fixture,'outcome_mission_reachability')
