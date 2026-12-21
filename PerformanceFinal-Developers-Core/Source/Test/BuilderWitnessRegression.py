"""Actual canHaveBuilder functions; live witness mutations and owned-list work."""
import sys,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Test'))
from NativeRegression import function,compile_and_run
old=subprocess.check_output(['git','show','123b233be:Sources/CvPlayer.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
code=r'''
#include <map>
#include <vector>
#include <cassert>
#include <cstdio>
#include <ctime>
#include <cstdlib>
#include <new>
#include <algorithm>
volatile unsigned long bytesAllocated=0;
void* operator new(size_t n) throw(std::bad_alloc){bytesAllocated+=(unsigned long)n;void* p=malloc(n);if(!p)throw std::bad_alloc();return p;}
void operator delete(void* p) throw(){free(p);}
#define PROFILE_EXTRA_FUNC()
typedef int BuildTypes;typedef int UnitTypes;
volatile unsigned long ownedChecks=0;
struct CvUnit {
 int id;unsigned mask;bool worker;
 CvUnit():id(0),mask(0),worker(true){}
 bool hasBuild(int b)const{++ownedChecks;return worker && (mask&(1u<<b))!=0;}
 int getID()const{return id;}
 struct Predicate {int b;Predicate(int v):b(v){}bool operator()(const CvUnit* u)const{return u->hasBuild(b);}};
 struct fn {static Predicate hasBuild(int b){return Predicate(b);}};
};
namespace algo {template<class R,class F>bool any_of(const R& r,F f){for(size_t i=0;i<r.size();++i)if(f(r[i]))return true;return false;}}
struct Info {unsigned mask;bool hasBuild(int b)const{return(mask&(1u<<b))!=0;}};
struct Globals {Info info[8];int getNumUnitInfos()const{return 8;}const Info&getUnitInfo(int t)const{return info[t];}}GC;
struct Common {
 std::vector<CvUnit*> owned;CvUnit* byId[1200];bool training[8];CvUnit* m_pTempUnit;
 Common():m_pTempUnit(NULL){std::fill(byId,byId+1200,(CvUnit*)NULL);std::fill(training,training+8,false);}
 const std::vector<CvUnit*>& units()const{return owned;}
 CvUnit* getUnit(int id)const{assert(id>=0 && id<1200);return byId[id];}
 bool canTrain(int t)const{return training[t];}
};
struct Before:Common {mutable std::map<int,bool> m_canHaveBuilder;bool canHaveBuilder(int)const;};
struct CvPlayer:Common {mutable std::map<int,int> m_canHaveBuilder;bool canHaveBuilder(int)const;};
struct BadWitness:Common {mutable std::map<int,int> m_canHaveBuilder;bool canHaveBuilder(int)const;};
'''
code+=function(old,'bool CvPlayer::canHaveBuilder(').replace('CvPlayer::','Before::')+'\n'
body=function(new,'bool CvPlayer::canHaveBuilder(').replace('foreach_(const CvUnit* unit, units())','for(size_t index=0;index<owned.size();++index) if(const CvUnit* unit=owned[index])')
assert 'witness != m_pTempUnit && 'in body
code+=body+'\n'
code+=body.replace('CvPlayer::','BadWitness::').replace('witness != m_pTempUnit && ','')+'\n'
code+=r'''
unsigned randomState=991817;unsigned next(){randomState=1664525u*randomState+1013904223u;return randomState>>8;}
int main(){unsigned checks=0;
 for(int trial=0;trial<4000;++trial){
  Before old;CvPlayer fixed;CvUnit units[48];int count=next()%48;
  for(int t=0;t<8;++t){GC.info[t].mask=next()&255;old.training[t]=fixed.training[t]=(next()&3)==0;}
  for(int i=0;i<count;++i){units[i].id=i;units[i].mask=next()&255;units[i].worker=(next()&3)!=0;old.owned.push_back(&units[i]);fixed.owned.push_back(&units[i]);old.byId[i]=fixed.byId[i]=&units[i];}
  for(int q=0;q<80;++q){
   int b=next()%8;
   if(count){int i=next()%count;
    switch(next()%5){
     case 0:units[i].mask^=1u<<(next()%8);break; // promotion/extra action change
     case 1:units[i].worker=!units[i].worker;break;
     case 2:if(old.byId[i]){old.byId[i]=fixed.byId[i]=NULL;old.owned.erase(std::find(old.owned.begin(),old.owned.end(),&units[i]));fixed.owned.erase(std::find(fixed.owned.begin(),fixed.owned.end(),&units[i]));}break;
     case 3:if(!old.byId[i]){old.byId[i]=fixed.byId[i]=&units[i];old.owned.push_back(&units[i]);fixed.owned.push_back(&units[i]);}break; // ID reuse/transfer
     default:units[i].mask=next()&255;break;
    }
   }
   if(q%7==0){old.m_canHaveBuilder.clear();fixed.m_canHaveBuilder.clear();}
   assert(old.canHaveBuilder(b)==fixed.canHaveBuilder(b));++checks;
  }
 }
 // Unit ID zero is a valid witness. A lost or changed witness must fall back.
 {Before old;CvPlayer fixed;CvUnit unit;unit.id=0;unit.mask=1;old.owned.push_back(&unit);fixed.owned.push_back(&unit);old.byId[0]=fixed.byId[0]=&unit;
 assert(old.canHaveBuilder(0)&&fixed.canHaveBuilder(0));unit.mask=0;for(int t=0;t<8;++t)GC.info[t].mask=0;
 assert(!old.canHaveBuilder(0)&&!fixed.canHaveBuilder(0));++checks;}
 // firstUnit/nextUnit omit m_pTempUnit, whereas getUnit can return it. A
 // load/init window or another map can leave a previously cached ID naming
 // that temporary object. It must never become a capability witness.
 for(int samePointer=0;samePointer<2;++samePointer){
  Before before;CvPlayer after;BadWitness bad;CvUnit real,temp;real.id=temp.id=0;real.mask=temp.mask=1;
  before.owned.push_back(&real);after.owned.push_back(&real);before.byId[0]=after.byId[0]=&real;
  assert(before.canHaveBuilder(0)&&after.canHaveBuilder(0));
  bad.owned.push_back(&real);bad.byId[0]=&real;assert(bad.canHaveBuilder(0));
  CvUnit* temporary=samePointer?&real:&temp;
  before.owned.clear();after.owned.clear();before.byId[0]=after.byId[0]=temporary;before.m_pTempUnit=after.m_pTempUnit=temporary;
  bad.owned.clear();bad.byId[0]=temporary;bad.m_pTempUnit=temporary;
  for(int t=0;t<8;++t)GC.info[t].mask=0;
  assert(!before.canHaveBuilder(0)&&!after.canHaveBuilder(0));++checks;
  assert(bad.canHaveBuilder(0)); // previous witness implementation reproduced
 }
 {Before before;CvPlayer after;CvUnit a,b;a.id=0;b.id=1;a.mask=b.mask=1;
  before.owned.push_back(&a);before.owned.push_back(&b);after.owned=before.owned;
  before.byId[0]=after.byId[0]=&a;before.byId[1]=after.byId[1]=&b;
  assert(before.canHaveBuilder(0)&&after.canHaveBuilder(0));
  before.owned.erase(before.owned.begin());after.owned.erase(after.owned.begin());before.m_pTempUnit=after.m_pTempUnit=&a;
  assert(before.canHaveBuilder(0)&&after.canHaveBuilder(0));assert(after.m_canHaveBuilder[0]==1);++checks;
 }
 // Controlled work proxy: same owned list and query outcomes, last unit builds.
 Before old;CvPlayer fixed;CvUnit units[1000];
 for(int t=0;t<8;++t){GC.info[t].mask=0;}
 for(int i=0;i<1000;++i){units[i].id=i;units[i].mask=i==999?1:0;old.owned.push_back(&units[i]);fixed.owned.push_back(&units[i]);old.byId[i]=fixed.byId[i]=&units[i];}
 const int queries=200000;volatile unsigned long sum=0;ownedChecks=0;clock_t start=clock();
 for(int q=0;q<queries;++q)sum+=old.canHaveBuilder(0);double oldSeconds=double(clock()-start)/CLOCKS_PER_SEC;unsigned long oldChecks=ownedChecks;
 ownedChecks=0;start=clock();for(int q=0;q<queries;++q)sum+=fixed.canHaveBuilder(0);double newSeconds=double(clock()-start)/CLOCKS_PER_SEC;unsigned long newChecks=ownedChecks;
 assert(sum==2u*queries && oldChecks==1000u*queries && newChecks==999u+queries);
 std::map<int,bool> beforeNodes;std::map<int,int> afterNodes;
 unsigned long at=bytesAllocated;for(int i=0;i<64;++i)beforeNodes[i]=true;unsigned long beforeBytes=bytesAllocated-at;
 at=bytesAllocated;for(int i=0;i<64;++i)afterNodes[i]=999;unsigned long afterBytes=bytesAllocated-at;
 printf("PASS %u actual-function mutation contracts. owned-checks %lu -> %lu; seconds %.6f -> %.6f; 64 existing-cache entries bool=%lu int-witness=%lu bytes (sentinels already allocated).\n",checks,oldChecks,newChecks,oldSeconds,newSeconds,beforeBytes,afterBytes);
}
'''
compile_and_run(code,'builder_witness')
