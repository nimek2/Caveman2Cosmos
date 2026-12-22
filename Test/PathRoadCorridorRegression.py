"""Native production helper oracle, shared with routeRev."""
from NativeRegression import ROOT, compile_and_run

source = r'''

#include "HEADER"
#include <cassert>
#include <cstdio>
#include <cstdlib>
struct Graph {
 int w,h;bool wrap;std::vector<int> tiles;
 Graph(int x,int y,bool r):w(x),h(y),wrap(r),tiles(x*y,3){}
 int size()const{return w*h;}
 bool land(int p)const{return (tiles[p]&1)!=0;}
 bool road(int p)const{return land(p) && (tiles[p]&2)!=0;}
 int rail(int p)const{return road(p)&&(tiles[p]&4)?5:0;}
 bool crossing(int,int)const{return true;}
 int distance(int a,int b)const{
  int dx=std::abs(a%w-b%w);
  return std::max(wrap?std::min(dx,w-dx):dx,std::abs(a/w-b/w));
 }
 int offset(int a,int b)const{return distance(a,b);}
 int neighbor(int p,int d)const{
  const int dx[]={0,1,1,1,0,-1,-1,-1},dy[]={-1,-1,0,1,1,1,0,-1};
  int x=p%w+dx[d],y=p/w+dy[d];if(y<0||y>=h)return -1;
  if(wrap)x=(x+w)%w;else if(x<0||x>=w)return -1;return y*w+x;
 }
};
bool reachable(const Graph& g,int a,int b){
 if(!g.road(a)||!g.road(b))return false;
 std::vector<int> seen(g.size(),0),q(1,a);seen[a]=1;
 for(unsigned h=0;h<q.size();++h){if(q[h]==b)return true;for(int d=0;d<8;++d){int n=g.neighbor(q[h],d);if(n>=0&&!seen[n]&&g.road(n)){seen[n]=1;q.push_back(n);}}}return false;
}
unsigned seed=19;int rnd(int n){seed=1664525*seed+1013904223;return (seed>>1)%n;}
int main(){
 PathRoadCorridor guide;int checks=0;
 for(int i=0;i<5000;++i){Graph g(5+rnd(18),5+rnd(18),i%2!=0);
  for(int p=0;p<g.size();++p)g.tiles[p]=rnd(5)==0?0:(rnd(3)==0?1:3);
  const int a=rnd(g.size()),b=rnd(g.size());const bool r=guide.build(g,a,b,g.size());
  assert(r==reachable(g,a,b));if(r){assert(guide.allows(a)&&guide.allows(b));for(int p=0;p<g.size();++p)if(guide.allows(p))assert(g.land(p));}
  assert(guide.visits()<=g.size());++checks;
  g.tiles[b]=0;assert(!guide.build(g,a,b));for(int p=0;p<g.size();++p)assert(!guide.allows(p));
 }
 Graph longRoad(80,3,false);for(int p=0;p<longRoad.size();++p)longRoad.tiles[p]=0;
 for(int x=0;x<80;++x)longRoad.tiles[80+x]=3;
 assert(!guide.build(longRoad,80,159,12));assert(guide.visits()==12);
 assert(guide.build(longRoad,80,159,200));
 for(int x=0;x<80;++x)longRoad.tiles[80+x]=7;
 assert(guide.buildRail(longRoad,80,159,100)&&guide.visits()==79);
 assert(!guide.buildRail(longRoad,80,159,50)&&!guide.allows(80));
 longRoad.tiles[120]=3;assert(!guide.buildRail(longRoad,80,159,100));
 assert(guide.build(longRoad,80,159,200));
 longRoad.tiles[120]=0;assert(!guide.build(longRoad,80,159,200));
 assert(!guide.build(longRoad,-1,159));assert(!guide.allows(-1));
 printf("PASS: %d random road graphs vs independent BFS; wraps, foreign/unrevealed/water masks, mutations, bounded exhaustion and no stale corridor\n",checks);
}
'''
compile_and_run(source.replace("HEADER", (ROOT/"Sources"/"PathRoadCorridor.h").as_posix()), "road_corridor")
