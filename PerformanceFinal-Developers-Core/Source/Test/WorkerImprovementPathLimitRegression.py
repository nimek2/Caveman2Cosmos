"""Native production helper oracle, shared with routeRev."""
from NativeRegression import ROOT, compile_and_run

source = r'''

#include <cassert>
#include <cstdio>
#include "HEADER"
unsigned int rng=20261013;
int random(int n){rng=1664525*rng+1013904223;return (rng>>1)%n;}
int serviceScore(int raw,int turns){return turns<1 ? std::max(1,raw)*3/2 : std::max(1,raw/turns);}
int main(){
 int checks=0,pruned=0;
 for(int n=0;n<=20000;n+=7)for(int factor=1;factor<=3;++factor)for(int best=0;best<=40000;best+=101){
  int limit=workerImprovementPathLimit(n,factor,best);
  if(limit>=0)assert((n/(limit+1))*factor>best);
  assert((n/(limit+2))*factor<=best);++checks;
 }
 assert(workerImprovementPathLimit(1000,2,INT_MAX)==-1);
 assert(workerImprovementPathLimit((__int64)INT_MAX*1000,1,0)==INT_MAX);
 assert(workerServiceBonusPathLimit(100,INT_MAX,100)==-1);
 for(int trial=0;trial<30000;++trial){
  int oldBest=0,newBest=0,oldId=-1,newId=-1;
  int oldService=0,newService=0,oldServiceId=-1,newServiceId=-1;
  for(int id=0;id<60;++id){
   int raw=random(400)-40,turns=random(120),allowed=random(30);
   bool reachable=random(5)!=0,current=random(12)==0,city=random(2)!=0;
   bool bonus=random(2)!=0,emptyMovement=random(2)!=0;
   // Local improvements: the current tile gets 3/2 before multiplying by 1000.
   // Resource improvements: current tile gets 3, city radius gets 2 after division.
   int base=bonus ? raw*1000*(current?3:1) : (current?raw*3/2:raw)*1000;
   int multiplier=bonus && city ? 2 : 1;
   int effectiveTurns=turns+(!bonus && !current && emptyMovement ? 1 : 0);
   int score=(base/(effectiveTurns+1))*multiplier;
   if(reachable && score>oldBest){oldBest=score;oldId=id;}
   // A positive countervalue omitted by the precheck can only raise the bound.
   int counter=random(200),upper=base+counter*1000*(bonus && current?3:1);
   int limit=workerImprovementPathLimit(upper,multiplier,newBest);
   if(reachable && turns<=limit){if(score>newBest){newBest=score;newId=id;}}
   else ++pruned;
   assert(oldBest==newBest && oldId==newId);
   int service=serviceScore(raw,turns);
   if(reachable && turns<=allowed && service>oldService){oldService=service;oldServiceId=id;}
   int serviceLimit=workerServiceBonusPathLimit(raw,newService,allowed);
   if(reachable && turns<=serviceLimit && service>newService){newService=service;newServiceId=id;}
   assert(oldService==newService && oldServiceId==newServiceId);
  }
 }
 printf("PASS: %d exact integer bounds; 30000 ranked sequences for local/resource/service cases; %d searches omitted\n",checks,pruned);
}
'''
compile_and_run(source.replace("HEADER", (ROOT/"Sources"/"WorkerImprovementPathLimit.h").as_posix()), "worker_bounds")
