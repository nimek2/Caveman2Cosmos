"""Execute persistent production producers/consumer, including directed roots."""
import ast,re
from NativeRegression import ROOT,function,compile_and_run
values={}
for node in ast.parse((ROOT/'Test/ConnectionRequestsRegression.py').read_text()).body:
    if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ('prefix','body'):
        values[node.targets[0].id]=ast.literal_eval(node.value)
prefix=values['prefix']
prefix=prefix.replace('int cityScans=0,routeQueries=0,nativePaths=0;','int cityScans=0,routeQueries=0,nativePaths=0,plotQueries=0,distances=0,routeSearches=0;')
prefix=prefix.replace('++routeQueries;return p?', '++routeQueries;if(p)++plotQueries;return p?')
prefix=prefix.replace('  const CvPlot*from=', '  ++routeSearches;const CvPlot*from=')
prefix=prefix.replace('return stepDistance(a,b,x,y);','++distances;return stepDistance(a,b,x,y);')
setup=values['body'].split('int main()')[0]
worker=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_routeCity(')
strip=lambda path:re.sub(r'^#include[^\n]*\n','',(ROOT/path).read_text(),flags=re.M)
body=r'''
bool has(const std::vector<ConnectionRequests::Request>& jobs,int a,int b){
 for(size_t i=0;i<jobs.size();++i)if((jobs[i].source==a&&jobs[i].target==b)||(jobs[i].source==b&&jobs[i].target==a))return true;
 return false;
}
int main(){CvCity cities[2];CvUnitAI worker;start(cities,worker);
 std::vector<ConnectionRequests::Request>jobs=ConnectionRequests::candidates(worker);
 assert(jobs.size()==2&&has(jobs,0,7));
 int selected=distances,lookups=plotQueries,searches=routeSearches;
 for(int i=0;i<2000;++i){
  ConnectionRequests::invalidate();RoadConnectivity::invalidate();
  if(i%20==0)++GC.game.turn;
  jobs=ConnectionRequests::candidates(worker);assert(jobs.size()==2&&has(jobs,0,7));
  assert(ConnectionRequests::needed(0,&GC.map.plots[0],&GC.map.plots[7]));
 }
 assert(distances==selected&&plotQueries==lookups&&routeSearches==searches);
 // A nearer new city cannot replace a live request. Other producers can
 // publish their own single request; the held0->7 request remains present.
 CvCity nearer;nearer.tile=&GC.map.plots[2];nearer.owner=nearer.map=0;nearer.tile->city=&nearer;player.towns.push_back(&nearer);
 ConnectionRequests::invalidate();jobs=ConnectionRequests::candidates(worker);assert(has(jobs,0,7));
 // Completing the approach leg and cancelling the final leg are not proof
 // of completion or global infeasibility. Only the actual final endpoint
 // triggers one native validation; the still-unbuilt request survives it.
 ConnectionRequests::claim(worker,&GC.map.plots[0],&GC.map.plots[7]);
 selected=distances;ConnectionRequests::routeMissionEnded(0,0,71,0,0);
 jobs=ConnectionRequests::candidates(worker);assert(has(jobs,0,7)&&distances==selected);
 ConnectionRequests::routeMissionEnded(0,0,71,7,0);
 jobs=ConnectionRequests::candidates(worker);assert(has(jobs,0,7));
 selected=distances;lookups=plotQueries;
 for(int i=0;i<1000;++i){++GC.game.turn;ConnectionRequests::invalidate();ConnectionRequests::candidates(worker);}
 assert(distances==selected&&plotQueries==lookups);
 // Fulfilment advances the producer. Existing orders loaded from a save
 // have no claim record, but endpoint notification still checks their job.
 for(int i=0;i<8;++i)GC.map.plots[i].road=1;
 RoadConnectivity::invalidate();ConnectionRequests::routeMissionEnded(0,0,999,7,0);
 jobs=ConnectionRequests::candidates(worker);assert(!has(jobs,0,7));
 // A tracked city order ends as soon as its producer joins the land network,
 // including after publication removed the completed request. Both native
 // legs finish successfully; an unrelated/manual route is not intercepted.
 setup(cities,worker);player.posts.clear();ConnectionRequests::candidates(worker);
 ConnectionRequests::claim(worker,&GC.map.plots[0],&GC.map.plots[7]);
 assert(!ConnectionRequests::cityJobFinished(0,0,71,7,0));
 for(int i=0;i<8;++i)GC.map.plots[i].road=0;
 RoadConnectivity::invalidate();ConnectionRequests::invalidate();ConnectionRequests::candidates(worker);
 assert(ConnectionRequests::cityJobFinished(0,0,71,0,0));
 assert(ConnectionRequests::cityJobFinished(0,0,71,7,0));
 assert(!ConnectionRequests::cityJobFinished(0,0,71,3,0));
 assert(!ConnectionRequests::cityJobFinished(0,0,999,7,0));
 ConnectionRequests::routeMissionEnded(0,0,71,0,0);
 assert(ConnectionRequests::cityJobFinished(0,0,71,7,0));
 ConnectionRequests::routeMissionEnded(0,0,71,7,0);
 assert(!ConnectionRequests::cityJobFinished(0,0,71,7,0));
 // Missing physical attachment is not answered by the preferred-route
 // finder's NO_ROUTE convention. A capable builder takes the nearest city
 // request using its real construction path, without that redundant finder.
 setup(cities,worker);player.posts.clear();for(int i=0;i<64;++i)GC.map.plots[i].best=-1;
 routeSearches=0;jobs=ConnectionRequests::candidates(worker);assert(has(jobs,0,7));
 assert(worker.AI_routeCity()&&routeSearches==0);
 // Worker-specific inability cannot poison the owner's request.
 start(cities,worker);worker.group.canUpgrade=false;assert(!worker.AI_routeCity());
 assert(has(ConnectionRequests::candidates(worker),0,7));
 worker.group.canUpgrade=true;assert(worker.AI_routeCity());
 // A working mixed/lower-quality land trade route is sufficient; the native
 // preferred-route root exception must not trigger a new city upgrade job.
 setup(cities,worker);player.posts.clear();for(int i=0;i<64;++i)GC.map.plots[i].road=0;GC.map.plots[0].road=-1;
 worker.position=0;jobs=ConnectionRequests::candidates(worker);assert(jobs.empty());
 worker.position=7;assert(!worker.AI_routeCity());
 // Choose nearest eligible land first. An even closer town on a different
 // connected landmass never displaces the valid pending job.
 setup(cities,worker);player.posts.clear();nearer.tile=&GC.map.plots[1];nearer.owner=nearer.map=0;nearer.tile->city=&nearer;nearer.tile->land=2;player.towns.push_back(&nearer);
 jobs=ConnectionRequests::candidates(worker);assert(has(jobs,0,7)&&!has(jobs,0,1));
 // Parent/capture invalidation remains global evidence, unlike a builder
 // failure. Automatic roads/pillage and reset are covered by the original
 // producer regression, which executes this same production implementation.
 start(cities,worker);ConnectionRequests::candidates(worker);
 GC.map.plots[7].city=NULL;cities[1].tile=&GC.map.plots[6];GC.map.plots[6].city=&cities[1];
 GC.map.plots[27].assigned=&cities[1];ConnectionRequests::fortSiteChanged(0,&GC.map.plots[27]);
 ConnectionRequests::invalidate();ConnectionRequests::publishForts(0);
 jobs=ConnectionRequests::candidates(worker);assert(has(jobs,6,27)&&!has(jobs,0,27));
 // A fourth distant city must not cause an all-pairs search after the three
 // closest partners were considered. Native NO_ROUTE acceptance is retained.
 setup(cities,worker);player.towns.clear();player.posts.clear();CvCity town[5];const int pos[]={0,2,4,6,7};
 for(int i=0;i<64;++i){GC.map.plots[i].city=NULL;GC.map.plots[i].road=-1;GC.map.plots[i].best=-1;}
 for(int i=0;i<5;++i){town[i].tile=&GC.map.plots[pos[i]];town[i].owner=town[i].map=0;town[i].tile->city=&town[i];player.towns.push_back(&town[i]);}
 GC.map.plots[7].best=1;worker.position=0;
 jobs=ConnectionRequests::candidates(worker);assert(!has(jobs,0,7));
 for(int i=0;i<64;++i)GC.map.plots[i].road=i%2;RoadConnectivity::invalidate();ConnectionRequests::invalidate();
 assert(ConnectionRequests::candidates(worker).empty());
 printf("PASS persistent actual city/site requests:2000 infrastructure mutations and100 turns without target reselection/native revalidation; terminal events/cancellation, one mixed-route land attachment, capable-builder fallback, land filter, parent changes and bounded three-partner planning\n");
}
'''
compile_and_run(prefix+'\n#include "RoadConnectivity.h"\n#include "ReadOnlyRouteConnectivity.h"\n'+strip('Sources/RoadConnectivity.cpp')+'\n#include "NativeRoutePolicy.h"\n'+strip('Sources/ConnectionRequests.cpp')+'\n'+worker+'\n'+setup+'\n'+body,'persistent_connection_requests')
