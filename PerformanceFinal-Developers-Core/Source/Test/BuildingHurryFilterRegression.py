"""Compare the actual building hurry score before and after the city gate."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

path = 'Sources/CvCityAI.cpp'
before = subprocess.check_output(['git', 'show', 'e760eb783:' + path], cwd=ROOT).decode('latin1')
after = (ROOT / path).read_text(encoding='latin1')
def loop(source):
    start = source.index('int iBestHappy = 0;', source.index('void CvCityAI::CalculateAllBuildingValues('))
    end = source.index('int iValue = iBestHappy * 10;', start)
    return source[start:end] + 'return iBestHappy;'

predicate = function(after, 'bool CvCityAI::AI_cityCanBenefitFromHurry(')
old_method = function(before, 'int CvCityAI::AI_getHappyFromHurry(int').replace('::AI_getHappyFromHurry(', '::oldHappy(')
new_method = function(after, 'int CvCityAI::AI_getHappyFromHurry(int')
gate = next(line for line in after.splitlines() if 'const bool bHurryCanImproveHappiness =' in line)
fixture = r'''
#include <cassert>
#include <cstdio>
#define AI_PERF_COUNT(x,y)
#define AI_PERF_SCOPE(x)
typedef int HurryTypes;typedef int BuildingTypes;
struct Global{int anger;int getNumHurryInfos()const{return 6;}int getHURRY_POP_ANGER()const{return anger;}}GC;
struct CvCityAI{
 int timer,angry,health,salt;bool noUnhappiness;mutable int checks;
 int getHurryAngerTimer()const{return timer;}
 int angryPopulation(int)const{return angry;}
 int healthRate(bool,int)const{return health;}
 bool isNoUnhappiness()const{return noUnhappiness;}
 bool canHurryBuilding(int h,int b)const{++checks;return (h+2*b+salt)%7<4;}
 int populationCost(int h,int b)const{return (7*h+b+salt)%13;}
 bool AI_cityCanBenefitFromHurry()const;
 int oldHappy(int)const;
 int AI_getHappyFromHurry(int)const;
 int AI_getHappyFromHurry(int h,int b)const{return AI_getHappyFromHurry(populationCost(h,b));}
 int before(int eBuilding)const;
 int after(int eBuilding,bool bHurryCanImproveHappiness)const;
 void compare(long& oldChecks,long& newChecks)const{
  GATE
  for(int b=0;b<37;++b){
   checks=0;
   int expected=before(b);oldChecks+=checks;
   checks=0;
   int actual=after(b,bHurryCanImproveHappiness);newChecks+=checks;
   assert(expected==actual);
  }
 }
};
PREDICATE
OLD_METHOD
NEW_METHOD
int CvCityAI::before(int eBuilding)const{
 if(isNoUnhappiness())return 0;
 OLD_LOOP
}
int CvCityAI::after(int eBuilding,bool bHurryCanImproveHappiness)const{
 if(isNoUnhappiness())return 0;
 NEW_LOOP
}
int main(){
 long oldChecks=0,newChecks=0,comparisons=0;
 for(int i=0;i<600;++i){
  GC.anger=i%8-2;
  CvCityAI city={i%7,i%9,i%15-7,i,i%19==0,0};
  city.compare(oldChecks,newChecks);comparisons+=37;
 }
 assert(newChecks<oldChecks);
 printf("PASS %ld identical hurry happiness scores; cost eligibility checks %ld -> %ld\n",comparisons,oldChecks,newChecks);
}
'''
fixture = fixture.replace('GATE', gate).replace('PREDICATE', predicate).replace('OLD_METHOD', old_method).replace('NEW_METHOD', new_method)
fixture = fixture.replace('OLD_LOOP', loop(before).replace('AI_getHappyFromHurry((HurryTypes)iI, eBuilding)', 'oldHappy(populationCost(iI,eBuilding))'))
compile_and_run(fixture.replace('NEW_LOOP', loop(after)), 'BuildingHurryFilterRegression')
