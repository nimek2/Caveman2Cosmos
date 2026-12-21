"""Execute production continuation against changing world/group/route states."""
from NativeRegression import ROOT, compile_and_run, function
import os
os.environ['INCLUDE']=str(ROOT/'Build/deps/Boost-1.55.0/include')+os.pathsep+os.environ.get('INCLUDE','')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include "NavalCommitment.h"
#include <boost155/foreach.hpp>
#define foreach_ BOOST_155_FOREACH
enum {DOMAIN_SEA,DOMAIN_LAND,MISSION_SKIP,MISSION_HEAL,MISSION_MOVE_TO,MISSIONAI_PICKUP,NO_MISSIONAI=-1,NO_UNITAI=-1};
namespace MoveCheck {enum {IgnoreLocation};}
typedef int MissionAITypes;typedef int PlayerTypes;
struct CvUnitAI;struct CvUnit;struct CvSelectionGroup;
struct CvPlot {int x,y,owner,danger;bool city,shipyard,enemy;int damage;
 int getX()const{return x;}int getY()const{return y;}int getOwner()const{return owner;}
 bool isVisibleEnemyUnit(const CvUnitAI*)const{return enemy;}bool isCity(bool)const{return city;}
 bool isShipyard()const{return shipyard;}int getTotalTurnDamage(const CvSelectionGroup*)const{return damage;}};
struct Map {int type;CvPlot tiles[3];int getType()const{return type;}
 CvPlot*plot(int x,int y){return x>=0&&x<3&&y==0?&tiles[x]:0;}int plotNum(int x,int y)const{return x+3*y;}};
struct Game {int turn;int getGameTurn()const{return turn;}};
struct Globals {Map map;Game game;Map&getMap(){return map;}Game&getGame(){return game;}}GC;
struct CvUnit {bool dead,hurt;CvSelectionGroup*group;bool isHurt()const{return hurt;}
 bool isDelayedDeath()const{return dead;}CvSelectionGroup*getGroup(){return group;}int getOwner()const{return 0;}int getID()const{return 1;}int AI_getUnitAIType()const{return 0;}};
struct CvSelectionGroup {int id,cargo,members,skips,heals,moves;bool busy,allmove,canheal,success;CvPlot*dest;std::vector<CvUnit*>units_;
 int getNumUnits()const{return members;}int getCargo()const{return cargo;}
 int AI_getMissionAIType()const{return NO_MISSIONAI;}
 const std::vector<CvUnit*>&units()const{return units_;}bool isBusy()const{return busy;}bool canAllMove()const{return allmove;}
 bool canStartMission(int,int,int)const{return canheal;}
 void pushMission(int m,int=-1,int=-1,int=0,bool=false,bool=false,int=-1,const CvPlot*=0){if(m==MISSION_SKIP)++skips;else{assert(m==MISSION_HEAL);++heals;}}
 bool pushMissionInternal(int,int,int,int,bool,bool,int,const CvPlot*);
};
struct Player {CvUnit*alive;int AI_getPlotDanger(const CvPlot*p)const{return p->danger;}CvUnit*getUnit(int){return alive;}}player;
#define GET_PLAYER(x) player
struct CvUnitAI: CvUnit {int m_aiNavalCommitment[NavalCommitment::COUNT];bool human,npc,cargo,head,river,legal,unsafe,haspath;int domain,role,position,paths;
 bool isHuman()const{return human;}bool isNPC()const{return npc;}int getDomainType()const{return domain;}bool isCargo()const{return cargo;}
 bool isGroupHead()const{return head;}int getOwner()const{return 0;}int getGroupID()const{return group->id;}int AI_getUnitAIType()const{return role;}
 int getX()const{return position;}int getY()const{return 0;}CvPlot*plot()const{return &GC.map.tiles[position];}
 bool atPlot(const CvPlot*p)const{return p==plot();}bool canEnterPlot(const CvPlot*,int)const{return legal;}
 bool exposedToDanger(const CvPlot*p,int,bool)const{return unsafe||p->danger>0;}
 bool generatePath(const CvPlot*,int,bool,int*t){++paths;*t=1;return haspath;}
 const CvPlot*getPathEndTurnPlot()const{return &GC.map.tiles[1];}
 void AI_rememberNavalCommitment(int,const CvPlot*,int=0,MissionAITypes=NO_MISSIONAI,const CvUnit*=0);
 bool AI_continueNavalCommitment();bool AI_continueNavalBoarding(){return false;}bool AI_navalPickupStillNeeded(const CvPlot*){return true;}bool AI_navalDeliveryStillUseful(const CvPlot*){return true;}bool AI_settlerSeaFerry(){return true;}};
namespace NavigableRivers {bool boat(const CvUnitAI&u){return u.river;}}
bool CvSelectionGroup::pushMissionInternal(int,int,int,int,bool,bool,int,const CvPlot*p){++moves;dest=const_cast<CvPlot*>(p);return success;}
PRODUCTION_FUNCTIONS
struct Case {CvUnitAI u;CvUnit tail;CvSelectionGroup g;
 Case(){GC.map.type=0;GC.game.turn=10;for(int i=0;i<3;++i){CvPlot&p=GC.map.tiles[i];p.x=i;p.y=0;p.owner=p.danger=p.damage=0;p.city=i==2;p.shipyard=p.enemy=false;}
 u.human=u.npc=u.cargo=u.river=u.unsafe=u.dead=false;u.head=u.legal=u.haspath=u.hurt=true;u.domain=DOMAIN_SEA;u.role=24;u.position=u.paths=0;
 u.group=&g;g.id=7;g.cargo=0;g.members=2;g.skips=g.heals=g.moves=0;g.busy=false;g.allmove=g.canheal=g.success=true;
 tail.hurt=tail.dead=false;tail.group=&g;g.units_.push_back(&u);g.units_.push_back(&tail);player.alive=&u;
 for(int j=0;j<NavalCommitment::COUNT;++j)u.m_aiNavalCommitment[j]=0;
 u.AI_rememberNavalCommitment(NavalCommitment::REPAIR,&GC.map.tiles[2]);}
};
int main(){int cases=0;
 for(int n=0;n<100;++n)for(int scenario=0;scenario<25;++scenario){Case c;
  switch(scenario){case 1:c.u.human=true;break;case 2:c.u.npc=true;break;case 3:c.u.domain=DOMAIN_LAND;break;case 4:c.u.cargo=true;break;
  case 5:c.u.dead=true;break;case 6:c.u.head=false;break;case 7:GC.map.type=1;break;case 8:c.u.role=25;break;case 9:c.g.id=8;break;
  case 10:c.g.members=3;break;case 11:c.g.cargo=1;break;case 12:GC.map.tiles[2].owner=1;break;case 13:GC.map.tiles[2].city=false;break;
  case 14:c.u.legal=false;break;case 15:GC.map.tiles[2].enemy=true;break;case 16:GC.map.tiles[2].danger=1;break;case 17:c.u.unsafe=true;break;
  case 18:c.u.hurt=false;break;case 19:c.u.position=2;break;case 20:c.g.allmove=false;break;case 21:c.u.haspath=false;break;
  case 22:GC.game.turn=13;break;case 23:c.g.success=false;break;case 24:c.u.hurt=false;c.tail.hurt=true;break;}
  bool result=c.u.AI_continueNavalCommitment();
  bool expected=scenario==0||scenario==19||scenario==20||scenario==21||scenario==23||scenario==24;
  assert(result==expected);
  if(!expected)assert(c.u.m_aiNavalCommitment[NavalCommitment::KIND]==NavalCommitment::NONE&&c.g.moves==0&&c.g.heals==0);
  if(scenario==19)assert(c.g.heals==1&&c.u.paths==0);
  if(scenario==20||scenario==21||scenario==23)assert(c.g.skips==1);
  if(scenario==0||scenario==24)assert(c.g.moves==1&&c.u.paths==1&&c.g.dest==&GC.map.tiles[2]);
  ++cases;
 }
 Case c;c.u.haspath=false;assert(c.u.AI_continueNavalCommitment());GC.game.turn=11;assert(c.u.AI_continueNavalCommitment());GC.game.turn=13;assert(!c.u.AI_continueNavalCommitment());
 Case d;d.u.m_aiNavalCommitment[NavalCommitment::KIND]=NavalCommitment::REFUGE;d.u.position=2;assert(!d.u.AI_continueNavalCommitment());
 Case e;e.g.success=false;player.alive=0;assert(e.u.AI_continueNavalCommitment());assert(e.g.skips==0);
 printf("PASS %d production repair/refuge continuations: ownership, role, map, group/cargo, danger, mixed wounded fleets, arrivals, stalls, failed moves and death\n",cases);
}
'''.replace('CvPlot*=','CvPlot* =').replace('CvUnit*=','CvUnit* =')
source=(ROOT/'Sources/CvNavalCommitment.inl').read_text()
fixture=fixture.replace('PRODUCTION_FUNCTIONS',function(source,'void CvUnitAI::AI_rememberNavalCommitment(')+'\n'+function(source,'bool CvUnitAI::AI_continueNavalCommitment('))
compile_and_run(fixture,'naval_commitment')
