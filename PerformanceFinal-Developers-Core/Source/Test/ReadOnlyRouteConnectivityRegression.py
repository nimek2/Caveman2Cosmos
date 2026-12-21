"""Exact read-only route components vs independent BFS using pinned routeValid."""
from NativeRegression import ROOT,function,compile_and_run
import subprocess
old=subprocess.check_output(['git','show','cd03cc6a9:Sources/CvGameCoreUtils.cpp'],cwd=ROOT).decode('latin1')
predicate=function(old,'int routeValid(').replace('int routeValid(','int originalRouteValid(',1)
prefix=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <algorithm>
typedef int PlayerTypes;typedef int RouteTypes;
unsigned long GetCurrentThreadId(){return 1;}
#include "WorkerRouteQueryMemo.h"
#include "NativeRoutePolicy.h"
#include "ReadOnlyRouteConnectivity.h"
struct CvPlot {int owner,road,best;bool owned;
 bool isOwned()const{return owned;}int getTeam()const{return owner;}
 int getRouteType()const{return road;}};
struct Map {CvPlot plots[64];bool wrapX,wrapY;int getType()const{return 0;}
 int plotNum(int x,int y)const{return y*8+x;}CvPlot*plotSorenINLINE(int x,int y){return &plots[plotNum(x,y)];}};
struct Globals {Map map;Map&getMap(){return map;}}GC;
struct Player {int team;int getTeam()const{return team;}int getBestRoute(const CvPlot*p)const{return p->best;}}players[3];
#define GET_PLAYER(x) players[x]
struct FAStar{int owner;};struct FAStarNode{int m_iX,m_iY;};
struct Face {int GetInfo(FAStar*f){return f->owner;}};
struct DLL {Face face;Face*getFAStarIFace(){return &face;}}dll,*gDLL=&dll;
void adjacent(int node,std::vector<int>&out){
 for(int dy=-1;dy<=1;++dy)for(int dx=-1;dx<=1;++dx)if(dx||dy){
  int x=node%8+dx,y=node/8+dy;
  if(GC.map.wrapX)x=(x+8)%8;if(GC.map.wrapY)y=(y+8)%8;
  if(x>=0&&x<8&&y>=0&&y<8)out.push_back(y*8+x);
 }
}
struct World {int owner;int calls[64];World(int o):owner(o){std::fill(calls,calls+64,0);}
 bool accepts(int node){++calls[node];return NativeRoutePolicy::accepts(players[owner],&GC.map.plots[node]);}
 void adjacent(int node,std::vector<int>&out){::adjacent(node,out);}
};
unsigned seed=0x78628;unsigned randomValue(){seed=1664525u*seed+1013904223u;return seed>>9;}
'''
body=r'''
bool oracle(int owner,int from,int to){
 bool seen[64]={false};std::vector<int>queue(1,from),neighbors;seen[from]=true;FAStar f;f.owner=owner;
 FAStarNode parent,node;
 for(size_t i=0;i<queue.size();++i){if(queue[i]==to)return true;neighbors.clear();adjacent(queue[i],neighbors);
  for(size_t j=0;j<neighbors.size();++j){int n=neighbors[j];node.m_iX=n%8;node.m_iY=n/8;
   if(!seen[n]&&originalRouteValid(&parent,&node,0,NULL,&f)){seen[n]=true;queue.push_back(n);}
  }
 }return false;
}
int main(){for(int p=0;p<3;++p)players[p].team=p;
 unsigned queries=0;
 for(int trial=0;trial<240;++trial){
  GC.map.wrapX=(trial&1)!=0;GC.map.wrapY=(trial&2)!=0;int owner=trial%3;
  for(int i=0;i<64;++i){CvPlot&p=GC.map.plots[i];p.owner=randomValue()%3;p.owned=randomValue()%3!=0;
   p.road=(int)(randomValue()%5)-1;p.best=(int)(randomValue()%5)-1;
   if(trial%5==0){p.owner=owner;p.road=p.best=1;} // Large connected components.
  }
  {World world(owner);ReadOnlyRouteConnectivity graph(64);
   for(int a=0;a<64;++a)for(int b=0;b<64;++b){assert(graph.connected(world,a,b)==oracle(owner,a,b));++queries;}
   for(int i=0;i<64;++i)assert(world.calls[i]<=1);
  }
  // Orders/tech/terrain/ownership changes are read by a new planning phase.
  GC.map.plots[trial%64].road=3;GC.map.plots[(trial+7)%64].owner=(owner+1)%3;
  {World world(owner);ReadOnlyRouteConnectivity graph(64);
   for(int a=0;a<64;++a){int b=(a*7+trial)%64;assert(graph.connected(world,a,b)==oracle(owner,a,b));++queries;}
  }
 }
 for(int i=0;i<64;++i){GC.map.plots[i].owned=true;GC.map.plots[i].owner=0;GC.map.plots[i].road=GC.map.plots[i].best=1;}
 GC.map.plots[0].road=-1;
 {World world(0);ReadOnlyRouteConnectivity graph(64);assert(graph.connected(world,0,63));assert(!graph.connected(world,63,0));assert(graph.connected(world,0,0));}
 printf("PASS %u native-predicate BFS comparisons: all endpoint pairs, roads/rails/NO_ROUTE/owners, diagonal/wrapped maps, disconnected components, asymmetric native root exception and fresh phases; <=1 plot predicate per phase\n",queries);
}
'''
compile_and_run(prefix+predicate+body,'readonly_route_connectivity')
