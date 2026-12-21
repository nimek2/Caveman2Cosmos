"""Compare the actual unit preconditions and their order across building scores."""
import subprocess
from NativeRegression import ROOT, compile_and_run, function

path = 'Sources/CvCityAI.cpp'
signature = 'void CvCityAI::CalculateAllBuildingValues('
before = function(subprocess.check_output(['git', 'show', 'd8a529302:' + path], cwd=ROOT).decode('latin1'), signature)
after = function((ROOT / path).read_text(encoding='latin1'), signature)

def loop(source, anchor):
    start = source.index(anchor, source.index('if ((!bDevelopingCity || bCapital) && kBuilding.EnablesUnits())'))
    end = source.index('// check if this building enables the train condition', start)
    return source[start:end] + 'result.push_back(2*iI+bUnitIsEnabler); } }\n'

old_loop = loop(before, 'for (int iI = 0; iI < GC.getNumUnitInfos(); iI++)')
new_loop = loop(after, 'foreach_(const UnitTypes eUnit, techEligibleUnits)')
init = function(after, 'if (!techEligibleUnitsReady)')
declarations = after[after.index('std::vector<UnitTypes> techEligibleUnits;'):after.index('bool techEligibleUnitsReady = false;') + len('bool techEligibleUnitsReady = false;')]
fixture = r'''
#include <vector>
#include <cassert>
#include <cstdio>
#define AI_PERF_SCOPE(x)
#define foreach_(item,seq) for(size_t ix=0;ix<(seq).size();++ix) for(bool once=true;once;once=false) for(item=(seq)[ix];once;once=false)
typedef int UnitTypes;typedef int TechTypes;typedef int BuildingTypes;
struct CvUnitInfo {
 int tech;std::vector<int> prereqs;
 int getPrereqAndTech()const{return tech;}
 int getNumPrereqAndBuildings()const{return (int)prereqs.size();}
 int getPrereqAndBuilding(int i)const{return prereqs[i];}
 bool isPrereqAndBuilding(int b)const{
  for(size_t i=0;i<prereqs.size();++i)if(prereqs[i]==b)return true;return false;
 }
};
struct Globals {
 std::vector<CvUnitInfo> units;
 int getNumUnitInfos()const{return (int)units.size();}
 const CvUnitInfo& getUnitInfo(int u)const{return units[u];}
}GC;
struct Team {
 bool techs[48];mutable int checks;
 bool isHasTech(int t)const{++checks;return t<0||techs[t];}
}team;
bool activeBuildings[48];
bool isActiveBuilding(int b){return activeBuildings[b];}
unsigned seed=28829;
int draw(int n){seed=1664525u*seed+1013904223u;return (seed>>12)%n;}
int main(){
 unsigned prior=0,current=0;
 for(int round=0;round<800;++round){
  for(int t=0;t<48;++t){team.techs[t]=draw(5)<round%5;activeBuildings[t]=draw(3)==0;}
  GC.units.resize(60+draw(220));
  for(size_t u=0;u<GC.units.size();++u){
   CvUnitInfo& info=GC.units[u];info.tech=draw(49)-1;info.prereqs.clear();
   for(int j=draw(6);j>0;--j)info.prereqs.push_back(draw(48));
  }
  DECLARATIONS
  for(int j=0;j<18;++j){
   const int eBuilding=draw(48);
   team.checks=0;std::vector<int> reference;
   {std::vector<int>& result=reference; OLD_LOOP }
   prior+=team.checks;
   team.checks=0;std::vector<int> result;
   INIT_INDEX
   NEW_LOOP
   current+=team.checks;
   assert(result==reference);
  }
 }
 assert(current*18==prior);
 printf("PASS 14400 ordered unit-unlock inputs (no eligibility/order changes); team technology queries %u -> %u\n",prior,current);
}
'''
compile_and_run(fixture.replace('DECLARATIONS', declarations).replace('OLD_LOOP', old_loop)
                .replace('INIT_INDEX', init).replace('NEW_LOOP', new_loop), 'city_building_unit_unlocks')
