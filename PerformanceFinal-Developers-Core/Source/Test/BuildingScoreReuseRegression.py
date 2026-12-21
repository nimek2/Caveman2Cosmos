"""Compare actual indexed dependency scores and commerce outputs with the prior loops."""
import re
import subprocess
from NativeRegression import ROOT, compile_and_run, function

path = 'Sources/CvCityAI.cpp'
old = subprocess.check_output(['git', 'show', 'c9a5da378:' + path], cwd=ROOT).decode('latin1')
new = (ROOT / path).read_text(encoding='latin1')
signature = 'void CvCityAI::CalculateAllBuildingValues('
old, new = [function(source, signature) for source in (old, new)]
globals_cpp = (ROOT / 'Sources/CvGlobals.cpp').read_text(encoding='latin1')
index = function(globals_cpp, 'void cvInternalGlobals::cacheAIBuildingScoreDependencies()')
unit_index = index[index.index('const int numBuildings'):index.index('for (int i = 0; i < numBuildings; ++i)')]
building_index = function(index, 'foreach_(const BuildingModifier2& requirement, info.getPrereqNumOfBuildings())')

def dependencies(src):
    start = src.index('int religiousBuildingValue = 0;')
    end = src.index('if (kBuilding.getVoteSourceType()', start)
    code = src[start:end].rstrip()
    if 'CITY_BUILD_COUNT_PREREQ_VISITS' in code:
        code = code.rsplit('}', 1)[0]
    return code

def commerce(src):
    start = src.index('int iValue = (\n', src.index('BUILDINGFOCUSINDEX_PRODUCTION,\n\t\t\t\tAI_getBuildingProductionValue('))
    end = src.index('if (!isHuman())', start)
    code = src[start:end]
    if 'directValues' in code:
        code = 'int directValues[NUM_COMMERCE_TYPES];\n' + code.rsplit('}', 1)[0]
    else:
        code = code.replace('valuesCache->AccumulateToAny(iValue, false);\n\t\t\t}', 'valuesCache->AccumulateToAny(iValue, false);')
    return code

method = 'int CvCityAI::AI_getBuildingCommerceValue'
old_method = function(subprocess.check_output(['git', 'show', 'c9a5da378:' + path], cwd=ROOT).decode('latin1'), method)
new_method = function((ROOT / path).read_text(encoding='latin1'), method)
params = re.search(r'\((.*?)\)\s*const\s*\{', new_method, re.S)[1]
old_params = params.replace(', int* directValues', '')
fixture = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstdio>
#include <utility>
#include <vector>
#define AI_PERF_COUNT(x,y)
#define PROFILE_FUNC()
#define MAX_INT INT_MAX
#define foreach_(item,seq) for(size_t ii=0;ii<(seq).size();++ii) for(bool once=true;once;once=false) for(item=(seq)[ii];once;once=false)
typedef int BuildingTypes;typedef int UnitTypes;typedef int ReligionTypes;typedef int CommerceTypes;
typedef std::pair<int,int> BuildingModifier2;typedef std::pair<int,int> ReligionModifier;
enum {YIELD_COMMERCE=2};
enum {COMMERCE_GOLD,COMMERCE_RESEARCH,COMMERCE_CULTURE,COMMERCE_ESPIONAGE,NUM_COMMERCE_TYPES,
      NO_VOTESOURCE=-1,NO_RELIGION=-1,BUILDINGFOCUSINDEX_GOLD=0,BUILDINGFOCUSINDEX_RESEARCH,BUILDINGFOCUSINDEX_CULTURE,
      BUILDINGFOCUSINDEX_BIGCULTURE,BUILDINGFOCUSINDEX_ESPIONAGE};
unsigned seed=41237;
int draw(int n){seed=1664525u*seed+1013904223u;return (seed>>13)%n;}
struct CvUnitInfo {
 std::vector<int> required;int role,religion;
 int getNumPrereqAndBuildings()const{return (int)required.size();}
 int getPrereqAndBuilding(int j)const{return required[j];}
 bool isPrereqAndBuilding(int b)const{return std::find(required.begin(),required.end(),b)!=required.end();}
 int getDefaultUnitAIType()const{return role;}
 int getPrereqReligion()const{return religion;}
 bool getReligionSpreads(int r)const{return (r+role)%2==0;}
};
struct CvBuildingInfo{
 std::vector<BuildingModifier2> required;
 int commerce,weight,faith;
 const std::vector<BuildingModifier2>& getPrereqNumOfBuildings()const{return required;}
 int getCommerceModifier(int)const{return commerce;}
 int getSpecialistCommerceChange(int s,int c)const{return (weight+c+s)%5-2;}
 std::vector<ReligionModifier> getReligionChanges()const{return std::vector<ReligionModifier>(1,ReligionModifier(faith,weight));}
 int getVoteSourceType()const{return faith-1;}
};
long unitVisits=0,buildVisits=0,commerceCalls=0;
struct Globals {
 std::vector<CvUnitInfo> units;
 std::vector<CvBuildingInfo> buildings;
 std::vector<std::vector<int> > m_aiCountPrereqDependents,m_aiRequiredBuildingUnits;
 int getNumUnitInfos()const{return (int)units.size();}
 int getNumBuildingInfos()const{return (int)buildings.size();}
 int getNumSpecialistInfos()const{return 9;}
 const CvUnitInfo& getUnitInfo(int i)const{++unitVisits;return units[i];}
 const CvBuildingInfo& getBuildingInfo(int i)const{return buildings[i];}
 const std::vector<int>& getAICountPrereqDependents(int b)const{return m_aiCountPrereqDependents[b];}
 const std::vector<int>& getAIRequiredBuildingUnits(int b)const{return m_aiRequiredBuildingUnits[b];}
 void rebuild(){
  UNIT_INDEX
  for(int i=0;i<numBuildings;++i){
   const BuildingTypes building=(BuildingTypes)i;const CvBuildingInfo& info=getBuildingInfo(building);
   BUILD_INDEX
  }
 }
}GC;
struct CvPlayerAI {
 int count,scale,seed;
 int AI_totalAreaUnitAIs(int,int r)const{return (seed+r)%3;}
 int getHasReligionCount(int r)const{return (seed+r)%count;}
 int countNumBuildings(int b)const{return (seed+b)%19;}
 int getBuildingCount(int b)const{return (seed+b)%7;}
 int getBuildingCountPlusMaking(int b)const{return (seed+b)%11;}
 int getBuildingPrereqBuilding(int b,int p)const{
  ++buildVisits;
  const std::vector<BuildingModifier2>& req=GC.buildings[b].required;
  for(size_t i=0;i<req.size();++i)if(req[i].first==p)return req[i].second<1 ? 0 : req[i].second*scale;
  return 0;
 }
 int AI_commerceWeight(int c,const void*)const{return 53+(seed+c)%193;}
}player;
#define GET_PLAYER(x) player
struct Team {bool hasHolyCity(int r)const{return r%2==0;}}team;
struct BuildingCommerceYield {};
struct Cache {
 int scores[5],any;
 Cache():any(0){for(int i=0;i<5;++i)scores[i]=0;}
 void AccumulateToAny(int x,bool){any+=x;}
 void AccumulateTo(int i,int x,bool){scores[i]+=x;}
 bool operator==(const Cache& x)const{return any==x.any && std::equal(scores,scores+5,x.scores);}
};
struct CvCityAI{
 int state;
 int getOwner()const{return 0;}
 int findCommerceRateRank(int c)const{return 1+(state+c)%12;}
 bool isHolyCity(int r)const{return (state+r)%3==0;}
 bool hasBuilding(int b)const{return (state+b)%7==0;}
 BuildingCommerceYield AI_buildingCommerceYield(int,const CvBuildingInfo&,int)const{return BuildingCommerceYield();}
 int getBuildingCommerceValue(int b,int c,int* y,int* s,int* base,int* empire,const BuildingCommerceYield* =NULL)const{
  ++commerceCalls;
  if(base[c]==MAX_INT)base[c]=31+state+c;
  return (17*state+4*b+13*c)%181-93+y[0]+s[c]+base[c]+empire[c];
 }
 int commerceBefore(OLD_PARAMS)const;
 int AI_getBuildingCommerceValue(NEW_PARAMS)const;
 int depsBefore(int eBuilding)const;
 int depsAfter(int eBuilding)const;
 Cache scoreBefore(int eBuilding)const;
 Cache scoreAfter(int eBuilding)const;
};
OLD_METHOD
NEW_METHOD
int CvCityAI::depsBefore(int eBuilding)const{ DEPS_CONTEXT OLD_DEPS return iValue; }
int CvCityAI::depsAfter(int eBuilding)const{ DEPS_CONTEXT NEW_DEPS return iValue; }
Cache CvCityAI::scoreBefore(int eBuilding)const{ COMMERCE_CONTEXT OLD_COMMERCE return result; }
Cache CvCityAI::scoreAfter(int eBuilding)const{ COMMERCE_CONTEXT NEW_COMMERCE return result; }
int main(){
 long oldB=0,newB=0,oldU=0,newU=0,oldC=0,newC=0;
 for(int round=0;round<420;++round){
  GC.buildings.resize(40+draw(120));GC.units.resize(50+draw(100));
  for(size_t i=0;i<GC.buildings.size();++i){
   CvBuildingInfo& b=GC.buildings[i];b.required.clear();b.commerce=draw(37)-16;b.weight=draw(9);b.faith=draw(4);
   for(int j=draw(7);j>0;--j)b.required.push_back(BuildingModifier2(draw(GC.getNumBuildingInfos()+2)-1,draw(6)-1));
  }
  for(size_t i=0;i<GC.units.size();++i){
   CvUnitInfo& u=GC.units[i];u.required.clear();u.role=draw(8);u.religion=draw(5)-1;
   for(int j=draw(6);j>0;--j)u.required.push_back(draw(GC.getNumBuildingInfos()+2)-1);
  }
  GC.rebuild(); // Rebuild each time with different effective XML definitions.
  for(int n=0;n<50;++n){
   CvCityAI city={draw(997)};player.count=1+draw(120);player.scale=1+draw(5);player.seed=draw(847);
   const int b=draw(GC.getNumBuildingInfos());
   buildVisits=unitVisits=commerceCalls=0;
   int expected=city.depsBefore(b);Cache expectedCommerce=city.scoreBefore(b);
   oldB+=buildVisits;oldU+=unitVisits;oldC+=commerceCalls;
   buildVisits=unitVisits=commerceCalls=0;
   assert(expected==city.depsAfter(b));assert(expectedCommerce==city.scoreAfter(b));
   newB+=buildVisits;newU+=unitVisits;newC+=commerceCalls;
  }
 }
 assert(oldC==21000*9 && newC==21000*4 && newB<oldB/20 && newU<oldU/20);
 printf("PASS 21000 dependency and commerce score comparisons; building checks %ld -> %ld, unit info reads %ld -> %ld, direct commerce %ld -> %ld\n",oldB,newB,oldU,newU,oldC,newC);
}
'''
deps_context = '''
const CvPlayerAI& kOwner=player;
const int iNumBuildings=GC.getNumBuildingInfos(),iNumCities=player.count,iNumCitiesInArea=1+state%player.count,
 iCultureRank=1+state%11,iCulturalVictoryNumCultureCities=3,pArea=0;
const bool bCulturalVictory1=state%2!=0,bCulturalVictory2=state%5!=0,bCulturalVictory3=state%7==0,bCapital=state%3==0;
int iValue=0;
'''
commerce_context = '''
Cache result;Cache* valuesCache=&result;
const CvBuildingInfo& kBuilding=GC.getBuildingInfo(eBuilding);
const bool bIsLimitedWonder=state%3==0,bFinancialTrouble=state%2==0,bCulturalVictory1=state%7==0;
int aiFreeSpecialistYield[]={state%11,0,state%13},aiFreeSpecialistCommerce[]={1,0,2,-3};
int aiBaseCommerceRate[]={MAX_INT,19,MAX_INT,3},aiPlayerCommerceRate[]={0,14,5,8},aiCommerceRank[]={MAX_INT,MAX_INT,MAX_INT,MAX_INT};
const int iLimitedWonderLimit=state%5,iTotalPopulation=state/2,eStateReligion=state%3;
'''
for marker, code in (
    ('UNIT_INDEX', unit_index), ('BUILD_INDEX', building_index),
    ('OLD_METHOD', old_method.replace('AI_getBuildingCommerceValue', 'commerceBefore')), ('NEW_METHOD', new_method),
    ('OLD_PARAMS', old_params), ('NEW_PARAMS', params),
    ('DEPS_CONTEXT', deps_context), ('OLD_DEPS', dependencies(old)), ('NEW_DEPS', dependencies(new)),
    ('COMMERCE_CONTEXT', commerce_context),
    ('OLD_COMMERCE', commerce(old).replace('AI_getBuildingCommerceValue', 'commerceBefore')),
    ('NEW_COMMERCE', commerce(new)),
):
    fixture = fixture.replace(marker, code)
compile_and_run(fixture, 'building_score_reuse')
