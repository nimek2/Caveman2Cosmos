"""Actual rally selector: stronger groups, stable ties and protected posts."""
from pathlib import Path
from NativeRegression import function, compile_and_run

ROOT = Path(__file__).resolve().parents[1]

src=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
header=(ROOT/'Sources/ArmyRallyRules.h').read_text().replace('#pragma once','')
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#define PROFILE_FUNC()
#define foreach_(decl,values) for(size_t ix=0;ix<(values).size();++ix)for(bool once=true;once;)for(decl=(values)[ix];once;once=false)
typedef int UnitAITypes;typedef int MissionAITypes;typedef int UnitValueFlags;
enum{UNITAI_ATTACK_CITY,UNITAI_ATTACK,UNITAI_COUNTER,UNITAI_RESERVE,UNITAI_WORKER,
 NO_MISSIONAI=-1,MISSIONAI_GROUP=1,MISSIONAI_ASSAULT,MISSIONAI_REGROUP,MISSIONAI_WAIT_FOR_ESCORT,MISSIONAI_WAIT_FOR_SEE_INVISIBLE,MISSIONAI_GUARD_BONUS,MISSIONAI_GUARD_CITY,MISSIONAI_LOAD_ASSAULT,MISSIONAI_HEAL_SUPPORT,MISSIONAI_PROPERTY_CONTROL_MAINTAIN};
enum{DOMAIN_LAND,DOMAIN_SEA,ACTIVITY_AWAKE,ACTIVITY_HEAL,UNITVALUE_FLAGS_DEFENSIVE=1,UNITVALUE_FLAGS_OFFENSIVE=2,MISSION_MOVE_TO_UNIT=1,MOVE_LOCAL_RALLY=8192,MOVE_NO_ENEMY_TERRITORY=4};
struct CvSelectionGroup;struct Area{}areas[2];
struct CvPlot{int x,y,team,areaID;bool valid;int getTeam()const{return team;}};
struct CvUnit{int id,owner,role,domain,areaID;bool cargo;CvPlot* tile;
 int getOwner()const{return owner;}int getID()const{return id;}int getDomainType()const{return domain;}
 bool isCargo()const{return cargo;}int AI_getUnitAIType()const{return role;}CvPlot* plot()const{return tile;}
 int getX()const{return tile->x;}int getY()const{return tile->y;}const Area* area()const{return &areas[areaID];}};
struct CvSelectionGroup{int id,mission,activity,strength;bool joins,reachable;CvUnit* head;mutable int values;int selected,orders;
 CvUnit* getHeadUnit()const{return head;}int getID()const{return id;}int AI_getMissionAIType()const{return mission;}int getActivityType()const{return activity;}
 int AI_getGenericValueTimes100(int)const{++values;return strength;}
 bool pushMissionInternal(int,int,int id,int,bool,bool,int,void*,const CvUnit*);
};
struct Player{std::vector<CvSelectionGroup*> groups;const std::vector<CvSelectionGroup*>& groups_non_empty()const{return groups;}}player;
bool CvSelectionGroup::pushMissionInternal(int,int,int id,int flags,bool,bool,int,void*,const CvUnit*){
 assert(flags==(MOVE_LOCAL_RALLY|MOVE_NO_ENEMY_TERRITORY));++orders;for(size_t i=0;i<player.groups.size();++i)if(player.groups[i]->head->id==id){
  if(!player.groups[i]->reachable)return false;selected=id;return true;}assert(false);return false;}
#define GET_PLAYER(x) player
int plotDistance(int a,int b,int c,int d){return std::max(abs(a-c),abs(b-d));}
struct CvUnitAI:CvUnit{CvSelectionGroup* group;bool allTerrain;int getTeam()const{return owner;}CvSelectionGroup* getGroup()const{return group;}
 bool isHuman()const{return false;}bool canMoveAllTerrain()const{return allTerrain;}bool isEnemy(int t)const{return t>0;}bool AI_plotValid(const CvPlot* p)const{return p->valid;}
 bool canJoinGroup(const CvPlot*,const CvSelectionGroup* other,bool whole)const{assert(whole);return other->joins;}
 bool AI_rallyToStrongerGroup();};
namespace UnitTravelConnectivity {
 bool landUnitCanReach(const CvUnit* unit,const CvPlot* plot,bool){return unit->areaID==plot->areaID;}
}
namespace ContractTravel {
 bool mayArrive(const CvUnit* unit,const CvPlot* plot,int maxTurns){
  return plotDistance(unit->getX(),unit->getY(),plot->x,plot->y)<=2*maxTurns;
 }
}
HEADER
METHOD
unsigned seed=4327;int rnd(int n){seed=seed*1664525+1013904223;return(seed>>1)%n;}
int main(){CvUnitAI actor;CvSelectionGroup own;CvPlot origin;origin.x=origin.y=0;origin.team=0;origin.valid=true;
 actor.id=999;actor.owner=0;actor.domain=DOMAIN_LAND;actor.areaID=0;actor.tile=&origin;actor.group=&own;actor.allTerrain=false;own.id=50;
 for(int trial=0;trial<30000;++trial){CvSelectionGroup g[16];CvUnit u[16];CvPlot plots[16];player.groups.clear();own.strength=1+rnd(10000);own.values=own.orders=0;own.selected=-1;
  int expected=-1,expectedOrders=0;std::vector<std::pair<int,int> > eligible;for(int i=0;i<16;++i){g[i].id=i+1;g[i].head=&u[i];g[i].mission=rnd(12)-1;g[i].activity=rnd(8)==0?ACTIVITY_HEAL:ACTIVITY_AWAKE;g[i].strength=rnd(16000);g[i].joins=rnd(6)!=0;g[i].reachable=rnd(6)!=0;g[i].values=0;
   u[i].id=i;u[i].owner=0;u[i].domain=rnd(8)?DOMAIN_LAND:DOMAIN_SEA;u[i].role=rnd(5);u[i].cargo=rnd(12)==0;u[i].areaID=rnd(7)?0:1;u[i].tile=&plots[i];plots[i].areaID=u[i].areaID;
   plots[i].x=1+rnd(12);plots[i].y=rnd(12);plots[i].team=rnd(10)?0:1;plots[i].valid=rnd(6)!=0;player.groups.push_back(&g[i]);
   bool mission=g[i].mission==-1||(g[i].mission>=1&&g[i].mission<=5);
   bool valid=mission&&u[i].role<4&&u[i].domain==DOMAIN_LAND&&!u[i].cargo&&u[i].areaID==0&&plots[i].team==0&&plots[i].valid&&g[i].joins&&g[i].activity!=ACTIVITY_HEAL;
   bool stronger=g[i].strength>=own.strength;int dist=plotDistance(0,0,plots[i].x,plots[i].y);
   if(valid&&stronger&&dist<=2*ArmyRally::MaxTurns)eligible.push_back(std::make_pair(dist,i));
  }
  std::sort(eligible.begin(),eligible.end());
  for(size_t i=0;i<eligible.size()&&expectedOrders<ArmyRally::MaxOrders;++i){
   ++expectedOrders;const int candidate=eligible[i].second;
   if(g[candidate].reachable){expected=candidate;break;}
  }
  bool result=actor.AI_rallyToStrongerGroup();assert(result==(expected>=0));assert(own.selected==expected);assert(own.values<=1);assert(own.orders==expectedOrders);
 }
 assert(!armyRallyMission(MISSIONAI_GUARD_BONUS));assert(!armyRallyMission(MISSIONAI_GUARD_CITY));assert(!armyRallyMission(MISSIONAI_LOAD_ASSAULT));
 assert(!armyRallyStronger(10600,50,500,1));assert(armyRallyStronger(100,50,100,1));assert(!armyRallyStronger(100,1,100,50));
 puts("PASS 30000 actual rally selections: nearest legal stronger army, guarded posts/loads/healing excluded, same area/domain, stable equal-strength direction, optimistic range, bounded fallback and one own value");
}
'''.replace('HEADER',header).replace('METHOD',function(src,'bool CvUnitAI::AI_rallyToStrongerGroup('))
compile_and_run(fixture,'army_rally')
