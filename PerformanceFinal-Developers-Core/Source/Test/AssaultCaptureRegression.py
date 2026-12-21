"""Production capture selection, stack requests, live restrictions and queue coverage."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run

unit=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
city=(ROOT/'Sources/CvCity.cpp').read_text(encoding='latin1')
cityAI=(ROOT/'Sources/CvCityAI.cpp').read_text(encoding='latin1')
player=(ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
ai=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
attack=function(ai,'void CvUnitAI::AI_attackCityMove(')
legacy=function(subprocess.check_output(['git','show','ad2153a78:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1'),'void CvUnitAI::AI_attackCityMove(')

def reinforcement_call(s):
    start=s.index('GET_PLAYER(getOwner()).getContractBroker().advertiseWork(',s.index('// If we\'re still on home turf'))
    return s[start:s.index(');',start)+2]

prefix=attack[attack.index('const int iCityCaptureCount ='):attack.index('\n\tif (bReadyToAttack)',attack.index('const int iCityCaptureCount ='))]
urgent=function(attack,'if (iCityCaptureCount < 2 && !isCargo())')
urgent=urgent.replace(function(urgent,'if (gUnitLogLevel > 2)'), '') # observer only
assert 'bReadyToAttack = AssaultCaptureNeed::enough' in attack
fixture=r'''
#include <algorithm>
#include <functional>
#include <vector>
#include <cassert>
#include <cstdio>
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl,seq) for(decl:seq)
#define PROPERTY_MASK 15
#define ADVISOR_MASK 7
typedef int UnitAITypes;typedef int UnitTypes;typedef int AdvisorTypes;typedef int UnitCombatTypes;typedef int PropertyTypes;typedef int InvisibleTypes;
enum {NO_UNITAI=-1,NO_UNIT=-1,NO_ADVISOR=-1,NO_UNITCOMBAT=-1,NO_PROPERTY=-1,NO_INVISIBLE=-1,
 DOMAIN_LAND=0,DOMAIN_SEA=1,UNITAI_ATTACK_CITY=5,UNITAI_SEE_INVISIBLE=20,UNITAI_SEE_INVISIBLE_SEA=21,
 GAMEOPTION_COMBAT_HIDE_SEEK,NO_UNITCAPABILITIES=0,HIGH_PRIORITY_ESCORT_PRIORITY=400,LOW_PRIORITY_ESCORT_PRIORITY=100,
 CONTRACTUAL_STATE_AWAITING_ANSWER=1,ORDER_TRAIN=0,ORDER_BUILD=1};
struct CvString {};
struct CvUnitInfo {int domain=DOMAIN_LAND,limit=100,combat=4;bool defensive=false,noCapture=false;
 int getDomainType()const{return domain;}bool isOnlyDefensive()const{return defensive;}bool isNoCapture()const{return noCapture;}
 int getCombatLimit()const{return limit;}int getCombat()const{return combat;}bool isFound()const{return false;}
 int getNumSeeInvisibleTypes()const{return 0;}int getSeeInvisibleType(int)const{return 0;}int getVisibilityIntensityType(int)const{return 0;}};
CRITERIA
struct Map {int plotNum(int x,int y)const{return x+10*y;}};
struct Globals {CvUnitInfo info[5];Map map;const CvUnitInfo& getUnitInfo(int i)const{return info[i];}
 Map&getMap(){return map;}Globals&getGame(){return *this;}bool isOption(int)const{return false;}int getGameTurn()const{return 7;}}GC;
struct CvPlot {int x,y;int getX()const{return x;}int getY()const{return y;}};
struct CvUnit;
struct ContractPropertyValues {int value(const CvUnit&,int)const{return 0;}};
struct CvUnit {int type=0,role=UNITAI_ATTACK_CITY,limit=100;bool dead=false,delayed=false,attack=true,defensive=false,noCapture=false;
 int getUnitType()const{return type;}int AI_getUnitAIType()const{return role;}bool isNoCapture()const{return noCapture;}
 int combatLimit()const{return limit;}bool canAttack()const{return attack;}bool isOnlyDefensive()const{return defensive;}
 bool isDead()const{return dead;}bool isDelayedDeath()const{return delayed;}
 int AI_beneficialPropertyValueToCity(void*,int)const{return 0;}int getSameTileHeal()const{return 0;}int getAdjacentTileHeal()const{return 0;}
 int getBestHealingTypeConst()const{return 0;}int getNumHealSupportTotal()const{return 0;}bool isCommander()const{return false;}bool isCommodore()const{return false;}
 bool meetsUnitSelectionCriteria(const CvUnitSelectionCriteria*,ContractPropertyValues* = NULL)const;};
MATCHING
struct CvCityAI {bool AI_isNegativePropertyUnit(int)const{return false;}bool AI_meetsUnitSelectionCriteria(UnitTypes,const CvUnitSelectionCriteria*)const;};
CITY_MATCHING
struct CvSelectionGroup {std::vector<const CvUnit*> all;const std::vector<const CvUnit*>&units()const{return all;}int getNumUnits()const{return (int)all.size();}};
CAPTURE_NEED
struct Broker {int posts=0;CvUnitSelectionCriteria requested;
 void advertiseWork(int,int,int,int,const CvUnit*,int,int=-1,const CvUnitSelectionCriteria*c=NULL){++posts;requested=c?*c:CvUnitSelectionCriteria();}};
struct Player {Broker broker;Broker&getContractBroker(){return broker;}}player;
#define GET_PLAYER(x) ::player
struct CvUnitAI:CvUnit {CvSelectionGroup group;bool cargo=false;int m_contractsLastEstablishedTurn=0,m_contractualState=0;
 int getOwner()const{return 0;}int getX()const{return 0;}int getY()const{return 0;}bool isCargo()const{return cargo;}const CvSelectionGroup*getGroup()const{return &group;}
 void request(bool bReadyToAttack){PREFIX if(bReadyToAttack){URGENT} NORMAL;}
 void requestLegacy(bool bReadyToAttack){LEGACY;}
 void requestWithStrength(int iComparePostBombard,int iAttackRatio,bool bReadyToAttack){PREFIX STRENGTH NORMAL;}
};
struct OrderData {int eOrderType=ORDER_TRAIN;struct {int contractedAIType=UNITAI_ATTACK_CITY,plotIndex=0;}unit;int type=0;int getUnitType()const{return type;}};
namespace algo {template<class C,class F>int count_if(const C&c,F f){return (int)std::count_if(c.begin(),c.end(),f);}}
using std::bind;using std::placeholders::_1;
QUEUE_MATCH
struct CvCity {std::vector<OrderData>m_orderQueue;int numQueuedUnits(UnitAITypes,const CvPlot*)const;
 int numQueuedUnits(UnitAITypes,const CvPlot*,const CvUnitSelectionCriteria*)const;};
QUEUE_COUNT
int main(){
 GC.info[1].limit=75;GC.info[2].defensive=true;GC.info[3].noCapture=true;GC.info[4].domain=DOMAIN_SEA;
 CvUnitSelectionCriteria plain,capture;capture.CanCapture(true);CvCityAI city;CvUnit u;
 for(int role=-1;role<80;++role){plain.UnitAI(role);capture.UnitAI(role);assert(plain.getHash()!=capture.getHash());}
 plain.UnitAI(NO_UNITAI);capture.UnitAI(NO_UNITAI);
 for(int type=0;type<5;++type){u.type=type;assert(u.meetsUnitSelectionCriteria(&plain));
  assert(u.meetsUnitSelectionCriteria(&capture)==(type==0));assert(city.AI_meetsUnitSelectionCriteria(type,&capture)==(type==0));
  assert(city.AI_meetsUnitSelectionCriteria(type,&plain));}
 u.type=0;u.noCapture=true;assert(!u.meetsUnitSelectionCriteria(&capture));u.noCapture=false;
 u.limit=75;assert(!u.meetsUnitSelectionCriteria(&capture));u.limit=100;
 u.defensive=true;assert(!u.meetsUnitSelectionCriteria(&capture));u.defensive=false;
 u.attack=false;assert(!u.meetsUnitSelectionCriteria(&capture));u.attack=true;
 CvUnitAI leader;CvUnit soldiers[40];for(int i=0;i<40;++i)leader.group.all.push_back(&soldiers[i]);
 for(int n=0;n<=40;++n)for(int c=0;c<=n;++c){leader.group.all.resize(n);for(int i=0;i<n;++i){soldiers[i]=CvUnit();soldiers[i].noCapture=i>=c;leader.group.all[i]=&soldiers[i];}
  assert(AssaultCaptureNeed::count(&leader.group)==c);assert(AssaultCaptureNeed::enough(c,n)==(c>5||3*c>n));
  player.broker=Broker();leader.request(false);assert(player.broker.posts==1);
  assert(player.broker.requested.m_bCanCapture==(c<2||!(c>5||3*c>n)));
 }
 leader.group.all.clear();leader.group.all.push_back(&soldiers[0]);soldiers[0]=CvUnit();soldiers[0].type=1;soldiers[0].limit=75;
 player.broker=Broker();leader.requestLegacy(false);assert(player.broker.requested.matchesCapture(GC.info[1]));
 player.broker=Broker();leader.request(false);assert(!player.broker.requested.matchesCapture(GC.info[1]));assert(player.broker.requested.matchesCapture(GC.info[0]));
 player.broker=Broker();leader.request(true);assert(player.broker.posts==2&&player.broker.requested.m_bCanCapture);
 soldiers[0]=CvUnit();soldiers[0].dead=true;assert(AssaultCaptureNeed::count(&leader.group)==0);soldiers[0].dead=false;soldiers[0].delayed=true;assert(AssaultCaptureNeed::count(&leader.group)==0);
 // The existing tactical strength score keeps infantry demand alive beyond the head-count target.
 leader.group.all.clear();for(int i=0;i<15;++i){soldiers[i]=CvUnit();leader.group.all.push_back(&soldiers[i]);}
 player.broker=Broker();leader.requestWithStrength(92,173,true);assert(player.broker.requested.m_bCanCapture);
 player.broker=Broker();leader.requestWithStrength(190,173,true);assert(!player.broker.requested.m_bCanCapture);
 CvCity port;CvPlot target={0,0},other={1,0};OrderData ram;ram.type=1;OrderData infantry;port.m_orderQueue={ram,infantry};
 assert(port.numQueuedUnits(UNITAI_ATTACK_CITY,NULL)==2);assert(port.numQueuedUnits(UNITAI_ATTACK_CITY,NULL,&plain)==2);
 assert(port.numQueuedUnits(UNITAI_ATTACK_CITY,NULL,&capture)==1);assert(port.numQueuedUnits(UNITAI_ATTACK_CITY,&other,&capture)==0);
 port.m_orderQueue[1].eOrderType=ORDER_BUILD;assert(port.numQueuedUnits(UNITAI_ATTACK_CITY,NULL,&capture)==0);
 port.m_orderQueue[1]=infantry;port.m_orderQueue[1].unit.contractedAIType=99;assert(port.numQueuedUnits(UNITAI_ATTACK_CITY,NULL,&capture)==0);
 puts("PASS production capture criteria/hash, cached city eligibility, live restrictions, 861 stack compositions, real legacy/new reinforcement calls, siege support and queued-unit coverage");
}
'''
fixture=fixture.replace('CRITERIA',function((ROOT/'Sources/CvUnitSelectionCriteria.h').read_text(),'class CvUnitSelectionCriteria')+';')
fixture=fixture.replace('CITY_MATCHING',function(cityAI,'bool CvCityAI::AI_meetsUnitSelectionCriteria('))
fixture=fixture.replace('MATCHING',function(unit,'bool CvUnit::meetsUnitSelectionCriteria('))
fixture=fixture.replace('CAPTURE_NEED',(ROOT/'Sources/AssaultCaptureNeed.h').read_text())
strength='if(iComparePostBombard<iAttackRatio) captureCriteria.CanCapture(true);'
assert strength in attack
fixture=fixture.replace('STRENGTH',strength)
fixture=fixture.replace('PREFIX',prefix).replace('URGENT',urgent).replace('NORMAL',reinforcement_call(attack)).replace('LEGACY',reinforcement_call(legacy))
fixture=fixture.replace('QUEUE_MATCH',function(city,'bool matchUnitAtPlot('))
first=function(city,'int CvCity::numQueuedUnits(');rest=city[city.index(first)+len(first):]
fixture=fixture.replace('QUEUE_COUNT',first+'\n'+function(rest,'int CvCity::numQueuedUnits('))
compile_and_run(fixture,'AssaultCapture')
value=function(player,'int CvPlayerAI::AI_unitValue(')
assert value.index('!criteria->matchesCapture(kUnitInfo)')<value.index('kUnitInfo.getDomainType()')
broker=(ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1')
assert 'pDestPlot : NULL, &m_workRequests[iI].criteria)' in broker
assert 'if (m_workRequests[iI].criteria.m_bCanCapture) xSum.add(m_workRequests[iI].criteria.getHash());' in broker
print('PASS production scoring and broker tender/queue criteria wiring')
