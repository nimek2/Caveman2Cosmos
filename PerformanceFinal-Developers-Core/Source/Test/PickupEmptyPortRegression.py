"""Complete production pickup before/after supply-first filtering."""
import os,subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','dfc1a37cd:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
code=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#include <boost155/foreach.hpp>
#include "TransportPickupPathLimit.h"
#define foreach_ BOOST_155_FOREACH
#define PROFILE_FUNC()
#define FErrorMsg(x)
#define FAssert(x) assert(x)
#define MAX_INT INT_MAX
typedef int UnitAITypes;typedef int AreaAITypes;
enum{UNITAI_ASSAULT_SEA,UNITAI_SETTLER_SEA,UNITAI_ATTACK_CITY,UNITAI_ATTACK,UNITAI_COUNTER,UNITAI_CITY_DEFENSE,UNITAI_WORKER,UNITAI_MISSIONARY,
 AREAAI_DEFENSIVE,AREAAI_OFFENSIVE,AREAAI_MASSING,AREAAI_ASSAULT,AREAAI_ASSAULT_ASSIST,AREAAI_NEUTRAL,
 DOMAIN_LAND,DOMAIN_AIR,NO_TEAM=-1};
enum{MISSION_SKIP=3,MISSION_MOVE_TO=0,MISSIONAI_PICKUP=22,MOVE_AVOID_ENEMY_WEIGHT_3=64,GAMEOPTION_COMBAT_SIZE_MATTERS=1,
 PUF_isAvailableUnitAITypeGroupie=20,PUF_canDefend=21,PUF_isDomainType=22,PUF_canDefendGroupHead=23,PUF_isCityAIType=24,PUF_isFiniteRange=25,PUF_isFiniteRangeAndNotJustProduced=26};
struct CvCity;struct CvUnitAI;
long defenses,counts,paths;bool sizeMatters;
struct Area{int kind,power;int getAreaAIType(int)const{return kind;}};
struct CvPlot{int id;CvCity*city;bool valid,enemy,exposed;int getX()const{return id;}int getY()const{return 0;}CvCity*getPlotCity()const{return city;}
 bool isVisibleEnemyUnit(const void*)const{return enemy;}
 int plotCount(int,int,int,const void*,int,int,int,int=0)const;};
struct CvCity{int id,owner,acquired,pop,production,productionTurns,productionUnit,needed,garrison,reserved,volume,turns,waypoint,ferry;
 int supply[8],oldSupply[8],ordered[8],oldOrdered[8];bool danger,defendedLocal,defendedRemote,reachable;Area a;CvPlot p;
 int getOwner()const{return owner;}int getGameTurnAcquired()const{return acquired;}Area*area(){return &a;}CvPlot*plot(){return &p;}
 int getPopulation()const{return pop;}int getProductionUnitAI()const{return production;}int getProductionTurnsLeft()const{return productionTurns;}int getProductionUnit()const{return productionUnit;}
 bool AI_isDanger()const{++defenses;return danger;}int AI_neededDefenders()const{++defenses;return needed;}
 bool AI_isDefended(int mod)const{++defenses;return mod<0?defendedLocal:defendedRemote;}};
int CvPlot::plotCount(int what,int role,int require,const void*,int,int,int finite,int)const{
 if(what!=PUF_isAvailableUnitAITypeGroupie){++defenses;return city->garrison;}++counts;
 return require==1?(finite==PUF_isFiniteRange?city->ordered[role]:city->oldOrdered[role]):(finite==PUF_isFiniteRange?city->supply[role]:city->oldSupply[role]);}
struct CvUnitInfo{int domain,range;int getDomainType()const{return domain;}int getAirRange()const{return range;}};
struct Game{int getGameTurn()const{return 100;}bool isOption(int)const{return sizeMatters;}};
struct Globals{Game game;CvUnitInfo infos[3];Game&getGame(){return game;}const CvUnitInfo&getUnitInfo(int i){return infos[i];}}GC;
struct Team{int countEnemyPowerByArea(Area*a)const{return a->power;}}team;
#define GET_TEAM(x) team
struct Group{bool full,accept;int cargo,space,chosen,mission,orders;
 bool AI_isFull()const{return full;}int getCargo()const{return cargo;}int getCargoSpace()const{return space;}
 void pushMission(int m,int,int,int,bool,bool,int,const CvPlot*p){++orders;mission=m;chosen=p?p->id:-1;}
 bool pushMissionInternal(int m,int x=-1,int y=-1,int flags=0,bool append=false,bool manual=false,int ai=-1,const CvPlot*p=0){++orders;mission=m;chosen=p?p->id:x;return accept;}};
struct Player{std::vector<CvCity*>towns;const std::vector<CvCity*>&cities()const{return towns;}int strengthOfBestUnitAI(int,int)const{++defenses;return 100;}
 int AI_plotTargetMissionAIs(CvPlot*p,int,Group*)const{return p->city->reserved;}
 int AI_plotTargetMissionAIsinCargoVolume(CvPlot*p,int,Group*)const{return p->city->volume;}}player;
#define GET_PLAYER(x) player
CvPlot plots[32];
struct CvUnitAI{int role,origin,last;bool waiting;Group g;
 int AI_getUnitAIType()const{return role;}int getOwner()const{return 0;}int getTeam()const{return 0;}Group*getGroup(){return &g;}
 CvPlot*plot(){return &plots[origin];}bool atPlot(CvPlot*p){return p->id==origin;}bool AI_plotValid(CvPlot*p){return p->valid;}
 bool generatePath(CvPlot*p,int,bool,int*turns,int max){++paths;*turns=p->city->turns;last=p->city->waypoint;return p->city->reachable&&*turns<=max;}
 CvPlot*getPathEndTurnPlot(){return &plots[last];}bool exposedToDanger(CvPlot*p,int){return p->exposed;}bool isWaitingOnUnitAIAny()const{return waiting;}
 bool before(UnitAITypes,bool,int);bool after(UnitAITypes,bool,int);
};
int orderedWorkerFerryPassengers(CvPlot*p,CvUnitAI*,bool){return p->city->ferry;}
'''

for src,label in [(old,'before'),(new,'after')]:code+=function(src,'bool CvUnitAI::AI_pickup(').replace('::AI_pickup(','::'+label+'(')+'\n'
code+=r'''
unsigned seed=71582;int rnd(int n){seed=1664525*seed+1013904223;return(seed>>8)%n;}
int main(){long bd=0,ad=0,bp=0,ap=0,bc=0,ac=0;int successes=0;
 GC.infos[0].domain=DOMAIN_LAND;GC.infos[0].range=0;GC.infos[1].domain=DOMAIN_AIR;GC.infos[1].range=0;GC.infos[2].domain=DOMAIN_AIR;GC.infos[2].range=5;
 for(int w=0;w<16000;++w){CvCity cities[24];player.towns.clear();
  for(int i=0;i<32;++i){plots[i].id=i;plots[i].city=0;plots[i].valid=true;plots[i].enemy=plots[i].exposed=false;}
  for(int i=0;i<24;++i){CvCity&c=cities[i];c.id=i;c.owner=rnd(6)?0:1;c.acquired=rnd(100);c.pop=1+rnd(30);c.production=rnd(9)-1;c.productionTurns=rnd(8);c.productionUnit=rnd(3);
   c.needed=rnd(8);c.garrison=rnd(10);c.reserved=rnd(4);c.volume=rnd(4);c.turns=rnd(25);c.waypoint=rnd(32);c.ferry=rnd(6)==0?rnd(3):0;
   c.danger=rnd(5)==0;c.defendedLocal=rnd(2)!=0;c.defendedRemote=rnd(2)!=0;c.reachable=rnd(5)!=0;c.a.kind=AREAAI_DEFENSIVE+rnd(6);c.a.power=rnd(2);
   c.p=plots[i];c.p.city=&c;c.p.valid=rnd(8)!=0;c.p.enemy=rnd(9)==0;plots[i]=c.p;player.towns.push_back(&c);
   for(int r=0;r<8;++r){c.supply[r]=rnd(6)==0?rnd(8):0;c.oldSupply[r]=rnd(c.supply[r]+1);c.ordered[r]=rnd(c.supply[r]+1);c.oldOrdered[r]=rnd(c.ordered[r]+1);}
  }
  CvUnitAI a;a.role=rnd(3)==0?UNITAI_MISSIONARY:rnd(2);a.origin=rnd(32);a.last=0;a.waiting=rnd(5)==0;a.g.full=rnd(8)==0;a.g.accept=rnd(6)!=0;a.g.cargo=rnd(3);a.g.space=1+rnd(500);a.g.chosen=a.g.mission=-1;a.g.orders=0;CvUnitAI b=a;
  sizeMatters=rnd(2)!=0;int role=UNITAI_ATTACK_CITY+rnd(6),limit=rnd(3)==0?INT_MAX:rnd(12);bool production=rnd(2)!=0;
  defenses=counts=paths=0;bool x=a.before(role,production,limit);bd+=defenses;bc+=counts;bp+=paths;
  defenses=counts=paths=0;bool y=b.after(role,production,limit);ad+=defenses;ac+=counts;ap+=paths;
  assert(x==y&&a.g.orders==b.g.orders&&a.g.mission==b.g.mission&&a.g.chosen==b.g.chosen&&a.last==b.last);successes+=y;
 }
 // Empty ports never need a garrison calculation; a distant real passenger
 // still survives the ordinary bounded-then-unbounded fallback.
 CvCity empty={0};empty.owner=0;empty.pop=10;empty.production=-1;empty.a.kind=AREAAI_NEUTRAL;empty.a.power=0;empty.defendedLocal=empty.defendedRemote=true;empty.reachable=true;empty.turns=12;empty.waypoint=0;
 empty.p.id=0;empty.p.city=&empty;empty.p.valid=true;plots[0]=empty.p;plots[31].city=0;
 player.towns.clear();player.towns.push_back(&empty);CvUnitAI u;u.role=UNITAI_ASSAULT_SEA;u.origin=31;u.last=0;u.waiting=false;u.g.full=false;u.g.cargo=0;u.g.space=4;u.g.accept=true;u.g.orders=0;sizeMatters=false;
 defenses=counts=paths=0;assert(!u.after(UNITAI_ATTACK,true,7)&&defenses==0&&paths==0&&u.g.orders==0);
 empty.supply[UNITAI_ATTACK]=1;empty.oldSupply[UNITAI_ATTACK]=1;
 assert(!u.after(UNITAI_ATTACK,false,7));assert(u.after(UNITAI_ATTACK,false,INT_MAX)&&u.g.orders==1);
 assert(successes>0&&ad<bd&&bp==ap);
 printf("PASS 16000 complete production pickup selections: identical return/mission/target/path publication; production, finite/old/ordered passengers, cargo capacity, local/remote garrison, danger, area, path limits, reservations and dispatch failure. Defense queries %ld -> %ld; passenger reads %ld -> %ld; paths %ld -> %ld. No new cache bytes.\n",bd,ad,bc,ac,bp,ap);
}
'''
os.environ['INCLUDE']=str(ROOT/'Build/deps/Boost-1.55.0/include')+os.pathsep+os.environ.get('INCLUDE','')
compile_and_run(code,'pickup_empty_ports')
