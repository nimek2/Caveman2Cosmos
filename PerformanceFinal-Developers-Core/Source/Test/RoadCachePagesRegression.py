"""Actual paged component cache: boundaries, copies, resets and callback order."""
import subprocess
from NativeRegression import ROOT, compile_and_run

old = subprocess.check_output(['git', 'show', '5a543a387:Sources/ReadOnlyRouteConnectivity.h'], cwd=ROOT).decode('latin1')
old = old.replace('#pragma once', '').replace('ReadOnlyRouteConnectivity', 'BaselineComponents')
source = r'''
#include <vector>
#include <map>
#include <algorithm>
#include <cstdio>
#include <cassert>
'''+(ROOT/'Sources/ReadOnlyRouteConnectivity.h').read_text().replace('#pragma once','').replace(
    'class ReadOnlyRouteConnectivity {','class ReadOnlyRouteConnectivity {\npublic: // Fixture-only access to force epoch rollover.\n')+old+r'''
unsigned rng=0x748321u;unsigned rnd(){rng=1664525u*rng+1013904223u;return rng>>8;}
struct World {
 std::vector<unsigned char> valid;std::vector<int> trace;
 explicit World(int count):valid(count,1){}
 bool accepts(int n){trace.push_back(n*2);return valid[n]!=0;}
 void adjacent(int n,std::vector<int>& out){
  trace.push_back(n*2+1);if(n>0)out.push_back(n-1);if(n+1<(int)valid.size())out.push_back(n+1);
  if(n>=97)out.push_back(n-97);if(n+97<(int)valid.size())out.push_back(n+97);
 }
};
bool oracle(World& world,int from,int to){
 int size=(int)world.valid.size();if(from<0||to<0||from>=size||to>=size)return false;
 if(from==to)return true;if(!world.valid[to])return false;
 std::vector<unsigned char>seen(size,0);std::vector<int>q(1,from),neighbors;seen[from]=1;
 for(size_t i=0;i<q.size();++i){neighbors.clear();world.adjacent(q[i],neighbors);
  for(size_t j=0;j<neighbors.size();++j){int n=neighbors[j];if(!seen[n]&&world.valid[n]){
   if(n==to)return true;seen[n]=1;q.push_back(n);}}
 }return false;
}
int main(){
 const int sizes[]={0,1,2,63,64,1023,1024,1025,2047,2048,2049,4097,6656,24800};
 ReadOnlyRouteConnectivity current(0);BaselineComponents baseline(0);unsigned checks=0,digest=2166136261u;
 for(int trial=0;trial<84;++trial){int count=sizes[trial%14];World a(count),b(count);
  for(int i=0;i<count;++i)a.valid[i]=b.valid[i]=(trial%3==0?1:rnd()%5!=0);
  current.reset(count);baseline.reset(count);
  for(int phase=0;phase<3;++phase){
   if(phase){for(int i=0;i<count;i+=23)a.valid[i]=b.valid[i]=rnd()%3!=0;current.reset(count);baseline.reset(count);}
   for(int query=0;query<80;++query){int from=count?(int)(rnd()%(count+2))-1:-1,to=count?(int)(rnd()%(count+2))-1:0;
    a.trace.clear();b.trace.clear();bool x=baseline.connected(a,from,to),y=current.connected(b,from,to);
    assert(x==y&&a.trace==b.trace);assert(y==oracle(b,from,to));
    digest=(digest^(unsigned)y^(unsigned)(from+1)^(unsigned)(to+1))*16777619u;++checks;
   }
   // Copies must own their pages; resetting one must not clear the other.
   ReadOnlyRouteConnectivity clone=current;BaselineComponents oldClone=baseline;
   int from=count?count/3:0,to=count?count-1:0;a.trace.clear();b.trace.clear();
   assert(oldClone.connected(a,from,to)==clone.connected(b,from,to)&&a.trace==b.trace);
   current.reset(count);baseline.reset(count);
   a.trace.clear();b.trace.clear();assert(oldClone.connected(a,from,to)==clone.connected(b,from,to)&&a.trace==b.trace);
   current=clone;baseline=oldClone;
  }
 }
 // Force wrap without billions of iterations: old labels must be discarded.
 World a(64),b(64);current.reset(64);baseline.reset(64);
 assert(current.connected(b,0,63)&&baseline.connected(a,0,63));
 b.valid[32]=a.valid[32]=0;current.revision=~0u;current.reset(64);baseline.reset(64);
 assert(current.revision==1);assert(!current.connected(b,0,63)&&!baseline.connected(a,0,63));
 printf("PASS page/reset differential: %u oracle comparisons, exact ordered predicates/adjacency, sizes 0..24800, partial/full 1024 pages, repeated invalidations, revision rollover and independent copy/assignment; digest=%08X\n",checks,digest);
}
'''
compile_and_run(source, 'road_cache_pages_regression')
