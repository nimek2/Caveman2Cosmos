"""Paired current-cache baseline versus cold/fallback optimization, no game."""
from NativeRegression import compile_and_run
from RoadCacheColdTestSupport import source_and_body

source, _ = source_and_body()
source += r'''
extern "C" __declspec(dllimport) int __stdcall QueryPerformanceCounter(__int64*);
extern "C" __declspec(dllimport) int __stdcall QueryPerformanceFrequency(__int64*);
double now(){__int64 tick,frequency;QueryPerformanceCounter(&tick);QueryPerformanceFrequency(&frequency);return double(tick)/double(frequency);}
volatile unsigned resultSink=0;
extern "C" __declspec(dllimport) void* __stdcall GetCurrentThread();
extern "C" __declspec(dllimport) void* __stdcall GetModuleHandleA(const char*);
extern "C" __declspec(dllimport) void* __stdcall GetProcAddress(void*,const char*);
typedef int(__stdcall* CycleQuery)(void*,unsigned __int64*);
unsigned __int64 cycles(){
 static CycleQuery query=(CycleQuery)GetProcAddress(GetModuleHandleA("kernel32.dll"),"QueryThreadCycleTime");
 unsigned __int64 value=0;const bool ok=query&&query(GetCurrentThread(),&value);assert(ok);return value;
}
unsigned __int64 lastCycles=0;
double measure(int version,int scenario,int count){
 CvCity cities[2];CvUnitAI worker;setup(cities,worker);
 for(int i=0;i<64;++i)GC.map.plots[i].road=1;
 if(scenario==2||scenario==4)for(int i=0;i<64;++i)if(i%8==4)GC.map.plots[i].road=-1;
 const CvPlot*from=&GC.map.plots[0],*to=&GC.map.plots[63];
 if(scenario!=1){
  if(version==0)ConnectionRequestsBaseline::needed(0,from,to);
  if(version==1)ConnectionRequests::needed(0,from,to);
 }
 unsigned result=0;unsigned __int64 cycleStart=cycles();double start=now();
 for(int i=0;i<count;++i){
  if(scenario==4)from=&GC.map.plots[(i%8)*8];
  if(scenario==1){if(version==0)RoadConnectivityBaseline::invalidate();if(version==1)RoadConnectivity::invalidate();}
  if(scenario==3){if(version==0)RoadConnectivityBaseline::reset();if(version==1)RoadConnectivity::reset();}
  bool needed=version==0?ConnectionRequestsBaseline::needed(0,from,to):
   version==1?ConnectionRequests::needed(0,from,to):ConnectionRequestsBefore::needed(0,from,to);
  assert(needed==(scenario==2||scenario==4));result+=needed;
 }
 double elapsed=now()-start;lastCycles=cycles()-cycleStart;resultSink=result;return elapsed*1000.0;
}
struct LargeWorld {
 bool accepts(int)const{return true;}
 void adjacent(int n,std::vector<int>&out)const{
  const int x=n%124,y=n/124;
  for(int dy=-1;dy<=1;++dy)for(int dx=-1;dx<=1;++dx)if(dx||dy){
   int a=x+dx,b=y+dy;if(a>=0&&a<124&&b>=0&&b<200)out.push_back(b*124+a);}
 }
};
template<class Graph> double largeComponent(){
 LargeWorld world;Graph graph(24800);unsigned result=0;unsigned __int64 cycleStart=cycles();double start=now();
 for(int i=0;i<12;++i){graph.reset(24800);result+=graph.connected(world,0,24799);}
 double elapsed=now()-start;lastCycles=cycles()-cycleStart;assert(result==12);resultSink=result;return elapsed*1000.0;
}
int main(){
 const char*names[]={"road_warm_connected","road_invalidated_connected","road_disconnected_fallback","road_fresh_connected","road_varied_fallback"};
 const int counts[]={4000000,60000,240000,60000,240000};
 for(int scenario=0;scenario<5;++scenario){
  measure(0,scenario,100);measure(1,scenario,100);
  for(int sample=0;sample<9;++sample){double a=0,b=0;unsigned __int64 ac=0,bc=0;
   // Short interleaved blocks limit bias from unrelated work/frequency drift.
   for(int block=0;block<16;++block){
    if((sample+block)%2){b+=measure(1,scenario,counts[scenario]/16);bc+=lastCycles;a+=measure(0,scenario,counts[scenario]/16);ac+=lastCycles;}
    else{a+=measure(0,scenario,counts[scenario]/16);ac+=lastCycles;b+=measure(1,scenario,counts[scenario]/16);bc+=lastCycles;}
   }
   printf("BENCH %s sample=%d queries=%d before_ms=%.6f after_ms=%.6f before_cycles=%I64u after_cycles=%I64u\n",names[scenario],sample,counts[scenario],a,b,ac,bc);
  }
  double native=measure(2,scenario,counts[scenario]);
  printf("NATIVE %s queries=%d ms=%.6f (no-cache control, not the before baseline)\n",names[scenario],counts[scenario],native);
 }
 largeComponent<ReadOnlyRouteConnectivityBaseline>();largeComponent<ReadOnlyRouteConnectivity>();
 for(int sample=0;sample<9;++sample){double a,b;unsigned __int64 ac,bc;
  if(sample%2){b=largeComponent<ReadOnlyRouteConnectivity>();bc=lastCycles;a=largeComponent<ReadOnlyRouteConnectivityBaseline>();ac=lastCycles;}
  else{a=largeComponent<ReadOnlyRouteConnectivityBaseline>();ac=lastCycles;b=largeComponent<ReadOnlyRouteConnectivity>();bc=lastCycles;}
  printf("BENCH component_24800 sample=%d queries=12 before_ms=%.6f after_ms=%.6f before_cycles=%I64u after_cycles=%I64u\n",sample,a,b,ac,bc);
 }
}
'''
compile_and_run(source, 'road_cache_cold_benchmark')
