"""Execute AI_load's actual candidate-selection phase, including all cargo gates."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

old = subprocess.check_output(['git','show','5d74bf2a2:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
fixture = r'''
#include <map>
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define PROFILE(x)
#define nullptr NULL
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int UnitAITypes;typedef int MissionAITypes;
namespace MoveCheck {enum {IgnoreLocation=1};}
enum {NO_UNITAI=-1,NO_MISSIONAI=-1,DOMAIN_LAND=0,DOMAIN_SEA=1,GAMEOPTION_COMBAT_SIZE_MATTERS=1,MISSION_SKIP=0,
 MISSIONAI_LOAD_ASSAULT=1,MISSIONAI_LOAD_SETTLER=2,MISSIONAI_LOAD_SPECIAL=3,MISSIONAI_ATTACK_SPY=4};
static int paths=0,floods=0;
struct CvUnit;struct CvSelectionGroup;
struct Area {int getNumAIUnits(int,int)const{return 100;}} region;
struct CvPlot {int id,owner,team,turns;bool enemy,reachable;
 bool isVisibleEnemyUnit(const CvUnit*)const{return enemy;}int getTeam()const{return team;}bool isOwned()const{return owner>=0;}};
struct CvUnit {CvPlot tile;CvSelectionGroup* group;int id,role,cargo,space,sameCargo;bool legal,loaded,carrying;
 CvPlot* plot(){return &tile;}const CvPlot* plot()const{return &tile;}int AI_getUnitAIType()const{return role;}
 bool atPlot(const CvPlot* p)const{return p==plot();}bool canEnterPlot(const CvPlot*,int)const{return true;}
 bool canLoadOntoUnit(const CvUnit* t,const CvPlot*)const{return t->legal;}
 int cargoSpaceAvailable(int,int)const{return space;}int getUnitAICargo(int)const{return sameCargo;}int getCargo()const{return cargo;}
 CvSelectionGroup* getGroup()const{return group;}};
struct CvSelectionGroup {CvUnit* target;CvPlot* destination;int mission,count,volume;
 const CvUnit* AI_getMissionAIUnit()const{return target;}int AI_getMissionAIType()const{return mission;}
 int getNumUnits()const{return count;}int getNumUnitCargoVolumeTotal()const{return volume;}
 CvPlot* AI_getMissionAIPlot()const{return destination;}void pushMission(int){}
};
struct CvPlayer {std::vector<CvUnit*> ships;std::vector<CvSelectionGroup*> missions;
 const std::vector<CvUnit*>& getUnitsByAIRole(int)const{return ships;}
 const std::vector<CvSelectionGroup*>& groups()const{return missions;}
 int AI_unitTargetMissionAIs(const CvUnit* u,MissionAITypes* types,int n,const CvSelectionGroup* skip,int=-1,bool volume=false)const{
  int result=0;for(size_t i=0;i<missions.size();++i)if(missions[i]!=skip&&missions[i]->target==u)
   for(int j=0;j<n;++j)if(types[j]==NO_MISSIONAI||types[j]==missions[i]->mission)result+=volume?missions[i]->volume:missions[i]->count;
  return result;}
} player;
#define GET_PLAYER(x) ::player
struct Game {bool sm;bool isOption(int)const{return sm;}};
struct Globals {Game game;const Game& getGame()const{return game;}} GC;
struct CvReachablePlotSet {bool ready;CvReachablePlotSet(CvSelectionGroup*,int):ready(false){}
 void Populate(int){ready=true;++floods;}int find(const CvPlot* p)const{assert(ready);return p->reachable?0:1;}int end()const{return 1;}};
struct CvUnitAI: CvUnit {
 const CvPlot* rendezvous;bool defensive,human;bool hasCargo()const{return carrying;}bool isCargo()const{return loaded;}
 int getDomainType()const{return DOMAIN_LAND;}bool canMoveAllTerrain()const{return false;}Area* area()const{return &region;}
 int getOwner()const{return 0;}int getTeam()const{return 0;}int getSpecialUnitType()const{return 0;}
 bool atPlot(const CvPlot* p)const{return p==plot()||p==rendezvous;}bool isPotentialEnemy(int t,const CvPlot*)const{return t==1;}
 bool AI_isCityAIType()const{return defensive;}bool isHuman()const{return human;}
 bool generatePath(const CvPlot* p,int,bool,int* turns,int limit){++paths;*turns=p->turns;return p->reachable&&p->turns<=limit;}
 int legacy(UnitAITypes,MissionAITypes,UnitAITypes,int,int,int,int,int,int,int);
 int updated(UnitAITypes,MissionAITypes,UnitAITypes,int,int,int,int,int,int,int);
};
'''
fixture += (ROOT/'Sources/LoadTransportCandidate.h').read_text().replace('#pragma once','')+'\n'
for source,name in ((old,'legacy'),(new,'updated')):
    body = function(source,'bool CvUnitAI::AI_load(')
    body = body[:body.index('\n\tif (bestTransportUnit != NULL && iMaxTransportPath < MAX_INT)')]
    body = body.replace('bool CvUnitAI::AI_load','int CvUnitAI::'+name)
    fixture += body+'\n return bestTransportUnit ? bestTransportUnit->id+10 : 0;\n}\n'
fixture += r'''
static unsigned state=31;int rnd(int n){state=state*1664525U+1013904223U;return (state>>8)%n;}
int main(){int cases=0;long oldPaths=0,newPaths=0,oldFloods=0,newFloods=0;
 for(int trial=0;trial<24000;++trial){
  CvUnitAI unit;CvUnit ships[24];CvSelectionGroup groups[25];CvPlot targets[24];
  player.ships.clear();player.missions.clear();GC.game.sm=rnd(2)!=0;
  unit.rendezvous=NULL;unit.group=&groups[24];unit.loaded=false;unit.carrying=false;unit.role=rnd(4);unit.defensive=false;unit.human=false;
  groups[24].count=1+rnd(12);groups[24].volume=1+rnd(500);groups[24].target=NULL;groups[24].mission=-1;
  for(int i=0;i<24;++i){CvUnit& s=ships[i];s.id=i;s.role=rnd(4);s.space=rnd(40);s.cargo=rnd(20);s.sameCargo=rnd(5);s.legal=rnd(3)!=0;s.group=&groups[i];
   s.tile.id=i;s.tile.turns=rnd(20);s.tile.enemy=rnd(25)==0;s.tile.reachable=rnd(5)!=0;
   targets[i].owner=rnd(3)-1;targets[i].team=rnd(3)-1;
   groups[i].destination=rnd(3)?&targets[i]:NULL;groups[i].target=rnd(3)?&ships[rnd(24)]:NULL;groups[i].mission=rnd(6)-1;groups[i].count=rnd(10);groups[i].volume=rnd(50);
   player.ships.push_back(&s);player.missions.push_back(&groups[i]);}
  if(trial%5==0)unit.rendezvous=ships[rnd(24)].plot();
  player.missions.push_back(&groups[24]);
  int role=rnd(4),other=rnd(5)-1,minCargo=rnd(7)-1,minSpace=rnd(7)-1,maxSpace=rnd(50)-1,maxOur=rnd(7)-1,range=trial%3?rnd(12):MAX_INT;
  paths=floods=0;int before=unit.legacy(role,1,other,minCargo,minSpace,maxSpace,maxOur,0,range,MAX_INT);oldPaths+=paths;oldFloods+=floods;
  paths=floods=0;int after=unit.updated(role,1,other,minCargo,minSpace,maxSpace,maxOur,0,range,MAX_INT);newPaths+=paths;newFloods+=floods;
  assert(before==after);++cases;
 }
 assert(newPaths<oldPaths&&newFloods<oldFloods);
 printf("PASS %d actual transport selectors: reservations, Size Matters, cargo/role/capacity gates, enemy destinations, path turns, scores and tie order; paths %ld -> %ld; floods %ld -> %ld\n",cases,oldPaths,newPaths,oldFloods,newFloods);
}
'''
if __name__=='__main__':compile_and_run(fixture,'load_preflight')
