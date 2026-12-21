"""VC71 differential tests of the actual five valuation loops and XML cache."""
from pathlib import Path
import re
import subprocess
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
valuation = function(source, 'int CvPlayerAI::AI_promotionValue(')
loops = []
for flag in ['BUILD', 'TERRAIN', 'FEATURE', 'FLANKING', 'UNIT_COMBAT']:
    signature = re.search(r'for \(int iI = 0; \(effectMask & PromotionValueEffectCache::'+flag+r'\) && iI < [^\n]+', valuation)[0]
    loops.append(function(valuation, signature))

# Compare with the pre-port performance implementation, not a separately
# reimplemented scoring formula. No dynamic game result is cached.
parent = subprocess.check_output(['git', 'show', '6041e5b72ed898d534934170c799aeabf70ed327:Sources/CvPlayerAI.cpp'], cwd=ROOT).decode('latin1')
parent = function(parent, 'int CvPlayerAI::AI_promotionValue(')
old_loops = []
for loop in loops:
    old = re.sub(r'\(effectMask & PromotionValueEffectCache::\w+\) && ', '', loop)
    assert old in parent
    old_loops.append(old)
assert valuation.count('effectMask & PromotionValueEffectCache::') == 6
assert '(void)pUnit->unitCombatModifier((UnitCombatTypes)0);' in valuation
infos = (ROOT/'Sources/CvInfos.cpp').read_text(encoding='latin1')
for signature in ['bool CvPromotionInfo::read(', 'void CvPromotionInfo::copyNonDefaults(']:
    assert 'm_aiValueEffects.invalidate();' in function(infos, signature)

methods = sorted(set(re.findall(r'(?:kPromotion|kUnit|pUnit|pPlot)(?:\.|->)(\w+)\(', '\n'.join(loops))))
methods.remove('area')
enums = sorted(set(re.findall(r'\bUNITAI_\w+', '\n'.join(loops))))
extra = ['getNumBuildInfos', 'getNumTerrainInfos', 'getNumFeatureInfos', 'getNumUnitCombatInfos',
         'getNumRevealedTerrainTiles', 'getNumRevealedFeatureTiles', 'getNumRevealedTiles', 'getHealthPercent']
getters = ''
for i, name in enumerate(methods+extra):
    if name.startswith('getNum') and name.endswith('Infos'):
        value = 'count'
    elif name == 'getIgnoreTerrainDamage':
        value = '(mask & 2) && (seed & 1) ? count-1 : -1'
    elif name.startswith('getNumRevealed'):
        value = '1 + (seed % 23)'
    else:
        family = 0
        if name == 'getBuildWorkRateModifierChangeType': family = 1
        elif name in ['getTerrainAttackPercent','getTerrainDefensePercent','getTerrainWorkPercent','getTerrainDoubleMove','getWithdrawOnTerrainTypeChange']: family = 2
        elif name in ['getFeatureAttackPercent','getFeatureDefensePercent','getFeatureWorkPercent','getFeatureDoubleMove','getWithdrawOnFeatureTypeChange']: family = 4
        elif name == 'getFlankingStrengthbyUnitCombatTypeChange': family = 8
        elif name == 'getUnitCombatModifierPercent': family = 16
        value = ('(kind == 1 && !(mask & %d)) ? 0 : '%family if family else '') + 'value(%d, a)'%i
    getters += '''int %s(int a=0, int b=0) const { ++reads; %s return %s; }\n'''%(name, 'if(commander<0)commander=int(seed%97);' if name=='unitCombatModifier' else '', value)

declarations = '''int iValue=0, iTemp=0, iPass=0, iTempValue=0;
const int iMoves=2; const bool bNoDefensiveBonus=(seed & 4)!=0;
const bool bTerrainDamage=(seed & 8)!=0;
'''
def wrapper(name, blocks, optimized):
    result = declarations
    if optimized:
        result += 'const unsigned int effectMask=cache.get(kPromotion,count,count,count,count);\n'
    for i, block in enumerate(blocks):
        result += '{\n'+('iPass=0; iTempValue=0;\n' if i in [0,1,2] else '')
        if i==4 and optimized:
            result += 'if(pUnit && !(effectMask & PromotionValueEffectCache::UNIT_COMBAT) && count>0) (void)pUnit->unitCombatModifier((UnitCombatTypes)0);\n'
        result += block+'\n'
        if i == 0: result += 'if(iPass>0) iTempValue/=iPass; iValue+=iTempValue;\n'
        if i in [1,2]: result += 'if(iPass>0) iValue+=iTempValue/iPass;\n'
        result += '}\n'
    return '''int %s(const Obj& kPromotion,const Obj& kUnit,const Obj* pUnit,const Obj* pPlot,int eUnitAI,unsigned seed,PromotionValueEffectCache& cache) { %s return iValue; }\n'''%(name,result)

native = r'''
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include "PromotionValueEffects.h"
typedef int TerrainTypes; typedef int FeatureTypes; typedef int UnitCombatTypes;
int count=0; unsigned long reads=0;
int getTeam(){return 0;}
ENUMS
struct Obj {
 unsigned seed; int kind, mask; mutable int commander;
 Obj(unsigned s=0,int k=0,int m=0):seed(s),kind(k),mask(m),commander(-1){}
 int value(int salt,int arg)const { unsigned n=seed*1664525U+unsigned(salt)*1013904223U+unsigned(arg)*69069U; return n%7 ? 0 : int(n%41)-20; }
 const Obj* area()const{return this;}
 const Obj& getTerrainInfo(int)const{return *this;}
 GETTERS
}; Obj GC;
FUNCTIONS
void require(bool b){if(!b){puts("FAIL");exit(1);}}
int main(){
 unsigned state=761463175U; unsigned long cases=0, hits=0;
 for(int mask=0;mask<32;++mask)for(int trial=0;trial<4000;++trial){
  state=state*1664525U+1013904223U; count=(state>>20)%37;
  const unsigned seed=state; Obj promo(seed,1,mask),unit(seed+3,2),live(seed+7,3),plot(seed+11,4);
  const Obj* pUnit=(trial & 1)?&live:NULL;const Obj* pPlot=(trial & 2)?&plot:NULL;
  const int role=trial%ROLE_COUNT;PromotionValueEffectCache cache;
  const int before=reference(promo,unit,pUnit,pPlot,role,seed,cache);
  const int chosenCommander=live.commander;live.commander=-1;
  const int after=optimized(promo,unit,pUnit,pPlot,role,seed,cache);require(before==after);require(chosenCommander==live.commander);++cases;
  const unsigned long n=reads;const unsigned m=cache.get(promo,count,count,count,count);
  require(reads==n);++hits;
  promo.mask=31-mask;cache.invalidate();
  require(reference(promo,unit,pUnit,pPlot,role,seed,cache)==optimized(promo,unit,pUnit,pPlot,role,seed,cache));++cases;
  if(!count)require(cache.get(promo,0,0,0,0)==0);
 }
 printf("PASS actual valuation loop parity: %lu cases; %lu cache hits with zero XML getter reads; invalidation and all 32 effect combinations\n",cases,hits);
 return 0;
}
'''
native = native.replace('ENUMS', 'enum {'+','.join(enums)+',ROLE_COUNT};')
native = native.replace('GETTERS', getters).replace('FUNCTIONS', wrapper('reference',old_loops,False)+wrapper('optimized',loops,True))
compile_and_run(native, 'PromotionValueEffectsRegression')

trace = (ROOT/'Sources/CvSelectionGroup.cpp').read_text(encoding='latin1')
assert trace.count('C2C_MISSION_TRACE(') == 18
assert 'OutputDebugString(' not in trace
for name, define, expected in [('Release','',0), ('Diagnostic','#define C2C_MISSION_DIAGNOSTICS\n',1), ('Debug','#define _DEBUG\n',1)]:
    compile_and_run('''#include <cstdlib>
#include <cstdio>
int descriptions=0,outputs=0;
const char* formatDescription(){++descriptions;return "mission";}
void OutputDebugString(const char*){++outputs;}
DEFINE
#include "MissionDiagnostics.h"
int main(){C2C_MISSION_TRACE(formatDescription());if(descriptions!=EXPECTED || outputs!=EXPECTED)return 1; puts("PASS trace FLAG");return 0;}
'''.replace('DEFINE',define).replace('EXPECTED',str(expected)).replace('FLAG',name), 'MissionTrace'+name)
print('PASS Release does not evaluate descriptions or output; Debug/diagnostic preserve the trace.')
