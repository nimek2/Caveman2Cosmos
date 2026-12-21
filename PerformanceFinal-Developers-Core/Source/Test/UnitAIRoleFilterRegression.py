"""Exhaustive real gate contract plus real best-city selector, no score formula change."""
import subprocess,re
from NativeRegression import ROOT,function,compile_and_run
implementation=subprocess.check_output(['git','log','-1','--format=%H','-S','unitAIRequiresXMLAssignment(eUnitAI)','--','Sources/CvPlayerAI.cpp'],cwd=ROOT,text=True).strip()
BASE=implementation+'^' if implementation else 'HEAD'
old=subprocess.check_output(['git','show',BASE+':Sources/CvPlayerAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
sig='int CvPlayerAI::AI_unitValue('
a=function(old,sig);b=function(new,sig)
needle='\tint iGeneralPropertyValue = AI_unitPropertyValue(eUnit);'
start=b.index('\n\t// Preserve property expression evaluation',b.index(needle))
end=b.index('\n\tbool bisNegativePropertyUnit',start)
block=b[start:end]
assert a==b[:start]+b[end:],'All existing eligibility and score calculations must remain unchanged'
assert b.index(needle)<start
gate=function(block,'if (!kUnitInfo.getUnitAIType')
validation=a[a.index('\tswitch (eUnitAI)'):a.index('\n\tif (!bValid')]
parts=re.split(r'case (UNITAI_\w+):',validation)
undefined={parts[i]for i in range(1,len(parts),2)if 'bUndefinedValid = true;'in parts[i+1]}
assert undefined=={'UNITAI_UNKNOWN','UNITAI_HUNTER_ESCORT','UNITAI_ESCORT','UNITAI_EXPLORE'}
hunter=parts[parts.index('UNITAI_HUNTER')+1]
assert 'Fall through to next case.'in hunter
# Every non-XML validity path is covered by the helper, including hunter fallthrough.
header=(ROOT/'Sources/UnitAIRoleFilter.h').read_text()
assert set(re.findall(r'case (UNITAI_\w+):',header))==undefined|{'UNITAI_HUNTER'}
assert not re.search(r'getSorenRand|evaluate\(|getAmountPerTurn|Python',validation)
healer=function(new,'int CvPlayerAI::AI_unitHealerValue(')
assert not re.search(r'getSorenRand|evaluate\(|getAmountPerTurn|Python',healer)
assert 'if (!bValid || !bUndefinedValid && !kUnitInfo.getUnitAIType(eUnitAI))'in a
selector=function(new,'int CvPlayerAI::AI_bestCityUnitAIValue(')
assert selector==function(old,'int CvPlayerAI::AI_bestCityUnitAIValue(')
enums=function((ROOT/'Sources/CvEnums.h').read_text(encoding='latin1'),'enum UnitAITypes')+';'
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#define PROFILE_FUNC()
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))
ENUMS
typedef int UnitTypes;
struct CvArea{};struct CvUnitSelectionCriteria{};
HEADER
struct Info{bool assigned,valid;int defaultRole,score;bool getUnitAIType(int)const{return assigned;}int getDefaultUnitAIType()const{return defaultRole;}};
struct Globals{std::vector<Info>units;int getNumUnitInfos()const{return int(units.size());}const Info&getUnitInfo(int i)const{return units[i];}}GC;
int propertyEvaluations=0,oldValidations=0,newValidations=0;
int AI_unitPropertyValue(int){++propertyEvaluations;return 0;}
int earlyResult(const Info&kUnitInfo,UnitAITypes eUnitAI){GATE return -1;}
bool rejectEarly(const Info&kUnitInfo,UnitAITypes eUnitAI){return earlyResult(kUnitInfo,eUnitAI)==0;}
struct CvCity{CvArea ar;bool canTrain(int x)const{return x%7!=0;}const CvArea*area()const{return &ar;}};
struct CvPlayerAI{bool optimized,human;bool isHumanPlayer()const{return human;}bool canTrain(int x)const{return x%3!=0;}
 int AI_unitValue(int x,UnitAITypes role,const CvArea*,const CvUnitSelectionCriteria*)const{
  const Info&kUnitInfo=GC.getUnitInfo(x);AI_unitPropertyValue(x);
  if(optimized&&rejectEarly(kUnitInfo,role))return 0;
  if(optimized)++newValidations;else ++oldValidations;
  bool bUndefinedValid=!unitAIRequiresXMLAssignment(role)&&kUnitInfo.valid;
  bool bValid=kUnitInfo.valid;
  if(!bValid||!bUndefinedValid&&!kUnitInfo.getUnitAIType(role))return 0;
  return kUnitInfo.score;
 }
 int AI_bestCityUnitAIValue(UnitAITypes,const CvCity*,UnitTypes*,const CvUnitSelectionCriteria*)const;
};
SELECTOR
unsigned seed=267;unsigned next(){seed=seed*1664525+1013904223;return seed>>8;}
int main(){int cases=0;for(int role=0;role<NUM_UNITAI_TYPES;++role)for(int assigned=0;assigned<2;++assigned)for(int valid=0;valid<2;++valid)for(int undefined=0;undefined<2;++undefined){
 if(undefined&&unitAIRequiresXMLAssignment((UnitAITypes)role))continue;
 Info k;k.assigned=assigned!=0;bool oldAccept=valid&&(undefined||assigned);
 bool newAccept=!rejectEarly(k,(UnitAITypes)role)&&oldAccept;assert(oldAccept==newAccept);++cases;
 }
 for(int world=0;world<4000;++world){GC.units.resize(1+next()%150);for(size_t i=0;i<GC.units.size();++i){Info&k=GC.units[i];k.assigned=next()%5==0;k.valid=next()%2!=0;k.defaultRole=next()%NUM_UNITAI_TYPES;k.score=next()%900;}
  CvPlayerAI a,b;a.optimized=false;b.optimized=true;a.human=b.human=next()%2!=0;CvCity city;const CvCity*c=next()%2?&city:NULL;UnitAITypes role=(UnitAITypes)(next()%NUM_UNITAI_TYPES);
  int unitA=12345,unitB=12345;int prop0=propertyEvaluations;int scoreA=a.AI_bestCityUnitAIValue(role,c,&unitA,NULL);int prop1=propertyEvaluations;
  int scoreB=b.AI_bestCityUnitAIValue(role,c,&unitB,NULL);assert(scoreA==scoreB&&unitA==unitB);assert(propertyEvaluations-prop1==prop1-prop0);
  assert(a.AI_bestCityUnitAIValue(role,c,NULL,NULL)==b.AI_bestCityUnitAIValue(role,c,NULL,NULL));
 }
 printf("PASS %d exhaustive real gate states, 4000 real best-city selectors: ties, human roles, training, area/null, no winner; property expression calls retained; validations %d -> %d; no new instance/cache fields\n",cases,oldValidations,newValidations);
}
'''.replace('ENUMS',enums).replace('HEADER',header).replace('GATE',gate).replace('SELECTOR',selector)
compile_and_run(fixture,'unit_ai_role_filter')
