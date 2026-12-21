# Differential test of actual native scalar queries and the batched history update.
from NativeRegression import ROOT,function,compile_and_run
import subprocess
current=(ROOT/'Sources/CvCity.cpp').read_text(encoding='latin1')
original=subprocess.check_output(['git','show','995adba2e:Sources/CvCity.cpp'],cwd=ROOT).decode('latin1')
assert function(current,'bool CvCity::hasRawVicinityBonus(')==function(original,'bool CvCity::hasRawVicinityBonus(')
assert function(current,'bool CvCity::canTrain(')==function(original,'bool CvCity::canTrain('),'Performance training eligibility must remain unchanged'
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <algorithm>
#define PROFILE_FUNC()
#define SAFE_DELETE_ARRAY(x) {delete[] x;x=NULL;}
typedef int BonusTypes;typedef int BuildingTypes;
enum{NO_BONUS=-1,MPOPTION_SIMULTANEOUS_TURNS=1};
namespace TurnPreparation{bool bulkRawVicinity(){return true;}}
struct CvPlot{int bonus,owner;bool visible;int getBonusType(int)const;int getOwner()const{return owner;}}tiles[65];
unsigned mapReads=0;int CvPlot::getBonusType(int)const{++mapReads;return visible?bonus:NO_BONUS;}
struct Bonus{std::vector<int>providers;const std::vector<int>&getBuildingsProvidingBonus()const{return providers;}}bonuses[128];
struct Globals{bool simultaneous;Globals&getGame(){return *this;}bool isMPOption(int)const{return simultaneous;}int getNumBonusInfos()const{return 128;}int getNumBuildingInfos()const{return 32;}const Bonus&getBonusInfo(int i)const{return bonuses[i];}}GC;
CvPlot*plotCity(int,int,int i){return tiles[i].owner==-2?NULL:&tiles[i];}
struct CvCity{
 mutable bool *m_pabHasRawVicinityBonusCached,*m_pabHasRawVicinityBonus;
 bool m_pabHadVicinityBonus[128],m_pabHadRawVicinityBonus[128],vicinity[128],available[128],active[32];
 int plots;CvCity():m_pabHasRawVicinityBonusCached(NULL),m_pabHasRawVicinityBonus(NULL),plots(0){}
 ~CvCity(){delete[]m_pabHasRawVicinityBonusCached;delete[]m_pabHasRawVicinityBonus;}
 int getX()const{return 0;}int getY()const{return 0;}int getOwner()const{return 0;}int getTeam()const{return 0;}
 int getNumCityPlots()const{return plots;}CvPlot*plot()const{return &tiles[0];}
 bool bonusAvailableFromBuildings(int i)const{return available[i];}bool isActiveBuilding(int i)const{return active[i];}
 bool hasVicinityBonus(int i)const{return vicinity[i];}bool hasRawVicinityBonus(int)const;
 void updateVicinityBonusHistory();
};
'''
fixture+=function(current,'bool CvCity::hasRawVicinityBonus(')+'\n'+function(current,'void CvCity::updateVicinityBonusHistory(')
fixture+=r'''
unsigned seed=23181;unsigned rnd(){seed=seed*1664525U+1013904223U;return seed>>8;}
int main(){unsigned long checks=0,scalarReads=0,bulkReads=0;
 for(int trial=0;trial<10000;++trial){
  CvCity a,b;a.plots=b.plots=1+rnd()%64;GC.simultaneous=rnd()%3==0;
  for(int i=0;i<65;++i){tiles[i].owner=int(rnd()%4)-2;tiles[i].bonus=int(rnd()%129)-1;tiles[i].visible=rnd()%3!=0;}
  bool allocated=rnd()%2!=0;
  if(allocated){a.m_pabHasRawVicinityBonusCached=new bool[128];b.m_pabHasRawVicinityBonusCached=new bool[128];a.m_pabHasRawVicinityBonus=new bool[128];b.m_pabHasRawVicinityBonus=new bool[128];}
  for(int i=0;i<32;++i)a.active[i]=b.active[i]=rnd()%2!=0;
  for(int i=0;i<128;++i){
   a.vicinity[i]=b.vicinity[i]=rnd()%2!=0;a.available[i]=b.available[i]=rnd()%2!=0;
   bonuses[i].providers.clear();for(int j=0;j<4;++j)if(rnd()%2)bonuses[i].providers.push_back(rnd()%32);
   if(allocated){a.m_pabHasRawVicinityBonusCached[i]=b.m_pabHasRawVicinityBonusCached[i]=rnd()%3!=0;a.m_pabHasRawVicinityBonus[i]=b.m_pabHasRawVicinityBonus[i]=rnd()%2!=0;}
  }
  mapReads=0;
  for(int i=0;i<128;++i){a.m_pabHadVicinityBonus[i]=a.hasVicinityBonus(i);a.m_pabHadRawVicinityBonus[i]=a.hasRawVicinityBonus(i);}
  scalarReads+=mapReads;mapReads=0;b.updateVicinityBonusHistory();bulkReads+=mapReads;
  for(int i=0;i<128;++i){assert(a.m_pabHadVicinityBonus[i]==b.m_pabHadVicinityBonus[i]);assert(a.m_pabHadRawVicinityBonus[i]==b.m_pabHadRawVicinityBonus[i]);if(!GC.simultaneous){assert(a.m_pabHasRawVicinityBonusCached[i]==b.m_pabHasRawVicinityBonusCached[i]);assert(a.m_pabHasRawVicinityBonus[i]==b.m_pabHasRawVicinityBonus[i]);}++checks;}
 }
 assert(bulkReads<scalarReads);
 printf("PASS %lu actual scalar/batched history answers, caches, buildings, null/foreign plots and simultaneous turns; plot queries %lu -> %lu\n",checks,scalarReads,bulkReads);
}
'''
compile_and_run(fixture,'performance_turn_history')
assert 'updateVicinityBonusHistory();'in function(current,'void CvCity::doTurn()')
