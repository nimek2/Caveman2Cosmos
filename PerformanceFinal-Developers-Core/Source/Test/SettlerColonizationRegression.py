"""Execute production colony planning, transport intent, and invalidation."""
from NativeRegression import ROOT, compile_and_run, function
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <boost155/foreach.hpp>
#define foreach_ BOOST_155_FOREACH
typedef int PlayerTypes;
enum {MISSIONAI_LOAD_SETTLER=1,MISSIONAI_FOUND,MISSION_SKIP,UNITAI_SETTLER_SEA,
 UNITAI_SETTLE,NO_UNITAI=-1,NO_MISSIONAI=-1,MOVE_SAFE_TERRITORY=8,MOVE_NO_ENEMY_TERRITORY=16};
struct CvUnit;struct CvUnitAI;struct CvSelectionGroup;
struct CvPlot {bool legal,enemy,water;int value;std::vector<const CvPlot*>coasts;std::vector<CvUnit*>people;
 CvPlot():legal(true),enemy(false),water(false),value(100){}
 int getFoundValue(int){return value;}bool isVisibleEnemyUnit(const void*)const{return enemy;}
 bool isWater()const{return water;}const std::vector<const CvPlot*>&adjacent()const{return coasts;}
 const std::vector<CvUnit*>&units()const{return people;}};
struct CvUnit {int owner,id,role;bool cargo,head,dead;CvSelectionGroup*group;CvUnit*ship;
 CvUnit():owner(0),id(1),role(UNITAI_SETTLE),cargo(false),head(true),dead(false),group(NULL),ship(NULL){}
 int getOwner()const{return owner;}int getID()const{return id;}int AI_getUnitAIType()const{return role;}
 bool isCargo()const{return cargo;}bool isGroupHead()const{return head;}bool isDelayedDeath()const{return dead;}
 CvSelectionGroup*getGroup()const{return group;}CvUnit*getTransportUnit()const{return ship;}};
struct CvSelectionGroup {int mission,skips;CvPlot*goal;CvUnit*boat;
 CvSelectionGroup():mission(NO_MISSIONAI),skips(0),goal(NULL),boat(NULL){}
 int AI_getMissionAIType()const{return mission;}CvPlot*AI_getMissionAIPlot()const{return goal;}
 CvUnit*AI_getMissionAIUnit()const{return boat;}
 void AI_setMissionAI(int m,const CvPlot*p,const CvUnit*u){mission=m;goal=const_cast<CvPlot*>(p);boat=const_cast<CvUnit*>(u);}
 void pushMission(int m,int,int,int,bool,bool,int ai,const CvPlot*p,const CvUnit*u){assert(m==MISSION_SKIP);++skips;AI_setMissionAI(ai,p,u);}};
struct CvPlayerAI {int cities,limit,penalty,happiness,reservations;bool financial;CvUnit*unit;
 CvPlayerAI():cities(2),limit(0),penalty(0),happiness(1),reservations(0),financial(false),unit(NULL){}
 int getNumCities()const{return cities;}int getCityLimit()const{return limit;}
 int getCityOverLimitUnhappy()const{return penalty;}int AI_getOverallHappyness(int)const{return happiness;}
 bool AI_isFinancialTrouble()const{return financial;}CvUnit*getUnit(int)const{return unit;}
 int AI_plotTargetMissionAIs(const CvPlot*,int,const CvSelectionGroup*)const{return reservations;}}thePlayer;
#define GET_PLAYER(x) thePlayer
namespace UnitTravelConnectivity {bool connected=false,sea=true;
 bool landUnitCanReach(const void*,const CvPlot*){return connected;}
 bool seaUnitCanReach(const void*,const CvPlot*){return sea;}}
struct CvUnitAI: CvUnit {bool found,human,npc,loadResult,dieOnLoad;int loads,continued;CvSelectionGroup own;CvUnit transport;
 CvUnitAI():found(true),human(false),npc(false),loadResult(false),dieOnLoad(false),loads(0),continued(0){group=&own;}
 bool isFound()const{return found;}bool isHuman()const{return human;}bool isNPC()const{return npc;}
 bool canFound(const CvPlot*p)const{return found&&p->legal;}
 bool AI_load(int,int,int,int,int,int,int,int flags){assert(flags&MOVE_NO_ENEMY_TERRITORY);++loads;
  own.goal=NULL; // Native boarding may clear/change group metadata.
  if(dieOnLoad){thePlayer.unit=NULL;return true;}
  if(loadResult){cargo=true;ship=&transport;}return loadResult;}
 bool AI_continueFoundingMission(){++continued;return true;}
 bool AI_canPlanColony()const;bool AI_colonyShipCanReach(const CvUnit*,const CvPlot*)const;
 bool AI_loadForColony(CvPlot*);bool AI_continueOverseasSettlement();int AI_colonyPassengers(const CvPlot*)const;
};
void civilianDecisionTrace(const CvUnitAI&,const char*,int,const CvPlot*){}
#include "CvSettlerColonization.inl"
void reset(CvUnitAI& u){u=CvUnitAI();u.group=&u.own;thePlayer=CvPlayerAI();thePlayer.unit=&u;
 UnitTravelConnectivity::connected=false;UnitTravelConnectivity::sea=true;}
int main(){CvUnitAI u;CvPlot goal,coast;coast.water=true;goal.coasts.push_back(&coast);reset(u);
 assert(u.AI_canPlanColony());u.found=false;assert(!u.AI_canPlanColony());assert(!u.AI_loadForColony(&goal)&&u.loads==0);
 reset(u);thePlayer.financial=true;assert(!u.AI_canPlanColony());thePlayer.cities=0;assert(u.AI_canPlanColony());
 reset(u);thePlayer.limit=2;assert(!u.AI_canPlanColony());thePlayer.penalty=1;assert(u.AI_canPlanColony());
 thePlayer.happiness=-1;assert(!u.AI_canPlanColony());
 reset(u);assert(u.AI_loadForColony(&goal));assert(u.loads==1&&u.own.skips==1);
 assert(u.own.goal==&goal&&u.own.mission==MISSIONAI_LOAD_SETTLER&&u.own.boat==NULL);
 for(int turn=0;turn<20;++turn){assert(u.AI_continueOverseasSettlement());assert(u.own.goal==&goal);}
 assert(u.loads==21);u.loadResult=true;assert(u.AI_continueOverseasSettlement());
 assert(u.isCargo()&&u.own.goal==&goal&&u.own.boat==&u.transport);
 for(int changed=0;changed<5;++changed){reset(u);goal.legal=true;goal.enemy=false;goal.value=100;
  u.own.AI_setMissionAI(MISSIONAI_LOAD_SETTLER,&goal,NULL);
  switch(changed){case 0:u.found=false;break;case 1:goal.legal=false;break;
   case 2:thePlayer.financial=true;break;case 3:goal.enemy=true;break;case 4:thePlayer.reservations=1;break;}
  assert(!u.AI_continueOverseasSettlement()&&u.loads==0&&u.own.mission==NO_MISSIONAI);
 }
 reset(u);goal.legal=true;goal.enemy=false;goal.value=100;u.own.AI_setMissionAI(MISSIONAI_LOAD_SETTLER,&goal,NULL);
 UnitTravelConnectivity::connected=true;assert(u.AI_continueOverseasSettlement());
 assert(u.continued==1&&u.loads==0&&u.own.mission==MISSIONAI_FOUND);
 reset(u);u.dieOnLoad=true;assert(u.AI_loadForColony(&goal)&&thePlayer.unit==NULL);
 reset(u);CvUnit boat;assert(u.AI_colonyShipCanReach(&boat,&goal));
 UnitTravelConnectivity::sea=false;assert(!u.AI_colonyShipCanReach(&boat,&goal));
 UnitTravelConnectivity::sea=true;u.found=false;assert(!u.AI_colonyShipCanReach(&boat,&goal));
 reset(u);CvUnitAI ship;CvPlot port;port.people.push_back(&u);
 assert(ship.AI_colonyPassengers(&port)==0); // Residents alone are not a plan.
 u.own.AI_setMissionAI(MISSIONAI_LOAD_SETTLER,&goal,&ship);
 assert(ship.AI_colonyPassengers(&port)==1);u.found=false;assert(ship.AI_colonyPassengers(&port)==0);
 u.found=true;u.own.boat=&boat;assert(ship.AI_colonyPassengers(&port)==0);
 puts("PASS production city capability/limits/finances, 20-turn named colony wait, saved mission goal through boarding, unavailable coast, invalid goals, local reconnection, dead unit and explicit passenger reservations");
}
'''
compile_and_run(fixture,'settler_colonization')
# Verify the real entry refuses non-founding units before any city-site loop.
text=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
settle=function(text,'void CvUnitAI::AI_settleMove()')
assert settle.index('if (!isFound())') < settle.index('AI_getNumCitySites()')
assert 'AI_load(' not in settle and 'AI_loadForColony(pOverseasSite)' in settle
assert 'canFound(pCitySitePlot)' in settle
