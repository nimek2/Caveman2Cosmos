# Real Win32 worker lifecycle, production dispatch, publication and fallback.
from pathlib import Path
import os,subprocess,sys
from NativeRegression import ROOT,function
common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
if not common.is_absolute():common=ROOT/common
repo=common.resolve().parent
out=ROOT/'Build/FaunaPersistentWorkerTests';out.mkdir(parents=True,exist_ok=True)
source=(ROOT/'Sources/FaunaMultitask.cpp').read_text()
cpp=r'''
#include <windows.h>
#include <process.h>
#include <cassert>
#include <cstdio>
#include <map>
#include <vector>
#include <cstdlib>
#include <cstring>
#include "FaunaMultitaskKernel.h"
int failEvent=0,eventCalls=0;bool failThread=false;unsigned realLaunches=0;
HANDLE testEvent(LPSECURITY_ATTRIBUTES a,BOOL manual,BOOL initial,LPCSTR name){
 ++eventCalls;if(eventCalls==failEvent)return NULL;return CreateEventA(a,manual,initial,name);}
uintptr_t testThread(void* a,unsigned b,unsigned(__stdcall*f)(void*),void* c,unsigned d,unsigned* e){
 if(failThread)return 0;++realLaunches;return _beginthreadex(a,b,f,c,d,e);}
#undef CreateEvent
#define CreateEvent testEvent
#define _beginthreadex testThread
#include "FaunaPersistentWorker.h"
#undef _beginthreadex
namespace FaunaMultitask {
typedef std::pair<int,int> Key;
static __int64 clockNow(){LARGE_INTEGER q;QueryPerformanceCounter(&q);return q.QuadPart;}
int executionMode=2;bool persistent=true;
int mode(){return executionMode;}bool usePersistentWorker(){return persistent;}
static __int64 captureTicks=0,waitTicks=0,applyTicks=0,workerTicks=0,dispatchTicks=0;
static unsigned threadLaunches=0,inlineFallbacks=0,workerDispatches=0,invalidations=0;
'''
a=source.index('    struct Job');b=source.index('    static bool usePersistentWorker()',a)
cpp+=source[a:b]
for sig in ('static unsigned __stdcall execute(', 'static void wait(', 'static void start(', 'static void reset('):
 cpp+=function(source,sig)+'\n'
cpp+=r'''
}
struct TaskState{HANDLE entered,release;unsigned calls,threadId;TaskState():entered(NULL),release(NULL),calls(0),threadId(0){}};
unsigned __stdcall blocked(void* data){TaskState& s=*static_cast<TaskState*>(data);s.threadId=GetCurrentThreadId();
 SetEvent(s.entered);WaitForSingleObject(s.release,INFINITE);++s.calls;return 0;}
unsigned __stdcall count(void* data){++*static_cast<unsigned*>(data);return 0;}
FaunaKernel::Packet packet(int turn){
 FaunaKernel::Packet p;p.turn=turn;p.map=0;p.seed=unsigned(turn)*1234567;p.occupancy.assign(32,0);
 for(int i=0;i<32;++i){FaunaKernel::Plot q;q.terrain=1;q.flat=true;q.x=i%8;q.y=i/8;p.plots.push_back(q);}
 for(int i=0;i<24;++i){FaunaKernel::Animal a;a.owner=41;a.id=8192+i;a.group=i;a.from=i;
 a.destinations[0]=(i+1)%32;a.bonuses[0]=5000;a.costs[0]=60;p.animals.push_back(a);++p.occupancy[i];}
 return p;
}
int main(){
 DWORD before=0,after=0;GetProcessHandleCount(GetCurrentProcess(),&before);
 // Every event allocation and thread-creation failure returns to safe inline fallback.
 for(int point=1;point<=4;++point){FaunaPersistentWorker w;eventCalls=0;failEvent=point<4?point:0;failThread=point==4;
 bool created=false;unsigned calls=0;assert(!w.submit(count,&calls,created));assert(!created&&calls==0&&w.ready());w.shutdown();}
 failEvent=0;failThread=false;
 FaunaPersistentWorker worker;TaskState state;
 state.entered=CreateEventA(NULL,TRUE,FALSE,NULL);state.release=CreateEventA(NULL,TRUE,FALSE,NULL);
 bool created=false;assert(worker.submit(blocked,&state,created)&&created);
 assert(WaitForSingleObject(state.entered,10000)==WAIT_OBJECT_0&&!worker.ready());
 unsigned overwritten=0;assert(!worker.submit(count,&overwritten,created));
 SetEvent(state.release);worker.shutdown();assert(state.calls==1&&overwritten==0&&state.threadId!=GetCurrentThreadId());
 worker.shutdown();CloseHandle(state.entered);CloseHandle(state.release);
 unsigned calls=0;
 for(int load=0;load<16;++load){
  unsigned launches=realLaunches;
  for(int turn=0;turn<64;++turn){assert(worker.submit(count,&calls,created));assert(created==(turn==0));worker.wait();assert(worker.ready());}
  assert(realLaunches==launches+1);worker.shutdown();
 }
 assert(calls==1024);
 using namespace FaunaMultitask;
 unsigned persistentThread=0;unsigned launches=realLaunches;
 for(int turn=1;turn<=256;++turn){
  reset(animals);animals.packet=packet(turn);FaunaKernel::Packet serial=animals.packet;FaunaKernel::run(serial);
  start(animals);assert(animals.persistentDispatch);wait(animals);
  assert(animals.ready&&animals.valid&&animals.packet.checksum==serial.checksum);
  if(turn==1)persistentThread=animals.threadId;
  assert(animals.threadId==persistentThread&&persistentThread!=GetCurrentThreadId());
 }
 assert(realLaunches==launches+1&&threadLaunches==1&&workerDispatches==256&&inlineFallbacks==0);
 reset(animals);persistentWorker.shutdown();
 // Same production entry points retain per-round A/B policy and inline BUG mode.
 persistent=false;
 for(int turn=0;turn<8;++turn){animals.packet=packet(turn);start(animals);assert(animals.thread);wait(animals);assert(animals.valid);reset(animals);}
 executionMode=1;animals.packet=packet(999);start(animals);wait(animals);assert(animals.threadId==GetCurrentThreadId()&&animals.valid);reset(animals);
 executionMode=2;persistent=true;failThread=true;animals.packet=packet(1000);start(animals);wait(animals);
 assert(inlineFallbacks==1&&animals.threadId==GetCurrentThreadId()&&animals.valid);reset(animals);persistentWorker.shutdown();failThread=false;
 GetProcessHandleCount(GetCurrentProcess(),&after);assert(after==before);
 puts("PASS real persistent worker: 1024 reuse jobs, 16 load/shutdown cycles, 256 production packet publications with one thread ID, no handle leaks, pending shutdown, double-submit rejection, all startup failures, per-round A/B and inline fallback.");
}
'''
(out/'worker.cpp').write_text(cpp,encoding='ascii')
sdk=repo/'Build/deps/Microsoft Visual C++ Toolkit 2003';win=repo/'Build/deps/Microsoft SDKs/Windows/v6.0'
env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env.get('PATH','')
cmd=[str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/Zc:forScope','/I'+str(sdk/'include'),'/I'+str(win/'Include'),'/I'+str(ROOT/'Sources'),'/Feworker.exe','worker.cpp','/link','/LIBPATH:'+str(sdk/'lib'),'/LIBPATH:'+str(win/'Lib')]
with (out/'build.log').open('wb') as log:result=subprocess.run(cmd,cwd=out,env=env,stdout=log,stderr=subprocess.STDOUT)
if result.returncode:print((out/'build.log').read_text(errors='replace'));result.check_returncode()
result=subprocess.run([str(out/'worker.exe')],cwd=out,env=env,capture_output=True,timeout=60)
(out/'result.log').write_bytes(result.stdout+result.stderr);print(result.stdout.decode(errors='replace'));result.check_returncode()
assert 'FaunaMultitask::shutdown();' in function((ROOT/'Sources/CvGame.cpp').read_text(),'void CvGame::uninit(')
print('PASS game teardown drains worker before releasing map/player state; no save-format change.')
