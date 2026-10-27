"""Permanent Always Fast: nested planning, exact mechanical roots and cache modes."""
import contextlib,io,runpy
import NativeRegression as native
from NativeRegression import ROOT,function
held=[];original=native.compile_and_run
try:
 native.compile_and_run=lambda code,name:held.append(code)
 with contextlib.redirect_stdout(io.StringIO()):runpy.run_path(str(ROOT/'Test/StackPromotionsFastAidRegression.py'))
finally:native.compile_and_run=original
source=(ROOT/'Sources/StackPromotions.cpp').read_text()
cpp=held[0].split('int main(){setup();',1)[0]
cpp+=function(source,'bool detailedForCombat(')+'\n'
cpp+=r'''
int main(){setup();
 assert(detailed()&&detailedForCombat(true));
 unsigned builds=active.unitBuilds,pools=active.poolBuilds;
 {EvaluationScope planning(false);
  for(int i=0;i<100000;++i){EvaluationScope pair(true);
   assert(!detailed()&&!detailedForCombat(true));
  }
  assert(active.unitBuilds==builds&&active.poolBuilds==pools);
  {MechanicsScope mechanics;assert(detailed()&&detailedForCombat(true));
   {EvaluationScope nested(false);assert(detailed());}
  }
  assert(!detailed());
  try{MechanicsScope ui;throw 2;}catch(int){}assert(mechanicsDepth==0&&!detailed());
 }
 assert(detailed()&&!planningEvaluation&&mechanicsDepth==0);
 puts("PASS 100000 permanent nested planning scopes: no Aid rebuilds; exact mechanics/UI and exception restoration.");
}
'''
native.compile_and_run(cpp,'stack_always_fast')
for name,sigs in {
 'CvUnit.cpp':['void CvUnit::attack(','void CvUnit::resolveCombat(','void CvUnit::updateCombat(', 'void CvUnit::resolveAirCombat(','void CvUnit::updateAirCombat(','void CvUnit::doHeal(','bool CvUnit::airStrike(','bool CvUnit::rangeStrike(','bool CvUnit::interceptTest('],
 'CvSelectionGroup.cpp':['bool CvSelectionGroup::groupAttack('],
 'CvDLLWidgetData.cpp':['void CvDLLWidgetData::parseHelp(']}.items():
 for sig in sigs:assert function((ROOT/'Sources'/name).read_text(encoding='latin1'),sig).split('{',1)[1].lstrip().startswith('StackPromotions::MechanicsScope exactMechanics;')
unit=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
assert 'dominantEstimate' not in source+unit
assert 'C2C_FAST_AID_EXPERIMENT' not in source
assert 'MechanicsScope' not in function((ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1'),'void CvUnit::getDefenderCombatValues(')
group=function((ROOT/'Sources/CvSelectionGroupAI.cpp').read_text(encoding='latin1'),'int CvSelectionGroupAI::AI_attackOdds(')
assert 'g_attackOddsCacheExactAid != StackPromotions::detailed()' in group
assert 'g_attackOddsCacheExactAid = StackPromotions::detailed();' in group
boundary=group.rfind('\n\t{',0,group.index('PROFILE("CvSelectionGroupAI::AI_attackOdds.CacheMiss")'))
prefix=group[:boundary]
cache_fixture=r'''
#include <map>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define PATH_OPP_ELEMENT(x)
#define PATH_OPP_COUNT(x,y)
namespace StackPromotions {bool mode=true;bool detailed(){return mode;}struct EvaluationScope{EvaluationScope(bool){}};}
struct CvPlot {};
struct CvSelectionGroupAI {int AI_attackOdds(const CvPlot*,bool,bool,bool*,int)const;};
int calculations=0;
'''+prefix+r'''
 ++calculations;
 iResult=StackPromotions::detailed()?80:95;
 (*g_attackOddsCache)[pPlot]=iResult|ODDS_CACHE_WIN_BIT;
 if(bWin)*bWin=true;
 return iResult;
}
int main(){CvSelectionGroupAI group;CvPlot plot;bool win=false;
 for(int i=0;i<2000;++i){
  StackPromotions::mode=false;assert(group.AI_attackOdds(&plot,true,false,&win,50)==95&&win);
  int n=calculations;assert(group.AI_attackOdds(&plot,true,false,&win,50)==95&&calculations==n);
  StackPromotions::mode=true;assert(group.AI_attackOdds(&plot,true,false,&win,50)==80&&calculations==n+1);
  assert(group.AI_attackOdds(&plot,true,false,&win,50)==80&&calculations==n+1);
 }
 puts("PASS 8000 actual group odds-cache calls: warm results reused; AI/mechanical mode transitions invalidate rather than share approximate results.");
}
'''
native.compile_and_run(cache_fixture,'stack_variants_group_cache')
