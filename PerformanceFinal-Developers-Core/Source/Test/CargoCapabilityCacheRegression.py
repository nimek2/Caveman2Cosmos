"""Actual cargo estimator shares the existing cache without build-key overlap."""
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
code=r'''
#include <cassert>
#include <cstdio>
#include <map>
#define FASSERT_BOUNDS(lo,hi,v) assert((v)>=(lo)&&(v)<(hi))
typedef int UnitTypes;typedef int UnitAITypes;
enum{NO_UNIT=-1,NUM_UNITAI_TYPES=5};
int activeMap=0;
#define CURRENT_MAP activeMap
struct Info{int volume;int getBaseCargoVolume()const{return volume;}};
struct Globals{Info info[5];int getNumBuildInfos()const{return 12;}const Info&getUnitInfo(int u)const{return info[u];}}GC;
struct CvPlayer{
 mutable std::map<int,int>m_canHaveBuilder;mutable int searches;int best[2][5];
 int getBestUnitType(int role)const{++searches;return best[CURRENT_MAP][role];}
 int getBestUnitTypeCargoVolume(int)const;
};
'''+function(source,'int CvPlayer::getBestUnitTypeCargoVolume(')+r'''
int main(){CvPlayer p;p.searches=0;long fresh=0;
 for(int turn=0;turn<1000;++turn){p.m_canHaveBuilder.clear();
  for(int b=0;b<12;++b)p.m_canHaveBuilder[b]=b%3==0?-1:(b%3==1?-2:0);
  auto builders=p.m_canHaveBuilder;
  for(int role=0;role<5;++role){GC.info[role].volume=(turn+role)%201;p.best[0][role]=role;p.best[1][role]=NO_UNIT;}
  p.best[0][4]=NO_UNIT;int before=p.searches;
  for(int q=0;q<100;++q)for(int role=0;role<5;++role){int expected=role==4?0:GC.info[role].volume;assert(p.getBestUnitTypeCargoVolume(role)==expected);++fresh;}
  assert(p.searches==before+5);
  for(auto it=builders.begin();it!=builders.end();++it)assert(p.m_canHaveBuilder[it->first]==it->second);
  // This is a planning estimate: same-turn availability changes wait for clear.
  int estimate=p.getBestUnitTypeCargoVolume(0);
  activeMap=1;assert(p.getBestUnitTypeCargoVolume(0)==0);
  activeMap=0;assert(p.getBestUnitTypeCargoVolume(0)==estimate);
  p.best[0][0]=NO_UNIT;assert(p.getBestUnitTypeCargoVolume(0)==estimate);
  p.m_canHaveBuilder.clear();assert(p.getBestUnitTypeCargoVolume(0)==0);
 }
 assert(p.searches==7000);
 printf("PASS 500000 cargo queries: one choice per map/role/lifetime, no overlap with builder sentinels or unit IDs, empty role and explicit refresh; full selections %ld -> %d\n",fresh,p.searches);
}
'''
assert 'm_canHaveBuilder.clear()' in function(source,'void CvPlayer::reset(')
compile_and_run(code,'cargo_capability_cache')
