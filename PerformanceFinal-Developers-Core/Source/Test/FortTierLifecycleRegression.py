"""Persistent fort requests only re-evaluate after tier topology/site edits."""
import ast,re,subprocess
from NativeRegression import ROOT,compile_and_run
values={}
for node in ast.parse((ROOT/'Test/ConnectionRequestsRegression.py').read_text()).body:
    if isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ('prefix','body'):
        values[node.targets[0].id]=ast.literal_eval(node.value)
prefix=values['prefix'].replace('#include <cstdlib>','#include <cstdlib>\n#include <cstring>')
prefix=prefix.replace('#define AI_PERF_COUNT(x,y)','int fortChecks=0;\n#define AI_PERF_COUNT(x,y) do{if(strcmp(#x,"ROAD_FORT_PRODUCERS_CHECKED")==0)fortChecks+=(y);}while(0)')
prefix=prefix.replace('namespace TradeNetworkViews {','unsigned __int64 mockTierStamp=1;\nnamespace TradeNetworkViews {').replace('return RoadConnectivity::generation();','return ::mockTierStamp;')
strip=lambda text:re.sub(r'^#include[^\n]*\n','',text,flags=re.M)
source=strip((ROOT/'Sources/ConnectionRequests.cpp').read_text())
road=strip((ROOT/'Sources/RoadConnectivity.cpp').read_text())
before=strip(subprocess.check_output(['git','show','2dec88354:Sources/ConnectionRequests.cpp'],cwd=ROOT,text=True)).replace('namespace ConnectionRequests {','namespace Before {')
header=strip((ROOT/'Sources/ConnectionRequests.h').read_text()).replace('#pragma once','').replace('namespace ConnectionRequests','namespace Before')
setup=values['body'].split('int main()')[0]
body=r'''
int main(){CvCity cities[2];CvUnitAI worker;setup(cities,worker,27);
 Before::reset();Before::publishForts(0);
 ConnectionRequests::publishForts(0);assert(fortChecks==2);
 std::vector<ConnectionRequests::Request> jobs=ConnectionRequests::candidates(worker);
 assert(jobs.size()==2);int oldChecks=0,newChecks=0;
 for(int i=0;i<1000;++i){
  ++GC.game.turn;RoadConnectivity::invalidate();ConnectionRequests::invalidate();Before::invalidate();
  int start=fortChecks;Before::publishForts(0);oldChecks+=fortChecks-start;
  start=fortChecks;ConnectionRequests::publishForts(0);newChecks+=fortChecks-start;
 }
 assert(oldChecks==1000&&newChecks==0&&ConnectionRequests::candidates(worker).size()==2);
 // The real tier revision's separation from road/resource edits is checked
 // against TradeNetworkViews in its production graph fixture.
 int initial=fortChecks;++mockTierStamp;
 ConnectionRequests::publishForts(0);assert(fortChecks==initial+1);
 for(int i=0;i<1000;++i)ConnectionRequests::publishForts(0);
 assert(fortChecks==initial+1);
 // A site lifecycle event is independent of its connectivity version.
 CvPlot&site=GC.map.plots[27];site.assigned=NULL;ConnectionRequests::fortSiteChanged(0,&site);
 ConnectionRequests::publishForts(0);assert(ConnectionRequests::candidates(worker).size()==1);
 site.assigned=&cities[0];ConnectionRequests::fortSiteChanged(0,&site);
 ConnectionRequests::publishForts(0);assert(ConnectionRequests::candidates(worker).size()==2);
 printf("PASS unchanged tier despite 1000 turns/unrelated road revisions: fort assessments %d -> %d; 1000 warm publications -> 0 reassessments; one tier edit -> one assessment; parent loss/restoration remain live\n",oldChecks,newChecks);
}
'''
compile_and_run(prefix+'\n#include "ReadOnlyRouteConnectivity.h"\n#include "NativeRoutePolicy.h"\n'+road+'\n'+header+before+'\n'+source+'\n'+setup+body,'fort_tier_lifecycle')
