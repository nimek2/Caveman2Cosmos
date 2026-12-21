"""Execute the production civilian continuations against live-state changes."""
from NativeRegression import ROOT, compile_and_run

fixture = r'''
#include <cassert>
#define AI_PERF_SCOPE(x)
#include <cstdio>
#include <vector>
#include <boost155/foreach.hpp>
#define foreach_ BOOST_155_FOREACH
#include "CivilianDecision.h"
typedef int BonusTypes;
typedef int BuildTypes; typedef int MissionAITypes;
enum {DOMAIN_LAND, DOMAIN_SEA, NO_BUILD=-1, NO_ROUTE=-1};
enum {NO_BONUS=-1,NO_MISSIONAI=-1, MISSIONAI_BUILD=1, MISSIONAI_WAIT_FOR_ESCORT,
 MISSIONAI_PICKUP, MISSIONAI_FOUND};
enum {MISSION_SKIP, MISSION_ROUTE_TO, MISSION_FOUND, MISSION_MOVE_TO, MISSION_BUILD};
enum {MOVE_WITH_CAUTION=1, MOVE_SAFE_TERRITORY=2, MOVE_NO_ENEMY_TERRITORY=4, MOVE_IGNORE_DANGER=8,
 HIGHEST_PRIORITY_ESCORT_PRIORITY,
 OFFENSIVE_UNITCAPABILITIES, UNITAI_ESCORT, CONTRACTUAL_STATE_AWAITING_ANSWER};
struct CvUnit {int owner,id,role,cargo;bool movable;
 CvUnit():owner(0),id(0),role(0),cargo(0),movable(true){}
 int getOwner()const{return owner;}int getID()const{return id;}
 int AI_getUnitAIType()const{return role;}int getCargo()const{return cargo;}
 bool canMove()const{return movable;}};
struct CvPlot;
struct CvCity {int owner,best,value;CvCity():owner(0),best(2),value(100){}
 int getOwner()const{return owner;}int getCityPlotIndex(const CvPlot*)const{return 1;}
 int AI_getBestBuild(int)const{return best;}int AI_getBestBuildValue(int)const{return value;}}jobCity;
struct CvPlot {
 CvCity*working;
 int x,y,owner,improvement,route,feature,unitCount,value; bool city,enemy,connected,found,build;
 CvPlot():x(0),y(0),owner(0),improvement(0),route(0),feature(0),unitCount(1),value(100),
 city(false),enemy(false),connected(false),found(true),build(true),working(NULL){}
 const CvCity*getWorkingCity()const{return working;}
 std::vector<CvUnit*> local; std::vector<BonusTypes> resources;bool worked,outpost;
 const std::vector<CvUnit*>&units()const{return local;}
 bool isBeingWorked()const{return worked;}bool isResourceOutpost()const{return outpost;}
 std::vector<BonusTypes>getMapResources(int,bool)const{return resources;}
 int getNonObsoleteBonusType(int)const{return resources.empty()?NO_BONUS:resources[0];}
 int getX()const{return x;} int getY()const{return y;} int getOwner()const{return owner;}
 int getImprovementType()const{return improvement;} int getRouteType()const{return route;}
 int getFeatureType()const{return feature;} int getNumUnits()const{return unitCount;}
 bool isCity()const{return city;} bool isVisibleEnemyUnit(const void*)const{return enemy;}
 bool isConnectedToCapital(int)const{return connected;} int getFoundValue(int){return value;}
};
struct CvSelectionGroup {
 int mission,members,strength,pushed,lastMission,paths,bestBuild; bool defend,result;
 CvPlot* target;
 CvSelectionGroup():mission(MISSIONAI_WAIT_FOR_ESCORT),members(1),strength(0),pushed(0),
 lastMission(-1),paths(0),bestBuild(2),defend(false),result(true),target(NULL){}
 int AI_getMissionAIType()const{return mission;} CvPlot* AI_getMissionAIPlot()const{return target;}
 int getNumUnits()const{return members;} bool canDefend()const{return defend;}
 int getStrength()const{return strength;}
 void clearMissionQueue(){pushed=0;}bool startMission(){return result;}
 int getBestBuildRoute(const CvPlot*,BuildTypes* b)const{*b=bestBuild;return bestBuild;}
 bool pushMissionInternal(int m,int,int,int,bool,bool,int ai,const CvPlot* p){
  ++pushed;lastMission=m;mission=ai;target=const_cast<CvPlot*>(p);return result;}
 void pushMission(int m,int=-1,int=-1,int=0,bool=false,bool=false,int ai=-1,const CvPlot* p=NULL){
  ++pushed;lastMission=m;mission=ai;target=const_cast<CvPlot*>(p);}
 void AI_setMissionAI(int m,const CvPlot* p,const void*){mission=m;target=const_cast<CvPlot*>(p);}
};
struct Broker {int ads; Broker():ads(0){}
 void advertiseWork(int,int,int,int,const void*,int,int){++ads;}};
struct CvPlayerAI {
 int cities,pickups,reservations; bool financial,danger; std::vector<CvPlot*> sites; Broker broker;
 CvPlayerAI():cities(2),pickups(0),reservations(0),financial(false),danger(false){}
 int AI_getNumCitySites()const{return (int)sites.size();} CvPlot* AI_getCitySite(int n)const{return sites[n];}
 int getNumCities()const{return cities;} bool AI_isFinancialTrouble()const{return financial;}
 int AI_unitTargetMissionAIs(const void*,int)const{return pickups;}
 int AI_plotTargetMissionAIs(const CvPlot*,int,const CvSelectionGroup*,int=0)const{return reservations;}
 bool AI_getAnyPlotDanger(const CvPlot*,int,bool)const{return danger;}
 Broker& getContractBroker(){return broker;}
} player;
#define GET_PLAYER(x) player
struct Map {int type; CvPlot plots[8];Map():type(0){for(int i=0;i<8;++i)plots[i].x=i;}
 int getType()const{return type;} int plotNum(int x,int)const{return x;}
 CvPlot* plotByIndex(int n){return n>=0&&n<8?&plots[n]:NULL;}};
struct Game {int turn;Game():turn(10){}int getGameTurn()const{return turn;}};
struct Globals {Map map;Game game;Map&getMap(){return map;}Game&getGame(){return game;}} GC;
namespace UnitTravelConnectivity {bool connected=true;bool landUnitCanReach(const void*,const CvPlot*){return connected;}}
struct CvUnitAI {
 CivilianDecision::State m_civilianDecision; CvSelectionGroup group;
 int owner,role,type,groupId,domain,location,minDefense,m_contractsLastEstablishedTurn,m_contractualState;
 mutable int safeQueries,ignoreQueries,foundQueries;
 bool human,npc,cargo,dead,head,routeAllowed,valid,safe,physical;
 CvUnitAI():owner(0),role(3),type(10),groupId(20),domain(DOMAIN_LAND),location(0),minDefense(100),
 m_contractsLastEstablishedTurn(-1),m_contractualState(0),safeQueries(0),ignoreQueries(0),foundQueries(0),
 human(false),npc(false),cargo(false),dead(false),head(true),routeAllowed(true),valid(true),safe(false),physical(true){}
 int getOwner()const{return owner;} int AI_getUnitAIType()const{return role;}
 int getTeam()const{return owner;}
 int getUnitType()const{return type;}int getGroupID()const{return groupId;}int getDomainType()const{return domain;}
 bool isHuman()const{return human;}bool isNPC()const{return npc;}bool isCargo()const{return cargo;}
 bool isDelayedDeath()const{return dead;}bool isGroupHead()const{return head;}
 CvSelectionGroup*getGroup()const{return const_cast<CvSelectionGroup*>(&group);}
 CvPlot*plot()const{return GC.getMap().plotByIndex(location);}
 int getX()const{return plot()->x;}int getY()const{return plot()->y;}
 bool canFound(const CvPlot* p)const{++foundQueries;return p->found;}
 bool canBuild(const CvPlot* p,int)const{return p->build;}bool canBuildRoute()const{return routeAllowed;}
 bool AI_plotValid(const CvPlot*)const{return valid;}bool atPlot(const CvPlot* p)const{return p==plot();}
 bool generateSafePathforVulnerable(const CvPlot*)const{++safeQueries;return safe;}
 bool generateIgnoreDangerPath(const CvPlot*)const{++ignoreQueries;return physical;}
 bool generatePath(const CvPlot*,int flags,bool)const{
  if(flags!=MOVE_SAFE_TERRITORY)assert(flags&MOVE_NO_ENEMY_TERRITORY);
  if(flags&MOVE_IGNORE_DANGER){++ignoreQueries;return physical;}++safeQueries;return safe;}
 const CvPlot*getPathEndTurnPlot()const{return GC.getMap().plotByIndex(1);}
 bool exposedToDanger(const CvPlot*,int)const{return player.danger;}
 int AI_minSettlerDefense()const{return minDefense;}
 void AI_rememberCivilianDecision(int,const CvPlot*,int=0);
 bool AI_civilianDecisionContext()const;std::vector<int>AI_civilianCitySites()const;
 std::vector<int>AI_civilianLocalUnits()const;std::vector<int>AI_civilianRouteEvidence(const CvPlot*)const;
 bool AI_continueWorkerRoute();bool AI_continueSettlerEscort();bool AI_continueFoundingMission();
 void AI_requestSettlerEscort();
};
#include "CvCivilianDecision.inl"
void setup(CvUnitAI& u,int kind){
 player=CvPlayerAI();GC.map=Map();GC.game=Game();u=CvUnitAI();UnitTravelConnectivity::connected=true;
 GC.map.plots[0].city=true;player.sites.push_back(&GC.map.plots[3]);
 for(int i=0;i<8;++i){GC.map.plots[i].worked=false;GC.map.plots[i].outpost=false;}
 u.group.target=&GC.map.plots[2];
 if(kind==CivilianDecision::SETTLER_ESCORT){u.role=2;u.group.target=u.plot();}
 if(kind==CivilianDecision::WORKER_CITY_JOB){jobCity=CvCity();u.group.target->working=&jobCity;u.group.mission=MISSIONAI_BUILD;u.safe=true;}
 u.AI_rememberCivilianDecision(kind,u.group.target,1);
 if(kind==CivilianDecision::WORKER_CITY_JOB){u.m_civilianDecision.build=2;u.m_civilianDecision.pickup=GC.game.turn;}
 assert(u.m_civilianDecision.kind==kind);
}
int main(){
 CvUnitAI u;int checked=0;
 // AI policy: reuse one accepted improvement for up to six turns, with live
 // execution checks; route-building capability is irrelevant to this kind.
 setup(u,CivilianDecision::WORKER_CITY_JOB);u.routeAllowed=false;
 for(int i=0;i<6;++i){assert(u.AI_continueWorkerRoute());assert(u.group.lastMission==MISSION_BUILD);++GC.game.turn;}
 assert(!u.AI_continueWorkerRoute()&&u.m_civilianDecision.kind==0);
 for(int change=0;change<15;++change){setup(u,CivilianDecision::WORKER_CITY_JOB);
  switch(change){case 0:jobCity.best=3;break;case 1:jobCity.value=0;break;case 2:jobCity.owner=1;break;
   case 3:u.group.target->working=NULL;break;case 4:u.safe=false;break;case 5:player.danger=true;break;
   case 6:u.group.target->build=false;break;case 7:u.group.target->enemy=true;break;case 8:u.group.target->owner=1;break;
   case 9:++u.groupId;break;case 10:++u.group.members;break;case 11:++u.type;break;
   case 12:++player.cities;break;case 13:player.financial=true;break;case 14:--GC.game.turn;break;}
  assert(!u.AI_continueWorkerRoute()&&u.m_civilianDecision.kind==0&&u.group.pushed==0);++checked;
 }
 setup(u,CivilianDecision::WORKER_CITY_JOB);u.location=2;u.safe=false;
 assert(u.AI_continueWorkerRoute()&&u.safeQueries==0&&u.group.lastMission==MISSION_BUILD);
 // A failed safety path retains this one job across arbitrarily many turns.
 setup(u,CivilianDecision::WORKER_ROUTE);
 for(int i=0;i<30;++i){++GC.game.turn;assert(u.AI_continueWorkerRoute());
  assert(u.group.lastMission==MISSION_SKIP&&u.group.target==&GC.map.plots[2]);}
 assert(u.safeQueries==30&&u.ignoreQueries==30); // No scan over other jobs.
 u.safe=true;assert(u.AI_continueWorkerRoute());assert(u.group.lastMission==MISSION_ROUTE_TO);
 // Each relevant live-state change invalidates, without issuing an order.
 for(int change=0;change<21;++change){setup(u,CivilianDecision::WORKER_ROUTE);
  switch(change){case 0:u.human=true;break;case 1:u.npc=true;break;case 2:u.cargo=true;break;
   case 3:u.dead=true;break;case 4:u.head=false;break;case 5:u.owner=1;break;
   case 6:++GC.map.type;break;case 7:++u.role;break;case 8:++u.type;break;
   case 9:++u.groupId;break;case 10:++u.group.members;break;case 11:++player.cities;break;
   case 12:player.financial=true;break;case 13:GC.map.plots[2].owner=1;break;
   case 14:++GC.map.plots[2].route;break;case 15:++GC.map.plots[2].improvement;break;
   case 16:++GC.map.plots[2].feature;break;case 17:GC.map.plots[2].enemy=true;break;
   case 18:GC.map.plots[2].build=false;break;case 19:player.reservations=1;break;
   case 20:u.group.mission=MISSIONAI_FOUND;break;}
  assert(!u.AI_continueWorkerRoute());assert(u.m_civilianDecision.kind==0&&u.group.pushed==0);++checked;
 }
 setup(u,CivilianDecision::WORKER_ROUTE);u.physical=false;
 assert(!u.AI_continueWorkerRoute()&&u.group.pushed==0);
 setup(u,CivilianDecision::WORKER_ROUTE);u.group.bestBuild=3;
 assert(!u.AI_continueWorkerRoute()&&u.group.pushed==0);++checked;
 setup(u,CivilianDecision::WORKER_ROUTE);UnitTravelConnectivity::connected=false;
 assert(!u.AI_continueWorkerRoute()&&u.group.pushed==0);++checked;
 setup(u,CivilianDecision::WORKER_CONNECTION);GC.map.plots[2].connected=true;
 assert(!u.AI_continueWorkerRoute()&&u.group.pushed==0);
 setup(u,CivilianDecision::SETTLER_ESCORT);
 for(int i=0;i<30;++i){++GC.game.turn;assert(u.AI_continueSettlerEscort());
  assert(u.group.lastMission==MISSION_SKIP);assert(u.AI_continueSettlerEscort());}
 assert(player.broker.ads==30&&u.safeQueries==0&&u.ignoreQueries==0);
 // Replacing a transport or changing its free cargo/movement wakes the wait,
 // even when the number of units on the city tile is unchanged.
 for(int change=0;change<5;++change){setup(u,CivilianDecision::SETTLER_ESCORT);
  CvUnit ship;u.plot()->local.push_back(&ship);
  u.AI_rememberCivilianDecision(CivilianDecision::SETTLER_ESCORT,u.plot());
  switch(change){case 0:++ship.id;break;case 1:++ship.owner;break;case 2:++ship.role;break;
   case 3:++ship.cargo;break;case 4:ship.movable=false;break;}
  assert(!u.AI_continueSettlerEscort()&&u.group.pushed==0);++checked;
 }
 for(int change=0;change<2;++change){setup(u,CivilianDecision::WORKER_ROUTE);
  switch(change){case 0:GC.map.plots[2].worked=true;break;case 1:GC.map.plots[2].resources.push_back(1);break;}
  assert(!u.AI_continueWorkerRoute()&&u.group.pushed==0);++checked;
 }
 for(int change=0;change<8;++change){setup(u,CivilianDecision::SETTLER_ESCORT);
  switch(change){case 0:++u.location;break;case 1:++u.group.members;break;
   case 2:++GC.map.plots[0].unitCount;break;case 3:++player.pickups;break;
   case 4:GC.map.plots[3].value=0;break;case 5:GC.map.plots[3].found=false;break;
   case 6:player.sites.push_back(&GC.map.plots[4]);break;
   case 7:u.group.defend=true;u.group.strength=101;break;}
  assert(!u.AI_continueSettlerEscort());assert(u.group.pushed==0);++checked;
 }
 // Score changes alone cannot let a waiting settler leave without its escort.
 // Availability and sign changes still wake the normal policy immediately.
 setup(u,CivilianDecision::SETTLER_ESCORT);
 for(int i=1;i<1000;++i){GC.map.plots[3].value=i;assert(u.AI_continueSettlerEscort());}
 for(int change=0;change<3;++change){setup(u,CivilianDecision::SETTLER_ESCORT);
  switch(change){case 0:GC.map.plots[3].enemy=true;break;
   case 1:player.reservations=1;break;case 2:GC.map.plots[3].value=-1;break;}
  assert(!u.AI_continueSettlerEscort());assert(u.group.pushed==0);++checked;
 }
 setup(u,CivilianDecision::SETTLER_ESCORT);player.danger=true;
 assert(!u.AI_continueSettlerEscort()&&u.group.pushed==0);++checked;
 setup(u,CivilianDecision::SETTLER_ESCORT);UnitTravelConnectivity::connected=false;
 assert(!u.AI_continueSettlerEscort()&&u.group.pushed==0);++checked;
 setup(u,CivilianDecision::SETTLER_ESCORT);u.group.mission=MISSIONAI_FOUND;
 u.group.target=&GC.map.plots[3];u.group.defend=true;u.group.strength=100;u.safe=true;
 assert(u.AI_continueFoundingMission()&&u.safeQueries==1&&u.group.target==&GC.map.plots[3]);
 assert(u.group.lastMission==MISSION_MOVE_TO);
 for(int change=0;change<5;++change){setup(u,CivilianDecision::SETTLER_ESCORT);
  u.group.mission=MISSIONAI_FOUND;u.group.target=&GC.map.plots[3];u.group.defend=true;u.group.strength=100;u.safe=true;
  switch(change){case 0:GC.map.plots[3].found=false;break;case 1:GC.map.plots[3].enemy=true;break;
   case 2:u.group.strength=50;break;case 3:u.safe=false;break;case 4:player.reservations=1;break;}
  assert(!u.AI_continueFoundingMission());assert(u.group.pushed==0&&u.group.mission==NO_MISSIONAI);++checked;
 }
 setup(u,CivilianDecision::SETTLER_ESCORT);u.location=3;u.group.mission=MISSIONAI_FOUND;
 u.group.target=u.plot();u.group.defend=true;u.group.strength=100;u.safe=true;
 assert(u.AI_continueFoundingMission()&&u.group.lastMission==MISSION_FOUND);
 printf("PASS civilian production continuations: 30-turn waits, one-job safety validation, fresh escort ads, arrival, %d invalidation cases; no repeated site paths\n",checked);
}
'''
compile_and_run(fixture,'civilian_decision')
