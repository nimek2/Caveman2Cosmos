"""Actual ownership traversal, free grants and recursive obsoletion contracts."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

old = subprocess.check_output(['git','show','f6d735b1527ce353d953e63d4d91530875969ffd:Sources/CvUnit.cpp'],cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
fixture = r'''
#include "PromotionTraversal.h"
#include <map>
#include <vector>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define OUTBREAKS_AND_AFFLICTIONS
typedef int PromotionTypes;typedef int UnitCombatTypes;
const int NO_PROMOTION=-1;
struct PromotionRequirements {typedef int flags;enum{None=0,Promote=1,Equip=2,Afflict=4};};
struct PromotionKeyedInfo {bool m_bHasPromotion;int free;PromotionKeyedInfo():m_bHasPromotion(false),free(0){}bool Empty()const{return !m_bHasPromotion&&!free;}};
struct Info {std::vector<int>classes;bool equip,afflict,allowed;int prerequisite,requiredCombat,changeCombat,keep;
 Info():equip(false),afflict(false),allowed(true),prerequisite(-1),requiredCombat(-1),changeCombat(0),keep(0){}
 int getNumFreetoUnitCombats()const{return (int)classes.size();}int getFreetoUnitCombat(int i)const{return classes[i];}
 bool isFreetoUnitCombat(int combat)const{for(size_t i=0;i<classes.size();++i)if(classes[i]==combat)return true;return false;}
 bool isEquipment()const{return equip;}bool isAffliction()const{return afflict;}
};typedef Info CvPromotionInfo;
struct Combat {int group,quality;int getGroupBase()const{return group;}int getQualityBase()const{return quality;}};
struct Globals {std::vector<Info>infos;std::vector<Combat>combats;std::vector<std::vector<int> >cached;
 int getNumPromotionInfos()const{return (int)infos.size();}int getNumUnitCombatInfos()const{return (int)combats.size();}
 const Info&getPromotionInfo(int p)const{return infos[p];}const Combat&getUnitCombatInfo(int c)const{return combats[c];}
 const std::vector<int>&getFreeUnitCombatPromotions(int c)const{return cached[c];}
}GC;
unsigned state=761463175;unsigned rnd(unsigned n){state=state*1664525U+1013904223U;return(state>>8)%n;}
unsigned long lookups=0;
struct CvUnit {
 mutable std::map<int,PromotionKeyedInfo>m_promotionKeyedInfo;int combatMask,retrains,depth,grantCalls,addOnRemoval;bool after,recursive,commander,commodore;
 std::vector<int>trace;
 CvUnit():combatMask(0),retrains(0),depth(0),grantCalls(0),addOnRemoval(-1),after(false),recursive(false),commander(false),commodore(false){}
 bool isHasPromotion(int p)const{++lookups;std::map<int,PromotionKeyedInfo>::iterator it=m_promotionKeyedInfo.find(p);if(it==m_promotionKeyedInfo.end())return false;if(m_promotionKeyedInfo.size()>32&&it->second.Empty()){m_promotionKeyedInfo.erase(it);return false;}return it->second.m_bHasPromotion;}
 bool isPromotionFree(int p)const{isHasPromotion(p);std::map<int,PromotionKeyedInfo>::const_iterator it=m_promotionKeyedInfo.find(p);return it!=m_promotionKeyedInfo.end()&&it->second.free>0;}
 PromotionTypes getNextOwnedPromotion(PromotionTypes)const;PromotionTypes getPreviousOwnedPromotion(PromotionTypes)const;
 bool isHasUnitCombat(int c)const{return(combatMask&(1<<c))!=0;}bool isCommander()const{return commander;}bool isCommodore()const{return commodore;}
 void setHasUnitCombat(int c,bool value){trace.push_back(70000+c*2+value);if(value)combatMask|=1<<c;else combatMask&=~(1<<c);}
 bool canAcquirePromotion(int p,int flags){trace.push_back(20000+p*8+flags);const Info&i=GC.infos[p];return !isHasPromotion(p)&&i.allowed&&(i.prerequisite<0||isHasPromotion(i.prerequisite))&&(i.requiredCombat<0||isHasUnitCombat(i.requiredCombat));}
 bool canKeepPromotion(int p,bool free,bool messages){trace.push_back(40000+p*4+free);const Info&i=GC.infos[p];return i.keep!=1&&(i.prerequisite<0||isHasPromotion(i.prerequisite))&&(i.requiredCombat<0||isHasUnitCombat(i.requiredCombat));}
 void changeRetrainsAvailable(int n){retrains+=n;}
 void beforeGrant();void afterGrant();void beforeObsolete();void afterObsolete();
 void setHasPromotion(int p,bool value,bool free=true){if(isHasPromotion(p)==value)return;trace.push_back(10000+p*2+value);m_promotionKeyedInfo[p].m_bHasPromotion=value;if(!value&&free)m_promotionKeyedInfo[p].free=0;combatMask^=GC.infos[p].changeCombat;
  if(!value&&addOnRemoval>=0){int add=addOnRemoval;addOnRemoval=-1;m_promotionKeyedInfo[add].m_bHasPromotion=true;}
  if(recursive&&depth<30){++depth;if(after)afterGrant();else beforeGrant();--depth;}
 }
};
'''
fixture += function(new,'PromotionTypes CvUnit::getNextOwnedPromotion(')+'\n'
fixture += function(new,'PromotionTypes CvUnit::getPreviousOwnedPromotion(')+'\n'
for signature, before, after in [('void CvUnit::checkFreetoCombatClass(', 'beforeGrant', 'afterGrant'),('void CvUnit::checkPromotionObsoletion(', 'beforeObsolete', 'afterObsolete')]:
    name=signature.split('::')[1].split('(')[0]
    fixture += function(old,signature).replace('::'+name,'::'+before)+'\n'
    fixture += function(new,signature).replace('::'+name,'::'+after)+'\n'
fixture += r'''
void equal(const CvUnit&a,const CvUnit&b){assert(a.trace==b.trace&&a.combatMask==b.combatMask&&a.retrains==b.retrains);assert(a.m_promotionKeyedInfo.size()==b.m_promotionKeyedInfo.size());std::map<int,PromotionKeyedInfo>::const_iterator x=a.m_promotionKeyedInfo.begin(),y=b.m_promotionKeyedInfo.begin();for(;x!=a.m_promotionKeyedInfo.end();++x,++y)assert(x->first==y->first&&x->second.m_bHasPromotion==y->second.m_bHasPromotion&&x->second.free==y->second.free);}
void dense(CvUnit&u,std::vector<int>&trace,bool reverse,int policy){for(int n=0;n<GC.getNumPromotionInfos();++n){int p=reverse?GC.getNumPromotionInfos()-1-n:n;if(!u.isHasPromotion(p))continue;trace.push_back(p);u.m_promotionKeyedInfo.erase(p);if(policy==1){int add=p+(reverse?-1:1);if(add>=0&&add<GC.getNumPromotionInfos())u.m_promotionKeyedInfo[add].m_bHasPromotion=true;}if(policy==2)u.m_promotionKeyedInfo.erase(p+(reverse?-1:1));}}
void indexed(CvUnit&u,std::vector<int>&trace,bool reverse,int policy){for(int p=reverse?u.getPreviousOwnedPromotion(-1):u.getNextOwnedPromotion(-1);p!=-1;p=reverse?u.getPreviousOwnedPromotion(p):u.getNextOwnedPromotion(p)){trace.push_back(p);u.m_promotionKeyedInfo.erase(p);if(policy==1){int add=p+(reverse?-1:1);if(add>=0&&add<GC.getNumPromotionInfos())u.m_promotionKeyedInfo[add].m_bHasPromotion=true;}if(policy==2)u.m_promotionKeyedInfo.erase(p+(reverse?-1:1));}}
int main(){long visited=0;
 for(int run=0;run<16000;++run){int count=1+rnd(600);GC.infos.assign(count,Info());CvUnit a;
  for(int k=0;k<90;++k){PromotionKeyedInfo&v=a.m_promotionKeyedInfo[rnd(count)];v.m_bHasPromotion=rnd(5)==0;v.free=rnd(4)==0;}
  a.m_promotionKeyedInfo[-1].m_bHasPromotion=true;a.m_promotionKeyedInfo[count].m_bHasPromotion=true;CvUnit b=a;
  std::vector<int>ta,tb;bool reverse=run&1;dense(a,ta,reverse,run%3);indexed(b,tb,reverse,run%3);assert(ta==tb);equal(a,b);visited+=(long)tb.size();
 }
 long grants=0,obsolete=0;
 for(int run=0;run<8000;++run){int count=1+rnd(96);GC.infos.assign(count,Info());GC.combats.resize(5);
  for(int c=0;c<5;++c){GC.combats[c].group=rnd(3)?-20:0;GC.combats[c].quality=rnd(3)?-20:0;}
  for(int p=0;p<count;++p){Info&i=GC.infos[p];for(int k=0;k<3;++k)if(rnd(3)==0)i.classes.push_back(int(rnd(8))-1);i.equip=rnd(9)==0;i.afflict=rnd(9)==0;i.allowed=rnd(4)!=0;i.prerequisite=rnd(3)?-1:int(rnd(count));i.requiredCombat=rnd(2)?-1:int(rnd(5));i.changeCombat=rnd(4)?0:1<<rnd(5);i.keep=rnd(4)==0;}
  PromotionTraversal::cacheFreeUnitCombat(GC,GC.cached);
  for(int c=0;c<5;++c){std::vector<int>want;for(int p=count-1;p>=0;--p)if(GC.infos[p].isFreetoUnitCombat(c))want.push_back(p);assert(want==GC.cached[c]);}
  CvUnit a;a.combatMask=rnd(32);a.recursive=run%3==0;a.commander=run%11==0;a.commodore=run%13==0;
  for(int k=0;k<30;++k){PromotionKeyedInfo&v=a.m_promotionKeyedInfo[rnd(count)];v.m_bHasPromotion=rnd(4)==0;v.free=rnd(3)==0;}
  CvUnit b=a;b.after=true;a.beforeGrant();b.afterGrant();equal(a,b);++grants;
  a.trace.clear();b.trace.clear();a.recursive=b.recursive=false;a.addOnRemoval=b.addOnRemoval=rnd(count);
  a.beforeObsolete();b.afterObsolete();equal(a,b);++obsolete;
  // Metadata reload must replace old lists, including duplicates and empty data.
  GC.infos.assign(count,Info());PromotionTraversal::cacheFreeUnitCombat(GC,GC.cached);for(int c=0;c<5;++c)assert(GC.cached[c].empty());
 }
 printf("PASS 16000 ascending/descending live traversals (%ld callbacks), %ld actual recursive free-grant and %ld actual fixed-point obsoletion pairs; XML duplicate/reload lists, mutation order, free counters and retrains\n",visited,grants,obsolete);
}
'''
compile_and_run(fixture,'promotion_traversal')
