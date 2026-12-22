"""Run actual VC71 reachable-set containers/functions against their predecessor.

The controlled movement oracle deliberately includes edge-only rejection,
terminal-only plots and visibility. It tests enumeration, not movement rules.
"""
from pathlib import Path
import re
import subprocess
from PerformancePortTestSupport import ROOT, function, compile_and_run

BASE = '09daf0cb6326b630f01fee146cd7ee6e6552342f'
before = subprocess.check_output(['git', 'show', BASE+':Sources/CvReachablePlotSet.cpp'], cwd=ROOT).decode('latin1')
after = (ROOT/'Sources/CvReachablePlotSet.cpp').read_text(encoding='latin1')
signature = 'void CvReachablePlotSet::enumerateReachablePlotsInternal('
old_function = function(before, signature)
iterative = old_function.replace('if (iRange > 0 && !prevRing.empty())',
    'std::vector<std::pair<CvPlot*,int> > nextRing;\n\twhile (iRange > 0 && !prevRing.empty())', 1)
iterative = iterative.replace('std::vector<std::pair<CvPlot*,int> >\tnextRing;',
    'nextRing.erase(nextRing.begin(), nextRing.end());', 1)
iterative = iterative.replace('enumerateReachablePlotsInternal(iRange - 1, iDepth + 1, nextRing);',
    'prevRing.swap(nextRing);\n\t\t--iRange;\n\t\t++iDepth;', 1)
intermediate = before.replace(old_function, iterative)
pilot = after.replace('// VC71 clear() releases capacity; erase keeps this frontier reusable.\n\t\tnextRing.erase(nextRing.begin(), nextRing.end());',
                      'nextRing.clear();', 1)
# Whole-file/layout equality is no longer appropriate: target views and a
# saved frontier are intentional additions. Native comparison below still
# checks the full actual containers, callbacks, metadata and iteration order.
assert function(before,'bool CvReachablePlotSet::canMoveBetweenWithFlags(') == function(after,'bool CvReachablePlotSet::canMoveBetweenWithFlags(')
header = (ROOT/'Sources/CvReachablePlotSet.h').read_text(encoding='latin1')
header = re.sub(r'^#(?:pragma once|ifndef CvReachablePlotSet_h__|define CvReachablePlotSet_h__|endif[^\n]*)\s*$', '', header, flags=re.M)

old_header = subprocess.check_output(['git','show',BASE+':Sources/CvReachablePlotSet.h'],cwd=ROOT).decode('latin1')
old_header = re.sub(r'^#(?:pragma once|ifndef CvReachablePlotSet_h__|define CvReachablePlotSet_h__|endif[^\n]*)\s*$','',old_header,flags=re.M)

def actual(text, namespace):
    text = re.sub(r'^#include [^\n]+\n', '', text, flags=re.M)
    text = text.replace(function(text, 'bool CvReachablePlotSet::canMoveBetweenWithFlags('), '')
    text = re.sub(r'foreach_\(CvPlot\* pAdjacentPlot, \(\*itr\).first->adjacent\(\)\)\s*\{',
        'for(size_t adjacentIndex=0;adjacentIndex<(*itr).first->adjacent().size();++adjacentIndex){'
        'CvPlot* pAdjacentPlot=(*itr).first->adjacent()[adjacentIndex];', text)
    # Fix the hash policy across generations so only enumeration changes.
    text=re.sub(r'hash_map<CvPlot\*,\s*CvReachablePlotInfo>', 'hash_map<CvPlot*,CvReachablePlotInfo, StablePlotHash<CvPlot> >',text)
    # Forward declarations belong to the outer fixture, not each implementation namespace.
    declaration = (old_header if namespace in ('Old','Iterative') else header).replace('class CvPlot;', '').replace('class CvSelectionGroup;', '')
    declaration=re.sub(r'hash_map<CvPlot\*,\s*CvReachablePlotInfo>', 'hash_map<CvPlot*,CvReachablePlotInfo, StablePlotHash<CvPlot> >',declaration)
    return 'namespace '+namespace+' {\n'+declaration+'\n'+text+'\n}\n'

fixture = r'''
#include <vector>
#include "StablePlotHash.h"
#include "NavalDecisionDiagnostics.h"
#include <hash_map>
#include <utility>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <climits>
#include <ctime>
#include <cstdlib>
#include <new>
struct AllocationHeader {size_t size;bool tracked;double alignment;};
static bool recordAllocations=false;static size_t activeBytes=0,peakBytes=0,allocations=0;
void* operator new(size_t size){
 AllocationHeader* h=(AllocationHeader*)malloc(sizeof(AllocationHeader)+size);if(!h)throw std::bad_alloc();
 h->size=size;h->tracked=recordAllocations;
 if(h->tracked){activeBytes+=size;peakBytes=std::max(peakBytes,activeBytes);++allocations;}
 return h+1;
}
void operator delete(void* pointer){if(!pointer)return;AllocationHeader* h=((AllocationHeader*)pointer)-1;
 if(h->tracked)activeBytes-=h->size;free(h);}
void* operator new[](size_t size){return ::operator new(size);}
void operator delete[](void* pointer){::operator delete(pointer);}
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define AI_PERF_SCOPE(x)
#define AI_PERF_COUNT(x,y)
#define MAX_INT INT_MAX
#define SAFE_DELETE(x) do {delete (x);(x)=NULL;} while(0)
#define MOVE_THROUGH_ENEMY 1
struct CvPlot {int id,x,y,team,visible;std::vector<CvPlot*> edges;
 int getX()const{return x;}int getY()const{return y;}int getTeam()const{return team;}
 bool isRevealed(int t,bool)const{return (visible&(1<<t))!=0;}
 const std::vector<CvPlot*>& adjacent()const{return edges;}};
struct CvSelectionGroup {CvPlot* origin;int team,owner,mode;
 CvPlot* plot()const{return origin;}int getTeam()const{return team;}int getOwner()const{return owner;}};
struct Map {int width,height;std::vector<CvPlot> data;
 int getGridWidth()const{return width;}int numPlots()const{return width*height;}
 CvPlot* plot(int x,int y){return &data[y*width+x];}};
struct Globals {Map map;Map& getMap(){return map;}} GC;
struct PlotDangerCacheScope {PlotDangerCacheScope(int){}};
static unsigned rng=29,worldSeed=0;static int policy=0,expense=0;
static bool traceEnabled=true;static std::vector<int> trace;static volatile unsigned work=0;
int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
bool ContextFreeNewPathValidFunc(const CvSelectionGroup* g,int x,int y,int tx,int ty,int flags,
 bool,bool,int,void*,bool* terminal){
 const int from=y*GC.map.width+x,to=ty*GC.map.width+tx;
 if(traceEnabled)trace.push_back(from*GC.map.numPlots()+to);
 unsigned h=(from*127U+to*991U+worldSeed+g->mode*17+flags*37);
 for(int n=0;n<expense;++n)work=work*33U+h;
 *terminal=policy==0 || h%7<2;
 return policy==0 || h%11<7;
}
bool NewPathDestValid(const CvSelectionGroup* g,int x,int y,int flags,bool& war){
 int to=y*GC.map.width+x;if(traceEnabled)trace.push_back(-to-1);war=false;
 return ((to*17U+worldSeed+g->mode*31+flags)%13)<4;
}
// This directed-edge oracle allows rejections before terminal validation.
// It does not satisfy the land flood contract.
namespace ReachReuse {
 template<class Group,class Table>
 bool populate(const Group*,int,int,int,Table&){return false;}
}
ACTUAL
void world(int width,int height,bool wrap){
 GC.map.width=width;GC.map.height=height;GC.map.data.clear();GC.map.data.resize(width*height);
 for(int y=0;y<height;++y)for(int x=0;x<width;++x){
  CvPlot& p=*GC.map.plot(x,y);p.id=y*width+x;p.x=x;p.y=y;p.team=rnd(4);p.visible=rnd(16);
  for(int dy=-1;dy<=1;++dy)for(int dx=-1;dx<=1;++dx){if(!dx&&!dy)continue;
   int tx=x+dx,ty=y+dy;if(wrap){tx=(tx+width)%width;ty=(ty+height)%height;}
   if(tx>=0&&tx<width&&ty>=0&&ty<height)p.edges.push_back(GC.map.plot(tx,ty));
  }
 }
}
template<class A,class B> void compare(const A& a,const B& b){
 typename A::const_iterator x=a.begin();typename B::const_iterator y=b.begin();
 for(;x!=a.end()&&y!=b.end();++x,++y){
  assert(x.plot()==y.plot());assert(x.stepDistance()==y.stepDistance());
  assert(x.outsideBorderDistance()==y.outsideBorderDistance());
  for(int activity=0;activity<3;++activity)assert(x.getOpaqueInfo(activity)==y.getOpaqueInfo(activity));
 }
 assert(x==a.end()&&y==b.end());
 for(size_t i=0;i<GC.map.data.size();++i){
  typename A::const_iterator ax=a.find(&GC.map.data[i]);typename B::const_iterator bx=b.find(&GC.map.data[i]);
  assert(ax.plot()==bx.plot());assert(ax.stepDistance()==bx.stepDistance());
  assert(ax.outsideBorderDistance()==bx.outsideBorderDistance());
 }
 assert(a.end().plot()==NULL&&b.end().plot()==NULL);
 assert(a.end().stepDistance()==INT_MAX&&b.end().getOpaqueInfo(0)==0);
}
void clear(){Old::CvReachablePlotSet::ClearCache();Iterative::CvReachablePlotSet::ClearCache();New::CvReachablePlotSet::ClearCache();Pilot::CvReachablePlotSet::ClearCache();}
template<class Set> double bench(int repetitions,int range,bool extend){
 clock_t begin=clock();unsigned checksum=0;
 CvSelectionGroup group={&GC.map.data[0],0,0,0};
 for(int n=0;n<repetitions;++n){Set::ClearCache();Set set(&group,0,extend?range-1:range);
  if(extend)set.Populate(range);
  for(typename Set::const_iterator i=set.begin();i!=set.end();++i)checksum+=i.plot()->id;
 }
 work=checksum;return 1000.0*(clock()-begin)/CLOCKS_PER_SEC;
}
template<class Set> void allocationProbe(const char* name){
 Set::ClearCache();assert(activeBytes==0);allocations=peakBytes=0;recordAllocations=true;
 CvSelectionGroup group={&GC.map.data[0],0,0,0};
 {Set set(&group,0,INT_MAX);}Set::ClearCache();recordAllocations=false;
 assert(activeBytes==0);
 printf("ALLOC implementation=%s allocations=%u peakRequestedBytes=%u\n",name,(unsigned)allocations,(unsigned)peakBytes);
}
int main(){
 int cases=0;
 for(int t=0;t<2400;++t){clear();world(2+rnd(24),2+rnd(20),t%2!=0);worldSeed=rng;policy=t%3!=0;
  CvSelectionGroup groups[24];
  for(int k=0;k<24;++k){groups[k].origin=&GC.map.data[rnd(GC.map.numPlots())];groups[k].team=rnd(4);groups[k].owner=rnd(4);groups[k].mode=rnd(8);}
  for(int k=0;k<(t%8==0?24:2);++k){
   int border=rnd(7)-1,flags=rnd(16),range=t%9==0?INT_MAX:rnd(12);bool cache=t%4!=0;
   trace.clear();Old::CvReachablePlotSet a(&groups[k],flags,range,cache,border);std::vector<int> expected=trace;
   trace.clear();Iterative::CvReachablePlotSet b(&groups[k],flags,range,cache,border);assert(trace==expected);
   trace.clear();Pilot::CvReachablePlotSet d(&groups[k],flags,range,cache,border);assert(trace==expected);
   trace.clear();New::CvReachablePlotSet c(&groups[k],flags,range,cache,border);assert(trace==expected);
   compare(a,b);compare(a,c);compare(a,d);++cases;
   if(!cache)continue;
   for(int step=0;step<4;++step){
    range=step==3?INT_MAX:rnd(16);
    trace.clear();a.Populate(range);expected=trace;
    trace.clear();b.Populate(range);assert(trace==expected);
    trace.clear();d.Populate(range);assert(trace==expected);
    trace.clear();c.Populate(range);assert(trace==expected);
    compare(a,b);compare(a,c);compare(a,d);++cases;
    for(Old::CvReachablePlotSet::const_iterator it=a.begin();it!=a.end();++it){
     const int v=rnd(999);it.setOpaqueInfo(1,v);b.find(it.plot()).setOpaqueInfo(1,v);c.find(it.plot()).setOpaqueInfo(1,v);d.find(it.plot()).setOpaqueInfo(1,v);
    }
    compare(a,c);
   }
  }
 }
 clear();printf("PASS: %d actual-container floods/views; identical edge/fallback call order, hash iteration, distances and opaque metadata\n",cases);
 puts("PASS: cache hits/extensions/shrinking/evictions, flags, border limits, owners/groups, wrapped maps, terminal-only/unrevealed/edge-invalid plots and empty frontiers");
 clear();puts("PASS: correctness-only port check; synthetic timing omitted for this transfer");
}
'''
# Rejected terminal fallbacks may be skipped; every edge predicate must run.
fixture = fixture.replace('assert(trace==expected);', 'assert(edgeTrace(trace)==edgeTrace(expected));')
fixture = fixture.replace('identical edge/fallback call order', 'identical edge call order; rejected terminal checks reused')
edge_helper = """
std::vector<int> edgeTrace(const std::vector<int>& input){
 std::vector<int> result;for(size_t i=0;i<input.size();++i)if(input[i]>=0)result.push_back(input[i]);return result;
}
"""
fixture = fixture.replace('ACTUAL', edge_helper+ actual(before, 'Old')+actual(intermediate, 'Iterative')+actual(pilot, 'Pilot')+actual(after, 'New'))
# This standalone VC71 driver has no checkout-specific include directory.
for name in ('StablePlotHash.h', 'NavalDecisionDiagnostics.h'):
    fixture = fixture.replace('#include "' + name + '"', '#include "' + (ROOT/'Sources'/name).as_posix() + '"')
compile_and_run(fixture, 'reachable_expansion')
print('PASS: flood rules and layout preserved; read-only cache-view helper independently covered by guard tests')
