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
    unit = 'iI' if source is before else 'eUnit'
    relevant = 'if (bUnitIsEnabler || kUnit.conditional || grantsBonus(eBuilding,kUnit)) ' if source is before else ''
    return source[start:end] + relevant + 'result.push_back(2*' + unit + '+bUnitIsEnabler); } }\n'

old_loop = loop(before, 'for (int iI = 0; iI < GC.getNumUnitInfos(); iI++)')
new_loop = loop(after, 'BuildingEnablementCandidates<UnitTypes> candidates')
index = function((ROOT/'Sources/CvGlobals.cpp').read_text(encoding='latin1'), 'void cvInternalGlobals::cacheAIUnitUnlocks()')
fixture = r'''
#include <algorithm>
#include <vector>
#include "BuildingEnablementCandidates.h"
#include <cassert>
#include <cstdio>
#define AI_PERF_SCOPE(x)
#define foreach_(item,seq) for(size_t ix=0;ix<(seq).size();++ix) for(bool once=true;once;once=false) for(item=(seq)[ix];once;once=false)
typedef int UnitTypes;typedef int TechTypes;typedef int BuildingTypes;
typedef int BonusTypes;typedef std::pair<int,int> BonusModifier;
struct CvBuildingInfo {
 std::vector<BonusModifier> grants;
 const std::vector<BonusModifier>& getFreeBonuses()const{return grants;}
};
struct CvUnitInfo {
 bool conditional;int bonus;std::vector<int> options;
 bool getTrainCondition()const{return conditional;}
 int getPrereqAndBonus()const{return bonus;}
 const std::vector<int>& getPrereqOrBonuses()const{return options;}
 int tech;std::vector<int> prereqs;
 int getPrereqAndTech()const{return tech;}
 int getNumPrereqAndBuildings()const{return (int)prereqs.size();}
 int getPrereqAndBuilding(int i)const{return prereqs[i];}
 bool isPrereqAndBuilding(int b)const{
  for(size_t i=0;i<prereqs.size();++i)if(prereqs[i]==b)return true;return false;
 }
};
struct Globals {
 CvBuildingInfo buildings[48];
 std::vector<std::vector<int> > m_aiRequiredBuildingUnits,m_aiEnabledUnits;
 std::vector<int> m_aiConditionalUnits;
 int getNumBonusInfos()const{return 24;}
 int getNumBuildingInfos()const{return 48;}
 const CvBuildingInfo& getBuildingInfo(int b)const{return buildings[b];}
 const std::vector<int>& getAIEnabledUnits(int b)const{return m_aiEnabledUnits[b];}
 const std::vector<int>& getAIConditionalUnits()const{return m_aiConditionalUnits;}
 void cacheAIUnitUnlocks();
 std::vector<CvUnitInfo> units;
 int getNumUnitInfos()const{return (int)units.size();}
 const CvUnitInfo& getUnitInfo(int u)const{return units[u];}
}GC;
INDEX_BODY
bool grantsBonus(int b,const CvUnitInfo& unit){
 for(const auto& grant:GC.buildings[b].grants)
  if(grant.first==unit.bonus || std::find(unit.options.begin(),unit.options.end(),grant.first)!=unit.options.end())return true;
 return false;
}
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
  GC.m_aiRequiredBuildingUnits.assign(48,std::vector<int>());
  for(auto& building:GC.buildings){
   building.grants.clear();
   for(int j=draw(4);j>0;--j)building.grants.push_back(BonusModifier(draw(24),1));
  }
  GC.units.resize(60+draw(220));
  for(size_t u=0;u<GC.units.size();++u){
   CvUnitInfo& info=GC.units[u];info.tech=draw(49)-1;info.prereqs.clear();
   info.conditional=draw(10)==0;info.bonus=draw(25)-1;info.options.clear();
   for(int j=draw(4);j>0;--j)info.options.push_back(draw(24));
   for(int j=draw(6);j>0;--j){
    int b=draw(48);
    if(!info.isPrereqAndBuilding(b))GC.m_aiRequiredBuildingUnits[b].push_back((int)u);
    info.prereqs.push_back(b);
   }
  }
  GC.cacheAIUnitUnlocks();
  for(int j=0;j<18;++j){
   const int eBuilding=draw(48);
   team.checks=0;std::vector<int> reference;
   {std::vector<int>& result=reference; OLD_LOOP }
   prior+=team.checks;
   team.checks=0;std::vector<int> result;
   NEW_LOOP
   current+=team.checks;
   assert(result==reference);
  }
 }
 assert(current<prior);
 printf("PASS 14400 ordered unit-unlock inputs (no eligibility/order changes); team technology queries %u -> %u\n",prior,current);
}
'''
compile_and_run(fixture.replace('INDEX_BODY', index.replace('cvInternalGlobals::', 'Globals::'))
                .replace('OLD_LOOP', old_loop).replace('NEW_LOOP', new_loop), 'city_building_unit_unlocks')
