"""Actual load rules and scoped plot presence, including independent danger storage."""
import re, subprocess
from NativeRegression import ROOT, function, compile_and_run

unit=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
plot=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
header=(ROOT/'Sources/CvPlot.h').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','e0d8d8519:Sources/CvUnit.cpp'],cwd=ROOT).decode('latin1')
assert plot.count('m_iReadOnlyCarrierPresence = -1;') == 3
assert not any('m_iReadOnlyCarrierPresence' in line and 'WRAPPER_' in line for line in plot.splitlines())
assert re.search(r'mutable bool m_bActivePlayerHasDangerCacheTestMoves;\s*mutable signed char m_iReadOnlyCarrierPresence;[^\n]*\s*mutable bool\* m_borderDangerCache;',header)
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstddef>
#define PROFILE_FUNC()
#define FAssert(x) assert(x)
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
enum {NO_SPECIALUNIT=-1,GAMEOPTION_COMBAT_SIZE_MATTERS=1};
'''+(ROOT/'Sources/PlotDangerCacheScope.h').read_text().replace('#pragma once','')+r'''
static long legalChecks=0,carrierChecks=0;
struct CvUnit;
namespace NavigableRivers {inline bool boat(const CvUnit&){return false;}}
struct CvPlot {
 std::vector<const CvUnit*> people;bool city;int team;
 mutable unsigned int m_iActivePlayerDangerCacheContext;
 mutable int m_iActivePlayerSafeRangeCache,m_iActivePlayerSafeRangeCacheTestMoves;
 mutable bool m_bActivePlayerHasDangerCache,m_bActivePlayerHasDangerCacheTestMoves;
 mutable signed char m_iReadOnlyCarrierPresence;
 CvPlot(){invalidateActivePlayerPlotCache();}
 const std::vector<const CvUnit*>& units()const{return people;}int getNumUnits()const{return people.size();}
 bool isCity(bool,int t)const{return city&&team==t;}
 void CachePathValidityResult(void*,bool,bool){}
 void invalidateActivePlayerPlotCache();bool mayHaveCarrierForLoading()const;
 PREPARE
};
struct Special {bool city;bool isCityLoad()const{return city;}};
struct Game {bool sm;bool isOption(int)const{return sm;}};
struct Globals {Game game;Special specials[4];const Game& getGame()const{return game;}
 const Special& getSpecialUnitInfo(int s)const{return specials[s];}} GC;
struct CvUnit {
 CvPlot* tile;CvUnit* transport;int type,team,special,domain,space,volume;bool carrier,trap;
 const CvPlot* plot()const{return tile;}bool atPlot(const CvPlot* p)const{return p==tile;}
 bool isCarrier()const{++carrierChecks;return carrier;}bool isArmedTrap()const{return trap;}
 int getUnitType()const{return type;}int getTeam()const{return team;}const CvUnit* getTransportUnit()const{return transport;}
 int getSpecialUnitType()const{return special;}int getDomainType()const{return domain;}
 int cargoSpaceAvailable(int,int)const{return space;}int SMCargoVolume()const{return volume;}
 bool canLoadOntoUnit(const CvUnit*,const CvPlot*)const;
 bool legacyCanLoad(const CvPlot*)const;bool canLoad(const CvPlot*)const;
};
'''.replace('PREPARE',function(header,'inline void prepareActivePlayerDangerCache() const'))
fixture+=function(plot,'void CvPlot::invalidateActivePlayerPlotCache(')+'\n'
fixture+=function(plot,'bool CvPlot::mayHaveCarrierForLoading(')+'\n'
predicate=function(unit,'bool CvUnit::canLoadOntoUnit(')
fixture+=predicate.replace('{','{ ++legalChecks;',1)+'\n'
fixture+=function(old,'bool CvUnit::canLoad(').replace('CvUnit::canLoad','CvUnit::legacyCanLoad')+'\n'
fixture+=function(unit,'bool CvUnit::canLoad(')+'\n'
fixture+=r'''
struct OldBlock{unsigned int context;int safe,moves;bool danger,test;bool* border;};
struct NewBlock{unsigned int context;int safe,moves;bool danger,test;signed char carrier;bool* border;};
static unsigned state=39;int rnd(int n){state=state*1664525U+1013904223U;return (state>>8)%n;}
int main(){assert(sizeof(void*)==4);assert(sizeof(OldBlock)==sizeof(NewBlock));assert(offsetof(OldBlock,border)==offsetof(NewBlock,border));
 GC.specials[0].city=GC.specials[2].city=false;GC.specials[1].city=GC.specials[3].city=true;
 long cases=0,oldCalls=0,newCalls=0,positive=0,oldCarrier=0,newCarrier=0;
 for(int trial=0;trial<1600;++trial){CvPlot plots[16];CvUnit people[128],passengers[16];bool expected[16][16];GC.game.sm=rnd(2)!=0;
  for(int p=0;p<16;++p){plots[p].city=rnd(2)!=0;plots[p].team=rnd(3);}
  for(int i=0;i<128;++i){CvUnit& u=people[i];int p=i/8;u.tile=&plots[p];u.transport=NULL;u.type=rnd(8);u.team=rnd(3);u.special=rnd(5)-1;u.domain=rnd(3);u.space=rnd(90);u.volume=1+rnd(50);u.carrier=trial%3!=0&&p%2!=0&&rnd(4)==0;u.trap=false;plots[p].people.push_back(&u);}
  for(int q=0;q<16;++q){CvUnit& u=passengers[q];u.tile=&plots[q];u.transport=rnd(5)==0?&people[rnd(128)]:NULL;u.type=rnd(8);u.team=rnd(3);u.special=rnd(5)-1;u.domain=rnd(3);u.space=0;u.volume=1+rnd(70);u.carrier=false;u.trap=rnd(9)==0;}
  legalChecks=carrierChecks=0;for(int q=0;q<16;++q)for(int p=0;p<16;++p){expected[q][p]=passengers[q].legacyCanLoad(&plots[p]);positive+=expected[q][p];}
  oldCalls+=legalChecks;oldCarrier+=carrierChecks;legalChecks=carrierChecks=0;
  {
   PlotDangerCacheScope scope(0);
   for(int q=0;q<16;++q)for(int p=0;p<16;++p){assert(passengers[q].canLoad(&plots[p])==expected[q][p]);++cases;}
   newCalls+=legalChecks;newCarrier+=carrierChecks;
   // Presence has separate storage; an answer cannot overwrite bool danger.
   plots[0].m_iActivePlayerSafeRangeCache=7;plots[0].m_iActivePlayerSafeRangeCacheTestMoves=9;plots[0].m_bActivePlayerHasDangerCache=true;plots[0].m_bActivePlayerHasDangerCacheTestMoves=true;
   assert(!plots[0].mayHaveCarrierForLoading());assert(plots[0].m_iActivePlayerSafeRangeCache==7&&plots[0].m_iActivePlayerSafeRangeCacheTestMoves==9&&plots[0].m_bActivePlayerHasDangerCache&&plots[0].m_bActivePlayerHasDangerCacheTestMoves);
   {PlotDangerCacheScope nested(0);assert(!plots[0].mayHaveCarrierForLoading());}
   {PlotDangerCacheScope other(1);assert(!plots[0].mayHaveCarrierForLoading());}
   {PlotDangerCacheScope disabled(0,false);assert(passengers[0].canLoad(&plots[0])==expected[0][0]);}
   assert(!plots[0].mayHaveCarrierForLoading());
  }
  // The list changes after a search; stale absence must never block new cargo.
  people[0].carrier=true;people[0].space=1000;people[0].team=passengers[0].team;people[0].type=passengers[0].type+1;passengers[0].trap=false;passengers[0].special=NO_SPECIALUNIT;passengers[0].transport=NULL;
  assert(passengers[0].canLoad(&plots[0])==passengers[0].legacyCanLoad(&plots[0]));
  {PlotDangerCacheScope later(0);assert(passengers[0].canLoad(&plots[0]));people[0].carrier=false;plots[0].invalidateActivePlayerPlotCache();assert(!passengers[0].canLoad(&plots[0]));}
 }
 assert(positive>0);assert(newCalls<oldCalls&&newCarrier<oldCarrier);
 CvPlot empty;CvUnit self;self.tile=&empty;self.carrier=true;self.transport=NULL;assert(!self.canLoad(&empty)&&!self.legacyCanLoad(&empty));empty.people.push_back(&self);
 {PlotDangerCacheScope scope(0);assert(!self.canLoad(&empty));} // Only itself is a carrier.
 printf("PASS %ld actual load queries: teams/types/cargo/Size Matters/traps/city-only loads; nested/disabled/new scopes, explicit invalidation, independent danger fields; positives %ld\n",cases,positive);
 printf("canLoadOntoUnit calls %ld -> %ld; carrier checks %ld -> %ld; Win32 context field block %u -> %u bytes (same pointer offset), no serialized tag\n",oldCalls,newCalls,oldCarrier,newCarrier,(unsigned)sizeof(OldBlock),(unsigned)sizeof(NewBlock));
}
'''
if __name__=='__main__':compile_and_run(fixture,'carrier_presence')
