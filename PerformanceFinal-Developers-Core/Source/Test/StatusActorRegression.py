"""Per-member status evaluation must read the evaluated member, not its leader."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
sig='bool CvUnitAI::AI_selectStatus('
a=function(subprocess.check_output(['git','show','27c52468d:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1'),sig)
b=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),sig)
b=b.replace('const int iRange = visibilityRange(plot()) + baseMoves();', 'int iRange = visibilityRange(plot()) + getMoves();').replace('const int iRange = pUnit->visibilityRange(plot()) + pUnit->baseMoves();', 'int iRange = pUnit->visibilityRange(plot()) + pUnit->getMoves();') # Separate range-unit contract.
old='!isHasPromotion(eBestStatus)';new='!(bStack ? isHasPromotion(eBestStatus) : pUnit->isHasPromotion(eBestStatus))'
assert a.replace('iTemp *= getDamage();','iTemp *= pUnit->getDamage();',1).replace(old,new,1)==b
tail=b[b.index('\tconst __int64 iCompare'):]
individual=b[b.index('\t\t\telse\n\t\t\t{',b.index('if (kPromotion.getLinePriority()')):]
st=individual.index('//selfheal');en=individual.index('\n\t\t\t\t}',st)
healing=individual[st:en]
assert 'pUnit->getDamage()'in healing and 'getDamage();'not in healing.replace('pUnit->getDamage();','')
fixture=r'''
#include <cassert>
#include <cstdio>
typedef int PromotionTypes;const int NO_PROMOTION=-1;
struct Promotion{int heal;bool quick;int getSelfHealModifier()const{return heal;}bool isQuick()const{return quick;}};
struct Globals{Promotion info[3];const Promotion&getPromotionInfo(int p)const{return info[p];}}GC;
struct CvUnit{int damage;bool held;int getDamage()const{return damage;}bool isHasPromotion(int)const{return held;}};
struct Leader:CvUnit{int chosen;CvUnit* actor;int calls;bool success;
 bool AI_activateStatus(bool stack,int p,CvUnit*u){++calls;actor=stack?this:u;chosen=p;return success;}
 int healValue(CvUnit*pUnit,const Promotion&kPromotion){int iTemp;int iValue=0;HEAL return iValue;}
 bool choose(bool bStack,CvUnit*pUnit,int iBestValue,int iWorstValue,PromotionTypes eBestStatus,PromotionTypes eWorstStatus){TAIL
};
int main(){int cases=0;for(int headDamage=0;headDamage<=100;headDamage+=5)for(int targetDamage=0;targetDamage<=100;targetDamage+=5)
for(int headHeld=0;headHeld<2;++headHeld)for(int targetHeld=0;targetHeld<2;++targetHeld)for(int stack=0;stack<2;++stack){
 Leader h;CvUnit member;h.damage=headDamage;h.held=headHeld!=0;member.damage=targetDamage;member.held=targetHeld!=0;h.chosen=-1;h.actor=NULL;h.calls=0;h.success=true;
 GC.info[1].quick=false;GC.info[2].quick=false;GC.info[2].heal=15;
 assert(h.healValue(&member,GC.info[2])==15*targetDamage/10);
 bool result=h.choose(stack!=0,&member,10,0,2,1);bool shouldAdd=!(stack?headHeld:targetHeld);
 assert(result==shouldAdd&&h.calls==(shouldAdd?1:0));if(shouldAdd){assert(h.actor==(stack?static_cast<CvUnit*>(&h):&member));assert(h.chosen==2);}
 ++cases;}
 printf("PASS %d actual action/individual-healing fragments: different leader/member damage and statuses; unchanged stack semantics and unrelated selector body\n",cases);
}
'''.replace('HEAL',healing).replace('TAIL',tail)
compile_and_run(fixture,'status_actor')
