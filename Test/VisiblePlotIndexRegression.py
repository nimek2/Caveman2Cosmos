"""Exercise the production map index against full scans, including map identity."""
from pathlib import Path
from NativeRegression import function, compile_and_run

ROOT = Path(__file__).resolve().parents[1]
maps = (ROOT/'Sources/CvMap.cpp').read_text()
plots = (ROOT/'Sources/CvPlot.cpp').read_text()
source = r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <algorithm>
#include "VisiblePlotIndex.h"
typedef int TeamTypes;
enum { NO_TEAM=-1, MAX_TEAMS=6 };
#define PROFILE_FUNC() ((void)0)
#define FASSERT_BOUNDS(lo, hi, n) assert((n)>=(lo)&&(n)<(hi))
#define foreach_(decl, collection) for (decl : collection)
struct CvMap;
struct CvPlot {
 int x,y,count[MAX_TEAMS],stolen[MAX_TEAMS];
 CvPlot():x(0),y(0) { std::fill_n(count,MAX_TEAMS,0);std::fill_n(stolen,MAX_TEAMS,0); }
 int getX()const{return x;} int getY()const{return y;}
 bool isVisible(int team,bool)const{return count[team]>0||stolen[team]>0;}
};
struct CvMap {
 VisiblePlotIndex m_visiblePlotIndex;
 int id;mutable int reads;
 std::vector<CvPlot> plots;
 CvMap(int type):id(type),reads(0){}
 int getType()const{return id;}
 bool plotsInitialized()const{return !plots.empty();}
 int numPlots()const{return int(plots.size());}
 int plotNum(int x,int y)const{return y*10+x;}
 const CvPlot* plotByIndex(int i)const{++reads;return &plots[i];}
 int plotIndexIfOwned(const CvPlot*p)const{
  int i=plotNum(p->x,p->y);
  return i>=0&&i<numPlots()&&&plots[i]==p?i:-1;
 }
 void rebuildVisiblePlotIndex();
 const std::vector<int>& getVisiblePlotIndices(int)const;
 static void updatePlotVisibility(const CvPlot&,int,bool);
 static void clearPlotVisibility(const CvPlot&);
};
struct Globals {
 std::vector<CvMap*> maps;int current;
 CvMap& getMap(){return *maps[current];}
 const std::vector<CvMap*>& getMaps(){return maps;}
} GC;
'''
for signature in ['CvMap* visibilityPlotMap(', 'void CvMap::rebuildVisiblePlotIndex(',
                  'const std::vector<int>& CvMap::getVisiblePlotIndices(',
                  'void CvMap::updatePlotVisibility(', 'void CvMap::clearPlotVisibility(']:
    source += function(maps, signature)+'\n'
source += r'''
void initialize(CvMap& map,int size) {
 map.plots.resize(size);
 for(int i=0;i<size;++i){map.plots[i].x=i%10;map.plots[i].y=i/10;}
}
void verify(CvMap& map) {
 for(int team=0;team<MAX_TEAMS;++team){
  std::vector<int> expected;
  for(int i=0;i<map.numPlots();++i)if(map.plots[i].isVisible(team,false))expected.push_back(i);
  assert(expected==map.getVisiblePlotIndices(team));
 }
}
void change(CvPlot& plot,int team,int delta,bool stolen=false){
 bool before=plot.isVisible(team,false);
 (stolen?plot.stolen[team]:plot.count[team])+=delta;
 assert(plot.count[team]>=0&&plot.stolen[team]>=0);
 if(before!=plot.isVisible(team,false))CvMap::updatePlotVisibility(plot,team,plot.isVisible(team,false));
}
int main(){
 CvMap earth(0),moon(1),empty(2);
 GC.maps.push_back(&earth);GC.maps.push_back(&moon);GC.maps.push_back(&empty);GC.current=0;
 initialize(earth,100);initialize(moon,100);
 earth.plots[5].count[0]=2;moon.plots[5].count[1]=1;
 // One initialization pass builds all team rows; later reads visit no plots.
 verify(earth);assert(earth.reads==100);verify(moon);verify(empty);
 earth.reads=moon.reads=0;verify(earth);verify(moon);assert(earth.reads==0&&moon.reads==0);
 change(earth.plots[5],0,-1);verify(earth); // overlapping sight, no transition
 change(earth.plots[5],0,1,true);change(earth.plots[5],0,-1);verify(earth);
 change(earth.plots[5],0,-1,true);verify(earth); // stolen sight was the last source
 change(moon.plots[6],2,1);verify(moon);verify(earth); // same coordinates, inactive map
 CvPlot temporary;temporary.x=6;change(temporary,2,1);verify(earth);verify(moon);
 // Churn before reads, including disappear/reappear, must retain sorted unique IDs.
 unsigned state=12345;
 for(int n=0;n<30000;++n){
  state=state*1664525u+1013904223u;
  CvMap& map=*GC.maps[(state>>16)%2];
  int index=int((state>>8)%100),team=int(state%MAX_TEAMS);
  CvPlot& p=map.plots[index];
  change(p,team,p.count[team]>0?-1:1);
  if(n%79==0){verify(earth);verify(moon);}
 }
 verify(earth);verify(moon);
 // Full recalculation removes old memberships before re-adding sight.
 for(int i=0;i<earth.numPlots();++i){
  CvPlot& p=earth.plots[i];CvMap::clearPlotVisibility(p);
  std::fill_n(p.count,MAX_TEAMS,0);std::fill_n(p.stolen,MAX_TEAMS,0);
 }
 verify(earth);change(earth.plots[33],4,1);verify(earth);
 // A map reset / reload must not retain rows from its former storage.
 earth.m_visiblePlotIndex.clear();earth.plots.clear();initialize(earth,50);
 earth.plots[12].stolen[5]=1;verify(earth);
 assert(earth.getVisiblePlotIndices(NO_TEAM).empty());
 puts("PASS visible index: overlaps, stolen sight, movement churn, sorted order, maps, reset, warm reads");
}
'''

# The real counter paths must publish transitions before callbacks can read rows.
for signature in ['void CvPlot::changeVisibilityCount(', 'void CvPlot::changeStolenVisibilityCount(']:
    body = function(plots, signature)
    update = body.index('CvMap::updatePlotVisibility(')
    assert body.index('if (bOldVisible != isVisible(eTeam, false))') < update < body.index('setRevealed(')
assert 'CvMap::clearPlotVisibility(*this)' in function(plots, 'void CvPlot::clearVisibilityCounts(')
assert 'CvMap::clearPlotVisibility(*this)' in function(plots, 'void CvPlot::reset(')
assert 'CvMap::clearPlotVisibility(' not in function(plots, 'void CvPlot::uninit(')
compile_and_run(source, 'VisiblePlotIndexRegression', 'x86')
compile_and_run(source, 'VisiblePlotIndexRegression', 'x64')
