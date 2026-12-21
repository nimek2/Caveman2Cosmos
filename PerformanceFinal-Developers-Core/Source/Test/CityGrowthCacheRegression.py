"""Actual growth accumulator and rebuild, compared with the full XML scan."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

old = subprocess.check_output(['git','show','674b5dca7:Sources/CvCity.cpp'],cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvCity.cpp').read_text(encoding='latin1')
code = r'''
#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
#include <map>
#include "PortableGrowthMath.h"
#define PROFILE_FUNC()
typedef int BuildingTypes;
struct BuiltBuildingData{};
int probes=0;
struct Info {int growth;int getPopulationgrowthratepercentage()const{return growth;}};
struct Globals {std::vector<Info> buildings;int getNumBuildingInfos()const{return int(buildings.size());}
 const Info& getBuildingInfo(int i)const{return buildings[i];}} GC;
struct CvCity {
 float m_fPopulationgrowthratepercentageLog;
 bool m_bPopulationGrowthRateDirty;
 std::map<BuildingTypes,BuiltBuildingData> m_buildingLedger;
 std::vector<bool> disabled;
 bool isActiveBuilding(int b)const{++probes;return m_buildingLedger.count(b)&&!disabled[b];}
 void legacy();void recalculatePopulationgrowthratepercentage();
 void changePopulationgrowthratepercentage(int,bool);
};
'''
code += function(old,'void CvCity::recalculatePopulationgrowthratepercentage()').replace('CvCity::recalculatePopulationgrowthratepercentage','CvCity::legacy')+'\n'
code += function(new,'void CvCity::recalculatePopulationgrowthratepercentage()')+'\n'
code += function(new,'void CvCity::changePopulationgrowthratepercentage(')+r'''
unsigned state=8711;int rnd(int n){state=state*1664525u+1013904223u;return(state>>8)%n;}
int main(){GC.buildings.resize(6000);for(int b=0;b<6000;++b)GC.buildings[b].growth=rnd(15)?0:rnd(40)-20;
 CvCity a,b;a.m_fPopulationgrowthratepercentageLog=b.m_fPopulationgrowthratepercentageLog=0;
 a.m_bPopulationGrowthRateDirty=b.m_bPopulationGrowthRateDirty=true;
 a.disabled.assign(6000,false);b.disabled=a.disabled;
 long fullProbes=0,cachedProbes=0,reused=0;
 for(int step=0;step<16000;++step){int id=rnd(6000),event=rnd(8),delta=GC.buildings[id].growth;
  if(event==0){a.m_buildingLedger[id]=b.m_buildingLedger[id]=BuiltBuildingData();if(delta)b.m_bPopulationGrowthRateDirty=true;}
  else if(event==1){a.m_buildingLedger.erase(id);b.m_buildingLedger.erase(id);if(delta)b.m_bPopulationGrowthRateDirty=true;}
  else if(event==2){bool off=!b.disabled[id];a.disabled[id]=b.disabled[id]=off;if(delta)b.m_bPopulationGrowthRateDirty=true;}
  else if(event==3){ // Existing incremental building/religious processing.
   a.changePopulationgrowthratepercentage(delta,true);b.changePopulationgrowthratepercentage(delta,true);
  }else if(event==4){ // Load/reset/modifier recalculation must rebuild even without buildings changing.
   a.m_fPopulationgrowthratepercentageLog=b.m_fPopulationgrowthratepercentageLog=0;b.m_bPopulationGrowthRateDirty=true;
  }
  bool dirty=b.m_bPopulationGrowthRateDirty;
  probes=0;a.legacy();fullProbes+=probes;
  probes=0;b.recalculatePopulationgrowthratepercentage();cachedProbes+=probes;
  assert(std::memcmp(&a.m_fPopulationgrowthratepercentageLog,&b.m_fPopulationgrowthratepercentageLog,sizeof(float))==0);
  assert(!b.m_bPopulationGrowthRateDirty);
  if(!dirty){assert(probes==0);++reused;}
 }
 assert(reused>3000&&cachedProbes<fullProbes/3);
 printf("PASS 16000 actual growth rebuilds: identical float bits and ascending accumulation; %ld unchanged reuses; building probes %ld -> %ld\n",reused,fullProbes,cachedProbes);
}
'''
# Notifications also cover disabled changes without processBuilding and ledger edits.
for sig in ('void CvCity::setDisabledBuilding(', 'void CvCity::alterBuildingLedger('):
    assert 'm_bPopulationGrowthRateDirty = true' in function(new,sig)
assert 'm_bPopulationGrowthRateDirty = true' in function(new,'void CvCity::clearModifierTotals()')
assert 'm_bPopulationGrowthRateDirty = true' in function(new,'void CvCity::reset(')
compile_and_run(code,'city_growth_cache')
