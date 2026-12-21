"""Compare the actual commerce yield subtotal, including integer rounding."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

path = 'Sources/CvCityAI.cpp'
old = subprocess.check_output(['git', 'show', 'ec425ca71:' + path], cwd=ROOT).decode('latin1')
new = (ROOT / path).read_text(encoding='latin1')
signature = 'int CvCityAI::getBuildingCommerceValue('
before, after = [function(s, signature) for s in (old, new)]
old_block = before[before.index('const int iSemiModifiedBase'):before.index('// add value for a commerce modifier')]
new_block = after[after.index('BuildingCommerceYield localYield;'):after.index('// add value for a commerce modifier')]
fixture = r'''
#include <cassert>
#include <cstdio>
#include <vector>
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;once=false) for(decl=(vec)[ix];once;once=false)
typedef int BuildingTypes;typedef int CommerceTypes;typedef int BonusTypes;
enum {YIELD_COMMERCE=2};
struct CvBuildingInfo {
 int seed;std::vector<int> bonuses;
 int getYieldModifier(int y)const{return (seed+y)%57-29;}
 const std::vector<int>& getBonusYieldEffects(int)const{return bonuses;}
 int getBonusYieldModifier(int b,int y)const{return (seed+b+y)%29-14;}
 int getBonusYieldChanges(int b,int y)const{return (seed+3*b+y)%13-6;}
 int getVicinityBonusYieldChanges(int b,int y)const{return (seed+b+3*y)%11-5;}
};
struct Team{int getBuildingYieldTechModifier(int y,int b)const{return (y+b)%33-16;}}team;
struct Player{int percent[4];int getCommercePercent(int c)const{return percent[c];}}player;
#define GET_TEAM(x) team
#define GET_PLAYER(x) player
SUBTOTAL_TYPE
struct CvCityAI{
 int seed;mutable int reads,bonusChecks;
 int getTeam()const{return 0;}int getOwner()const{return 0;}
 int getPlotYield(int y)const{return seed%87+y;}
 int getBaseYieldRateFromBuilding100(int y,int b)const{++reads;return (seed+y+b)%929-451;}
 int getBaseYieldRate(int y)const{return seed%179+y;}
 int findCommerceRateRank(int c)const{return 1+(seed+c)%12;}
 bool hasBonus(int b)const{++bonusChecks;return (seed+b)%5!=0;}
 bool hasVicinityBonus(int b)const{return (seed+b)%7==0;}
 BuildingCommerceYield AI_buildingCommerceYield(int,const CvBuildingInfo&,int)const;
 int oldScore(int eBuilding,const CvBuildingInfo& kBuilding,int iI,int iLimitedWonderLimit,int* aiFreeSpecialistYield)const{
  const Player& kOwner=player;int iResult=0;
  BEFORE
  return iResult;
 }
 int newScore(int eBuilding,const CvBuildingInfo& kBuilding,int iI,int iLimitedWonderLimit,int* aiFreeSpecialistYield,const BuildingCommerceYield* commonYield)const{
  const Player& kOwner=player;int iResult=0;
  AFTER
  return iResult;
 }
};
SUBTOTAL
unsigned seed=11639;
int draw(int n){seed=1664525u*seed+1013904223u;return (seed>>12)%n;}
int main(){
 long baseline=0,shared=0,oldBonusChecks=0,newBonusChecks=0;
 for(int i=0;i<18000;++i){
  CvCityAI city={draw(1500),0,0};CvBuildingInfo b;b.seed=draw(1500);
  for(int j=draw(16);j>0;--j)b.bonuses.push_back(draw(60));
  int y[3]={0,0,draw(93)-46};
  const int limit=draw(6)-2;
  for(int j=0;j<4;++j)player.percent[j]=draw(11)*10;
  int expected[4];
  for(int c=0;c<4;++c)expected[c]=city.oldScore(i,b,c,limit,y);
  baseline+=city.reads;oldBonusChecks+=city.bonusChecks;city.reads=city.bonusChecks=0;
  const BuildingCommerceYield common=city.AI_buildingCommerceYield(i,b,y[YIELD_COMMERCE]);
  for(int c=0;c<4;++c)assert(expected[c]==city.newScore(i,b,c,limit,y,&common));
  shared+=city.reads;newBonusChecks+=city.bonusChecks;
  for(int c=0;c<4;++c)assert(expected[c]==city.newScore(i,b,c,limit,y,NULL));
 }
 assert(baseline==shared*4&&oldBonusChecks==newBonusChecks*4);
 printf("PASS 72000 identical commerce yield values with both paths; common calculations %ld -> %ld, bonus checks %ld -> %ld\n",
        baseline,shared,oldBonusChecks,newBonusChecks);
}
'''
compile_and_run(fixture.replace('SUBTOTAL_TYPE', function(new, 'struct BuildingCommerceYield') + ';')
                .replace('SUBTOTAL', function(new, 'BuildingCommerceYield CvCityAI::AI_buildingCommerceYield('))
                .replace('BEFORE', old_block).replace('AFTER', new_block), 'BuildingCommerceYieldRegression')
