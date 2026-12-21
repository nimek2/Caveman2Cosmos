"""Actual city unit selection loops and the existing trainable-cache adapter."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','674b5dca7:Sources/CvCityAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvCityAI.cpp').read_text(encoding='latin1')
city=(ROOT/'Sources/CvCity.cpp').read_text(encoding='latin1')
code=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <unordered_map>
#include <algorithm>
#include <climits>
#define CAN_TRAIN_CACHING
#define LOG_CITY_BLOCK(level,...)
#define MAX_INT INT_MAX
#define FAssert assert
enum {NO_ADVISOR=-1,NO_UNIT=-1};typedef int UnitTypes;typedef int UnitAITypes;
bool unitAIRequiresXMLAssignment(int role){return role==0;}
namespace stdext {template<class K,class V>using hash_map=std::unordered_map<K,V>;}
struct Criteria {bool m_bNoNegativeProperties,capture;int m_eIgnoreAdvisor;};
struct Info {int score,advisor,experience;bool food,capture,suicide,notRole;
 bool getUnitAIType(int)const{return score>0;}bool getNotUnitAIType(int)const{return notRole;}int getAdvisorType()const{return advisor;}bool isSuicide()const{return suicide;}};
typedef Info CvUnitInfo;
struct Random {unsigned seed;int draws;int get(int n,const char*){++draws;seed=seed*1664525u+1013904223u;return(seed>>8)%n;}};
struct Game {Random random;int getSorenRandNum(int n,const char* s){return random.get(n,s);}};
struct Globals {std::vector<Info> units;Game game;Random asynchronous;std::vector<int> roleCandidates;
 const std::vector<int>&getRoleAssociatedUnits(int){roleCandidates.clear();for(size_t u=0;u<units.size();++u)if(units[u].getUnitAIType(0))roleCandidates.push_back(int(u));return roleCandidates;}
 int getNumUnitInfos()const{return int(units.size());}const Info& getUnitInfo(int i)const{return units[i];}
 Game&getGame(){return game;}Random&getASyncRand(){return asynchronous;}} GC;
namespace StackPromotions {template<class C>int productionPreference(const C&,int){return 0;}}
struct CvPlayerAI {int AI_unitValue(int u,int,const void*,const Criteria*)const{return GC.units[u].score;}} player;
struct CvCity {
 mutable bool m_canTrainCachePopulated,m_canTrainCacheDirty;
 mutable stdext::hash_map<UnitTypes,bool> m_canTrainCacheUnits;
 std::vector<bool> available,globalAllowed;
 mutable int criteriaCalls,trainCalls,populates;
 void populateCanTrainCache(bool=true)const {
  ++populates;m_canTrainCacheUnits.clear();for(size_t i=0;i<available.size();++i)if(available[i])m_canTrainCacheUnits[int(i)]=true;
  m_canTrainCachePopulated=true;m_canTrainCacheDirty=false;
 }
 bool copyTrainableUnitCandidates(std::vector<UnitTypes>&)const;
 bool canTrain(int u)const {
  ++trainCalls;if(!globalAllowed[u])return false;
  if(!m_canTrainCachePopulated)return available[u];
  if(m_canTrainCacheDirty)populateCanTrainCache();
  auto it=m_canTrainCacheUnits.find(u);if(it==m_canTrainCacheUnits.end())return false;
  if(!it->second){if(!available[u]){m_canTrainCacheUnits.erase(it);return false;}it->second=true;}
  return true;
 }
 bool isFoodProduction(int u)const{return GC.units[u].food;}
 bool AI_meetsUnitSelectionCriteria(int u,const Criteria* c)const {
  ++criteriaCalls;if(c->capture&&!GC.units[u].capture)return false;
  if(c->m_bNoNegativeProperties&&GC.game.getSorenRandNum(7,"property expression")==0)return false;
  return true;
 }
 int getProductionExperience(int u)const{return GC.units[u].experience;}
 const void* area()const{return NULL;}
 int before(bool,bool,bool,const Criteria&,int,int&);
 int after(bool,bool,bool,const Criteria&,int,int&);
};
'''
code+=function(city,'bool CvCity::copyTrainableUnitCandidates(')+'\n'
for text,name in ((old,'before'),(new,'after')):
    method=function(text,'UnitTypes CvCityAI::AI_bestUnitAI(')
    signature='for (int iI = GC.getNumUnitInfos() - 1;' if name=='before' else 'for (int candidate = 0;'
    loop=function(method,signature)
    prefix='' if name=='before' else method[method.index('\tstd::vector<UnitTypes> trainableCandidates;'):method.index('\tfor (int candidate = 0;')]
    code+='int CvCity::'+name+'(bool bGrowMore,bool bAsync,bool bNoRand,const Criteria& tempCriteria,int eUnitAI,int& iBestValue){CvPlayerAI& player=::player;int eBestUnit=NO_UNIT;iBestValue=0;'+prefix+loop+'return eBestUnit;}\n'
code+=r'''
unsigned seed=182;int rnd(int n){seed=seed*1664525u+1013904223u;return(seed>>8)%n;}
int main(){long oldVisits=0,newVisits=0;int empty=0,pending=0;
 for(int trial=0;trial<12000;++trial){int n=rnd(800);GC.units.resize(n);CvCity a;
  a.m_canTrainCachePopulated=rnd(4)!=0;a.m_canTrainCacheDirty=rnd(4)==0;a.populates=a.criteriaCalls=a.trainCalls=0;
  a.available.assign(n,false);a.globalAllowed.assign(n,false);
  for(int u=0;u<n;++u){Info& info=GC.units[u];info.score=rnd(51)-10;info.advisor=rnd(4);info.experience=rnd(30);info.food=rnd(7)==0;info.capture=rnd(2);info.suicide=rnd(13)==0;info.notRole=rnd(9)==0;
   a.available[u]=rnd(20)==0;a.globalAllowed[u]=rnd(3)!=0;
   if(a.available[u]||rnd(100)==0){bool ready=rnd(3)!=0;a.m_canTrainCacheUnits[u]=ready;if(!ready)++pending;}
  }
  Criteria c;c.m_bNoNegativeProperties=rnd(5)==0;c.capture=rnd(3)==0;c.m_eIgnoreAdvisor=rnd(5)-1;
  bool growth=rnd(4)==0,async=rnd(3)==0,noRand=rnd(3)==0;CvCity b=a;
  unsigned random=seed;GC.game.random.seed=random;GC.game.random.draws=0;GC.asynchronous.seed=random;GC.asynchronous.draws=0;
  int av,bv;int au=a.before(growth,async,noRand,c,0,av);unsigned gameEnd=GC.game.random.seed,asyncEnd=GC.asynchronous.seed;int draws=GC.game.random.draws,asyncDraws=GC.asynchronous.draws;
  GC.game.random.seed=random;GC.game.random.draws=0;GC.asynchronous.seed=random;GC.asynchronous.draws=0;
  int bu=b.after(growth,async,noRand,c,0,bv);
  assert(au==bu&&av==bv&&gameEnd==GC.game.random.seed&&asyncEnd==GC.asynchronous.seed&&draws==GC.game.random.draws&&asyncDraws==GC.asynchronous.draws);
  if(c.m_bNoNegativeProperties)assert(a.criteriaCalls==b.criteriaCalls);
  oldVisits+=a.criteriaCalls;newVisits+=b.criteriaCalls;if(bu==NO_UNIT)++empty;
 }
 assert(newVisits<oldVisits&&pending&&empty);
 printf("PASS 12000 actual city unit selectors: same winners, values, ties and both RNG streams; pending entries, dirty/absent caches, live limits, growth and negative-property fallback; criteria visits %ld -> %ld\n",oldVisits,newVisits);
}
'''
compile_and_run(code,'city_unit_candidates')
