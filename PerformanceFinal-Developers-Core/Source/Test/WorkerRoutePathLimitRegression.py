"""Native VC71 check: exact route ranking and the integer path bound."""
from pathlib import Path
import os
import subprocess

repo = Path(__file__).resolve().parents[1]
out = repo / 'Build/WorkerRoutePathLimitRegression'
out.mkdir(parents=True, exist_ok=True)
(out/'test.cpp').write_text(r'''
#include <cassert>
#include <cstdio>
#include <climits>
#include "WorkerRoutePathLimit.h"
int score(int turns,int percent){return (10000/(turns+1))*percent/100;}
unsigned int rng=1983;
int random(int limit){rng=1664525*rng+1013904223;return (rng>>1)%limit;}
int main(){
 int checks=0,pruned=0;
 for(int p=1;p<=400;++p)for(int b=0;b<=40000;b+=19){
  int bound=workerRoutePathLimit(p,b);
  if(bound>=0)assert(score(bound,p)>b);
  assert(score(bound+1,p)<=b);++checks;
 }
 assert(workerRoutePathLimit(100,INT_MAX)==-1);
 assert(workerRoutePathLimit(0,0)==-1);
 // Thousands of different priorities, failed paths, ties, zero-turn builds,
 // and long detours. Preserve the same winner in original iteration order.
 for(int trial=0;trial<20000;++trial){
  int oldBest=0,newBest=0,oldIndex=-1,newIndex=-1;
  for(int candidate=0;candidate<100;++candidate){
   int turns=random(30000),percent=1+random(400);bool reachable=random(4)!=0;
   if(candidate%11==0)turns=random(5);
   int v=score(turns,percent);
   if(reachable && v>oldBest){oldBest=v;oldIndex=candidate;}
   int bound=workerRoutePathLimit(percent,newBest);
   if(!reachable || turns>bound){++pruned;continue;}
   if(v>newBest){newBest=v;newIndex=candidate;}
  }
  assert(oldBest==newBest && oldIndex==newIndex);
 }
 printf("PASS: %d exact bounds; 20000 ranked sequences; %d losing searches pruned\n",checks,pruned);
}
''')
sdk=next(p/'Build/deps/Microsoft Visual C++ Toolkit 2003' for p in (repo,*repo.parents) if (p/'Build/deps/Microsoft Visual C++ Toolkit 2003/bin/cl.exe').exists())
env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env['PATH']
subprocess.run([str(sdk/'bin/cl.exe'),'/nologo','/O2','/EHsc','/MD',
                '/I'+str(sdk/'include'),'/I'+str(repo/'Sources'),
                '/Fetest.exe','/Fotest.obj','test.cpp','/link',
                '/LIBPATH:'+str(sdk/'lib')],cwd=out,env=env,check=True)
subprocess.run([str(out/'test.exe')],cwd=out,env=env,check=True)
