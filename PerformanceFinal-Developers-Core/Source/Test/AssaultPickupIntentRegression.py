"""Run production pickup predicates and both production count/production blocks."""
from NativeRegression import ROOT, function, compile_and_run

s=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
utils=(ROOT/'Sources/CvGameCoreUtils.cpp').read_text(encoding='latin1')
pickup=function(s,'bool CvUnitAI::AI_pickup(')
assert pickup.count('plotCount(PUF_isAvailableAssaultPickup, eUnitAI, requireOrder,')==2
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#define NULL 0
#define FAssert(x) assert(x)
typedef int UnitAITypes;typedef int AreaAITypes;
enum {UNITAI_ASSAULT_SEA,UNITAI_SETTLER_SEA,UNITAI_ATTACK_CITY,UNITAI_CITY_DEFENSE,
 AREAAI_OFFENSIVE,AREAAI_DEFENSIVE,AREAAI_MASSING,AREAAI_ASSAULT,AREAAI_ASSAULT_MASSING,AREAAI_ASSAULT_ASSIST,AREAAI_NEUTRAL,
 MISSIONAI_LOAD_ASSAULT,MISSIONAI_GROUP,NO_MISSIONAI,NO_TEAM,DOMAIN_LAND,DOMAIN_AIR,UNITAI_WORKER,UNITAI_SETTLE};
struct CvUnit;
struct Group {CvUnit*head;int mission;const CvUnit*getHeadUnit()const{return head;}int AI_getMissionAIType()const{return mission;}};
struct CvUnit {Group*group;int role;bool cargo,finite,old;Group* getGroup()const{return group;}
 int AI_getUnitAIType()const{return role;}bool isCargo()const{return cargo;}};
bool PUF_isUnitAITypeGroupie(const CvUnit*,int,int,const CvUnit* = NULL);
bool PUF_isUnitAIType(const CvUnit*u,int role,int){return u->role==role;}
'''
fixture+=function(utils,'bool PUF_isAvailableUnitAITypeGroupie(')+'\n'
fixture+=function(utils,'bool PUF_isUnitAITypeGroupie(')+'\n'
fixture+=function(s,'static bool requiresExplicitAssaultPickup(')+'\n'
fixture+=function(s,'static bool PUF_isAvailableAssaultPickup(')+'\n'
fixture+=r'''
bool PUF_isFiniteRange(const CvUnit*u,int,int,const CvUnit*){return u->finite;}
bool PUF_isFiniteRangeAndNotJustProduced(const CvUnit*u,int,int,const CvUnit*){return u->finite&&u->old;}
typedef bool(*Predicate)(const CvUnit*,int,int,const CvUnit*);
struct Plot {std::vector<CvUnit*>units;
 int plotCount(Predicate a,int r,int order,const CvUnit*other,int owner,int team,Predicate b){
  assert(owner==0&&team==NO_TEAM);int result=0;
  for(size_t i=0;i<units.size();++i)if(a(units[i],r,order,other)&&b(units[i],r,order,other))++result;
  return result;}};
struct Area {int ai;int getAreaAIType(int)const{return ai;}};
struct CvUnitInfo {int domain,range;int getDomainType()const{return domain;}int getAirRange()const{return range;}};
struct Globals {CvUnitInfo info;const CvUnitInfo&getUnitInfo(int)const{return info;}}GC;
struct City {Area a;Plot p;int production,turns;
 Area*area(){return &a;}Plot*plot(){return &p;}int getProductionUnitAI()const{return production;}
 int getProductionTurnsLeft()const{return turns;}int getProductionUnit()const{return 0;}};
struct Boat {int role;int AI_getUnitAIType()const{return role;}int getTeam()const{return 0;}int getOwner()const{return 0;}
 int AI_colonyPassengers(const Plot*)const{assert(false);return 0;}
 int local(City*,int,bool);int remote(City*,int,bool);};
'''
fixture+='int orderedWorkerFerryPassengers(const Plot*,const Boat*,bool){assert(false);return 0;}\n'
for kind,city in [('local','pCity'),('remote','pLoopCity')]:
    start=pickup.index('const bool requireOrder = requiresExplicitAssaultPickup(AI_getUnitAIType(), eUnitAI, '+city)
    block=function(pickup[start:],'if (!((eUnitAI == UNITAI_WORKER')
    end=pickup.index(block,start)+len(block)
    fixture+='int Boat::'+kind+'(City*'+city+',int eUnitAI,bool bCountProduction){int iValue=0;'+pickup[start:end]+';return iCount;}\n'
fixture+=r'''
int main(){int cases=0;
 for(int ship=0;ship<2;++ship)for(int role=2;role<=3;++role)
 for(int area=AREAAI_OFFENSIVE;area<=AREAAI_NEUTRAL;++area)
 for(int mask=0;mask<256;++mask){
  Boat boat;boat.role=ship;Group g;CvUnit u;g.head=&u;u.group=&g;u.role=role;
  g.mission=(mask&1)?MISSIONAI_LOAD_ASSAULT:((mask&2)?MISSIONAI_GROUP:NO_MISSIONAI);
  u.cargo=(mask&4)!=0;u.finite=(mask&8)!=0;u.old=(mask&16)!=0;
  City city;city.a.ai=area;city.p.units.push_back(&u);city.production=(mask&32)?role:-1;
  city.turns=(mask&64)?3:5;GC.info.domain=DOMAIN_LAND;GC.info.range=0;bool production=(mask&128)!=0;
  const bool landArmy=ship==UNITAI_ASSAULT_SEA&&role==UNITAI_ATTACK_CITY
   &&(area==AREAAI_OFFENSIVE||area==AREAAI_MASSING);
  const bool explicitOrder=g.mission==MISSIONAI_LOAD_ASSAULT;
  const bool available=!u.cargo&&u.finite&&(!landArmy||explicitOrder);
  const bool newProduction=!landArmy&&production&&city.production==role;
  assert(boat.local(&city,role,production)==int(available)+int(newProduction&&city.turns<4));
  assert(boat.remote(&city,role,production)==int(available&&(production||u.old))+int(newProduction));
  ++cases;
 }
 // Groupies follow their leader's role, not their own role. Preserve support.
 Group g;CvUnit head,member;g.head=&head;g.mission=MISSIONAI_LOAD_ASSAULT;
 head.role=UNITAI_ATTACK_CITY;head.group=&g;member.role=UNITAI_CITY_DEFENSE;member.group=&g;member.cargo=false;
 assert(PUF_isAvailableAssaultPickup(&member,UNITAI_ATTACK_CITY,1,NULL));
 member.cargo=true;assert(!PUF_isAvailableAssaultPickup(&member,UNITAI_ATTACK_CITY,1,NULL));
 printf("PASS %d actual local/remote pickup counters: land staging excluded, explicit embarkation retained, assault/neutral/settler/cargo/finite/new-unit and production policies checked\n",cases);
}
'''
compile_and_run(fixture,'assault_pickup_intent')
