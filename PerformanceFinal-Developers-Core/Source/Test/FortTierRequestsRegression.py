"""Execute original/current fort producers with existing tier connectivity."""
import ast,re,subprocess
from NativeRegression import ROOT,compile_and_run

values={}
for node in ast.parse((ROOT/'Test/ConnectionRequestsRegression.py').read_text()).body:
    if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ('prefix','body'):
        values[node.targets[0].id]=ast.literal_eval(node.value)
strip=lambda text:re.sub(r'^#include[^\n]*\n','',text,flags=re.M)
prefix=values['prefix'].replace('int cityScans=0,routeQueries=0,nativePaths=0;','int cityScans=0,routeQueries=0,nativePaths=0,plotRouteQueries=0;')
prefix=prefix.replace('++routeQueries;return p?','++routeQueries;if(p)++plotRouteQueries;return p?')
before=strip(subprocess.check_output(['git','show','1ef1da573:Sources/ConnectionRequests.cpp'],cwd=ROOT,text=True)).replace('namespace ConnectionRequests {','namespace Before {')
header=strip((ROOT/'Sources/ConnectionRequests.h').read_text()).replace('#pragma once','').replace('namespace ConnectionRequests','namespace Before')
after=strip((ROOT/'Sources/ConnectionRequests.cpp').read_text())
road=strip((ROOT/'Sources/RoadConnectivity.cpp').read_text())
setup=values['body'].split('int main()')[0]
body=r'''
int main(){
 CvCity cities[2];CvUnitAI worker;setup(cities,worker,27);
 for(int i=0;i<64;++i)GC.map.plots[i].road=0; // Connected basic road; preferred route is 1.
 Before::reset();plotRouteQueries=0;Before::publishForts(0);
 std::vector<Before::Request> old=Before::candidates(worker);
 const int oldPlotQueries=plotRouteQueries;
 const int oldLandChecks=UnitTravelConnectivity::landChecks;
 assert(old.size()==1&&old[0].source==27&&old[0].target==0);
 RoadConnectivity::reset();plotRouteQueries=0;UnitTravelConnectivity::landChecks=0;
 ConnectionRequests::publishForts(0);
 std::vector<ConnectionRequests::Request> current=ConnectionRequests::candidates(worker);
 assert(current.empty()&&plotRouteQueries==0&&nativePaths==0&&UnitTravelConnectivity::landChecks==0);
 assert(oldPlotQueries>0&&oldLandChecks>0); // Tier proof avoids both extra graphs.
 for(int i=0;i<10000;++i){
  assert(!ConnectionRequests::needed(0,&GC.map.plots[0],&GC.map.plots[27]));
  assert(!ConnectionRequests::needed(0,&GC.map.plots[27],&GC.map.plots[0]));
 }
 assert(plotRouteQueries==0&&nativePaths==0&&worker.group.orders.empty());
 // Pillage removes basic connectivity; restoring a lower-tier road closes
 // the same persistent request without demanding the preferred upgrade.
 for(int i=0;i<64;++i)GC.map.plots[i].road=-1;
 RoadConnectivity::invalidate();ConnectionRequests::invalidate();ConnectionRequests::fortRoadChanged(&GC.map.plots[18]);
 ConnectionRequests::publishForts(0);current=ConnectionRequests::candidates(worker);
 bool fort=false;for(size_t i=0;i<current.size();++i)if((current[i].source==0&&current[i].target==27)||(current[i].source==27&&current[i].target==0))fort=true;
 assert(fort);
 GC.map.plots[9].road=GC.map.plots[18].road=GC.map.plots[27].road=0;
 RoadConnectivity::invalidate();ConnectionRequests::invalidate();ConnectionRequests::fortRoadChanged(&GC.map.plots[18]);
 ConnectionRequests::publishForts(0);current=ConnectionRequests::candidates(worker);
 for(size_t i=0;i<current.size();++i)assert(current[i].target!=27&&current[i].source!=27);
 assert(plotRouteQueries==0&&nativePaths==0);
 printf("PASS connected basic-road fort: preferred-route queries %d -> 0, redundant request 1 -> 0; 20000 directed demand checks, pillage/reconnection and no worker mission/path side effects\n",oldPlotQueries);
}
'''
compile_and_run(prefix+'\n#include "RoadConnectivity.h"\n#include "ReadOnlyRouteConnectivity.h"\n#include "NativeRoutePolicy.h"\n'+road+'\n'+header+before+'\n'+after+'\n'+setup+body,'fort_tier_requests')
