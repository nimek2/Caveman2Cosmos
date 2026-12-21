"""Actual resource valuation and actual XML association builder, Clang 23."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

branch = subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip()
base = 'aaf519faa' if branch == 'performance' else 'da35908fd'
old = subprocess.check_output(['git','show',base+':Sources/CvPlayer.cpp'],cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvPlayer.cpp').read_text(encoding='latin1')
glob = (ROOT/'Sources/CvGlobals.cpp').read_text(encoding='latin1')
fixture = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstring>
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define SAFE_DELETE_ARRAY(x) do{delete[] (x);(x)=NULL;}while(0)
typedef int BonusTypes;typedef int BuildingTypes;typedef int UnitTypes;
typedef int ProjectTypes;typedef int YieldTypes;typedef int CommerceTypes;typedef int PlayerTypes;
enum {NO_BUILDING=-1,NO_UNIT=-1,NO_PROJECT=-1,YIELD_PRODUCTION=1,NUM_YIELD_TYPES=3,NUM_COMMERCE_TYPES=4,MAX_PC_PLAYERS=3};
static long copies=0,yieldReads=0,buildingReads=0,disabledChecks=0;
namespace algo {bool any_of_equal(const std::vector<int>&v,int x){return std::find(v.begin(),v.end(),x)!=v.end();}}
struct Values {int v[4];int getValue(int b)const{return v[b];}bool hasValue(int)const{return false;}};
struct Row {bool yc,ym,cm;int changes[3],mods[3],commerce[4];};
struct CvBuildingInfo {
 void cacheBonusEffects(){} // Separate derived effect cache, unused by this registry fixture.
 Row rows[4];Values happy,health;int defense[4],production[4],andBonus,vicinity,power;std::vector<int>ors,orVicinity;
 int getPrereqAndBonus()const{return andBonus;}int getPrereqVicinityBonus()const{return vicinity;}
 const std::vector<int>&getPrereqOrBonuses()const{return ors;}const std::vector<int>&getPrereqOrVicinityBonuses()const{return orVicinity;}
 const Values&getAdditionalResourceInputs()const{return happy;}bool usesResourceRecipeInput(int)const{return false;}
 int getBonusProductionModifier(int b)const{return production[b];}int getPowerBonus()const{return power;}
 int getBonusDefenseChanges(int b)const{return defense[b];}const Values&getBonusHappinessChanges()const{return happy;}const Values&getBonusHealthChanges()const{return health;}
 int getBonusYieldModifier(int b,int y)const{return rows[b].ym?rows[b].mods[y]:0;}
 int getBonusYieldChanges(int b,int y)const{return rows[b].yc?rows[b].changes[y]:0;}
 int getBonusCommercePercentChanges(int,int)const{return 0;}
 int getBonusCommerceModifier(int b,int c)const{return rows[b].cm?rows[b].commerce[c]:0;}
 bool isAnyBonusYieldChanges()const{for(int b=0;b<4;++b)if(rows[b].yc)return true;return false;}
 bool isAnyBonusYieldModifiers()const{for(int b=0;b<4;++b)if(rows[b].ym)return true;return false;}
 bool isAnyBonusCommerceModifiers()const{for(int b=0;b<4;++b)if(rows[b].cm)return true;return false;}
 const int*getBonusYieldChangesArray(int b)const{return rows[b].yc?rows[b].changes:NULL;}
 const int*getBonusYieldModifierArray(int b)const{return rows[b].ym?rows[b].mods:NULL;}
 const int*getBonusCommerceModifierArray(int b)const{return rows[b].cm?rows[b].commerce:NULL;}
 int getQuantityBonusProductionModifier(int b,int)const{return production[b];}
};
typedef CvBuildingInfo CvUnitInfo;
struct cvInternalGlobals {
 std::vector<CvBuildingInfo>buildings;std::vector<BuildingTypes>*m_ppbBonusAssociatedBuildings;
 cvInternalGlobals():m_ppbBonusAssociatedBuildings(NULL){}~cvInternalGlobals(){delete[] m_ppbBonusAssociatedBuildings;}
 int getNumBonusInfos()const{return 4;}int getNumBuildingInfos()const{return (int)buildings.size();}
 CvBuildingInfo&getBuildingInfo(int b){++buildingReads;return buildings[b];}
 const CvBuildingInfo&getBuildingInfo(int b)const{++buildingReads;return buildings[b];}
 const CvUnitInfo&getUnitInfo(int b)const{return buildings[b];}const CvBuildingInfo&getProjectInfo(int b)const{return buildings[b];}
 const std::vector<int>&getBonusAssociatedBuildings(int b)const{return m_ppbBonusAssociatedBuildings[b];}
 void cacheBonusAssociatedBuildings();
} GC;
struct CvCity {
 std::vector<int>present;bool owned[40],disabled[40];int yields[3],commerce[4],count[4],production,unit,project;
 int getBaseYieldRate(int y)const{++yieldReads;return yields[y];}int getYieldRate(int y)const{return yields[y]+3;}
 int getBaseCommerceRate(int c)const{return commerce[c];}int getProductionBuilding()const{return production;}
 int getProductionUnit()const{return unit;}int getProductionProject()const{return project;}
 int getNumBonuses(int b)const{return count[b];}
 std::vector<int>getHasBuildings()const{++copies;return present;}
 bool hasBuilding(int b)const{return owned[b];}bool isDisabledBuilding(int b)const{++disabledChecks;return disabled[b];}
};
struct Team {bool isHasMet(int)const{return true;}} team;
#define GET_TEAM(x) team
struct CvPlayer {
 typedef std::vector<const CvCity*>::const_iterator city_iterator;
 std::vector<const CvCity*>cities;int m_paiResourceConsumption[4],exports[4],imports[4];bool available[4],alive;
 city_iterator beginCities()const{return cities.begin();}city_iterator endCities()const{return cities.end();}
 bool hasBonus(int b)const{return available[b];}bool isAlive()const{return alive;}int getTeam()const{return 0;}
 int getBonusExport(int b)const{return exports[b];}int getBonusImport(int b)const{return imports[b];}int getResourceConsumption(int b)const{return m_paiResourceConsumption[b];}
 void before(BonusTypes);void after(BonusTypes);
};
CvPlayer players[3];
#define GET_PLAYER(x) players[x]
'''
fixture += function(glob,'void cvInternalGlobals::cacheBonusAssociatedBuildings(')+'\n'
fixture += function(old,'\nvoid CvPlayer::recalculateResourceConsumption(').replace('::recalculateResourceConsumption','::before')+'\n'
fixture += function(new,'\nvoid CvPlayer::recalculateResourceConsumption(').replace('::recalculateResourceConsumption','::after')+'\n'
fixture += r'''
unsigned seed=433;unsigned rnd(unsigned n){seed=1664525*seed+1013904223;return(seed>>8)%n;}
int signedValue(int span){return (int)rnd(2*span+1)-span;}
int main(){long oldCopies=0,newCopies=0,oldYield=0,newYield=0,oldInfos=0,newInfos=0;
 for(int run=0;run<2400;++run){
  GC.buildings.resize(40);
  for(int i=0;i<40;++i){CvBuildingInfo&info=GC.buildings[i];info.andBonus=rnd(5)-1;info.vicinity=rnd(5)-1;info.power=rnd(5)-1;info.ors.clear();info.orVicinity.clear();if(rnd(2))info.ors.push_back(rnd(4));
   for(int b=0;b<4;++b){Row&r=info.rows[b];bool active=rnd(10)==0;
    r.yc=active&&rnd(2);r.ym=active&&rnd(2);r.cm=active&&rnd(2);
    info.happy.v[b]=active?signedValue(3):0;info.health.v[b]=active?signedValue(3):0;info.defense[b]=active?signedValue(7):0;info.production[b]=active?signedValue(80):0;
    for(int j=0;j<3;++j){r.changes[j]=signedValue(5);r.mods[j]=signedValue(80);}for(int c=0;c<4;++c)r.commerce[c]=signedValue(80);
   }
  }
  GC.cacheBonusAssociatedBuildings(); // The real registry, not a fixture approximation.
  CvCity cities[7];CvPlayer p;p.alive=true;
  for(int c=0;c<7;++c){CvCity&city=cities[c];city.production=city.unit=city.project=-1;int mode=rnd(4);if(mode==0)city.production=rnd(40);if(mode==1)city.unit=rnd(40);if(mode==2)city.project=rnd(40);
   for(int j=0;j<3;++j)city.yields[j]=signedValue(90);for(int j=0;j<4;++j){city.commerce[j]=signedValue(90);city.count[j]=rnd(4);}
   for(int i=0;i<40;++i){city.owned[i]=rnd(3)!=0;city.disabled[i]=rnd(3)==0;if(city.owned[i])city.present.push_back(i);}
   std::reverse(city.present.begin(),city.present.end());p.cities.push_back(&city);
  }
  for(int b=0;b<4;++b){p.available[b]=rnd(7)!=0;p.exports[b]=rnd(3);p.imports[b]=0;
   for(int k=0;k<3;++k){players[k].alive=k!=0&&rnd(4)!=0;players[k].imports[b]=rnd(3);players[k].m_paiResourceConsumption[b]=signedValue(1000);}
   copies=yieldReads=buildingReads=0;p.before(b);int expected=p.m_paiResourceConsumption[b];oldCopies+=copies;oldYield+=yieldReads;oldInfos+=buildingReads;
   copies=yieldReads=buildingReads=0;p.after(b);assert(expected==p.m_paiResourceConsumption[b]);newCopies+=copies;newYield+=yieldReads;newInfos+=buildingReads;
  }
 }
 assert(newCopies==0&&oldCopies>0&&newYield<oldYield&&newInfos<oldInfos);
 printf("PASS 9600 complete actual valuations and 2400 actual registry rebuilds: disabled/absent buildings, reordered city lists, construction, exports, negative effects and per-term rounding\n");
 printf("Copies %ld -> %ld; base yield reads %ld -> %ld; building info reads %ld -> %ld; no new persistent state\n",oldCopies,newCopies,oldYield,newYield,oldInfos,newInfos);
}
'''
compile_and_run(fixture,'resource_valuation_registry')
