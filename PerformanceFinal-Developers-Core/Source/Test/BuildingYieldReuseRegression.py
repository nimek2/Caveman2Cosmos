"""Compare native direct and weighted building yield formulas before and after reuse."""
import subprocess
from NativeRegression import ROOT, compile_and_run, function

path = 'Sources/CvCityAI.cpp'
old = subprocess.check_output(['git', 'show', '95845ed55:' + path], cwd=ROOT).decode('latin1')
new = (ROOT / path).read_text(encoding='latin1')
functions = {}
declarations = []
for code, suffix in ((old, 'Before'), (new, 'After')):
    for name in ('AI_buildingYieldValue', 'AI_getBuildingYieldValue', 'AI_getBuildingProductionValue'):
        body = function(code, 'int CvCityAI::' + name)
        for callee in ('AI_buildingYieldValue', 'AI_getBuildingYieldValue', 'AI_getBuildingProductionValue'):
            body = body.replace(callee, callee + suffix)
        declaration = body.split('{', 1)[0].replace('CvCityAI::', '')
        declarations.append(declaration.replace('BuildingYieldPlotCounts* plotCounts)', 'BuildingYieldPlotCounts* plotCounts = NULL)') + ';')
        functions[name + suffix] = body

fixture = r'''
#include <cassert>
#include <climits>
#include <cstdio>
#include <algorithm>
#include <vector>
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define AI_PERF_COUNT(x,y)
#define MAX_INT INT_MAX
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;once=false) for(decl=(vec)[ix];once;once=false)
typedef int YieldTypes;typedef int BuildingTypes;typedef int BonusTypes;
enum{YIELD_FOOD,YIELD_PRODUCTION,YIELD_COMMERCE,NUM_YIELD_TYPES,NUM_PLOT_TYPES=4,NUM_CITY_PLOTS=37,NO_BONUS=-1};
struct CvArea {};
struct CvPlot{
 int type,terrain;bool workable,river,assigned;
 int getPlotType()const{return type;}
 int getTerrainType()const{return terrain;}
};
struct PlotArray{int first,second[3];};
typedef PlotArray TerrainArray;
struct CvBuildingInfo{
 std::vector<PlotArray> types,terrains;std::vector<int> bonuses;int seed;
 const std::vector<PlotArray>&getPlotYieldChanges()const{return types;}
 const std::vector<TerrainArray>&getTerrainYieldChanges()const{return terrains;}
 int getRiverPlotYieldChange(int y)const{return (seed+y)%9-6;}
 int getYieldModifier(int y)const{return (seed+y)%19-10;}
 const std::vector<int>&getBonusYieldEffects(int)const{return bonuses;}
 int getBonusYieldModifier(int b,int y)const{return (b+y+seed)%13-7;}
 int getVicinityBonusYieldChanges(int b,int y)const{return (b+y+seed)%7-4;}
 bool isPower()const{return seed%7==0;}
 int getPowerBonus()const{return seed%5-1;}
 int getFoodKept()const{return seed%21;}
 int getGlobalYieldModifier(int y)const{return (seed+y)%5-2;}
 int getAreaYieldModifier(int y)const{return (seed+2*y)%5-2;}
 int getSpecialistYieldChange(int s,int y)const{return (seed+y+s)%5-2;}
};
struct Globals{
 int getNumTerrainInfos()const{return 7;}
 int getNumSpecialistInfos()const{return 5;}
}GC;
struct Team{int getBuildingYieldTechModifier(int y,int b)const{return (y+b)%23-11;}}team;
#define GET_TEAM(x) team
struct CvCityAI;
typedef CvCityAI CvCity;
struct CvPlayerAI{
 std::vector<const CvCity*> list;
 const std::vector<const CvCity*>&cities()const{return list;}
 int AI_yieldWeight(int y)const{return 93+13*y;}
}player;
#define GET_PLAYER(x) player
struct BuildingYieldPlotCounts;
long checks=0,values=0;
struct CvCityAI{
 std::vector<const CvPlot*> tiles;
 int seed;const CvArea* location;
 const std::vector<const CvPlot*>&plots(int)const{return tiles;}
 bool canWork(const CvPlot*p)const{++checks;return p->workable;}
 int countNumRiverPlots()const{
  int n=0;
  for(size_t i=0;i<tiles.size();++i)if(tiles[i]->river&&tiles[i]->assigned)++n;
  return n;
 }
 int getTeam()const{return 0;}
 int getOwner()const{return 0;}
 const CvArea*area()const{return location;}
 int getPopulation()const{return 1+seed%38;}
 int getPlotYield(int y)const{return seed%57+y;}
 int getYieldRate(int y)const{return 1+(seed+y)%83;}
 int getBaseYieldRateFromBuilding100(int y,int b)const{++values;return (seed+b+7*y)%199-93;}
 int tradeRouteValue(const CvBuildingInfo& b,int y,bool foreign)const{return (b.seed+y)%23+(foreign?3:0);}
 bool hasBonus(int b)const{return (b+seed)%4!=0;}
 bool hasVicinityBonus(int b)const{return (b+seed)%7==0;}
 bool hasRawVicinityBonus(int b)const{return (b+seed)%3==0;}
 bool isPower()const{return seed%8==0;}
 int getPowerYieldRateModifier(int y)const{return 9+6*y;}
 int findBaseYieldRateRank(int y)const{return 1+(seed+y)%9;}
 bool canConstruct(int b)const{return (seed+b)%3!=0;}
 DECLARATIONS
};
DEFINITIONS
struct Score{
 int total,food,production,commerce;
 bool operator==(const Score& b)const{return total==b.total&&food==b.food&&production==b.production&&commerce==b.commerce;}
};
unsigned randomState=55461;
int draw(int n){randomState=1664525u*randomState+1013904223u;return (randomState>>12)%n;}
int main(){
 long originalChecks=0,newChecks=0,originalValues=0,newValues=0;
 for(int r=0;r<750;++r){
  CvCity city,other;CvArea areas[2];city.seed=draw(150);other.seed=draw(150);
  city.location=&areas[0];other.location=&areas[r%2];player.list.clear();player.list.push_back(&city);player.list.push_back(&other);
  CvPlot plots[NUM_CITY_PLOTS];
  for(int i=0;i<NUM_CITY_PLOTS;++i){
   CvPlot& p=plots[i];p.type=draw(4);p.terrain=draw(8)-1;p.workable=draw(5)!=0;p.river=draw(4)==0;p.assigned=draw(3)!=0;
   city.tiles.push_back(&p);
  }
  BuildingYieldPlotCounts inventory;
  for(int b=0;b<32;++b){
   CvBuildingInfo info;info.seed=draw(150);
   for(int i=draw(6);i>0;--i){PlotArray x={draw(5)-1,{draw(11)-5,draw(11)-5,draw(11)-5}};info.types.push_back(x);}
   for(int i=draw(6);i>0;--i){TerrainArray x={draw(8)-1,{draw(11)-5,draw(11)-5,draw(11)-5}};info.terrains.push_back(x);}
   for(int i=draw(5);i>0;--i)info.bonuses.push_back(draw(13));
   int specialist[3]={draw(7)-3,draw(7)-3,draw(7)-3};
   int aRank[3]={MAX_INT,MAX_INT,MAX_INT},bRank[3]={MAX_INT,MAX_INT,MAX_INT};
   const bool wonder=draw(3)==0,foreign=draw(2)!=0,finance=draw(2)!=0;
   const int limit=draw(4),pop=1+draw(120),food=draw(11)-5;
   checks=values=0;
   Score a;
   a.commerce=city.AI_buildingYieldValueBefore(YIELD_COMMERCE,b,info,foreign,specialist[YIELD_COMMERCE]);
   a.total=city.AI_getBuildingYieldValueBefore(b,info,wonder,foreign,finance,specialist,aRank,limit,city.area(),pop,food);
   a.food=city.AI_buildingYieldValueBefore(YIELD_FOOD,b,info,foreign,specialist[YIELD_FOOD])+info.getFoodKept();
   a.production=city.AI_getBuildingProductionValueBefore(b,info,wonder,foreign,specialist[YIELD_PRODUCTION],aRank[YIELD_PRODUCTION],limit);
   originalChecks+=checks;originalValues+=values;
   checks=values=0;
   int yields[3];
   for(int y=0;y<3;++y)yields[y]=city.AI_buildingYieldValueAfter(y,b,info,foreign,specialist[y],&inventory);
   Score c;
   c.commerce=yields[YIELD_COMMERCE];
   c.total=city.AI_getBuildingYieldValueAfter(b,info,wonder,foreign,finance,specialist,bRank,limit,city.area(),pop,food,yields);
   c.food=yields[YIELD_FOOD]+info.getFoodKept();
   c.production=city.AI_getBuildingProductionValueAfter(wonder,yields[YIELD_PRODUCTION],bRank[YIELD_PRODUCTION],limit);
   assert(a==c&&std::equal(aRank,aRank+3,bRank));
   newChecks+=checks;newValues+=values;
  }
 }
 assert(originalValues==144000&&newValues==72000&&newChecks<originalChecks);
 printf("PASS 24000 identical building yield scores; direct evaluations %ld -> %ld, workability checks %ld -> %ld\n",
        originalValues,newValues,originalChecks,newChecks);
}
'''
definition = function(new, 'struct BuildingYieldPlotCounts') + ';'
compile_and_run(fixture.replace('DECLARATIONS', '\n'.join(declarations))
                .replace('DEFINITIONS', definition + '\n' + '\n'.join(functions.values())), 'BuildingYieldReuseRegression')
