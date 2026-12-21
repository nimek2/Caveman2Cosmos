"""Run the real boarding continuation through cancellation and arrival cases."""
from NativeRegression import ROOT, function, compile_and_run
source=(ROOT/'Sources/CvNavalCommitment.inl').read_text()
fixture=r'''
#include <cassert>
#include <cstdio>
#include "NavalCommitment.h"
typedef int PlayerTypes;typedef int MissionAITypes;
enum {DOMAIN_SEA,DOMAIN_LAND,MISSION_SKIP,MISSION_MOVE_TO_UNIT,UNITVALUE_FLAGS_DEFENSIVE,
 UNITAI_ATTACK_CITY=198,MISSIONAI_LOAD_ASSAULT=199,UNITAI_SETTLE=200,MISSIONAI_LOAD_SETTLER=201,UNITAI_WORKER=202,MOVE_NO_ENEMY_TERRITORY=256,NO_MISSIONAI=-1};
bool loseShipOnMove=false;void loseShip();
struct CvUnit;struct CvUnitAI;struct CvCity;struct CvSelectionGroup;
struct CvPlot {int getTeam()const{return 1;}int index;CvCity*city;bool legal,enemy;
 CvCity*getPlotCity()const{return city;}bool isVisibleEnemyUnit(const void*)const{return enemy;}};
struct Map {int type;int getType()const{return type;}int plotNum(int x,int)const{return x;}};
struct Game {int turn;int getGameTurn()const{return turn;}};
struct Globals {Map map;Game game;Map&getMap(){return map;}Game&getGame(){return game;}}GC;
struct CvUnit {int owner,id,domain,role;bool dead,cargo,capacity;CvPlot*tile;CvSelectionGroup*group;
 int AI_getUnitAIType()const{return role;}
 bool isDelayedDeath()const{return dead;}int getOwner()const{return owner;}int getID()const{return id;}
 int getDomainType()const{return domain;}CvPlot*plot()const{return tile;}bool isCargo()const{return cargo;}
 CvSelectionGroup*getGroup()const{return group;}bool atPlot(const CvPlot*p)const{return tile==p;}
 bool canLoadOntoUnit(const CvUnit*u,const CvPlot*)const{return u->capacity;}};
struct CvSelectionGroup {int id,members,cargo,mission,skips,moves,loads;bool busy,success,arrive,rejectLoad;
 CvPlot*goal;CvUnit*target;CvUnit*actor;int getNumUnits()const{return members;}int getCargo()const{return cargo;}
 CvPlot*AI_getMissionAIPlot()const{return goal;}
 void AI_setMissionAI(int m,const CvPlot*p,const CvUnit*u){mission=m;goal=const_cast<CvPlot*>(p);target=const_cast<CvUnit*>(u);}
 CvUnit*AI_getMissionAIUnit()const{return target;}int AI_getMissionAIType()const{return mission;}
 int AI_getGenericValueTimes100(int)const{return 100;}bool isBusy()const{return busy;}
 void setTransportUnit(CvUnit*){++loads;if(!rejectLoad)actor->cargo=true;}
 bool pushMissionInternal(int m,int,int,int,bool,bool,int,const CvPlot*,const CvUnit*){assert(m==MISSION_MOVE_TO_UNIT);++moves;if(arrive)actor->tile=target->tile;if(loseShipOnMove)loseShip();return success;}
 void pushMission(int m,int,int,int,bool,bool,int,const CvPlot*,const CvUnit*){assert(m==MISSION_SKIP);++skips;}
};
struct CvCity {int owner;bool defended,happy;int getOwner()const{return owner;}
 bool AI_isDefended(int)const{return defended;}bool AI_isAdequateHappinessMilitary(int)const{return happy;}};
struct Player {CvUnit*unit;CvUnit*ship;CvUnit*getUnit(int id){return id==1?unit:ship;}}player;
void loseShip(){player.ship=0;}
#define GET_PLAYER(x) player
struct CvUnitAI: CvUnit {int m_aiNavalCommitment[NavalCommitment::COUNT];int role;bool human,npc,head,danger,defend,happiness,canColony;
 bool isHuman()const{return human;}bool isNPC()const{return npc;}bool isGroupHead()const{return head;}
 int AI_getUnitAIType()const{return role;}int getGroupID()const{return group->id;}int getX()const{return tile->index;}int getY()const{return 0;}
 bool exposedToDanger(const CvPlot*,int,bool)const{return danger;}bool canDefend()const{return defend;}bool isMilitaryHappiness()const{return happiness;}
 bool AI_isCityGarrison(const CvCity*)const{return true;}
 bool AI_canPlanColony()const{return canColony;}
 bool canFound(const CvPlot*p)const{return p->legal;}
 bool isPotentialEnemy(int,const CvPlot*p)const{return p->legal;}
 bool AI_continueNavalBoarding();};
PRODUCTION
using namespace NavalCommitment;
struct Case {CvUnitAI u;CvUnit ship;CvSelectionGroup g;CvPlot land,port;CvCity city;
 Case(){loseShipOnMove=false;GC.map.type=0;GC.game.turn=10;land.index=0;port.index=2;land.city=&city;port.city=0;
 land.legal=port.legal=true;land.enemy=port.enemy=false;city.owner=0;city.defended=city.happy=true;
 u.owner=0;u.id=1;u.domain=DOMAIN_LAND;u.dead=u.cargo=u.human=u.npc=u.danger=false;u.head=u.defend=u.happiness=u.canColony=true;u.tile=&land;u.group=&g;u.role=7;
 ship.owner=0;ship.id=2;ship.role=0;ship.domain=DOMAIN_SEA;ship.dead=false;ship.capacity=true;ship.tile=&port;
 g.goal=NULL;g.id=3;g.members=1;g.cargo=0;g.mission=2;g.target=&ship;g.actor=&u;g.skips=g.moves=g.loads=0;g.busy=g.arrive=g.rejectLoad=false;g.success=true;
 player.unit=&u;player.ship=&ship;
 for(int i=0;i<COUNT;++i)u.m_aiNavalCommitment[i]=0;
 int*s=u.m_aiNavalCommitment;s[KIND]=BOARD;s[MAP]=0;s[ROLE]=7;s[GROUP]=3;s[MEMBERS]=1;s[CARGO]=0;s[MISSION]=2;s[TARGET_OWNER]=0;s[TARGET_UNIT]=2;s[PROGRESS_TURN]=10;}
};
int main(){int cases=0;for(int n=0;n<100;++n)for(int mode=0;mode<26;++mode){Case c;
 switch(mode){case 1:c.u.human=true;break;case 2:c.u.npc=true;break;case 3:c.u.cargo=true;break;case 4:c.u.dead=true;break;
 case 5:c.u.head=false;break;case 6:GC.map.type=1;break;case 7:c.u.role=8;break;case 8:c.g.members=2;break;
 case 9:player.ship=0;break;case 10:c.ship.dead=true;break;case 11:c.ship.owner=1;break;case 12:c.ship.capacity=false;break;
 case 13:c.g.mission=9;break;case 14:c.u.danger=true;break;case 15:GC.game.turn=13;break;case 16:c.city.defended=false;break;
 case 17:c.city.happy=false;break;case 18:c.u.tile=&c.port;break;case 19:c.g.arrive=true;break;case 20:c.g.success=false;break;case 21:player.unit=0;break;case 22:c.ship.role=1;break;
 case 23:c.u.tile=&c.port;c.g.rejectLoad=true;break;case 24:c.g.arrive=c.g.rejectLoad=true;break;case 25:c.g.arrive=loseShipOnMove=true;break;}
 bool result=c.u.AI_continueNavalBoarding();bool expected=mode==0||(mode>=18&&mode<=21)||mode>=23;assert(result==expected);
 if(!expected)assert(c.u.m_aiNavalCommitment[NavalCommitment::KIND]==NavalCommitment::NONE&&c.g.moves==0&&c.g.loads==0);
 if(mode==18||mode==19)assert(c.u.cargo&&c.g.loads==1);
 if(mode==20)assert(c.g.skips==1);
 if(mode==21)assert(c.g.skips==0);++cases;
 if(mode>=23)assert(c.g.skips==1&&!c.u.cargo);
 }
 {Case c;c.u.role=UNITAI_SETTLE;c.g.mission=MISSIONAI_LOAD_SETTLER;c.g.goal=&c.land;c.g.arrive=true;
  c.u.m_aiNavalCommitment[ROLE]=UNITAI_SETTLE;c.u.m_aiNavalCommitment[MISSION]=MISSIONAI_LOAD_SETTLER;
  assert(c.u.AI_continueNavalBoarding());assert(c.u.cargo&&c.g.goal==&c.land);}
 {Case c;c.u.role=UNITAI_SETTLE;c.g.mission=MISSIONAI_LOAD_SETTLER;c.u.canColony=false;
  c.u.m_aiNavalCommitment[ROLE]=UNITAI_SETTLE;c.u.m_aiNavalCommitment[MISSION]=MISSIONAI_LOAD_SETTLER;
  assert(!c.u.AI_continueNavalBoarding()&&c.g.moves==0&&c.g.loads==0);}
 for(int enemy=0;enemy<2;++enemy){Case c;c.u.role=UNITAI_SETTLE;c.g.mission=MISSIONAI_LOAD_SETTLER;c.g.goal=&c.land;
  c.u.m_aiNavalCommitment[ROLE]=UNITAI_SETTLE;c.u.m_aiNavalCommitment[MISSION]=MISSIONAI_LOAD_SETTLER;
  c.land.legal=enemy!=0;c.land.enemy=enemy!=0;
  assert(!c.u.AI_continueNavalBoarding()&&c.g.moves==0&&c.g.loads==0);}
 for(int valid=0;valid<2;++valid){Case c;c.u.role=UNITAI_ATTACK_CITY;c.g.mission=MISSIONAI_LOAD_ASSAULT;
  c.g.goal=&c.land;c.land.legal=valid!=0;c.g.arrive=true;
  c.u.m_aiNavalCommitment[ROLE]=UNITAI_ATTACK_CITY;c.u.m_aiNavalCommitment[MISSION]=MISSIONAI_LOAD_ASSAULT;
  assert(c.u.AI_continueNavalBoarding()==(valid!=0));
  if(valid)assert(c.u.cargo&&c.g.goal==&c.land&&c.g.target==NULL);
  else assert(c.g.moves==0&&c.g.loads==0&&c.u.m_aiNavalCommitment[KIND]==NONE);}
 printf("PASS %d production boarding continuations: lost/full ship, roles, group, danger, garrison, stalled approach, loading on arrival and death; colony goal survives arrival; lost founding ability, illegal or enemy-occupied colony cancels boarding\n",cases);
}
'''.replace('PRODUCTION',function(source,'bool CvUnitAI::AI_continueNavalBoarding('))
compile_and_run(fixture,'naval_boarding_commitment')
