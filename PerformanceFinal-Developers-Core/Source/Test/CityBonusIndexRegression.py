"""Run production bonus getters, processBonus and index builder against full scans."""
from pathlib import Path
import re
import subprocess
from CityBuildingStatsRegression import ROOT, BASE, function, compile_and_run

current = (ROOT / 'Sources/CvCity.cpp').read_text(encoding='latin1')
previous = subprocess.check_output(['git', 'show', BASE + ':Sources/CvCity.cpp'], cwd=ROOT).decode('latin1')
globals_source = (ROOT / 'Sources/CvGlobals.cpp').read_text(encoding='latin1')
assert globals_source.count('cacheBonusAssociatedBuildings();') == 2
assert 'cacheBonusAssociatedBuildings();' in function(globals_source, 'void cvInternalGlobals::updateReplacements()')
signatures = [
 'int CvCity::getBonusHealth(BonusTypes', 'int CvCity::getBonusHappiness(BonusTypes',
 'int CvCity::getBonusPower(BonusTypes', 'int CvCity::getBonusYieldRateModifier(YieldTypes eIndex, BonusTypes',
 'int CvCity::getBonusCommerceRateModifier(CommerceTypes eIndex, BonusTypes',
 'int CvCity::getBonusCommercePercentChanges(CommerceTypes eIndex, BonusTypes',
 'void CvCity::processBonus(']
declarations = []
bodies = []
for signature in signatures:
    new = function(current, signature)
    old = function(previous, signature)
    declarations.append(new[:new.index('{')].replace('CvCity::', '').strip() + ';')
    bodies += [old.replace('CvCity::', 'Before::'), new.replace('CvCity::', 'After::')]
source = r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <algorithm>
#define PROFILE_EXTRA_FUNC()
#define PROFILE_FUNC()
#define SAFE_DELETE_ARRAY(p) {delete[] p;p=0;}
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int BuildingTypes;typedef int BonusTypes;typedef int YieldTypes;typedef int CommerceTypes;typedef int TraitTypes;
typedef std::pair<int,int> BonusModifier;
enum {NUM_YIELD_TYPES=3,NUM_COMMERCE_TYPES=4,NO_BONUS=-1,NO_YIELD=-1,RQ_YIELD_CHANGE=1};
namespace algo {template<class V,class T>bool any_of_equal(const V& v,T t){return std::find(v.begin(),v.end(),t)!=v.end();}}
namespace ResourcePerfComparison {enum {BONUS_EFFECTS};struct Timer{Timer(int){}};}
namespace EconomyPhasePerf {enum{BONUS_HEALTH,BONUS_HAPPINESS,BONUS_POWER,BONUS_YIELD,BONUS_COMMERCE,BONUS_VICINITY};struct Timer{Timer(int){}};}
static unsigned seed=21;int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
enum{B=96,R=24};
struct Modifiers {int values[R];int getValue(int b)const{return values[b];}};
struct CvBuildingInfo {
 Modifiers health,happiness;int power,andBonus;std::vector<int> orBonuses;
 int production[R],defense[R],yield[R][3],flat[R][3],commerce[R][4],percent[R][4];
 bool vicinity;
 const Modifiers& getBonusHealthChanges()const{return health;}const Modifiers& getBonusHappinessChanges()const{return happiness;}
 int getPowerBonus()const{return power;}int getPrereqAndBonus()const{return andBonus;}
 const std::vector<int>& getPrereqOrBonuses()const{return orBonuses;}
 int getBonusProductionModifier(int b)const{return production[b];}int getBonusDefenseChanges(int b)const{return defense[b];}
 int getBonusYieldModifier(int b,int y)const{return yield[b][y];}int getBonusYieldChanges(int b,int y)const{return flat[b][y];}
 int getBonusCommerceModifier(int b,int c)const{return commerce[b][c];}int getBonusCommercePercentChanges(int b,int c)const{return percent[b][c];}
 int getVicinityBonusYieldChanges(int,int)const{return vicinity;}bool hasResourceQuantityEffect(int,int,int)const{return false;}
};
struct BonusInfo{int health,happiness;int getHealth()const{return health;}int getHappiness()const{return happiness;}};
struct TraitInfo{std::vector<BonusModifier> happy;const std::vector<BonusModifier>& getBonusHappinessChanges()const{return happy;}};
struct cvInternalGlobals {
 CvBuildingInfo buildings[B];BonusInfo bonuses[R];TraitInfo traits[3];std::vector<int>* m_ppbBonusAssociatedBuildings;
 cvInternalGlobals():m_ppbBonusAssociatedBuildings(0){}~cvInternalGlobals(){delete[] m_ppbBonusAssociatedBuildings;}
 int getNumBonusInfos()const{return R;}int getNumBuildingInfos()const{return B;}int getNumTraitInfos()const{return 3;}
 const CvBuildingInfo& getBuildingInfo(int b)const{return buildings[b];}const BonusInfo& getBonusInfo(int b)const{return bonuses[b];}
 const TraitInfo& getTraitInfo(int t)const{return traits[t];}
 const std::vector<int>& getBonusAssociatedBuildings(int b)const{assert(m_ppbBonusAssociatedBuildings);return m_ppbBonusAssociatedBuildings[b];}
 void cacheBonusAssociatedBuildings();
} GC;
INDEX
struct Player{bool enabled[3];bool hasTrait(int t)const{return enabled[t];}} player;
#define GET_PLAYER(x) player
struct State {
 std::vector<int> m_hasBuildings;bool present[B],disabled[B],religious[B],available[R];int ledger[20],work[B][3];
 mutable int membershipChecks;
 int getOwner()const{return 0;}bool hasBuilding(int b)const{++membershipChecks;return present[b];}
 bool isReligiouslyLimitedBuilding(int b)const{return religious[b];}bool isDisabledBuilding(int b)const{return disabled[b];}
 const std::vector<int>& getHasBuildings()const{return m_hasBuildings;}bool hasBonus(int b)const{return available[b];}
 void changeBonusGoodHealth(int v){ledger[0]+=v;}void changeBonusBadHealth(int v){ledger[1]+=v;}
 void changeBonusGoodHappiness(int v){ledger[2]+=v;}void changeBonusBadHappiness(int v){ledger[3]+=v;}
 void changePowerCount(int v){ledger[4]+=v;}void changeBonusYieldRateModifier(int c,int v){ledger[5+c]+=v;}
 void changeBonusCommerceRateModifier(int c,int v){ledger[8+c]+=v;}void changeBonusCommercePercentChanges(int c,int v){ledger[12+c]+=v;}
 int getBuildingYieldChange(int b,int c)const{return work[b][c];}void updateYieldRate(int b,int c,int v){work[b][c]=v;}
};
struct Before:State{DECLS};struct After:State{DECLS};
BODIES
int main(){
 int comparisons=0,indexedPaths=0,ownedPaths=0;long indexEntries=0;
 for(int t=0;t<400;++t){
  // Rebuild the real index after each XML variant replacement, including removal of old effects.
  for(int b=0;b<B;++b){CvBuildingInfo& i=GC.buildings[b];i.power=rnd(R+1)-1;i.andBonus=rnd(R+1)-1;i.orBonuses.clear();i.orBonuses.push_back(rnd(R));i.vicinity=rnd(2)!=0;
   for(int r=0;r<R;++r){i.health.values[r]=rnd(17)==0?rnd(21)-10:0;i.happiness.values[r]=rnd(17)==0?rnd(21)-10:0;
    i.production[r]=rnd(30)==0?3:0;i.defense[r]=rnd(30)==0?4:0;
    for(int c=0;c<3;++c){i.yield[r][c]=rnd(30)==0?rnd(21)-10:0;i.flat[r][c]=rnd(30)==0?rnd(21)-10:0;}
    for(int c=0;c<4;++c){i.commerce[r][c]=rnd(30)==0?rnd(21)-10:0;i.percent[r][c]=rnd(30)==0?rnd(21)-10:0;}
   }
  }
  GC.cacheBonusAssociatedBuildings();
  Before a;After z;a.membershipChecks=z.membershipChecks=0;
  for(int b=0;b<B;++b){a.present[b]=t%7==0 ? false : t%2==0 || rnd(7)==0;a.disabled[b]=rnd(3)==0;a.religious[b]=rnd(3)==0;if(a.present[b])a.m_hasBuildings.push_back(b);for(int c=0;c<3;++c)a.work[b][c]=rnd(11)-5;}
  std::reverse(a.m_hasBuildings.begin(),a.m_hasBuildings.end());
  for(int c=0;c<20;++c)a.ledger[c]=0;
  for(int r=0;r<R;++r){a.available[r]=rnd(2)!=0;GC.bonuses[r].health=rnd(13)-6;GC.bonuses[r].happiness=rnd(13)-6;indexEntries+=GC.getBonusAssociatedBuildings(r).size();}
  for(int k=0;k<3;++k){player.enabled[k]=rnd(2)!=0;GC.traits[k].happy.clear();for(int r=0;r<R;++r)if(rnd(4)==0)GC.traits[k].happy.push_back(BonusModifier(r,rnd(13)-6));}
  static_cast<State&>(z)=a;
  for(int r=0;r<R;++r){
   const std::vector<int>& candidates=bonusEffectBuildings(r,z.m_hasBuildings);
   assert(candidates.size()<=z.m_hasBuildings.size());
   if(&candidates==&z.m_hasBuildings)++ownedPaths;else ++indexedPaths;
   assert(a.getBonusHealth(r)==z.getBonusHealth(r));assert(a.getBonusHappiness(r)==z.getBonusHappiness(r));assert(a.getBonusPower(r)==z.getBonusPower(r));comparisons+=3;
   for(int c=0;c<3;++c){assert(a.getBonusYieldRateModifier(c,r)==z.getBonusYieldRateModifier(c,r));++comparisons;}
   for(int c=0;c<4;++c){assert(a.getBonusCommerceRateModifier(c,r)==z.getBonusCommerceRateModifier(c,r));assert(a.getBonusCommercePercentChanges(c,r)==z.getBonusCommercePercentChanges(c,r));comparisons+=2;}
   int change=rnd(2)?1:-1;a.processBonus(r,change);z.processBonus(r,change);
   for(int c=0;c<20;++c){assert(a.ledger[c]==z.ledger[c]);++comparisons;}
   for(int b=0;b<B;++b)for(int c=0;c<3;++c){assert(a.work[b][c]==z.work[b][c]);++comparisons;}
  }
 }
 assert(indexedPaths>0 && ownedPaths>0);
 printf("Branches: indexed=%d owned=%d\n",indexedPaths,ownedPaths);
 printf("PASS: %d full-scan/indexed comparisons; 400 XML variants; signed effects, disabled/religion, absent buildings, traits, all yield/commerce channels and processBonus\n",comparisons);
}
'''
source = source.replace('INDEX', function(globals_source, 'void cvInternalGlobals::cacheBonusAssociatedBuildings()')+'\n'+function(current, 'const std::vector<BuildingTypes>& bonusEffectBuildings('))
# Expand the project's foreach macro to ordinary C++ iterators in the standalone harness.
# Preserve break/continue exactly (nested single-iteration macro emulations do not).
def adapt_foreach(text):
    index = [0]
    def expand(match):
        index[0] += 1
        name = 'entryIndex%d' % index[0]
        typ, var, values = match.groups()
        return 'for(size_t %s=0;%s<(%s).size();++%s) { %s %s=(%s)[%s];' % (name,name,values,name,typ,var,values,name)
    return re.sub(r'foreach_\((const .+?) (\w+), (.+)\)\s*\{', expand, text)
source = source.replace('DECLS', '\n'.join(declarations)).replace('BODIES', adapt_foreach('\n'.join(bodies)))
compile_and_run(source, 'bonus')
