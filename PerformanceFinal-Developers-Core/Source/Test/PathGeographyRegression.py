"""Actual shared-topology header: exhaustive edges, lifecycle and exact search order."""
from NativeRegression import ROOT, compile_and_run, function

header = (ROOT/'Sources/PathGeography.h').read_text(encoding='ascii')
fixture = r'''
#include <cassert>
#include <cstdio>
#include <ctime>
#include <algorithm>
HEADER
struct Plot { int id; bool water,road,known; };
struct Graph {
 int w,h;bool wx,wy;std::vector<Plot> plots;
 Graph(int x,int y,bool a,bool b):w(x),h(y),wx(a),wy(b),plots(x*y){
  for(int i=0;i<size();++i){plots[i].id=i;plots[i].water=false;plots[i].road=true;plots[i].known=true;}}
 int size() const{return w*h;}
 Plot* neighbor(int p,int d) const {
  const int dx[]={0,1,1,1,0,-1,-1,-1},dy[]={1,1,0,-1,-1,-1,0,1};
  int x=p%w+dx[d],y=p/w+dy[d];
  if(wx)x=(x+w)%w;if(wy)y=(y+h)%h;
  return x<0||x>=w||y<0||y>=h?0:const_cast<Plot*>(&plots[y*w+x]);
 }
};
unsigned seed=197;int rnd(int n){seed=1664525*seed+1013904223;return (seed>>1)%n;}
std::vector<int> flood(const Graph& g,const PathGeography<Plot>* cache,int origin){
 std::vector<int> seen(g.size(),0),q(1,origin);seen[origin]=1;
 for(unsigned h=0;h<q.size();++h)for(int d=0;d<8;++d){
  Plot* p=cache?cache->neighbor(q[h],d):g.neighbor(q[h],d);
  if(p&&!seen[p->id]&&!p->water&&p->known){seen[p->id]=1;q.push_back(p->id);}}
 return q;
}
int main(){
 PathGeography<Plot> cache;unsigned edges=0;int searches=0;
 assert(cache.empty()&&cache.bytes()==0);
 for(int w=1;w<=41;++w)for(int h=1;h<=23;++h)for(int flags=0;flags<4;++flags){
  Graph g(w,h,(flags&1)!=0,(flags&2)!=0);cache.build(g);
  assert(cache.size()==g.size());assert(cache.bytes()>=g.size()*8*sizeof(Plot*));
  for(int p=0;p<g.size();++p)for(int d=0;d<8;++d){assert(cache.neighbor(p,d)==g.neighbor(p,d));assert(cache.neighbors(p)[d]==g.neighbor(p,d));++edges;}
  // Geography cannot cache the outcome of a terrain/knowledge/unit-rule test.
  for(int repeat=0;repeat<3;++repeat){
   for(int p=0;p<g.size();++p){g.plots[p].water=rnd(5)==0;g.plots[p].known=rnd(7)!=0;g.plots[p].road=rnd(3)!=0;}
   const int origin=rnd(g.size());assert(flood(g,0,origin)==flood(g,&cache,origin));++searches;
  }
  // Reset before map storage goes away; same dimensions are not a cache key.
  cache.clear();assert(cache.empty()&&cache.bytes()==0);
 }
 Graph a(108,200,true,false),b(108,200,true,false);cache.build(a);
 cache.clear();cache.build(b);
 assert(cache.neighbor(109,0)==b.neighbor(109,0));
 // Multiple simultaneously live maps have independent pointer ownership.
 PathGeography<Plot> other;other.build(a);
 assert(other.neighbor(109,0)==a.neighbor(109,0));
 volatile unsigned checksum=0;const int repeats=60;
 clock_t start=clock();for(int i=0;i<repeats;++i)for(int p=0;p<b.size();++p)for(int d=0;d<8;++d){Plot* n=b.neighbor(p,d);if(n)checksum+=n->id;}
 double oldMs=1000.0*(clock()-start)/CLOCKS_PER_SEC;
 start=clock();for(int i=0;i<repeats;++i)for(int p=0;p<b.size();++p)for(int d=0;d<8;++d){Plot* n=cache.neighbor(p,d);if(n)checksum+=n->id;}
 double newMs=1000.0*(clock()-start)/CLOCKS_PER_SEC;
 printf("PASS edges=%u identical_order_floods=%d same_size_reload multiple_maps narrow_wraps live_permissions\n",edges,searches);
 printf("MICRO edges=%d legacy_ms=%.3f cached_ms=%.3f bytes=%u pointer_bytes=%u checksum=%u (synthetic, not game timing)\n",repeats*b.size()*8,oldMs,newMs,(unsigned)cache.bytes(),(unsigned)sizeof(Plot*),checksum);
}
'''
compile_and_run(fixture.replace('HEADER', header), 'path_geography')


import re,subprocess
maps=(ROOT/'Sources/CvMap.cpp').read_text(encoding='latin1')
assert function(maps,'void CvMap::uninit()').index('m_pathGeography.clear()')<function(maps,'void CvMap::uninit()').index('SAFE_DELETE_ARRAY(m_pMapPlots)')
assert 'm_pathGeography' not in function(maps,'void CvMap::write(')
path=(ROOT/'Sources/CvPathGenerator.cpp').read_text(encoding='latin1')
port='90c25828a'
old,ported=(subprocess.check_output(['git','show',commit+':Sources/CvPathGenerator.cpp'],
                                     cwd=ROOT).decode('latin1') for commit in (port+'^',port))
row_pattern=r'CvPlot\* const\* (nodeNeighbors|terminalNeighbors|plotNeighbors) = GC.getMap\(\).pathNeighbors\((node->m_plot|pTo|nodePlot)\);'
ported,rows=re.subn(row_pattern,'',ported)
assert rows==5
for name,origin in [('nodeNeighbors','node->m_plot'),('terminalNeighbors','pTo'),('plotNeighbors','nodePlot')]:
 assert path.count(name+'[iI]')=={'nodeNeighbors':2,'terminalNeighbors':1,'plotNeighbors':2}[name]
 ported=ported.replace(name+'[iI]','plotDirection('+origin+'->getX(), '+origin+'->getY(), (DirectionTypes)iI)')
assert len(re.findall(row_pattern,path))==5
assert re.sub(r'\s+','',ported)==re.sub(r'\s+','',old)
print('PASS topology port changed only neighbor lookups; current path engine retains all five directional row reads')
