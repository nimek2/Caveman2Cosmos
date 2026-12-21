#include <algorithm>
#include <map>
#include <set>
#include <vector>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
using namespace std;
typedef int PlayerTypes,TeamTypes,DomainTypes,UnitAITypes,UnitTypes,PromotionTypes,PromotionLineTypes,EventTriggerTypes,TechTypes,ReligionTypes,CorporationTypes,UnitCombatTypes;
enum {MAX_PLAYERS=1,MAX_PC_PLAYERS=1,DOMAIN_IMMOBILE,DOMAIN_AIR,DOMAIN_SEA,DOMAIN_LAND,NUM_DOMAIN_TYPES,NO_PROMOTIONLINE=-1,NO_DOMAIN=-1,NO_UNIT=-1,NO_UNITAI=-1,NO_PROMOTION=-1,NO_UNITCOMBAT=-1,NO_PLAYER=-1,ACTIVITY_INTERCEPT=6,MIN_INT=-999,FLTA_INDEX_MASK=65535};
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define FAssertMsg(a,b) assert(a)
#define foreach_(item,range) for(item:range)
#define GET_PLAYER(i) player
#define GET_TEAM(i) team
struct Team {bool isFriendlyTerritory(int){return false;}bool isHasTech(int){return false;}int getExtraMoves(int){return 0;}} team;
namespace SmartUnits{bool enabled=true;}
namespace SmartPython{bool enabled=true;}
namespace TurnIndexes{bool mapEnabled=true;}
namespace EmpireAI{bool enabled=true;}
namespace Support{bool enabled=true;}
namespace SmartPath{bool enabled=true;}
static int visits, missionVisits, supportChecks;
struct CvPropertyManipulators {
 int id;
 operator int()const{return id;}
 vector<int> getSources()const{return {id};}
 vector<int> getInteractions()const{return {};}
 vector<int> getPropagators()const{return {};}
};
struct Info{
 int id=0;
 const CvPropertyManipulators* getPropertyManipulators()const{static CvPropertyManipulators m;m.id=id;return &m;}
 int getLinePriority()const{return 1+id%3;}
 int getPromotionLine()const{return id/3;}
 bool isNotOnDomainType(int d)const{return id==1 && d==DOMAIN_LAND;}
 int getReligionSpreads(int r)const{return id==r;}
 int getCorporationSpreads(int r)const{return id==r;}
 int getMaxGlobalInstances()const{return -1;}
 int getAirRange()const{return 2;}
 int getNumPromotions()const{return 5;}
 int getPromotion(int i)const{return id*5+i;}
};
typedef Info CvPromotionInfo,CvPromotionLineInfo,CvUnitInfo;
struct CvEventTriggerInfo {
 int probability=2; bool python=false,onPlot=false;
 int getProbability()const{return probability;}
 bool isProbabilityUnitMultiply()const{return true;}
 int getNumUnits()const{return 1;}
 int getNumUnitsRequired()const{return 2;}
 int getUnitRequired(int)const{return 4;}
 const char* getPythonCanDoUnit()const{return python?"callback":"";}
 bool isUnitsOnPlot()const{return onPlot;}
};
enum { GAMEOPTION_COMBAT_SIZE_MATTERS };
struct Globals {
 Globals& getGame(){return *this;}
 bool isOption(int)const{return false;}
 Globals& getMap(){return *this;}
 int getGridWidth()const{return 100;}
 int getGridHeight()const{return 20;}
 bool isWrapX()const{return true;}
 bool isWrapY()const{return false;}
 Info info[1218]; CvEventTriggerInfo trigger;
 int getNumPromotionInfos(){return 1218;}
 int getNumStatusPromotions(){return 15;}
 int getStatusPromotion(int i){++visits;return i;}
 const Info& getPromotionInfo(int i){return info[i];}
 const Info& getUnitInfo(int i){return info[i];}
 const Info& getPromotionLineInfo(int i){return info[i];}
 int getInfoTypeForString(const char* s,bool=false){return strstr(s,"SELF_HEAL")?0:1;}
 const CvEventTriggerInfo& getEventTriggerInfo(int){return trigger;}
} GC;
struct CvArea{int getID()const{return 2;}} area;
struct CvUnit;
struct CvPlot {int x=0,y=0;
 vector<CvUnit*> members;
 vector<CvPlot*> neighbors;
 const vector<CvPlot*>& adjacent()const{return neighbors;}
 const vector<CvUnit*>& units()const{return members;}
 int area()const{return 0;}
int getX()const{return x;}int getY()const{return y;}int getTeam()const{return 0;}};
int plotDistance(int a,int b,int c,int d){int x=abs(a-c);return max(min(x,100-x),abs(b-d));}
struct CvUnit;
static vector<int> order;
struct CvSelectionGroup{
 int id=0,domain=-1,mission=-1;
 function<void()> action;
 vector<CvUnit*> members;
 const vector<CvUnit*>& units()const{return members;}
 CvUnit* getHeadUnit()const{return members[0];}
 int getID()const{return id;}
 int getOwner()const{return 0;}
 int getActivityType()const{return ACTIVITY_INTERCEPT;}
 int getDomainType()const{++visits;return domain<0 ? DOMAIN_IMMOBILE+id%4 : domain;}
 int getNumUnits()const{return members.size();}
 int getLengthMissionQueue()const{return mission<0 ? id%50==0 : mission;}
 const CvPlot* plot()const;
 void doTurn(){order.push_back(id);if(action)action();}
 void autoMission(){++missionVisits;if(getLengthMissionQueue()) order.push_back(id);}
 void doDelayedDeath(){}
 void resetHealing(){}
 struct fn {
 static auto doDelayedDeath(){return [](CvSelectionGroup* g){g->doDelayedDeath();};}
 static auto resetHealing(){return [](CvSelectionGroup* g){g->resetHealing();};}
 };
};
struct PromotionKeyedInfo{bool m_bHasPromotion;};
struct CvUnit{struct fn{static int getTriggerValue(int,const CvPlot*,bool){return 1;}};
 int id=0,extra=0,lent=0; bool fired=false;
 CvPlot tile;
 CvSelectionGroup group;
 map<int,PromotionKeyedInfo> held;
 int getOwner()const{return 0;}
 int getID()const{return id;}
 int getGroupID()const{return id;}
 const map<int,PromotionKeyedInfo>& getPromotionKeyedInfo()const{return held;}
 bool isHasPromotion(int i)const{++visits;return held.count(i)&&held.at(i).m_bHasPromotion;}
 int getTeam()const{return 0;}
 bool isAnimal()const{return false;}bool isNPC()const{return false;}bool isHuman()const{return false;}
 int getUnitType()const{return id%100;}
 const Info& getUnitInfo()const{return GC.info[getUnitType()];}
 bool isInvisible(int,bool,bool)const{return false;}
 bool canAirDefend()const{++visits;return id%11==0;}
 bool isMadeInterception()const{return fired;}
 bool isEnemy(int,const CvPlot*,const CvUnit*)const{return true;}
 int getDomainType()const{return DOMAIN_LAND;}
 bool hasMoved()const{return false;}
 const CvSelectionGroup* getGroup()const{return &group;}
 int getX()const{return tile.x;}int getY()const{return tile.y;}
 const CvPlot* plot()const{return &tile;}
 int airRange()const{return 2+extra+lent;}
 int currInterceptionProbability()const{return 20;}
 int getArea()const{++visits;return 2;}
 bool isDead()const{return false;}
 int AI_getUnitAIType()const{return id%5;}
 int getTriggerValue(int,const CvPlot*,bool)const{++visits;return getUnitType()==4?1:MIN_INT;}
 int personalAirRangeChange()const{return extra;}
 int spent=0,ability=0;
 bool isDelayedDeath()const{return false;}
 int getNumHealSupportTotal()const{++supportChecks;return ability;}
 bool hasHealSupportRemaining()const{return ability>spent;}
 int getSameTileHeal()const{return ability;}
 int getAdjacentTileHeal()const{return ability;}
 int getHealUnitCombatTypeTotal(int)const{return 0;}
 int getHealUnitCombatTypeAdjacentTotal(int)const{return 0;}
 int getHealSupportUsedTotal()const{return spent;}
 void setHealSupportUsed(int n){spent=n;}
 CvUnit* bestInterceptor(const CvPlot*)const;
 int interceptionChance(const CvPlot*)const;
 bool canHealOutsideFriendlyTerritory(const CvPlot*)const;
};
const CvPlot* CvSelectionGroup::plot()const{return getHeadUnit()->plot();}
struct CvCity{int getProductionUnit()const{return NO_UNIT;}};
struct CvPlayer{
 int getNationalFlightOperationRangeChange()const{return 0;}
 int getNationalMissileRangeChange()const{return 0;}
 vector<CvUnit*> army;
 vector<CvSelectionGroup*> gs;
 vector<CvCity*> cities()const{return {};}
 const vector<CvUnit*>& units()const{return army;}
 const vector<CvSelectionGroup*>& groups()const{return gs;}
 int getID()const{return 0;}
 int getTeam()const{return 0;}
 bool isAlive()const{return true;}
 bool isNPC()const{return false;}
 bool isHumanPlayer(bool=false)const{return false;}
 bool isTempUnit(const CvUnit*)const{return false;}
 int getNumUnits()const{return army.size();}
 CvUnit* getUnit(int i)const{return army.at(i);}
 CvSelectionGroup* getSelectionGroup(int i)const{return gs.at(i&FLTA_INDEX_MASK);}
 CvUnit* firstUnit(int* i)const{*i=0;return nextUnit(i);}
 CvUnit* nextUnit(int* i)const{return *i<(int)army.size()?army[(*i)++]:NULL;}
 bool isEventTriggerPossible(int)const{return true;}
 int getEventTriggerWeight(int)const;
 int countReligionSpreadUnits(const CvArea*,int,bool)const;
 void doTurnUnits();
} player;
struct CvGameObjectUnit{
 CvUnit* m_pUnit;
 typedef function<void(const CvPropertyManipulators*)> ManipCallbackFn;
 void foreachManipulator(ManipCallbackFn)const;
};
namespace algo{
 template<class R,class F>void for_each(const R& r,F f){for(auto p:r)f(p);}
 template<class R,class F>int count_if(const R& r,F){int n=0;for(auto p:r)n+=p->getTriggerValue(0,NULL,true)!=MIN_INT;return n;}
}
bool atWar(int,int){return true;}
int stepDistance(int x,int y,int a,int b){return plotDistance(x,y,a,b);}
namespace SmartUnits{
 bool timers(const CvPlayer&,bool){return true;}
 CvSelectionGroup* lookup(const CvPlayer& p,int id){auto g=p.getSelectionGroup(id);return g&&g->getID()==id?g:nullptr;}
}
#include "SmartSectors.inl"
namespace DoctrinePromotions { bool isBase(int){return false;} }
#include "loops.inc"
int main(){
 for(int i=0;i<1218;i++)GC.info[i].id=i;
 vector<CvUnit> troops(2000);
 for(int i=0;i<2000;i++){
  CvUnit& u=troops[i];u.id=u.group.id=i;u.group.members.push_back(&u);
  u.tile={i%100,i/100};player.army.push_back(&u);player.gs.push_back(&u.group);
  for(int j=12;j<27;j++)u.held[j]={true};
  u.held[100]={false};
 }
 int sum=0;
 for(auto u:player.army)CvGameObjectUnit{u}.foreachManipulator([&](const CvPropertyManipulators* i){sum+=i->id;});
 printf("property %d %d\n",sum,visits);
 visits=sum=0;for(auto u:player.army)sum+=u->canHealOutsideFriendlyTerritory(u->plot());
 printf("healing %d %d\n",sum,visits);
 visits=sum=0;for(int i=0;i<1000;i++)sum+=statuses();
 printf("status %d %d\n",sum,visits);
 visits=sum=0;for(int i=0;i<50;i++)sum+=player.getEventTriggerWeight(0);
 printf("events %d %d\n",sum,visits);
 visits=sum=0;for(int i=0;i<100;i++){
  auto p=troops[i*13].plot();auto best=troops[0].bestInterceptor(p);
  sum+=(best?best->id:0)+troops[0].interceptionChance(p);
 }
 printf("air %d %d\n",sum,visits);
 visits=sum=0;for(int i=0;i<100;i++)sum+=player.countReligionSpreadUnits(&area,4,false);
 printf("spread %d %d\n",sum,visits);
 visits=0;player.doTurnUnits();assert(order.size()==2000);
 for(int i=0;i<2000;i++)assert(order[i]==i/500+(i%500)*4);
 printf("domains %d %d\n",int(order.size()),visits);
 order.clear();
 for(int pass=0;pass<8;pass++){
#ifdef INDEXED
  if(TurnRoster::missions(player))continue;
#endif
  for(auto g:player.groups())g->autoMission();
 }
 assert(order.size()==320);
 printf("missions %d %d\n",int(order.size()),missionVisits);
#ifdef INDEXED
 // Baseline comparisons after moving an interceptor across a wrapped edge,
 // adding range from another unit, firing, and invalidating a profile.
 auto& first=troops[0];
 auto& donor=troops[23];
 donor.extra=7;
 TurnRoster::position(0);
 first.lent=donor.extra;
 for(int step=0;step<16;step++){
  TurnRoster::moved(first,first.tile);
  first.tile.x=(99+step)%100;
  TurnRoster::moved(first,first.tile);
  first.fired=step%2;
  for(int x=0;x<18;x++){
   auto p=troops[x].plot();
   TurnIndexes::mapEnabled=false;
   auto expected=first.bestInterceptor(p);
   int odds=first.interceptionChance(p);
   TurnIndexes::mapEnabled=true;
   assert(expected==first.bestInterceptor(p));
   assert(odds==first.interceptionChance(p));
  }
 }
 auto& trigger=GC.trigger;
 assert(TurnRoster::optionalEvent(trigger));
 trigger.probability=-1; assert(!TurnRoster::optionalEvent(trigger)); trigger.probability=2;
 trigger.onPlot=true; assert(!TurnRoster::optionalEvent(trigger));trigger.onPlot=false;
 trigger.python=true;assert(!TurnRoster::optionalEvent(trigger));trigger.python=false;
 first.held[0]={true};
 assert(TurnRoster::selfHeal(first));
 assert(!TurnRoster::statusAllowed(first,1));
 first.held[1]={true};
 assert(TurnRoster::statusAllowed(first,1));
 TurnRoster::completed(first,10);
 assert(TurnRoster::complete(first,10)&&!TurnRoster::complete(first,11));
 TurnRoster::forgetBuild(first);assert(!TurnRoster::complete(first,10));
 auto& m=troops[14];m.ability=2;m.tile.members.push_back(&m);
 auto& patient=troops[15];patient.tile.neighbors.push_back(&m.tile);
 TurnRoster::medicsChanged(m.tile);
 int amount=0;
 assert(TurnRoster::medic(patient.tile,0,-1,amount)==&m&&amount==2);
 m.spent=2;TurnRoster::used(m);amount=0;
 assert(!TurnRoster::medic(patient.tile,0,-1,amount));
 TurnRoster::beginRound();
 order.clear();
 // A head moves into the current phase, a later group is replaced in
 // the same slot, and an already visited slot changes to a later phase.
 first.group.action=[&](){
  troops[2].group.domain=DOMAIN_IMMOBILE;
  TurnRoster::groupChanged(0,2);
  troops[4].group.id=65540;
  TurnRoster::groupChanged(0,65540);
  first.group.domain=DOMAIN_LAND;
  TurnRoster::groupChanged(0,0);
 };
 player.doTurnUnits();
 assert(m.spent==0 && order.size()==2001 && order[0]==0 && order[1]==2 && order[2]==65540);
 assert(count(order.begin(),order.end(),0)==2 && count(order.begin(),order.end(),2)==1);
 first.group.action=nullptr;
 troops[2].group.mission=1;
 TurnRoster::groupChanged(0,2);
 order.clear();assert(TurnRoster::missions(player));
 assert(order.size()==41 && order[1]==2);
 for(int mask=0;mask<64;mask++){
  SmartUnits::enabled=mask&1;SmartPython::enabled=mask&2;Support::enabled=mask&4;
  EmpireAI::enabled=mask&8;TurnIndexes::mapEnabled=mask&16;SmartPath::enabled=mask&32;
  TurnRoster::beginRound();
  assert(player.countReligionSpreadUnits(&area,4,false)==20);
  assert(player.getEventTriggerWeight(0)==40);
  TurnRoster::Candidates list(player,TurnRoster::ROLE,3);
  int n=0;
  while(auto u=list.next())n+=u->AI_getUnitAIType()==3;
  assert(n==400);
 }
 TurnRoster::reset();
#endif
}
