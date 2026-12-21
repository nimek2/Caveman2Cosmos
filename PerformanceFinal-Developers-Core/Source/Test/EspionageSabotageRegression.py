"""Production building-candidate loop vs the old loop, including mixed missions."""
from EspionageMissionCostRegression import previous
from NativeRegression import ROOT, compile_and_run, function

ai = (ROOT/'Sources/CvPlayerAI.cpp').read_text()
old = previous('CvPlayerAI.cpp')
predicate = function(ai, 'bool usesBuildingSabotageCost(')
eligibility = function((ROOT/'Sources/CvPlayer.cpp').read_text(), 'bool CvPlayer::canSpyDestroyBuilding(')


def candidate_loop(text, name):
    whole = function(text, 'EspionageMissionTypes CvPlayerAI::AI_bestPlotEspionage(')
    body = whole[whole.index('//Destroy Building.'):]
    loop = function(body, 'for (int iMission =')
    return '''int CvPlayer::'''+name+'''(CvPlot* pSpyPlot) const {
 CvCity* pCity=pSpyPlot->getPlotCity();int iBestValue=20;
 int eBestMission=-1,eTargetPlayer=-1,iData=-1;CvPlot* pPlot=0;
 '''+loop+'''
 return iData;
}
'''


fixture = r'''
#include <vector>
#include <cassert>
#include <cstdio>
typedef int EspionageMissionTypes;typedef int BuildingTypes;typedef int PlayerTypes;
#define foreach_(decl,range) for(size_t fi=0;fi<(range).size();++fi) for(bool once=true;once;) for(decl=(range)[fi];once;once=false)
struct CvEspionageMissionInfo {
 unsigned bits;
 int getDestroyBuildingCostFactor()const{return bits&256?1:0;}
 int getStealTreasuryTypes()const{return bits&1?1:0;}
 int getBuyTechCostFactor()const{return bits&2?1:0;}
 int getSwitchCivicCostFactor()const{return bits&4?1:0;}
 int getSwitchReligionCostFactor()const{return bits&8?1:0;}
 int getDestroyUnitCostFactor()const{return bits&16?1:0;}
 int getDestroyProjectCostFactor()const{return bits&32?1:0;}
 int getDestroyProductionCostFactor()const{return bits&64?1:0;}
 int getBuyUnitCostFactor()const{return bits&128?1:0;}
};
struct CvBuildingInfo {int cost;bool limited;int getProductionCost()const{return cost;}};
struct Globals {
 CvEspionageMissionInfo missions[2];CvBuildingInfo buildings[8];
 int getNumEspionageMissionInfos()const{return 2;}
 const CvEspionageMissionInfo& getEspionageMissionInfo(int i)const{return missions[i];}
 const CvBuildingInfo& getBuildingInfo(int i)const{return buildings[i];}
} GC;
bool isLimitedWonder(int b){return GC.buildings[b].limited;}
struct CvCity {
 std::vector<int> buildings;unsigned disabled;
 const std::vector<int>& getHasBuildings()const{return buildings;}
 bool isDisabledBuilding(int b)const{return (disabled&(1u<<b))!=0;}
};
struct CvPlot {CvCity* city;int getOwner()const{return 1;}CvCity* getPlotCity()const{return city;}};
int valuationCalls=0,buildingValueCalls=0;unsigned rng=0;
std::vector<int> accepted;
struct CvPlayer {
 bool canSpyDestroyBuilding(PlayerTypes,BuildingTypes)const;
 int oldCandidates(CvPlot*)const;int newCandidates(CvPlot*)const;
 int AI_espionageVal(int,int mission,CvPlot* plot,int building)const{
  ++valuationCalls;
  // Independent base-cost priority oracle: an earlier effect is legal even
  // if a simultaneously flagged building effect has an ineligible target.
  unsigned effects=GC.missions[mission].bits;
  if(!(effects&255) && (!canSpyDestroyBuilding(1,building)||plot->city->isDisabledBuilding(building)))return 0;
  accepted.push_back(mission*8+building);
  ++buildingValueCalls;rng=rng*1664525u+1013904223u;
  return 21+int((rng>>16)%97);
 }
};
'''+predicate+'\n'+eligibility+'\n'+candidate_loop(old, 'oldCandidates')+candidate_loop(ai, 'newCandidates')+r'''
int main(){
 CvPlayer player;CvCity city;CvPlot plot;plot.city=&city;
 int costs[]={-1,0,1,2,20,100,400,1};
 for(int i=0;i<8;++i){city.buildings.push_back(i);GC.buildings[i].cost=costs[i];GC.buildings[i].limited=i>=6;}
 long cases=0,saved=0;
 for(unsigned bits=0;bits<512;++bits){
  CvEspionageMissionInfo& mission=GC.missions[0];mission.bits=bits;
  assert(usesBuildingSabotageCost(mission)==((bits&256)!=0&&(bits&255)==0));
  GC.missions[1].bits=256;
  for(unsigned disabled=0;disabled<256;++disabled){
   city.disabled=disabled;accepted.clear();valuationCalls=buildingValueCalls=0;rng=47;
   int expected=player.oldCandidates(&plot),oldCalls=valuationCalls,oldValues=buildingValueCalls;
   unsigned oldRng=rng;std::vector<int> oldAccepted=accepted;
   accepted.clear();valuationCalls=buildingValueCalls=0;rng=47;
   assert(player.newCandidates(&plot)==expected&&rng==oldRng&&accepted==oldAccepted&&buildingValueCalls==oldValues);
   assert(valuationCalls<=oldCalls);saved+=oldCalls-valuationCalls;++cases;
  }
 }
 assert(saved>0);
 printf("PASS %ld sabotage candidate comparisons; %ld redundant valuations skipped; same best target, accepted order and RNG, including mixed effects.\n",cases,saved);
}
'''

if __name__ == '__main__':
    compile_and_run(fixture, 'EspionageSabotageRegression')
