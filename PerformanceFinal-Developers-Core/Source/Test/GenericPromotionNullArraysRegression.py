"""Whole generic-value evaluator plus actual info-array getters, old vs new."""
import re,subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','4fb026c4f:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
infos=(ROOT/'Sources/CvInfos.cpp').read_text(encoding='latin1')
sig='int\tCvUnitAI::AI_genericUnitValueTimes100('
before=function(old,sig);after=function(new,sig)
names=set(re.findall(r'kPromotion\.(\w+)\(',after))
arrays=['UnitCombatModifier','TerrainDefense','FeatureDefense','TerrainAttack','FeatureAttack']
special={'getIgnoreTerrainDamage','getHealUnitCombatChangeType'}|{'get'+a+'Percent' for a in arrays}|{'isAny'+a+'Percent' for a in arrays}
fixture=r'''
#include <vector>
#include <utility>
#include <algorithm>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a)&&(c)<(b))
#define STD_PAIR(a,b) std::pair<a,b>
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int UnitValueFlags;typedef int PromotionTypes;typedef int UnitCombatTypes;typedef int TerrainTypes;typedef int FeatureTypes;
enum {UNITVALUE_FLAGS_DEFENSIVE=1,UNITVALUE_FLAGS_OFFENSIVE=2,UNITVALUE_FLAGS_UTILITY=4,UNITVALUE_FLAGS_ALL=7};
static long reads=0;
// AI_flushValueCache also notifies the subsequently added defense caches.
// Supply those dependencies without replacing the actual flush function.
namespace DefenseNeedEvents {static long changes=0;void changed(){++changes;}}
static long brokerChanges=0;
struct Broker {void noteDefenseGroupChanged(const void*){++brokerChanges;}};
struct Player {Broker broker;Broker&getContractBroker(){return broker;}} player;
#define GET_PLAYER(o) player
const int NO_PLAYER=-1;
struct Heal {int iHeal,iAdjacentHeal;};
struct CvPromotionInfo {int ignore;int storage[5][41];
 int getIgnoreTerrainDamage()const{return ignore;}
 Heal getHealUnitCombatChangeType(...)const{Heal h={0,0};return h;}
'''
for a in arrays:
 fixture+=' int* m_pi'+a+'Percent;int get'+a+'Percent(int)const;bool isAny'+a+'Percent()const;\n'
for n in sorted(names-special):fixture+=' int '+n+'(...)const{return 0;}\n'
fixture+=r'''};
struct Globals {CvPromotionInfo promos[8];int getNumUnitCombatInfos()const{return 37;}int getNumTerrainInfos()const{return 7;}int getNumFeatureInfos()const{return 5;}
 const CvPromotionInfo& getPromotionInfo(int i)const{return promos[i];}} GC;
struct Area {int getNumRevealedTiles(int)const{return 53;}int getNumRevealedTerrainTiles(int,int i)const{return 1+i*3;}int getNumRevealedFeatureTiles(int,int i)const{return 2+i;}} areaFixture;
struct PromotionKeyedInfo {bool m_bHasPromotion;};
struct CvUnitAI {mutable int m_iGenericValue;mutable UnitValueFlags m_eGenericValueFlagsCached;std::vector<std::pair<int,PromotionKeyedInfo> > promos;
 const std::vector<std::pair<int,PromotionKeyedInfo> >& getPromotionKeyedInfo()const{return promos;}
 int baseCombatStrNonGranular()const{return 18;}int getTeam()const{return 0;}const Area* area()const{return &areaFixture;}
 int getOwner()const{return 0;}bool isTempUnit()const{return false;}const void*getGroup()const{return NULL;}
 void AI_flushValueCache();int before(UnitValueFlags)const;int after(UnitValueFlags)const;};
'''
for a in arrays:
 for prefix in ['int CvPromotionInfo::get','bool CvPromotionInfo::isAny']:
  f=function(infos,prefix+a+'Percent(')
  if prefix.startswith('int'):f=f.replace('{','{\n ++reads;',1)
  fixture+=f+'\n'
fixture+=function(new,'void CvUnitAI::AI_flushValueCache(')+'\n'
fixture+=before.replace('::AI_genericUnitValueTimes100','::before')+'\n'+after.replace('::AI_genericUnitValueTimes100','::after')+'\n'
fixture+=r'''
unsigned seed=751;int rnd(int n){seed=1664525*seed+1013904223;return(seed>>8)%n;}
int main(){int cases=0;long oldReads=0,newReads=0;
 for(int trial=0;trial<4000;++trial){
  CvUnitAI a,b;a.AI_flushValueCache();b.AI_flushValueCache();a.m_eGenericValueFlagsCached=b.m_eGenericValueFlagsCached=0;
  for(int p=0;p<8;++p){CvPromotionInfo& info=GC.promos[p];int mask=rnd(64);info.ignore=(trial%3==0)?rnd(10)-2:-1;
   int* ptrs[5];for(int k=0;k<5;++k){for(int i=0;i<41;++i)info.storage[k][i]=(rnd(9)==0?rnd(40)-15:0);ptrs[k]=(mask&(1<<k))?info.storage[k]:NULL;}
   info.m_piUnitCombatModifierPercent=ptrs[0];info.m_piTerrainDefensePercent=ptrs[1];info.m_piFeatureDefensePercent=ptrs[2];info.m_piTerrainAttackPercent=ptrs[3];info.m_piFeatureAttackPercent=ptrs[4];
   PromotionKeyedInfo keyed;keyed.m_bHasPromotion=rnd(4)!=0;a.promos.push_back(std::make_pair(p,keyed));b.promos.push_back(std::make_pair(p,keyed));
  }
  for(int flag=0;flag<8;++flag){reads=0;int x=a.before(flag);oldReads+=reads;reads=0;int y=b.after(flag);newReads+=reads;assert(x==y&&a.m_iGenericValue==b.m_iGenericValue&&a.m_eGenericValueFlagsCached==b.m_eGenericValueFlagsCached);
   reads=0;assert(a.before(flag)==x&&b.after(flag)==y&&reads==0);++cases;}
  a.AI_flushValueCache();b.AI_flushValueCache();assert(a.before(7)==b.after(7));
 }
 assert(newReads<oldReads);
 assert(DefenseNeedEvents::changes==16000&&brokerChanges==16000);
 printf("PASS %d whole generic-value evaluations: exact values/cache flags and hits, flushes, absent and populated arrays, signed modifiers, ignore-terrain-damage alone/out-of-range, all flag combinations; modifier reads %ld -> %ld; zero persistent bytes added\n",cases,oldReads,newReads);
}
'''
compile_and_run(fixture,'generic_promotion_null_arrays')
