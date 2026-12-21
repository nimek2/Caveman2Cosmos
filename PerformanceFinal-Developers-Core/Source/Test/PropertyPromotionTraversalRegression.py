"""Run the actual live property traversal against the full XML-ID scan."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

old = subprocess.check_output(['git', 'show', 'da35908fd:Sources/CvGameObject.cpp'], cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvGameObject.cpp').read_text(encoding='latin1')
unit = (ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
fixture = r'''
#include "PromotionTraversal.h"
#include <map>
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <ctime>
#define PROFILE_EXTRA_FUNC()
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))
typedef int PromotionTypes;
const int NO_PROMOTION=-1;
struct PromotionKeyedInfo {bool m_bHasPromotion;int heldCounter;PromotionKeyedInfo():m_bHasPromotion(false),heldCounter(0){}bool Empty()const{return !m_bHasPromotion&&heldCounter==0;}};
struct CvPropertyManipulators {int id;};
struct Info {CvPropertyManipulators value;const CvPropertyManipulators*getPropertyManipulators()const{return &value;}};
struct Globals {int count;std::vector<Info>info;int getNumPromotionInfos()const{return count;}const Info&getPromotionInfo(int p)const{return info[p];}} GC;
static long queries=0;
struct CvUnit {
 mutable std::map<PromotionTypes,PromotionKeyedInfo>m_promotionKeyedInfo;
 Info type;
 const Info&getUnitInfo()const{return type;}
 const PromotionKeyedInfo*findPromotionKeyedInfo(int id)const;
 bool isHasPromotion(PromotionTypes)const;
 PromotionTypes getNextOwnedPromotion(PromotionTypes)const;
};
struct Callback {
 CvUnit*unit;std::vector<int>*trace;int policy;
 void operator()(const CvPropertyManipulators*p)const{
  trace->push_back(p->id);
  // Read-only gathering, BuildUp removal/replacement, a later newly granted
  // promotion, deletion of the current record, and removal of the next one.
  if(policy==1&&p->id>=0){unit->m_promotionKeyedInfo.erase(p->id);if(p->id+1<GC.count)unit->m_promotionKeyedInfo[p->id+1].m_bHasPromotion=true;}
  if(policy==2&&p->id>=0)unit->m_promotionKeyedInfo.erase(p->id+1);
  if(policy==3&&p->id==-1){unit->m_promotionKeyedInfo.clear();unit->m_promotionKeyedInfo[GC.count-1].m_bHasPromotion=true;}
  if(policy==4&&p->id>=0){unit->m_promotionKeyedInfo[p->id].m_bHasPromotion=false;if(p->id>0)unit->m_promotionKeyedInfo[0].m_bHasPromotion=true;}
 }
};
typedef Callback ManipCallbackFn;
struct CvGameObjectUnit {CvUnit*m_pUnit;void before(ManipCallbackFn)const;void after(ManipCallbackFn)const;};
'''
fixture += function(unit, 'const PromotionKeyedInfo* CvUnit::findPromotionKeyedInfo(').replace('{','{++queries;',1)+'\n'
fixture += function(unit, 'bool CvUnit::isHasPromotion(')+'\n'
fixture += function(unit, 'PromotionTypes CvUnit::getNextOwnedPromotion(')+'\n'
fixture += function(old, 'void CvGameObjectUnit::foreachManipulator(').replace('::foreachManipulator', '::before')+'\n'
fixture += function(new, 'void CvGameObjectUnit::foreachManipulator(').replace('::foreachManipulator', '::after')+'\n'
fixture += r'''
unsigned seed=7711;unsigned rnd(unsigned n){seed=1664525*seed+1013904223;return (seed>>8)%n;}
int main(){
 long visits=0;clock_t beforeTicks=0,afterTicks=0;
 for(int run=0;run<14000;++run){
  GC.count=1+rnd(2048);GC.info.resize(GC.count);for(int p=0;p<GC.count;++p)GC.info[p].value.id=p;
  CvUnit a;a.type.value.id=-1;
  for(int k=0;k<96;++k){PromotionKeyedInfo&v=a.m_promotionKeyedInfo[rnd(GC.count)];v.m_bHasPromotion=rnd(5)==0;v.heldCounter=rnd(3)==0;}
  // Sparse keyed records include free counters without ownership. Invalid
  // sentinel/out-of-range keys must never become property manipulators.
  a.m_promotionKeyedInfo[-1].m_bHasPromotion=true;a.m_promotionKeyedInfo[GC.count].m_bHasPromotion=true;
  CvUnit b=a;std::vector<int>ta,tb;CvGameObjectUnit x,y;x.m_pUnit=&a;y.m_pUnit=&b;
  int policy=run%7;Callback ca={&a,&ta,policy},cb={&b,&tb,policy};
  clock_t t=clock();x.before(ca);beforeTicks+=clock()-t;
  t=clock();y.after(cb);afterTicks+=clock()-t;
  assert(ta==tb);assert(a.m_promotionKeyedInfo.size()==b.m_promotionKeyedInfo.size());
  for(std::map<int,PromotionKeyedInfo>::const_iterator it=a.m_promotionKeyedInfo.begin();it!=a.m_promotionKeyedInfo.end();++it)
   assert(b.m_promotionKeyedInfo.find(it->first)->second.m_bHasPromotion==it->second.m_bHasPromotion&&b.m_promotionKeyedInfo.find(it->first)->second.heldCounter==it->second.heldCounter);
  visits+=(long)tb.size()-1;
  // Later calls observe additions/removals immediately; no persistent answers.
  a.m_promotionKeyedInfo[0].m_bHasPromotion=b.m_promotionKeyedInfo[0].m_bHasPromotion=(run%2)!=0;
  ta.clear();tb.clear();ca.policy=cb.policy=0;x.before(ca);y.after(cb);assert(ta==tb);
 }
 printf("PASS 28000 actual traversals: identical ordered callbacks, BuildUp replacement, empty/free/sentinel records, callback mutation and immediate refresh; old ownership queries %ld; callbacks %ld\n",queries,visits);
 printf("Fixture CPU ticks old=%ld new=%ld (not a game-time estimate)\n",(long)beforeTicks,(long)afterTicks);
}
'''
compile_and_run(fixture, 'property_promotion_traversal')
