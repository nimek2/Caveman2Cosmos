"""Compile production variant scopes, warm-cache peek and threshold gate."""
from pathlib import Path
import sys,runpy,contextlib,io
P=Path(__file__).resolve().parent
R=P.parent
sys.path.insert(0,str(R/'Tools'))
import NativeRegression as native
from PrepareFastAidVariants import sources,function
held=[];original=native.compile_and_run
# Capture the frozen old fixture rather than reintroducing the obsolete gate
# into current production merely to rerun the historical experiment.
import subprocess
from unittest.mock import patch
REF='3b46e99c54a3d747622701119c944cade441b805'
read_text=Path.read_text
run_path=runpy.run_path
def historical_read(path,*args,**kwargs):
 try:rel=path.relative_to(R).as_posix()
 except ValueError:return read_text(path,*args,**kwargs)
 if rel.startswith('Sources/'):
  return subprocess.check_output(['git','show',REF+':'+rel],cwd=R).decode('latin1')
 return read_text(path,*args,**kwargs)
def historical_run(path,*args,**kwargs):
 rel=Path(path).relative_to(R).as_posix()
 if rel.startswith('Test/StackPromotions'):
  env={'__file__':str(path),'__name__':'__historical__'}
  exec(compile(subprocess.check_output(['git','show',REF+':'+rel],cwd=R),str(path),'exec'),env)
  return env
 return run_path(path,*args,**kwargs)
try:
 native.compile_and_run=lambda code,name:held.append(code)
 with patch.object(Path,'read_text',historical_read),patch.object(runpy,'run_path',historical_run),contextlib.redirect_stdout(io.StringIO()):
  historical_run(native.ROOT/'Test/StackPromotionsDominanceRegression.py')
finally:native.compile_and_run=original
variant={n:b.decode('latin1')for n,b in sources().items()}
s=variant['Sources/StackPromotions.cpp']
cpp=held[0].split('int main(){setup();',1)[0]
for signature in ['bool detailed()','bool detailedForCombat(','bool dominantEstimate(']:
 cpp=cpp.replace(function(cpp,signature),function(s,signature),1)
cpp='#include <climits>\n#include <cstring>\nconst int MAX_INT=INT_MAX;int mechanicsDepth=0,testExperimentMode=1,forbiddenFullStrengthCalls=0;unsigned long long strengthPeekHits=0,strengthPeekMisses=0;int experimentMode(){return testExperimentMode;}\n'+cpp
cpp=cpp.replace('int hp,maxhp,predicted,', 'int roundAdj;int hp,maxhp,predicted,')
cpp=cpp.replace('CvUnit():hp(100)', 'CvUnit():roundAdj(0),hp(100)')
cpp=cpp.replace('int getHP()const', 'bool cachedUnaidedCurrCombatStr(int&)const;int currentStrAdjperRndTotal()const{return roundAdj;}int getHP()const',1)
cpp=cpp.replace('int currCombatStr(const CvPlot*,const CvUnit*)const{return int(effective);}', 'int currCombatStr(const CvPlot*,const CvUnit*)const{++forbiddenFullStrengthCalls;return int(effective);}')
cpp=cpp.replace('int currFirepower(const CvPlot*,const CvUnit*)const{return int(firepower);}', 'int currFirepower(const CvPlot*,const CvUnit*)const{++forbiddenFullStrengthCalls;return int(firepower);}')
cpp=cpp.replace('struct Globals {','const int GAMEOPTION_COMBAT_SIZE_MATTERS=1;struct Game{int turn;bool sm;Game():turn(3),sm(false){}int getGameTurn()const{return turn;}bool isOption(int)const{return sm;}};\nstruct Globals {Game game;const Game&getGame()const{return game;}',1)
cpp=cpp.replace('bool dominantEstimate(', 'long long initialStrength(const CvUnit&);\nbool dominantEstimate(',1)
cpp+='\n#define COMBATSTR_CACHE_SIZE 100\nCombatStrCacheEntry CombatStrCache[COMBATSTR_CACHE_SIZE];int CombatStrCacheInitializedTurn=3;\n'
cpp+=function(variant['Sources/CvUnit.cpp'],'bool CvUnit::cachedUnaidedCurrCombatStr(')+'\n'
for text,signature in [(variant['Sources/StackPromotions.h'],'class MechanicsScope'),(s,'MechanicsScope::MechanicsScope('),(s,'MechanicsScope::~MechanicsScope('),(s,'long long initialStrength(')]:
 cpp+=function(text,signature)+(';'if signature.startswith('class ')else '')+'\n'
cpp+=r'''
int main(){setup();memset(CombatStrCache,0,sizeof(CombatStrCache));
 CvUnit a=unit(TYPE),d=a;a.id=1;d.id=2;d.team=1;d.at=&away;
 home.occupants.push_back(&a);away.occupants.push_back(&d);
 int result=-1;assert(!a.cachedUnaidedCurrCombatStr(result)&&result==-1);
 CombatStrCacheEntry&entry=CombatStrCache[7];entry.iLRUIndex=10;entry.iResult=20000;entry.pForUnit=&a;
 assert(a.cachedUnaidedCurrCombatStr(result)&&result==20000&&entry.iLRUIndex==10);
 a.hp=50;assert(a.cachedUnaidedCurrCombatStr(result)&&result==10000);
 a.roundAdj=20;assert(a.cachedUnaidedCurrCombatStr(result)&&result==12000);a.hp=100;a.roundAdj=0;
 entry.exactAid=true;assert(!a.cachedUnaidedCurrCombatStr(result));entry.exactAid=false;
 entry.pPlot=&home;assert(!a.cachedUnaidedCurrCombatStr(result));entry.pPlot=NULL;
 entry.pAttackedPlot=&away;assert(!a.cachedUnaidedCurrCombatStr(result));entry.pAttackedPlot=NULL;
 entry.pAttacker=&d;assert(!a.cachedUnaidedCurrCombatStr(result));entry.pAttacker=NULL;
 entry.pForUnit=&d;assert(!a.cachedUnaidedCurrCombatStr(result));entry.pForUnit=&a;
 ++GC.game.turn;assert(!a.cachedUnaidedCurrCombatStr(result)&&entry.pForUnit==&a);--GC.game.turn;
 GC.game.sm=true;assert(a.cachedUnaidedCurrCombatStr(result)&&result==200);GC.game.sm=false;
 // A warm unaided entry wins over base strength. No exact-strength or Aid build.
 {EvaluationScope planning(false);EvaluationScope pair(true);
  assert(dominantEstimate(a,d,away));assert(strengthPeekHits>0&&strengthPeekMisses>0);
  entry.pForUnit=NULL;
  for(int i=1;i<=10000;++i){a.strength=i;d.strength=100;
   assert(dominantEstimate(a,d,away)==(i>=200||i<=50));}
  assert(forbiddenFullStrengthCalls==0&&active.poolBuilds==0&&active.unitBuilds==0);
  a.strength=200;d.predicted=100;assert(!dominantEstimate(a,d,away));d.predicted=-1;
  a.predicted=100;assert(!dominantEstimate(a,d,away));a.predicted=-1;
  a.combatCap=99;assert(!dominantEstimate(a,d,away));a.combatCap=100;
  option=false;assert(!dominantEstimate(a,d,away));option=true;
  {MechanicsScope mechanics;assert(!dominantEstimate(a,d,away)&&detailed());}
 }
 // Mode2 prevents nested attack/defender scopes from rebuilding exact Aid.
 testExperimentMode=2;
 active.profiles.push_back(ruleProfiles[23]);
 CvUnit donor=a;donor.id=3;home.occupants.push_back(&donor);++home.revision;
 assert(effects(a).count>0);unsigned builds=active.unitBuilds,pools=active.poolBuilds;
 {EvaluationScope planning(false);
  for(int i=0;i<100000;++i){EvaluationScope attack(true);
   assert(!detailed()&&!detailedForCombat(true));assert(effects(a).count==0);
  }
  assert(active.unitBuilds==builds&&active.poolBuilds==pools);
  {MechanicsScope combat;assert(detailed()&&detailedForCombat(true));assert(effects(a).count>0);
   {EvaluationScope nested(false);assert(detailed());}
  }
  assert(!detailed());
  try{MechanicsScope ui;throw 2;}catch(int){}assert(mechanicsDepth==0&&!detailed());
 }
 assert(detailed()&&detailedForCombat(true)&&mechanicsDepth==0);
 // Existing mode0 retains the previous context rules.
 testExperimentMode=0;{EvaluationScope planning(false);EvaluationScope pair(true);assert(detailed());}
 puts("PASS actual cache peek: warm/empty/turn/exact-mode/context/HP/round/Size Matters and no mutation; 10000 twofold boundaries with zero full strength/pool/effect builds; 100000 always-fast nested attack estimates; exact mechanics/UI and exception restoration.");
}
'''
import re,os
unitid=re.search(r'CvUnit unit\(int type\).*?case (\d+):',cpp,re.S).group(1)
cpp=cpp.replace('unit(TYPE)','unit('+unitid+')')
native.compile_and_run(cpp,'stack_variants')
# Production roots and all cache-mode tags must be present in the DLL overlay.
for name,sigs in {
 'Sources/CvUnit.cpp':['void CvUnit::attack(','void CvUnit::resolveCombat(','void CvUnit::updateCombat(', 'void CvUnit::resolveAirCombat(','void CvUnit::updateAirCombat(','void CvUnit::doHeal(','bool CvUnit::airStrike(','bool CvUnit::rangeStrike(','bool CvUnit::interceptTest('],
 'Sources/CvSelectionGroup.cpp':['bool CvSelectionGroup::groupAttack('],
 'Sources/CvDLLWidgetData.cpp':['void CvDLLWidgetData::parseHelp(']}.items():
 for sig in sigs:assert function(variant[name],sig).split('{',1)[1].lstrip().startswith('StackPromotions::MechanicsScope exactMechanics;')
assert 'MechanicsScope' not in function(variant['Sources/CvUnit.cpp'],'void CvUnit::getDefenderCombatValues(')
group=function(variant['Sources/CvSelectionGroupAI.cpp'],'int CvSelectionGroupAI::AI_attackOdds(')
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
print('PASS mechanical/UI exact roots and group-cache mode separation; production branches unchanged')
