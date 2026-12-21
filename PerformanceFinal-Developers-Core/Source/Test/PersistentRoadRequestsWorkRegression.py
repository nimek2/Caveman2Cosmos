"""Actual b260/current consumers: busy pending jobs must not rescan the map."""
import ast,re,subprocess
from NativeRegression import ROOT,function,compile_and_run
base='b260d5d8e471d874cb1ebfd99e6f28b415c3c70a'
values={}
for node in ast.parse((ROOT/'Test/ConnectionRequestsRegression.py').read_text()).body:
    if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ('prefix','body'):
        values[node.targets[0].id]=ast.literal_eval(node.value)
prefix=values['prefix'].replace('bool AI_routeCity();','bool AI_routeCity();bool AI_routeCityBefore();')
prefix=prefix.replace('int cityScans=0,routeQueries=0,nativePaths=0;','int cityScans=0,routeQueries=0,nativePaths=0,plotQueries=0;')
prefix=prefix.replace('++routeQueries;return p?', '++routeQueries;if(p)++plotQueries;return p?')
old=lambda path:subprocess.check_output(['git','show',base+':'+path],cwd=ROOT).decode('latin1')
strip=lambda text:re.sub(r'^#include[^\n]*\n','',text,flags=re.M)
header=strip(old('Sources/ConnectionRequests.h')).replace('#pragma once','').replace('namespace ConnectionRequests','namespace ConnectionRequestsBefore')
before=strip(old('Sources/ConnectionRequests.cpp')).replace('ConnectionRequests','ConnectionRequestsBefore')
old_worker=function(old('Sources/CvUnitAI.cpp'),'bool CvUnitAI::AI_routeCity(').replace('AI_routeCity(','AI_routeCityBefore(').replace('ConnectionRequests::','ConnectionRequestsBefore::')
worker=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_routeCity(')
setup=values['body'].split('int main()')[0]
body=r'''
int main(){CvCity cities[2];CvUnitAI worker;setup(cities,worker);player.posts.clear();worker.position=0;
 // A large completed road component touches a still-unroaded city. An
 // unrelated tile changes while another worker is already building the job.
 for(int i=0;i<64;++i){GC.map.plots[i].road=i%8==4||i==63?-1:0;GC.map.plots[i].best=0;
  std::vector<const CvPlot*>&links=GC.map.plots[i].links;
  for(size_t j=0;j<links.size();)if(links[j]->id==63)links.erase(links.begin()+j);else ++j;
 }
 GC.map.plots[63].links.clear();GC.map.plots[0].reserved=GC.map.plots[7].reserved=true;
 ConnectionRequestsBefore::reset();ConnectionRequests::reset();
 ConnectionRequestsBefore::candidates(worker);ConnectionRequests::candidates(worker);
 unsigned oldQueries=0,newQueries=0;
 for(int event=0;event<1000;++event){
  GC.map.plots[63].road=event%2?1:-1;RoadConnectivity::invalidate();
  ConnectionRequestsBefore::invalidate();ConnectionRequests::invalidate();
  int begin=plotQueries;bool before=worker.AI_routeCityBefore();oldQueries+=plotQueries-begin;
  begin=plotQueries;bool after=worker.AI_routeCity();newQueries+=plotQueries-begin;
  assert(before==after&&!after&&worker.group.orders.empty()&&nativePaths==0);
  std::vector<ConnectionRequests::Request>jobs=ConnectionRequests::candidates(worker);
  assert(jobs.size()==1&&jobs[0].source==0&&jobs[0].target==7);
 }
 assert(oldQueries>50000&&newQueries==0);
 printf("PASS1000 actual b260/current busy-job decisions identical, no orders/worker paths; expensive plot-route/build queries %u -> %u across infrastructure invalidations (controlled work counts, not game timing)\n",oldQueries,newQueries);
}
'''
road=strip((ROOT/'Sources/RoadConnectivity.cpp').read_text())
after=strip((ROOT/'Sources/ConnectionRequests.cpp').read_text())
compile_and_run(prefix+'\n#include "RoadConnectivity.h"\n#include "ReadOnlyRouteConnectivity.h"\n#include "NativeRoutePolicy.h"\n'+road+'\n'+header+before+'\n'+after+'\n'+old_worker+'\n'+worker+'\n'+setup+'\n'+body,'persistent_road_requests_work')
