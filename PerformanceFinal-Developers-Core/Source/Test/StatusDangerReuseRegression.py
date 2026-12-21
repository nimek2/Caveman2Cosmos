"""Reuse only an invariant danger answer during one read-only status selection."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
a=function(subprocess.check_output(['git','show','0364fef0d:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1'),'bool CvUnitAI::AI_selectStatus(')
b=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_selectStatus(')
b=b.replace('const int iRange = visibilityRange(plot()) + baseMoves();', 'int iRange = visibilityRange(plot()) + getMoves();').replace('const int iRange = pUnit->visibilityRange(plot()) + pUnit->baseMoves();', 'int iRange = pUnit->visibilityRange(plot()) + pUnit->getMoves();') # Separate range-unit contract.
b=b.replace('iTemp *= pUnit->getDamage();', 'iTemp *= getDamage();').replace('!(bStack ? isHasPromotion(eBestStatus) : pUnit->isHasPromotion(eBestStatus))', '!isHasPromotion(eBestStatus)') # Separate actor contract.
b=b.replace('const __int64 iCompare = (__int64)iBestValue + iWorstValue; // Negative scores are costs, not extra benefits.', 'const int iCompare = iBestValue - iWorstValue;') # Separate cancellation contract.
query='if (iCombatDanger < 0) iCombatDanger = GET_PLAYER(getOwner()).AI_getPlotDanger(plot(), iRange) > 0 ? 1 : 0;'
expected=a.replace('\tint iWorstDamagePercent = -1;','\tint iWorstDamagePercent = -1;\n\tint iCombatDanger = -1; // This evaluation is read-only until the final activation.',1)
expected=expected.replace('if (GET_PLAYER(getOwner()).AI_getPlotDanger(plot(), iRange) > 0)',query+'\n'+'\t'*6+'if (iCombatDanger > 0)')
assert expected==b
assert b.count(query)==2
assert b.index('int iCombatDanger = -1')<b.index('for (int iI')
assert b.index('AI_activateStatus(')>b.index('const int iCompare =')
fixture=r'''
#include <cassert>
#include <cstdio>
struct Player {int danger,owner,range;const int* target;long calls;
 int AI_getPlotDanger(const int* p,int r){assert(p==target&&r==range);++calls;return danger;}} player;
#define GET_PLAYER(x) player
int tile=0;const int* plot(){return &tile;}int getOwner(){return player.owner;}
unsigned state=37;int rnd(int n){state=state*1664525+1013904223;return (state>>8)%n;}
int main(){long before=0,after=0,comparisons=0;
 for(int invocation=0;invocation<100000;++invocation){
  player.danger=rnd(30)-2;player.owner=rnd(50);player.range=1+rnd(30);player.target=plot();int iCombatDanger=-1;
  for(int i=0;i<40;++i){int value=invocation%4==0?0:rnd(7)-3;bool hasPlot=invocation%11!=0;int oldValue=value,newValue=value;int iRange=player.range;
   if(hasPlot&&value!=0){player.calls=0;if(GET_PLAYER(getOwner()).AI_getPlotDanger(plot(),iRange)>0)oldValue*=2;before+=player.calls;
    player.calls=0;QUERY if(iCombatDanger>0)newValue*=2;after+=player.calls;}
   assert(oldValue==newValue);++comparisons;
  }
 }
 assert(after<before);printf("PASS %ld actual per-status danger comparisons, queries %ld -> %ld; fresh local answer across 100000 player/range/danger changes, zero queries without relevant effects\n",comparisons,before,after);
}
'''.replace('QUERY',query)
compile_and_run(fixture,'status_danger_reuse')
