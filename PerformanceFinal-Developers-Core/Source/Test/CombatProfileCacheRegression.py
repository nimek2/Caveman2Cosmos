"""Actual C++ combat-profile/reference functions, compiled with the supported VC71 toolchain."""
from pathlib import Path
from NativeRegression import function, compile_and_run
W=Path(__file__).resolve().parents[1]
unit=(W/'Sources/CvUnit.cpp').read_text(encoding='latin1')
methods=['const UnitCombatKeyedInfo* CvUnit::findUnitCombatKeyedInfo(', 'int CvUnit::unitCombatModifier(', 'int CvUnit::getExtraUnitCombatModifier(', 'void CvUnit::invalidateCombatProfile(','CombatProfileCache::Unit& CvUnit::combatProfileCache(bool classesNeeded) const','std::pair<int,int> CvUnit::intrinsicCombatProfile(','int CvUnit::combatModifierAgainstClassesUncached(','int CvUnit::combatModifierAgainstClasses(','bool CvUnit::isHasUnitCombat(']
source=r'''
#define COMBAT_PROFILE_CACHE_TEST
#include <cassert>
#include <cstdio>
#include <ctime>
#include "CombatProfileCache.h"
int CombatProfileCache::testMode=0;
#define FASSERT_BOUNDS(a,b,c) ((void)0)
const int NO_UNITCOMBAT=-1;typedef int UnitCombatTypes;
struct Key{bool m_bHasUnitCombat;int m_iExtraUnitCombatModifier;Key():m_bHasUnitCombat(false),m_iExtraUnitCombatModifier(0){}};typedef Key UnitCombatKeyedInfo;
struct Info{std::vector<int> mods;Info():mods(96,0){}int getUnitCombatModifier(int i)const{return mods[i];}};
struct CvUnit;
struct CvUnit {
 bool m_unitCombatSaveDefaults=false;
 static const Key& currentUnitCombatDefaults(){static const Key defaults;return defaults;}
 mutable CombatProfileCache::Unit*m_combatProfileCache;bool m_combatProfileSuspended,fighter,commander,commodore;CvUnit*general,*admiral;Info info;const Info*m_pUnitInfo;mutable std::map<int,Key>m_unitCombatKeyedInfo;int stack;
 CvUnit():m_combatProfileCache(0),m_combatProfileSuspended(false),fighter(true),commander(false),commodore(false),general(0),admiral(0),m_pUnitInfo(&info),stack(0){}
 ~CvUnit(){delete m_combatProfileCache;}
 const Key*findUnitCombatKeyedInfo(int i)const;
 bool canFight()const{return fighter;}bool isCommander()const{return commander;}bool isCommodore()const{return commodore;}const CvUnit*getCommander()const{return general;}const CvUnit*getCommodore()const{return admiral;}
 int unitCombatModifier(int)const; int getExtraUnitCombatModifier(int, bool=false, bool=false)const;
 void invalidateCombatProfile(bool=false)const;CombatProfileCache::Unit&combatProfileCache(bool=false)const;std::pair<int,int>intrinsicCombatProfile(unsigned,const std::vector<int>&)const;int combatModifierAgainstClassesUncached(const CvUnit&)const;int combatModifierAgainstClasses(const CvUnit&)const;bool isHasUnitCombat(int)const;
 void membership(int id,bool has){m_unitCombatKeyedInfo[id].m_bHasUnitCombat=has;invalidateCombatProfile(true);}
 void modifier(int id,int delta){m_unitCombatKeyedInfo[id].m_iExtraUnitCombatModifier+=delta;invalidateCombatProfile();}
};
struct Game{int getNumUnitCombatInfos(){return 96;}}GC;
namespace StackPromotions {
 bool active=false;
 bool enabled(){return active;}
 int versus(const CvUnit& unit,UnitCombatTypes combat){return active ? unit.stack*(combat%3-1) : 0;}
}
'''
keyed=function((W/'Sources/CvUnit.h').read_text(), 'class UnitCombatKeyedInfo')+';typedef UnitCombatKeyedInfo Key;'
source=source.replace('struct Key{bool m_bHasUnitCombat;int m_iExtraUnitCombatModifier;Key():m_bHasUnitCombat(false),m_iExtraUnitCombatModifier(0){}};typedef Key UnitCombatKeyedInfo;',keyed)
for signature in methods:source+=function(unit,signature)+'\n'
source+=r'''
unsigned seed=39371;unsigned rnd(unsigned n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int main(){
 for(int mode=1;mode<=3;++mode){CombatProfileCache::testMode=mode;
  CvUnit units[48],leaders[2];for(int n=0;n<48;++n){for(int c=0;c<96;++c){units[n].info.mods[c]=int(rnd(200))-100;if(rnd(5)==0)units[n].membership(c,true);if(rnd(4)==0)units[n].modifier(c,int(rnd(200))-100);}units[n].general=n%3?&leaders[0]:0;units[n].admiral=n%4?&leaders[1]:0;}
  leaders[0].fighter=false;
  for(int trial=0;trial<150000;++trial){CvUnit&u=units[rnd(48)];CvUnit&op=units[rnd(48)];int c=rnd(96);
   if(trial%11==0)u.modifier(c,int(rnd(20))-10);if(trial%13==0)op.membership(c,rnd(2)>0);if(trial%17==0)leaders[rnd(2)].modifier(c,int(rnd(20))-10);
   if(trial%19==0){u.general=rnd(2)?&leaders[0]:0;u.admiral=rnd(2)?&leaders[1]:0;u.commander=rnd(2)>0;u.commodore=rnd(2)>0;}
   if(trial%41==0)u.fighter=rnd(2)>0;if(trial%43==0)op.fighter=rnd(2)>0;
   StackPromotions::active=trial%2!=0;
   if(trial%7==0)u.stack=int(rnd(16))-8;
   u.m_combatProfileSuspended=trial%29==0;op.m_combatProfileSuspended=trial%31==0;
   assert(u.combatModifierAgainstClasses(op)==u.combatModifierAgainstClassesUncached(op));
   assert(u.isHasUnitCombat(c)==bool(u.findUnitCombatKeyedInfo(c)&&u.findUnitCombatKeyedInfo(c)->m_bHasUnitCombat));
   if(trial%37==0){delete u.m_combatProfileCache;u.m_combatProfileCache=0;assert(u.combatModifierAgainstClasses(op)==u.combatModifierAgainstClassesUncached(op));}
  }
 }
 assert(CombatProfileCache::stats().liveUnits==0&&CombatProfileCache::stats().liveBytes==0);
 for(int trial=0;trial<100000;++trial){CombatProfileCache::Unit cache;int base=1+rnd(10000),mod=int(rnd(800))-400;int expected=base*(mod>0?mod+100:10000/(100-mod));int value=-1;assert(!cache.neutral(base,mod,value));cache.setNeutral(base,mod,expected);assert(cache.neutral(base,mod,value)&&value==expected);assert(!cache.neutral(base+1,mod,value));assert(!cache.neutral(base,mod+1,value));cache.invalidate(false);assert(!cache.neutral(base,mod,value));}
 { CombatProfileCache::Registry&r=CombatProfileCache::registry();while(r.ids.size()<CombatProfileCache::MAX_SIGNATURES){std::vector<int>v(1,100000+int(r.ids.size()));assert(r.intern(v)>0);}std::vector<int>overflow(1,999999);assert(r.intern(overflow)==0);CombatProfileCache::Unit bounded;bounded.store(0,100,200);assert(bounded.find(0)==NULL); }
 puts("PASS450000 actual matchup/membership cases and100000 neutral cache cases: mutations, full class signatures, direct-map collisions, commanders/commodores, dynamic Aid on/off, load suspension, destruction/recreation; all fresh values equal; payload memory returns to zero.");
 // Same read-only workload and values for a cheap screening microbenchmark.
 CombatProfileCache::registry().ids.clear();CvUnit u,op;for(int c=0;c<32;++c){op.membership(c,true);u.modifier(c,c-15);}volatile int sink=0;
 for(int mode=0;mode<=3;++mode){CombatProfileCache::testMode=mode;u.invalidateCombatProfile();clock_t start=clock();for(int n=0;n<3000000;++n)sink+=u.combatModifierAgainstClasses(op);double seconds=double(clock()-start)/CLOCKS_PER_SEC;printf("MICRO mode=%d seconds=%.6f\n",mode,seconds);}
}
'''
compile_and_run(source, 'combat_profile')
# Actual save migration is suspended throughout raw writes and is cleared before
# kill(false), which may destroy this. Cache data never enters read/write fields.
read=function(unit,'void CvUnit::read(');assert read.rfind('SAFE_DELETE(m_combatProfileCache)')<read.index('if (bKill)')
assert 'm_combatProfileCache'not in function(unit,'void CvUnit::write(')
assert 'invalidateCombatProfile();'in function(unit,'void CvUnit::changeExtraUnitCombatModifier(')
assert 'invalidateCombatProfile(true);'in function(unit,'void CvUnit::setHasUnitCombat(')
print('PASS actual mutation hooks, load suspension/cleanup before possible self-destruction, and no serialized cache fields.')
