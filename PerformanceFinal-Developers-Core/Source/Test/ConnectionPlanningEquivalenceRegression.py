"""Cache-only comparison; newer city attachment policy is tested separately."""
from NativeRegression import ROOT,compile_and_run
import ast,re,subprocess
tree=ast.parse((ROOT/'Test/ConnectionRequestsRegression.py').read_text())
values={}
for node in tree.body:
    if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ('prefix','body'):
        values[node.targets[0].id]=ast.literal_eval(node.value)
prefix=values['prefix'].replace('int cityScans=0,routeQueries=0,nativePaths=0;','int cityScans=0,routeQueries=0,nativePaths=0,routeSearches=0;')
prefix=prefix.replace('  const CvPlot*from=','  ++routeSearches;const CvPlot*from=')
header=(ROOT/'Sources/ConnectionRequests.h').read_text()
before=subprocess.check_output(['git','show','cd1a61f02:Sources/ConnectionRequests.cpp'],cwd=ROOT,text=True)
def strip(text):return re.sub(r'^#include[^\n]*\n','',text,flags=re.M)
before=strip(before).replace('namespace ConnectionRequests {','namespace ConnectionRequestsBefore {')
header=strip(header).replace('#pragma once','').replace('namespace ConnectionRequests','namespace ConnectionRequestsBefore')
after=strip(subprocess.check_output(['git','show','b260d5d8e:Sources/ConnectionRequests.cpp'],cwd=ROOT,text=True))
setup=values['body'].split('int main()')[0]
body=r'''
unsigned seed=0x23487;unsigned randomValue(){seed=1664525u*seed+1013904223u;return seed>>9;}
int main(){CvCity cities[8];CvUnitAI worker;unsigned comparisons=0,oldSearches=0;
 for(int trial=0;trial<1200;++trial){
  CvCity base[2];setup(base,worker);
  player.towns.clear();
  for(int i=0;i<64;++i){CvPlot&p=GC.map.plots[i];p.city=NULL;p.assigned=NULL;
   p.owner=(int)(randomValue()%3)-1;p.best=(int)(randomValue()%3)-1;
   p.road=trial%4==0?p.best:(int)(randomValue()%3)-1;p.land=1+randomValue()%2;
  }
  const int positions[]={0,7,16,24,40,56,22,54};
  int count=2+trial%7;
  for(int i=0;i<count;++i){cities[i].tile=&GC.map.plots[positions[i]];cities[i].owner=cities[i].map=0;
   cities[i].tile->owner=0;cities[i].tile->city=&cities[i];player.towns.push_back(&cities[i]);}
  GC.map.plots[63].owner=0;GC.map.plots[63].assigned=&cities[trial%count];
  worker.position=randomValue()%64;
  RoadConnectivity::reset();ConnectionRequests::reset();ConnectionRequestsBefore::reset();routeSearches=0;
  std::vector<ConnectionRequestsBefore::Request> old=ConnectionRequestsBefore::candidates(worker);
  oldSearches+=routeSearches;routeSearches=0;
  std::vector<ConnectionRequests::Request> current=ConnectionRequests::candidates(worker);
  assert(routeSearches==0);assert(current.size()==old.size());
  for(size_t i=0;i<old.size();++i){assert(current[i].source==old[i].source&&current[i].target==old[i].target);++comparisons;}
  // Recalculation on a changed world must select the same initial jobs.
  GC.map.plots[trial%64].road=2;GC.map.plots[(trial+5)%64].owner=0;
  RoadConnectivity::invalidate();ConnectionRequests::reset();ConnectionRequestsBefore::invalidate();
  old=ConnectionRequestsBefore::candidates(worker);current=ConnectionRequests::candidates(worker);
  assert(current.size()==old.size());for(size_t i=0;i<old.size();++i){assert(current[i].source==old[i].source&&current[i].target==old[i].target);++comparisons;}
 }
 assert(oldSearches>1000);
 printf("PASS 2400 full old/new native planning boards, %u ordered requests identical; %u original native finder searches -> 0 planning searches; current-world worker validation unchanged\n",comparisons,oldSearches);
}
'''
road=strip((ROOT/'Sources/RoadConnectivity.cpp').read_text())
compile_and_run(prefix+'\n#include "RoadConnectivity.h"\n#include "ReadOnlyRouteConnectivity.h"\n'+road+'\n#include "NativeRoutePolicy.h"\n#include "ReadOnlyRouteConnectivity.h"\n'+header+before+after+setup+body,'connection_planning_equivalence')
