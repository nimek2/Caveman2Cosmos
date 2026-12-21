"""The real danger lookup must retain every LRU hit, eviction and invalidation."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run
header=(ROOT/'Sources/CvPlayerAI.h').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','HEAD:Sources/CvPlayerAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
fixture=r'''
#include <algorithm>
#include <cassert>
#include <cstdio>
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define foreach_(decl,items) for(decl:items)
#define PLOT_DANGER_CACHING
#define PLOT_DANGER_CACHE_SIZE 128
enum {NO_PLAYER=-1,DANGER_RANGE=4};typedef int PlayerTypes;
'''
for signature in ('struct plotDangerCacheEntry', 'class plotDangerCache\n'):
    fixture+=function(header,signature)+';\n'
fixture+=r'''
struct CvPlot {int x,y;int getX()const{return x;}int getY()const{return y;}};
struct CvPlayerAI {
 int player,world;mutable int plotDangerCacheReads,plotDangerCacheHits,computations;
 mutable class plotDangerCache plotDangerCache;
 int getID()const{return player;}
 int AI_getPlotDangerInternal(const CvPlot*p,int r,bool moves)const{++computations;return (p->x*19+p->y*23+r*17+player*31+world*11+(moves?7:0))%100;}
 int before(const CvPlot*,int,bool)const;int after(const CvPlot*,int,bool)const;
};
'''
for source,name in ((old,'before'),(new,'after')):
    fixture+=function(source,'int CvPlayerAI::AI_getPlotDanger(').replace('::AI_getPlotDanger(', '::'+name+'(')+'\n'
fixture+=r'''
unsigned seed=197;int rnd(int n){seed=seed*1664525u+1013904223u;return(seed>>8)%n;}
int main(){CvPlayerAI a,b;a.player=a.world=a.plotDangerCacheReads=a.plotDangerCacheHits=a.computations=0;b=a;CvPlot plots[500];
 for(int p=0;p<500;++p){plots[p].x=p%29;plots[p].y=p/29;}
 for(int q=0;q<500000;++q){
  if(q%431==0){a.plotDangerCache.clear();b.plotDangerCache.clear();++a.world;++b.world;}
  a.player=b.player=rnd(3);int n=rnd(5)?rnd(23):rnd(500);int range=rnd(4)==0?-1:rnd(6);bool moves=rnd(3)==0;
  assert(a.before(&plots[n],range,moves)==b.after(&plots[n],range,moves));
  assert(a.computations==b.computations&&a.plotDangerCacheHits==b.plotDangerCacheHits);
  assert(a.plotDangerCache.currentUseCounter==b.plotDangerCache.currentUseCounter);
  for(int i=0;i<128;++i){const plotDangerCacheEntry&x=a.plotDangerCache.entries[i];const plotDangerCacheEntry&y=b.plotDangerCache.entries[i];
   assert(x.plotX==y.plotX&&x.plotY==y.plotY&&x.iRange==y.iRange&&x.bTestMoves==y.bTestMoves&&x.ePlayer==y.ePlayer&&x.iResult==y.iResult&&x.iLastUseCount==y.iLastUseCount);
  }
 }
 printf("PASS 500000 actual danger lookups: exact results, internal calls, hits, LRU order, collision eviction and reset; %d hits\n",a.plotDangerCacheHits);
}
'''
compile_and_run(fixture,'plot_danger_hints')
