"""Actual status action tail: signed penalty must permit cancelling a bad status."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','c195d374b:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
sig='bool CvUnitAI::AI_selectStatus('
a=function(old,sig);b=function(source,sig)
b=b.replace('const int iRange = visibilityRange(plot()) + baseMoves();', 'int iRange = visibilityRange(plot()) + getMoves();').replace('const int iRange = pUnit->visibilityRange(plot()) + pUnit->baseMoves();', 'int iRange = pUnit->visibilityRange(plot()) + pUnit->getMoves();') # Separate range-unit contract.
b=b.replace('iTemp *= pUnit->getDamage();', 'iTemp *= getDamage();').replace('!(bStack ? isHasPromotion(eBestStatus) : pUnit->isHasPromotion(eBestStatus))', '!isHasPromotion(eBestStatus)') # Separate actor contract.
oldline='const int iCompare = iBestValue - iWorstValue;'
newline='const __int64 iCompare = (__int64)iBestValue + iWorstValue; // Negative scores are costs, not extra benefits.'
assert a.replace(oldline,newline,1)==b,'Unrelated selection, legality, danger and activation rules must stay unchanged'
tail=b[b.index('\tconst __int64 iCompare'):]
fixture=r'''
#include <cassert>
#include <cstdio>
#include <climits>
typedef int PromotionTypes;const int NO_PROMOTION=-1;
struct Promotion {bool quick;bool isQuick()const{return quick;}};
struct Globals {Promotion info[3];const Promotion&getPromotionInfo(int p)const{assert(p>=0&&p<3);return info[p];}} GC;
struct CvUnit{};
struct Selector {bool held,success;int selected,calls;
 bool isHasPromotion(int)const{return held;}
 bool AI_activateStatus(bool, int p,CvUnit*){++calls;selected=p;return success;}
 bool choose(int iBestValue,int iWorstValue,PromotionTypes eBestStatus,PromotionTypes eWorstStatus,bool bStack,CvUnit*pUnit){TAIL
};
unsigned state=19;unsigned next(){state=state*1664525+1013904223;return state>>1;}
int main(){int cancels=0,adds=0,holds=0;
 for(int i=0;i<80000;++i){int best=int(next()%1000),worst=-int(next()%1000);if(i%17==0){best=0;worst=-70;}if(i%19==0)best=-worst;if(i%23==0){best=INT_MAX;worst=INT_MIN;}
  int bp=next()%8?2:NO_PROMOTION,wp=next()%8?1:NO_PROMOTION;Selector s;s.held=next()%2!=0;s.success=next()%2!=0;s.selected=-1;s.calls=0;
  GC.info[1].quick=next()%2!=0;GC.info[2].quick=next()%2!=0;CvUnit unit;bool result=s.choose(best,worst,bp,wp,next()%2!=0,&unit);
  __int64 net=(__int64)best+worst;int expected=-1;if(net<0&&wp!=-1)expected=wp;else if(net>0&&bp!=-1&&!s.held)expected=bp;
  assert(s.selected==expected&&s.calls==(expected>=0?1:0));assert(result==(expected>=0&&s.success&&!GC.info[expected].quick));
  if(expected==1)++cancels;else if(expected==2)++adds;else ++holds;
 }
 assert(cancels>0&&adds>0&&holds>0);printf("PASS 80000 actual status action tails: cancel=%d add=%d hold=%d; signed penalties, ties, missing defaults, quick actions and overflow; other selector code unchanged\n",cancels,adds,holds);
}
'''.replace('TAIL',tail)
compile_and_run(fixture,'status_cancellation')
