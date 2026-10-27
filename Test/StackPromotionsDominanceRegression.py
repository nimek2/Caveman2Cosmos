"""Production dominance gate, nested scopes and actual pair-odds cache wrapper."""
import contextlib,io,runpy,re
import NativeRegression as native
from NativeRegression import ROOT,function,compile_and_run
held=[];original=native.compile_and_run
try:
 native.compile_and_run=lambda code,name:held.append(code)
 with contextlib.redirect_stdout(io.StringIO()):runpy.run_path(str(ROOT/'Test/StackPromotionsFastAidRegression.py'))
finally:native.compile_and_run=original
source=(ROOT/'Sources/StackPromotions.cpp').read_text()
cpp=held[0].split('int main(){setup();',1)[0]
cpp=cpp.replace('int id;CvSelectionGroup* group;', 'int hp,maxhp,predicted,powers,first,chance,combatCap;long long effective,firepower;bool immune;int id;CvSelectionGroup* group;')
cpp=cpp.replace('CvUnit():id(0)', 'CvUnit():hp(100),maxhp(100),predicted(-1),powers(0),first(0),chance(0),combatCap(100),effective(100),firepower(100),immune(false),id(0)')
cpp=cpp.replace('int getID()const',r'''int getHP()const{return hp;}int getMaxHP()const{return maxhp;}
 int AI_getPredictedHitPoints()const{return predicted;}int getCombatPowerShots()const{return powers;}
 int combatLimit(const CvUnit*)const{return combatCap;}int firstStrikes()const{return first;}
 int chanceFirstStrikes()const{return chance;}bool immuneToFirstStrikes()const{return immune;}
 int currCombatStr(const CvPlot*,const CvUnit*)const{return int(effective);}
 int currFirepower(const CvPlot*,const CvUnit*)const{return int(firepower);}
 int getID()const''')
header=(ROOT/'Sources/StackPromotions.h').read_text()
cpp+='unsigned long long dominanceQueries=0,dominanceChecks=0,dominanceSkipped=0;\n'
for text,sig in [(header,'class CombatEstimateScope'),(source,'CombatEstimateScope::CombatEstimateScope('),(source,'CombatEstimateScope::~CombatEstimateScope('),(source,'bool detailedForCombat('),(source,'bool dominantEstimate(')]:
 cpp+=function(text,sig)+(';'if sig.startswith('class ')else '')+'\n'
cpp+=r'''
int main(){setup();CvUnit a=unit(TYPE),d=a;a.id=1;d.id=2;d.team=1;d.at=&away;
 home.occupants.push_back(&a);away.occupants.push_back(&d);a.strength=1000;a.effective=a.firepower=1000;
 assert(!dominantEstimate(a,d,away)); // UI and normal combat stay exact.
 {EvaluationScope planning(false);
  assert(planningEvaluation&&!detailed());
  {EvaluationScope concrete(true);
   assert(dominantEstimate(a,d,away));
   {CombatEstimateScope estimate(true);assert(!detailed()&&!detailedForCombat(true));
    {EvaluationScope nested(true);assert(!detailed());}
    assert(!dominantEstimate(a,d,away));
   }
   assert(detailed()&&detailedForCombat(true));
   try{CombatEstimateScope estimate(true);throw 1;}catch(int){}assert(detailed());
   d.predicted=40;assert(!dominantEstimate(a,d,away));d.predicted=-1;
   a.predicted=100;assert(!dominantEstimate(a,d,away));a.predicted=-1;
   option=false;assert(!dominantEstimate(a,d,away));option=true;
   a.combatCap=99;assert(!dominantEstimate(a,d,away));a.combatCap=100;
   a.hp=74;assert(!dominantEstimate(a,d,away));a.hp=100;
   d.powers=1;assert(!dominantEstimate(a,d,away));d.powers=0;
   d.first=1;assert(!dominantEstimate(a,d,away));a.immune=true;assert(dominantEstimate(a,d,away));a.immune=false;d.first=0;
   d.effective=d.firepower=200;assert(!dominantEstimate(a,d,away));d.effective=d.firepower=100;
   a.effective=799;assert(!dominantEstimate(a,d,away));a.effective=800;assert(dominantEstimate(a,d,away));
   a.firepower=799;assert(!dominantEstimate(a,d,away));a.firepower=1000;
   a.cargo=true;assert(!dominantEstimate(a,d,away));a.cargo=false;
   a.dead=true;assert(!dominantEstimate(a,d,away));a.dead=false;
   d.domain=DOMAIN_AIR;assert(!dominantEstimate(a,d,away));d.domain=DOMAIN_LAND;
   home.occupants.push_back(&a);home.occupants.push_back(&a);home.occupants.push_back(&a);home.occupants.push_back(&a);++home.revision;
   assert(!dominantEstimate(a,d,away));home.occupants.resize(1);++home.revision;
   for(int i=1;i<10000;++i){a.strength=a.effective=a.firepower=i;d.strength=d.effective=d.firepower=100;
    assert(dominantEstimate(a,d,away)==(i>=800||i<=12));}
  }
  assert(!detailed());
 }
 assert(detailed()&&!planningEvaluation);unsigned exact=active.unitBuilds;
 {CombatEstimateScope estimate(true);assert(effects(a).count==0&&active.unitBuilds==exact);}
 puts("PASS 9999 ratio boundaries and context/health/terrain/firepower/first-strike/overcrowding/prediction/OFF/domain/death/cargo guards; nested exact getters cannot restore omitted Aid; scopes restore after exceptions.");
}
'''
unitid=re.search(r'CvUnit unit\(int type\).*?case (\d+):',cpp,re.S).group(1)
compile_and_run(cpp.replace('unit(TYPE)','unit('+unitid+')'),'stack_dominance_gate')
# Extract the real cache wrapper; the scoring body is a mode-observable fixture.
unit=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
body=function(unit,'int CvUnitAI::AI_attackOddsAtPlot(')
assert body.index('CombatEstimateScope')<body.index('resultsCache->find')
assert 'cacheKey.add(StackPromotions::detailed() ? 1 : 0)' in body
assert '!modifyPredictedResults' in body
fixture=r'''
#include <map>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define PATH_OPP_ELEMENT(x)
#define PATH_OPP_COUNT(x,y)
struct CvPlot {int getX()const{return 1;}int getY()const{return 2;}};
struct CvUnit {int getID()const{return 2;}};
namespace stdext {template<class K,class V>struct hash_map:std::map<K,V>{};}
struct CvChecksum {int key;CvChecksum():key(0){}void add(int x){key=key*31+x;}int get()const{return key;}};
namespace StackPromotions {
 bool mode=true,simplifiedCombat=false,dominant=false;
 struct EvaluationScope {bool old;EvaluationScope(bool m):old(mode){mode=m;}~EvaluationScope(){mode=old;}};
 struct CombatEstimateScope {bool old;CombatEstimateScope(bool s):old(simplifiedCombat){simplifiedCombat|=s;}~CombatEstimateScope(){simplifiedCombat=old;}};
 bool detailed(){return mode&&!simplifiedCombat;}
 bool dominantEstimate(const CvUnit&,const CvUnit&,const CvPlot&){return dominant;}
}
int eCachedAttackOddsPlayer=-1,calls=0;
struct CvUnitAI:CvUnit {
 bool m_bHasAttacked;int getOwner()const{return 1;}int getID()const{return 1;}
 int AI_attackOddsAtPlot(const CvPlot*,CvUnit*,bool);
 int AI_attackOddsAtPlotInternal(const CvPlot*,CvUnit*,bool){++calls;return StackPromotions::detailed()?95:99;}
};
'''+body+r'''
int main(){CvPlot p;CvUnitAI a;CvUnit d;
 for(int i=0;i<3000;++i){eCachedAttackOddsPlayer=-1;calls=0;
  StackPromotions::dominant=true;assert(a.AI_attackOddsAtPlot(&p,&d,false)==99&&calls==1);
  assert(a.AI_attackOddsAtPlot(&p,&d,false)==99&&calls==1);
  assert(a.AI_attackOddsAtPlot(&p,&d,true)==95&&calls==2);
  StackPromotions::dominant=false;assert(a.AI_attackOddsAtPlot(&p,&d,false)==95&&calls==3);
  assert(a.AI_attackOddsAtPlot(&p,&d,false)==95&&calls==3);
  StackPromotions::dominant=true;assert(a.AI_attackOddsAtPlot(&p,&d,false)==99&&calls==3);
  assert(a.AI_attackOddsAtPlot(&p,NULL,false)==100&&calls==3);
 }
 puts("PASS 21000 actual pair-odds wrapper calls: separate cached exact/approximate results, prediction always exact, no defender = 100.");
}
'''
compile_and_run(fixture,'stack_dominance_odds_cache')
