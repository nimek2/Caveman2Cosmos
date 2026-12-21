"""Actual XML-default builder and actual lazy damage expression; immutable selector audit."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','75a8c6948:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
sig='bool CvUnitAI::AI_selectStatus('
a=function(old,sig);b=function(new,sig)
b=b.replace('const int iRange = visibilityRange(plot()) + baseMoves();', 'int iRange = visibilityRange(plot()) + getMoves();').replace('const int iRange = pUnit->visibilityRange(plot()) + pUnit->baseMoves();', 'int iRange = pUnit->visibilityRange(plot()) + pUnit->getMoves();') # Separate range-unit contract.
b=b.replace('iTemp *= pUnit->getDamage();', 'iTemp *= getDamage();').replace('!(bStack ? isHasPromotion(eBestStatus) : pUnit->isHasPromotion(eBestStatus))', '!isHasPromotion(eBestStatus)') # Separate actor contract.
b=b.replace('const __int64 iCompare = (__int64)iBestValue + iWorstValue; // Negative scores are costs, not extra benefits.', 'const int iCompare = iBestValue - iWorstValue;') # Separate cancellation contract.
# The separately tested per-selection danger reuse is orthogonal to series 1.
b=b.replace('\tint iCombatDanger = -1; // This evaluation is read-only until the final activation.\n','')
b=b.replace('if (iCombatDanger < 0) iCombatDanger = GET_PLAYER(getOwner()).AI_getPlotDanger(plot(), iRange) > 0 ? 1 : 0;\n'+'\t'*6+'if (iCombatDanger > 0)', 'if (GET_PLAYER(getOwner()).AI_getPlotDanger(plot(), iRange) > 0)')
start=a.index('\t\tPromotionTypes eRemoveStatus = NO_PROMOTION;');end=a.index('\n\t\tif (kPromotion.getLinePriority()',start)
loop=a[start:end]
expected=a[:start]+'\t\tconst PromotionTypes eRemoveStatus = GC.getStatusDefaultPromotion(iI);\n'+a[end:]
expected=expected.replace('\tconst int iNumStatusPromotions = GC.getNumStatusPromotions();','\tconst int iNumStatusPromotions = GC.getNumStatusPromotions();\n\tint iWorstDamagePercent = -1;',1)
start=b.index('\t\t\t\t\tif (iTemp != 0)',b.index('//selfheal'));end=b.index('\n\t\t\t\t\tiTemp /= 10;',start)
lazy=b[start:end]
expected=expected.replace('\t\t\t\t\tiTemp *= getGroup()->getWorstDamagePercent();',lazy)
assert expected==b,'No change to legality/scoring/activation/tie order allowed'
g=(ROOT/'Sources/CvGlobals.cpp').read_text(encoding='latin1')
assert g.index('cacheStatusPromotionDefaults(*this, m_aiStatusDefaultPromotions)')>g.index('m_aiStatusPromotions.clear()')
header=(ROOT/'Sources/StatusPromotionDefaults.h').read_text()
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <ctime>
typedef int PromotionTypes;const int NO_PROMOTION=-1;
long reads=0,scans=0;
struct CvPromotionInfo {int line,priority;int getPromotionLine()const{return line;}int getLinePriority()const{return priority;}};
struct Globals {std::vector<CvPromotionInfo> info;std::vector<int> statuses;
 int getNumStatusPromotions()const{return (int)statuses.size();}int getStatusPromotion(int i)const{return statuses[i];}
 const CvPromotionInfo& getPromotionInfo(int i)const{++reads;return info[i];}};
HEADER
int oldDefault(const Globals& g,int i){int line=g.getPromotionInfo(g.getStatusPromotion(i)).getPromotionLine();for(int j=0;j<g.getNumStatusPromotions();++j){int p=g.getStatusPromotion(j);if(g.getPromotionInfo(p).getPromotionLine()==line&&g.getPromotionInfo(p).getLinePriority()==1)return p;}return -1;}
struct Group {int damage;int getWorstDamagePercent(){++scans;return damage;}} group;
Group* getGroup(){return &group;}
unsigned state=317;unsigned next(){state=state*1664525+1013904223;return state>>8;}
int main(){Globals g;std::vector<int> defaults;long comparisons=0,oldScans=0,newScans=0;
 for(int reload=0;reload<4000;++reload){g.info.clear();g.statuses.clear();int n=next()%90;for(int i=0;i<n;++i){CvPromotionInfo p={int(next()%13)-1,int(next()%5)};g.info.push_back(p);if(next()%5)g.statuses.push_back(i);}
 cacheStatusPromotionDefaults(g,defaults);assert(defaults.size()==g.statuses.size());for(int i=0;i<g.getNumStatusPromotions();++i){assert(oldDefault(g,i)==defaults[i]);++comparisons;}
 for(int invocation=0;invocation<25;++invocation){group.damage=next()%101;int iWorstDamagePercent=-1;for(int i=0;i<n;++i){int value=next()%5?0:int(next()%100)-50;scans=0;int expected=value*getGroup()->getWorstDamagePercent()/10;oldScans+=scans;int iTemp=value;scans=0;
 LAZY
 iTemp/=10;newScans+=scans;assert(iTemp==expected);}}
 }
 assert(newScans<oldScans);printf("PASS %ld XML defaults, 4000 rebuilds (missing/duplicate/defaultless/NO_LINE); unchanged full selector except audited replacements; damage scans %ld -> %ld\n",comparisons,oldScans,newScans);
}
'''.replace('HEADER',header.replace('#pragma once','')).replace('LAZY',lazy)
compile_and_run(fixture,'status_selection')
