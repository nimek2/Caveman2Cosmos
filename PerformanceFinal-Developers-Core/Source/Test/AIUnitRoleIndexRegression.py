"""Execute the real lazy getter with role/add/delete/map invalidations."""
from PerformancePortTestSupport import ROOT, function, compile_and_run
header=(ROOT/'Sources/AIUnitRoleIndex.h').read_text()
player=(ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
enum {NUM_UNITAI_TYPES=16};typedef int UnitAITypes;int currentMap=0;
#define CURRENT_MAP currentMap
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
static long scans=0;
struct CvUnit {int id,role;int AI_getUnitAIType()const{++scans;return role;}};
'''+header+r'''
struct CvPlayer {mutable AIUnitRoleIndex m_unitRoleCandidates;std::vector<CvUnit*> maps[3];
 const std::vector<CvUnit*>& units()const{return maps[CURRENT_MAP];}
 const std::vector<CvUnit*>& getUnitsByAIRole(UnitAITypes)const;
 void invalidateUnitRoleCandidates()const{m_unitRoleCandidates.invalidate();}
};
'''+function(player,'const std::vector<CvUnit*>& CvPlayer::getUnitsByAIRole(')+r'''
static unsigned seed=193;int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
int main(){CvPlayer owners[2];std::vector<CvUnit> units(600);
 for(int i=0;i<600;++i){units[i].id=i;units[i].role=i%16;owners[i%2].maps[i%3].push_back(&units[i]);}
 long queries=0,referenceScans=0;
 for(int step=0;step<24000;++step){
  CvPlayer& owner=owners[rnd(2)];currentMap=rnd(3);
  if(step%9==0&&!owner.maps[currentMap].empty()){owner.maps[currentMap][rnd(owner.maps[currentMap].size())]->role=rnd(16);owner.invalidateUnitRoleCandidates();}
  if(step%11==0&&!owner.maps[currentMap].empty()){
   CvUnit* unit=owner.maps[currentMap].back();owner.invalidateUnitRoleCandidates();owner.maps[currentMap].pop_back();
   CvPlayer& other=owners[&owner==owners?1:0];other.invalidateUnitRoleCandidates();other.maps[currentMap].insert(other.maps[currentMap].begin(),unit);
  }
  if(step%97==0){owners[0].invalidateUnitRoleCandidates();owners[1].invalidateUnitRoleCandidates();}
  for(int repeat=0;repeat<8;++repeat){int role=rnd(18)-1;std::vector<CvUnit*> expected;
   for(size_t i=0;i<owner.units().size();++i){++referenceScans;if(role>=0&&role<16&&owner.units()[i]->role==role)expected.push_back(owner.units()[i]);}
   const std::vector<CvUnit*>& result=owner.getUnitsByAIRole(role);assert(result==expected);++queries;
  }
 }
 printf("PASS %ld actual role getter queries: identical membership/order, creation/deletion/transfer equivalents, role changes, reset and three maps\n",queries);
 printf("CONTROLLED role scans %ld -> %ld; sizeof index=%u, pointers=%u bytes; no save fields\n",referenceScans,scans,(unsigned)sizeof(AIUnitRoleIndex),(unsigned)sizeof(CvUnit*));
}
'''
if __name__=='__main__':
    for sig in ('void CvPlayer::uninit(', 'void CvPlayer::read(', 'CvUnit* CvPlayer::addUnit(', 'void CvPlayer::deleteUnit('):
        assert 'invalidateUnitRoleCandidates();' in function(player,sig)
    ai=(ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
    assert 'invalidateUnitRoleCandidates();' in function(ai,'void CvPlayerAI::AI_changeNumAIUnits(')
    source=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
    assert 'getUnitsByAIRole(eUnitAI)' in function(source,'bool CvUnitAI::AI_load(')
    compile_and_run(fixture,'ai_unit_role_index')
