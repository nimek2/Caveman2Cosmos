"""Execute the actual cached pickup validation with live port/cargo changes."""
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvNavalCommitment.inl').read_text()
fixture=r'''
#include <cassert>
#include <cstdio>
#include <algorithm>
#include "NavalCommitment.h"
typedef int UnitAITypes;typedef int AreaAITypes;
enum {NO_UNITAI=-1,UNITAI_ASSAULT_SEA,UNITAI_SETTLER_SEA,UNITAI_ATTACK_CITY,UNITAI_CITY_DEFENSE,UNITAI_WORKER,UNITAI_SETTLE,
 AREAAI_DEFENSIVE,AREAAI_ASSAULT,NO_TEAM,DOMAIN_LAND,PUF_isAvailableAssaultPickup,PUF_isFiniteRange,PUF_isFiniteRangeAndNotJustProduced,
 PUF_canDefend,PUF_isDomainType,PUF_canDefendGroupHead,PUF_isCityAIType,MISSIONAI_PICKUP,GAMEOPTION_COMBAT_SIZE_MATTERS};
struct CvCity;struct CvPlot {CvCity*city;int available,defenders,cityDefenders,newUnits;
 CvCity*getPlotCity()const{return city;}
 int plotCount(int pred,int,int,const void*,int,int,int filter,int=0)const{
  if(pred==PUF_canDefend)return defenders;if(pred==PUF_canDefendGroupHead)return cityDefenders;
  return available-(filter==PUF_isFiniteRangeAndNotJustProduced?newUnits:0);}};
struct Area {int ai;int getAreaAIType(int)const{return ai;}};
struct CvCity {Area region;bool danger,defended;int acquired,needed;CvPlot tile;
 const Area*area()const{return &region;}bool AI_isDanger()const{return danger;}int getGameTurnAcquired()const{return acquired;}
 bool AI_isDefended(int)const{return defended;}int AI_neededDefenders()const{return needed;}};
struct Group {bool full;int space;bool AI_isFull()const{return full;}int getCargoSpace()const{return space;}};
struct Player {int reserved;int strengthOfBestUnitAI(int,int)const{return 100;}
 int AI_plotTargetMissionAIsinCargoVolume(const CvPlot*,int,const Group*)const{return reserved;}
 int AI_plotTargetMissionAIs(const CvPlot*,int,const Group*)const{return reserved;}}player;
struct Team {int power;int countEnemyPowerByArea(const Area*)const{return power;}}team;
#define GET_PLAYER(x) player
#define GET_TEAM(x) team
struct Game {int turn;bool sm;int getGameTurn()const{return turn;}bool isOption(int)const{return sm;}};
struct Globals {Game game;const Game&getGame()const{return game;}}GC;
struct CvUnitAI {int m_aiNavalCommitment[NavalCommitment::COUNT];int role,workers;Group group;bool local;
 int AI_getUnitAIType()const{return role;}int getTeam()const{return 0;}int getOwner()const{return 0;}
 Group*getGroup(){return &group;}bool atPlot(const CvPlot*)const{return local;}
 int AI_colonyPassengers(const CvPlot*)const{return 0;}
 bool AI_navalPickupStillNeeded(const CvPlot*);};
bool requiresExplicitAssaultPickup(int,int,int){return false;}
int orderedWorkerFerryPassengers(const CvPlot*,const CvUnitAI*u,bool){return u->workers;}
PRODUCTION
int main(){int cases=0;for(int sm=0;sm<2;++sm)for(int mode=0;mode<15;++mode){CvUnitAI u;CvCity city;
 u.role=UNITAI_ASSAULT_SEA;u.workers=2;u.group.full=false;u.group.space=sm?400:4;u.local=false;
 u.m_aiNavalCommitment[NavalCommitment::TARGET_OWNER]=UNITAI_ATTACK_CITY;u.m_aiNavalCommitment[NavalCommitment::TARGET_UNIT]=0;
 city.tile.city=&city;city.tile.available=4;city.tile.defenders=4;city.tile.cityDefenders=2;city.tile.newUnits=0;
 city.needed=2;city.acquired=0;city.danger=false;city.defended=true;city.region.ai=AREAAI_ASSAULT;
 GC.game.turn=100;GC.game.sm=sm!=0;team.power=0;player.reserved=0;
 switch(mode){case 1:u.group.full=true;break;case 2:city.danger=true;break;case 3:city.acquired=99;team.power=1;break;
 case 4:city.region.ai=AREAAI_DEFENSIVE;break;case 5:city.tile.available=0;break;case 6:city.tile.defenders=2;break;
 case 7:player.reserved=1;break;case 8:city.tile.newUnits=4;break;
 case 9:u.role=UNITAI_SETTLER_SEA;u.m_aiNavalCommitment[NavalCommitment::TARGET_OWNER]=UNITAI_WORKER;u.workers=0;break;
 case 10:u.role=UNITAI_SETTLER_SEA;u.m_aiNavalCommitment[NavalCommitment::TARGET_OWNER]=UNITAI_CITY_DEFENSE;city.tile.cityDefenders=1;break;
 case 11:u.m_aiNavalCommitment[NavalCommitment::TARGET_OWNER]=UNITAI_WORKER;city.defended=false;break;
 case 12:city.acquired=99;break;case 13:city.tile.newUnits=4;u.m_aiNavalCommitment[NavalCommitment::TARGET_UNIT]=1;break;
 case 14:u.local=true;break;}
 bool expected=mode==0||mode>=12;assert(u.AI_navalPickupStillNeeded(&city.tile)==expected);++cases;
 }
 printf("PASS %d production pickup validations: vanished passengers, capacity/reservations, new units, threatened/recent ports, garrisons, workers and Size Matters\n",cases);
}
'''.replace('PRODUCTION',function(source,'bool CvUnitAI::AI_navalPickupStillNeeded('))
compile_and_run(fixture,'naval_pickup_commitment')
