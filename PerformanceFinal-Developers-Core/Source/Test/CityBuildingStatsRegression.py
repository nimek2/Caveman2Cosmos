"""Execute the real city commerce aggregation against its full-scan predecessor."""
from pathlib import Path
import os
import subprocess

from NativeRegression import ROOT, function, compile_and_run
BASE = 'acad531a8'


if __name__ == '__main__':
    current = (ROOT / 'Sources/CvCity.cpp').read_text(encoding='latin1')
    previous = subprocess.check_output(['git', 'show', BASE + ':Sources/CvCity.cpp'],
                                       cwd=ROOT).decode('latin1')
    getter = function(current, 'int CvCity::getBuildingCommerceByBuilding(')
    assert getter == function(previous, 'int CvCity::getBuildingCommerceByBuilding(')
    source = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#define MIN_INT INT_MIN
#define m_aiBuildingCommerce commerce
#define PROFILE_FUNC()
#define FASSERT_BOUNDS(a,b,c) assert((c)>=(a) && (c)<(b))
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int BuildingTypes;typedef int CommerceTypes;typedef int ReligionTypes;typedef int CorporationTypes;
enum {NUM_COMMERCE_TYPES=4,COMMERCE_GOLD=0,NO_RELIGION=-1,NO_CORPORATION=-1};
static unsigned randomState=17;
int rnd(int n){randomState=randomState*1664525U+1013904223U;return (randomState>>8)%n;}
struct CvBuildingInfo {
 int change[4],doubling[4],perPop[4],religion,globalReligion,globalCorp;bool orbital;
 int getCommerceChange(int c)const{return change[c];}bool isOrbital()const{return orbital;}
 int getCommercePerPopChange(int c)const{return perPop[c];}int getReligionType()const{return religion;}
 int getGlobalReligionCommerce()const{return globalReligion;}int getGlobalCorporationCommerce()const{return globalCorp;}
 int getCommerceChangeDoubleTime(int c)const{return doubling[c];}
};
struct CvPlayer {int orbitalCities;int state;int countNumCitiesWithOrbitalInfrastructure()const{return orbitalCities;}
 int getStateReligion()const{return state;}int getStateReligionBuildingCommerce(int c)const{return c+1;}} player;
struct CvTeam {int getBuildingCommerceTechChange(int c,int b)const{return b-c;}} team;
struct ReligionInfo {int getGlobalReligionCommerce(int c)const{return c+2;}} religionInfo;
struct CorporationInfo {int getHeadquarterCommerce(int c)const{return c+3;}} corporationInfo;
struct Game {bool recalc;int year;bool isRecalculatingModifiers()const{return recalc;}
 int getGameTurnYear()const{return year;}int countReligionLevels(int r)const{return r+2;}
 int countCorporationLevels(int c)const{return c+4;}} game;
struct Globals {std::vector<CvBuildingInfo> buildings;bool negativeMaintenance;
 int getNumBuildingInfos()const{return buildings.size();}const CvBuildingInfo& getBuildingInfo(int b)const{return buildings[b];}
 bool getTREAT_NEGATIVE_GOLD_AS_MAINTENANCE()const{return negativeMaintenance;}Game& getGame()const{return game;}
 const ReligionInfo& getReligionInfo(int)const{return religionInfo;}const CorporationInfo& getCorporationInfo(int)const{return corporationInfo;}} GC;
#define GET_PLAYER(x) player
#define GET_TEAM(x) team
struct BuiltBuildingData {int iTimeBuilt;};
struct CvCity {
 std::vector<int> m_hasBuildings;bool present[128],disabled[128],religious[128],orbital;int population;
 int built[128],extra[128][4],commerce[4],dirty[4];mutable int visits;
 int getOwner()const{return 0;}int getTeam()const{return 0;}int getPopulation()const{return population;}
 bool isActiveBuilding(int b)const{++visits;return present[b]&&!disabled[b];}
 bool isReligiouslyLimitedBuilding(int b)const{return religious[b];}bool hasOrbitalInfrastructure()const{return orbital;}
 int getBuildingCommerceChange(int b,int c)const{return extra[b][c];}
 int getBonusCommercePercentChanges(int c,int b)const{return b+c;}
 BuiltBuildingData getBuildingData(int b)const{assert(present[b]);BuiltBuildingData d={built[b]};return d;}
 int getBuildingCommerce(int c)const{return commerce[c];}void setCommerceDirty(int c){++dirty[c];}
 int getBuildingCommerceByBuilding(int,int,bool=false,bool=false)const;
 void before();void after();
};
GETTER
BEFORE
AFTER
int main(){
 long oldVisits=0,newVisits=0;int cases=0;
 for(int t=0;t<6000;++t){
  int n=t<128?t:128;GC.buildings.resize(n);GC.negativeMaintenance=rnd(2)!=0;
  game.recalc=(t%17==0);game.year=rnd(1000);player.orbitalCities=rnd(40);player.state=rnd(4)-1;
  CvCity a;a.m_hasBuildings.clear();a.population=rnd(120)+1;a.orbital=rnd(2)!=0;a.visits=0;
  for(int c=0;c<4;++c){a.commerce[c]=rnd(300)-50;a.dirty[c]=0;}
  for(int b=0;b<n;++b){
   a.present[b]=rnd(4)==0;a.disabled[b]=rnd(3)==0;a.religious[b]=rnd(3)==0;
   if(a.present[b])a.m_hasBuildings.push_back(b);
   a.built[b]=(rnd(9)==0)?MIN_INT:rnd(1000)-500;
   CvBuildingInfo& info=GC.buildings[b];info.orbital=rnd(3)==0;info.religion=rnd(5)-1;
   info.globalReligion=rnd(5)-1;info.globalCorp=rnd(5)-1;
   for(int c=0;c<4;++c){info.change[c]=rnd(31)-15;info.doubling[c]=rnd(100);info.perPop[c]=rnd(200);a.extra[b][c]=rnd(21)-10;}
  }
  std::reverse(a.m_hasBuildings.begin(),a.m_hasBuildings.end()); // Ledger order differs from definition order.
  CvCity result=a;a.before();result.after();oldVisits+=a.visits;newVisits+=result.visits;
  for(int c=0;c<4;++c){assert(a.commerce[c]==result.commerce[c]);assert(a.dirty[c]==result.dirty[c]);++cases;}
 }
 printf("PASS: %d commerce/dirty comparisons, real getters; visits %ld -> %ld; empty/sparse cities, disabled/religion, age, orbital, religion/corporation, recalc\n",cases,oldVisits,newVisits);
}
'''
    source = source.replace('GETTER', getter)
    source = source.replace('BEFORE', function(previous, 'void CvCity::updateBuildingCommerce()')
                            .replace('CvCity::updateBuildingCommerce()', 'CvCity::before()'))
    source = source.replace('AFTER', function(current, 'void CvCity::updateBuildingCommerce()')
                            .replace('CvCity::updateBuildingCommerce()', 'CvCity::after()'))
    compile_and_run(source, 'commerce')
