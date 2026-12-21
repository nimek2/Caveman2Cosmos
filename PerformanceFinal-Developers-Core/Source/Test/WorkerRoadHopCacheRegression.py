"""Verify that the real shared road field retains every cost and guide."""
from NativeRegression import compile_and_run

compile_and_run(r'''
#include <cassert>
#include <cstdio>
#include "WorkerRoadHopCache.h"
struct Graph {
 int shift, blocked, denominator;mutable long probes;
 Graph():shift(0),blocked(-1),denominator(12),probes(0){}
 bool land(int index)const{return index>=0&&index<180&&index!=blocked;}
 int neighbor(int index,int direction)const{++probes;return direction==0?index+1:direction==1?index-1:-1;}
 int roadCost(int from,int to)const{return 1+shift+(from+to)%5;}
 int distance(int a,int b)const{return a>b?a-b:b-a;}
 int localCost()const{return denominator;}
};
void compare(const TenderLandHops& a,const TenderLandHops& b) {
 for(int i=0;i<180;++i){
  assert(a.cost(i)==b.cost(i));std::vector<int> x,y;
  a.appendGuide(i,x);b.appendGuide(i,y);assert(x==y);
 }
}
int main(){
 WorkerRoadHops::Cache cache;Graph baseline,current;unsigned __int64 network=1;
 long fresh=0,reused=0;
 for(int i=0;i<2000;++i){
  int map=(i/40)%2,team=(i/20)%2,origin=15+(i/10)%9,moves=1+(i/5)%2;
  if(i%15==0){++network;current.blocked=baseline.blocked=20+i%50;}
  if(i%35==0){WorkerRoadHops::invalidate();current.shift=baseline.shift=i%8;}
  TenderLandHops old;old.build(baseline,origin,96);++fresh;
  const long previous=current.probes;
  const TenderLandHops& shared=cache.get(current,map,team,origin,moves,network);
  reused+=current.probes==previous;
  compare(old,shared);
 }
 const long baselineProbes=baseline.probes, measuredProbes=current.probes;
 // New keys and changed topology must miss.
 for(int k=0;k<5;++k){
  const long previous=current.probes;
  cache.get(current,k==0?99:1,k==1?99:1,k==2?75:15,k==3?99:3,network+k);
  assert(current.probes>previous);
 }
 cache.get(current,0,0,15,1,network);
 long previous=current.probes;
 cache.get(current,0,0,15,1,network);assert(current.probes==previous);
 WorkerRoadHops::invalidate();
 current.shift=baseline.shift=9;
 TenderLandHops expected;expected.build(baseline,15,96);
 compare(expected,cache.get(current,0,0,15,1,network));assert(current.probes>previous);
 previous=current.probes;
 current.blocked=baseline.blocked=17;
 expected.build(baseline,15,96);
 compare(expected,cache.get(current,0,0,15,1,++network));assert(current.probes>previous);
 previous=current.probes;
 current.denominator=20;
 cache.get(current,0,0,15,1,network);assert(current.probes>previous);
 const TenderLandHops& oldMap = cache.get(current,0,0,15,1,network);
 assert(oldMap.cost(15)==0);
 cache.clear();
 assert(oldMap.cost(15)==INT_MAX);
 previous=current.probes;
 assert(cache.get(current,0,0,15,1,network).cost(15)==0 && current.probes>previous);
 assert(reused>1000&&measuredProbes<baselineProbes);
 // City-job selectors use 512 nodes; route selectors use 96. A short field
 // must never satisfy the longer query, including hash-slot collisions.
 current.blocked=-1;
 WorkerRoadHops::invalidate();
 for(int turn=0;turn<200;++turn){
  for(int budget=96;budget<=512;budget+=416){
   TenderLandHops full;full.build(current,15,budget);
   compare(full,cache.get(current,0,0,15,1,network,budget));
   const long stable=current.probes;
   compare(full,cache.get(current,0,0,15,1,network,budget));
   assert(current.probes==stable);
  }
  if(turn%10==0){current.shift=turn%7;WorkerRoadHops::invalidate();}
 }
 printf("PASS %ld identical road fields; builds %ld -> %ld, neighbor probes %ld -> %ld\n",
  fresh,fresh,fresh-reused,baselineProbes,measuredProbes);
}
''', 'worker_road_hop_cache')
