"""Actual admission function and stack policy, including staggered arrivals."""
import os
import subprocess
from pathlib import Path
from NativeRegression import ROOT, function, compile_and_run

boost=ROOT/'Build/deps/Boost-1.55.0/include'
if not boost.exists():
    common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
    if not common.is_absolute(): common=ROOT/common
    boost=common.resolve().parent/'Build/deps/Boost-1.55.0/include'
os.environ['INCLUDE']=str(boost)+os.pathsep+os.environ.get('INCLUDE','')
policy=(ROOT/'Sources/OffensiveStackBalance.h').read_text().replace('#pragma once','')
policy=policy.replace('#include "CvUnit.h"','').replace('#include "CvSelectionGroup.h"','')
unit=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
admission=function(unit,'bool CvUnit::canJoinGroup(')
ai=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
broker=function((ROOT/'Sources/CvContractBroker.cpp').read_text(encoding='latin1'),
                'advertisingUnit* CvContractBroker::findBestUnit(')
assert broker.index('OffensiveStackBalance::allows(present, added)') < broker.index('unitX->meetsUnitSelectionCriteria')
assert 'AI_allowGroup(unit, params.eUnitAI, params.bMergeWholeGroup)' in ai
assert 'AI_allowGroup(pLoopUnit, eUnitAI, true)' in ai
assert 'canJoinGroup(pPlot, pGroup, bMergeWholeGroup)' in function(ai,'bool CvUnitAI::AI_allowGroup(')
promotion=function(ai,'int CvUnitAI::AI_promotionValue(')
gate=promotion[promotion.index('\t// Do not voluntarily'):promotion.index('\treturn GET_PLAYER')]

compile_and_run(r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <boost155/foreach.hpp>
#define foreach_ BOOST_155_FOREACH
enum UnitAITypes {NO_UNITAI=-1,UNITAI_ATTACK,UNITAI_ATTACK_CITY,UNITAI_ATTACK_CITY_LEMMING,
 UNITAI_PARADROP,UNITAI_PILLAGE,UNITAI_ATTACK_SEA,UNITAI_HEALER,UNITAI_HEALER_SEA,
 UNITAI_GENERAL,UNITAI_GREAT_ADMIRAL,UNITAI_PROPERTY_CONTROL,UNITAI_PROPERTY_CONTROL_SEA,
 UNITAI_SEE_INVISIBLE,UNITAI_SEE_INVISIBLE_SEA,UNITAI_CITY_DEFENSE,NUM_ROLES};
const int NO_PLAYER=-1;
struct CvPlot{};struct CvSelectionGroup;
int classifications=0;
struct CvUnit {
 bool human,fight,attack,defend,cargo;int owner,domain;UnitAITypes role;CvSelectionGroup* group;
 CvUnit():human(false),fight(true),attack(true),defend(false),cargo(false),owner(0),domain(0),role(UNITAI_ATTACK_CITY),group(NULL){}
 bool isHuman()const{return human;}bool canFight()const{++classifications;return fight;}
 bool canAttack()const{return attack;}bool isOnlyDefensive()const{return defend;}
 UnitAITypes AI_getUnitAIType()const{return role;}CvSelectionGroup* getGroup()const{return group;}
 int getOwner()const{return owner;}int getDomainType()const{return domain;}
 bool isCargo()const{return cargo;}const CvUnit* getTransportUnit()const{return NULL;}
 bool canJoinGroup(const CvPlot*,const CvSelectionGroup*,bool=false)const;
};
struct CvSelectionGroup {
 std::vector<const CvUnit*> members;bool separate;int owner;
 CvSelectionGroup():separate(false),owner(0){}
 const std::vector<const CvUnit*>& units()const{return members;}
 const CvUnit* getHeadUnit()const{return members.empty()?NULL:members[0];}
 UnitAITypes getHeadUnitAI()const{return members.empty()?NO_UNITAI:members[0]->role;}
 bool AI_isForceSeparate()const{return separate;}int getOwner()const{return owner;}
 int getNumUnits()const{return (int)members.size();}int getDomainType()const{return 0;}
 bool atPlot(const CvPlot*)const{return true;}
};
''' + policy + '\n' + admission + r'''
struct Promotion{int change;int getDefenseOnlyChange()const{return change;}};
struct Globals{Promotion promo;const Promotion& getPromotionInfo(int)const{return promo;}}GC;
struct PromotionUnit: CvUnit {
 int value(int ePromotion)const {
''' + gate + r'''
  return 10;
 }
};
int main(){using namespace OffensiveStackBalance;int cases=0;
 for(int a=0;a<25;++a)for(int d=0;d<25;++d)
 for(int ia=0;ia<13;++ia)for(int id=0;id<13;++id) {
  Counts p,n;p.attackers=a;p.defenders=d;n.attackers=ia;n.defenders=id;
  assert(allows(p,n)==(id==0 || d+id<=a+ia));++cases;
 }
 CvPlot tile;CvUnit attacker,defender,medic,civilian;
 defender.attack=false;defender.defend=true;
 medic=defender;medic.role=UNITAI_HEALER;civilian.fight=false;civilian.attack=false;
 CvSelectionGroup source,target;CvUnit leader=attacker;leader.group=&target;
 target.members.push_back(&leader);source.members.push_back(&defender);defender.group=&source;
 assert(defender.canJoinGroup(&tile,&target));target.members.push_back(&defender);
 CvUnit later=defender;assert(!later.canJoinGroup(&tile,&target));
 assert(later.canJoinGroup(NULL,&target)); // upgrade structural query
 later.human=true;assert(later.canJoinGroup(&tile,&target));later.human=false;
 attacker.group=&source;assert(attacker.canJoinGroup(&tile,&target));
 medic.group=&source;civilian.group=&source;
 classifications=0;assert(medic.canJoinGroup(&tile,&target));assert(civilian.canJoinGroup(&tile,&target));
 assert(classifications==1); // support skips even combat classification
 source.members.push_back(&attacker);
 assert(!later.canJoinGroup(&tile,&target,false));assert(later.canJoinGroup(&tile,&target,true));
 // Final admission rechecks arrivals; adding the attack soldier opens one slot.
 target.members.push_back(&attacker);assert(later.canJoinGroup(&tile,&target));
 target.members.push_back(&later);assert(!defender.canJoinGroup(&tile,&target));
 target.separate=true;assert(!attacker.canJoinGroup(&tile,&target));target.separate=false;
 target.owner=1;assert(!attacker.canJoinGroup(&tile,&target));target.owner=0;
 leader.role=UNITAI_CITY_DEFENSE;assert(defender.canJoinGroup(&tile,&target));
 leader.role=UNITAI_ATTACK_CITY;target.members.clear();assert(defender.canJoinGroup(&tile,&target));
 PromotionUnit p;GC.promo.change=1;assert(p.value(0)==0);p.human=true;assert(p.value(0)==10);
 p.human=false;p.defend=true;assert(p.value(0)==10);p.defend=false;p.role=UNITAI_CITY_DEFENSE;assert(p.value(0)==10);
 p.role=UNITAI_ATTACK_CITY;GC.promo.change=0;assert(p.value(0)==10);GC.promo.change=-1;assert(p.value(0)==10);
 printf("PASS: %d actual admission policy combinations; staggered arrivals, whole vs single merge, support, human, upgrade and existing-over-limit repair\n",cases);
 puts("PASS: offensive promotion guard and all grouping/contract preflight integration contracts; no persistent cache");
}
''','offensive_stack_balance')
