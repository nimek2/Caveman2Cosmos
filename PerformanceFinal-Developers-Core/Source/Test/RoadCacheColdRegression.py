"""Complete baseline/current workers: same native calls, orders and controlled RNG."""
from NativeRegression import compile_and_run
from RoadCacheColdTestSupport import source_and_body, TIER_CONSUMER

source, body = source_and_body()
trace = r'''
std::vector<int> serviceTrace;unsigned serviceSeed=0,serviceDigest=0;int serviceDraws=0;
void resetServices(){serviceTrace.clear();serviceSeed=0x284615u;serviceDigest=2166136261u;serviceDraws=0;}
void recordService(int kind,int a,int b){
 serviceTrace.push_back(kind);serviceTrace.push_back(a);serviceTrace.push_back(b);
 serviceSeed=1664525u*serviceSeed+1013904223u;++serviceDraws;
 serviceDigest=(serviceDigest^serviceSeed^(unsigned)kind^(unsigned)a^(unsigned)b)*16777619u;
}
'''
if TIER_CONSUMER:
    # routeRev's actual fallback is the existing land-tier service. The fixture
    # exposes its live answer, so an inconclusive proof must never mask it.
    trace += '\nbool liveTierPermission=true;\n'
source = source.replace('int cityScans=0,routeQueries=0,nativePaths=0,routeSearches=0;',
    'int cityScans=0,routeQueries=0,nativePaths=0,routeSearches=0;\n' + trace)
replacements = {
    'void ForceReset(FAStar*){}': 'void ForceReset(FAStar*){recordService(1,0,0);}',
    '  ++routeSearches;const CvPlot*from=': '  recordService(2,y*8+x,b*8+a);++routeSearches;const CvPlot*from=',
    'PathWorkBudget* budget=NULL){++nativePaths;':
        'PathWorkBudget* budget=NULL){recordService(3,a->id,b->id);++nativePaths;',
    'bool generatePath(const CvPlot*p,int flags,bool reuse){++nativePaths;':
        'bool generatePath(const CvPlot*p,int flags,bool reuse){recordService(4,p->id,flags);++nativePaths;',
    'bool startMission(){queuedAtActivation=': 'bool startMission(){recordService(5,(int)orders.size(),0);queuedAtActivation=',
    'void pushMission(int,int x,int y,int,bool,bool,int,const CvPlot*p){assert':
        'void pushMission(int,int x,int y,int,bool,bool,int,const CvPlot*p){recordService(6,y*8+x,p->id);assert',
}
for before, after in replacements.items():
    if TIER_CONSUMER and before.startswith('  ++routeSearches;'):
        continue # routeRev does not call the EXE route finder in this consumer.
    assert source.count(before) == 1, before
    source = source.replace(before, after)
if TIER_CONSUMER:
    marker = 'return !a.water&&!b.water&&a.land==b.land&&getLandConnectionTier(a,b,tier)>=tier;'
    assert source.count(marker)==1
    source = source.replace(marker, marker.replace('return ', 'return (recordService(7,a.id,b.id),liveTierPermission)&&'))
body = body[:body.index(' assert(orders>1000&&requests>1000);')+len(' assert(orders>1000&&requests>1000);')]
body = body.replace('ConnectionRequestsBefore::', 'ConnectionRequestsBaseline::').replace(
    'AI_routeCityBefore()', 'AI_routeCityBaseline()').replace(
    'RoadConnectivity::Change change;', 'RoadConnectivityBaseline::Change oldChange;RoadConnectivity::Change change;')
body = body.replace('   bool before=worker.AI_routeCityBaseline();',
    '   resetServices();bool before=worker.AI_routeCityBaseline();\n'
    '   std::vector<int> oldTrace=serviceTrace;unsigned oldSeed=serviceSeed,oldDigest=serviceDigest;int oldDraws=serviceDraws;')
body = body.replace('   bool after=worker.AI_routeCity();',
    '   resetServices();bool after=worker.AI_routeCity();\n'
    '   assert(serviceTrace==oldTrace&&serviceSeed==oldSeed&&serviceDigest==oldDigest&&serviceDraws==oldDraws);\n'
    '   totalDigest=(totalDigest^serviceDigest^serviceSeed)*16777619u;')
body = body.replace('int main(){', 'int main(){unsigned totalDigest=2166136261u;')
body += r'''
 printf("PASS cold-cache baseline differential: %u worker decisions, %u ordered requests, %u mission legs; native fallback/path/order callback sequence and controlled RNG count/seed/trace identical; digest=%08X\n",decisions,requests,orders,totalDigest);
 // A memoized physical miss must never become a memoized native answer.
 CvCity cities[2];CvUnitAI worker;setup(cities,worker);
 for(int i=0;i<64;++i){GC.map.plots[i].road=2;GC.map.plots[i].best=2;}
 const CvPlot*from=&GC.map.plots[0],*to=&GC.map.plots[63];
 for(int phase=0;phase<6;++phase){
  for(int i=0;i<64;++i)GC.map.plots[i].best=phase%2?0:2;
  resetServices();bool before=ConnectionRequestsBaseline::needed(0,from,to);
  std::vector<int> oldTrace=serviceTrace;unsigned oldSeed=serviceSeed;
  resetServices();bool after=ConnectionRequests::needed(0,from,to);
  assert(before==after&&serviceTrace==oldTrace&&serviceSeed==oldSeed);
  assert(after==(phase%2!=0));
 }
 // Every prior proof must expire on the global invalidation counter's wrap.
 setup(cities,worker);for(int i=0;i<64;++i)GC.map.plots[i].road=1;
 assert(RoadConnectivity::connected(0,from,to));
 RoadConnectivity::revision()=~(unsigned __int64)0;RoadConnectivity::invalidate();
 RoadConnectivityBaseline::invalidate();for(int i=0;i<64;++i)GC.map.plots[i].road=-1;
 assert(!RoadConnectivity::connected(0,from,to));
 assert(ConnectionRequests::needed(0,from,to)==ConnectionRequestsBaseline::needed(0,from,to));
 puts("PASS live fallback scoring changes after repeated physical misses, and global revision rollover; no negative native answer cached");
}
'''
if TIER_CONSUMER:
    body = body.replace('for(int i=0;i<64;++i)GC.map.plots[i].best=phase%2?0:2;',
        'for(int i=0;i<64;++i)GC.map.plots[i].best=phase%2?0:2;liveTierPermission=phase%2==0;')
compile_and_run(source + body, 'road_cache_cold_regression')
