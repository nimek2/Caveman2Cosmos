"""Exercise the production invalidation paths, including nested suspended searches."""
from NativeRegression import ROOT, function, compile_and_run

plot = (ROOT/'Sources/CvPlot.cpp').read_text(encoding='utf-8')
world = (ROOT/'Sources/CvMap.cpp').read_text(encoding='utf-8')
fixture = r'''
#include <cassert>
#include <cstdio>
#include <map>
#include <vector>
#include "MovementCostCache.h"
#include "PlotDangerCacheScope.h"
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define SAFE_DELETE_ARRAY(p) do { delete[] (p); (p)=NULL; } while(0)
#define SAFE_DELETE(p) do { delete (p); (p)=NULL; } while(0)
enum {MAX_TEAMS=4};
struct IDInfo {};
template<class T> struct CLLNode {T m_data;};
struct CvUnit {void setDebugCount(int){}};
CvUnit* getUnit(IDInfo){return NULL;}
struct CvPlot;
std::map<int,int> defenders;
std::map<int,int>* g_bestDefenderCache=&defenders;
const CvPlot* g_bestDefenderCachePlot=NULL;
struct CvMap {
 static int clears;
 static void clearPlotVisibility(const CvPlot&){++clears;}
 void invalidateActivePlayerPlotCache();
};
int CvMap::clears=0;
struct CvPlot {
 static int m_iGlobalCachePathEpoch;
 mutable int m_iCachePathEpoch;
 mutable void* m_cachedPathValidityEntity;
 mutable void* m_cachedPathAlternateValidityEntity;
 mutable bool m_cachedPathValidity,m_cachedPathAlternateValidity;
 static MovementCostCache* m_movementCostCache;
 unsigned long long m_visibilityTeams;
 short* m_aiVisibilityCount;
 short* m_aiStolenVisibilityCount;
 short** m_apaiInvisibleVisibilityCount;
 std::vector<int> m_aPlotTeamVisibilityIntensity;
 CvPlot():m_visibilityTeams(0),m_aiVisibilityCount(NULL),m_aiStolenVisibilityCount(NULL),m_apaiInvisibleVisibilityCount(NULL){}
 static void NextCachePathEpoch();
 bool HaveCachedPathValidityResult(void*,bool,bool&)const;
 void CachePathValidityResult(void*,bool,bool);
 CLLNode<IDInfo>* headUnitNode(){return NULL;}
 CLLNode<IDInfo>* nextUnitNode(CLLNode<IDInfo>*){return NULL;}
 void verifyUnitValidPlot(){}
 void clearVisibilityCounts();
};
int CvPlot::m_iGlobalCachePathEpoch=0;
MovementCostCache movement;
MovementCostCache* CvPlot::m_movementCostCache=&movement;
CLEAR
PATH_FUNCTIONS
INVALIDATE
int main(){
 CvMap map;
 CvPlot pathPlot;bool answer=false;
 pathPlot.CachePathValidityResult(&map,false,true);
 pathPlot.CachePathValidityResult(&map,true,false);
 assert(pathPlot.HaveCachedPathValidityResult(&map,false,answer) && answer);
 assert(pathPlot.HaveCachedPathValidityResult(&map,true,answer) && !answer);
 // Turn transitions with no active search need no plot visits or danger token.
 map.invalidateActivePlayerPlotCache();
 assert(CvPlot::m_iGlobalCachePathEpoch==1 && PlotDangerCacheScope::token()==0);
 assert(!pathPlot.HaveCachedPathValidityResult(&map,false,answer));
 assert(!pathPlot.HaveCachedPathValidityResult(&map,true,answer));
 unsigned parentToken=0;
 {
  PlotDangerCacheScope parent(0);parentToken=PlotDangerCacheScope::token();
  assert(parentToken && PlotDangerCacheScope::matches(0));
  {
   PlotDangerCacheScope child(0);
   assert(PlotDangerCacheScope::token()==parentToken);
   map.invalidateActivePlayerPlotCache();
   assert(PlotDangerCacheScope::token()!=parentToken);
   assert(PlotDangerCacheScope::matches(0));
  }
  assert(PlotDangerCacheScope::token()!=parentToken);
  parentToken=PlotDangerCacheScope::token();
  {
   PlotDangerCacheScope foreign(1);
   const unsigned old=PlotDangerCacheScope::token();
   map.invalidateActivePlayerPlotCache();
   assert(PlotDangerCacheScope::token()!=old && PlotDangerCacheScope::matches(1));
  }
  assert(PlotDangerCacheScope::token()!=parentToken && PlotDangerCacheScope::matches(0));
  parentToken=PlotDangerCacheScope::token();
  {
   PlotDangerCacheScope disabled(0,false);
   map.invalidateActivePlayerPlotCache();
   assert(!PlotDangerCacheScope::token());
  }
  assert(PlotDangerCacheScope::token()!=parentToken);
 }
 assert(!PlotDangerCacheScope::token());
 // Actual visibility clearing must preserve movement entries and unrelated
 // defender results, while clearing detection-dependent target scores.
 CvPlot target,unrelated;
 MovementCostCache::Key key;key.data[0]=42;movement.set(key,90);
 g_bestDefenderCachePlot=&target;defenders[7]=123;
 for(int i=0;i<20000;++i){
  unrelated.m_visibilityTeams=1;
  unrelated.m_aiVisibilityCount=new short[MAX_TEAMS]();
  unrelated.m_apaiInvisibleVisibilityCount=new short*[MAX_TEAMS]();
  unrelated.m_apaiInvisibleVisibilityCount[0]=new short[3]();
  unrelated.m_aPlotTeamVisibilityIntensity.push_back(9);
  unrelated.clearVisibilityCounts();
  assert(movement.get(key)==90 && movement.size()==1);
  assert(defenders.size()==1 && defenders[7]==123);
  assert(!unrelated.m_visibilityTeams && !unrelated.m_aiVisibilityCount);
  assert(!unrelated.m_apaiInvisibleVisibilityCount && unrelated.m_aPlotTeamVisibilityIntensity.empty());
 }
 target.clearVisibilityCounts();assert(defenders.empty() && movement.get(key)==90);
 puts("PASS actual turn invalidation: nested/shared/foreign/disabled scopes and suspended parents; 20000 visibility resets retain movement and unrelated defender entries; cached target invalidates.");
}
'''.replace('PATH_FUNCTIONS', '\n'.join(function(plot, sig) for sig in (
    'bool CvPlot::HaveCachedPathValidityResult(', 'void CvPlot::CachePathValidityResult(',
    'void\tCvPlot::NextCachePathEpoch('))).replace(
    'CLEAR', function(plot, 'void CvPlot::clearVisibilityCounts(')).replace(
    'INVALIDATE', function(world, 'void CvMap::invalidateActivePlayerPlotCache('))
compile_and_run(fixture, 'CacheUpkeepRegression', architecture='x86')
