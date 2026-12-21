"""Persistent publication/lifecycle, per-task control and injected OS failures."""
from pathlib import Path
import os, sys, subprocess
sys.path.insert(0,str(Path(__file__).resolve().parent))
from NativeRegression import ROOT, native_sdk
source=ROOT/'Sources'
code=r'''
#define NOMINMAX
#include <windows.h>
#include <process.h>
#include <cassert>
#include <cstdio>
#include <cstdlib>
int failEvent=-1,failThread=0;
HANDLE testCreateEvent(LPSECURITY_ATTRIBUTES a,BOOL b,BOOL c,LPCSTR d){
 if(failEvent==0){failEvent=-1;return NULL;}if(failEvent>0)--failEvent;return CreateEventA(a,b,c,d);}
unsigned long testBegin(void* a,unsigned b,unsigned (__stdcall* f)(void*),void* p,unsigned flags,unsigned* id){
 if(failThread){--failThread;return 0;}return _beginthreadex(a,b,f,p,flags,id);}
#define CreateEventA testCreateEvent
#define _beginthreadex testBegin
#include "ValueTask.h"
struct Input {int value,output;DWORD thread;HANDLE release;Input():value(0),output(0),thread(0),release(NULL){}};
void evaluate(void* p){Input& in=*static_cast<Input*>(p);in.thread=GetCurrentThreadId();
 if(in.release)assert(WaitForSingleObject(in.release,10000)==WAIT_OBJECT_0);in.output=in.value*7+11;}
struct TailInput{HANDLE entered,release;volatile LONG accepted;DWORD thread;int canceled;TailInput():entered(NULL),release(NULL),accepted(0),thread(0),canceled(0){}};
void tailRun(void* p){TailInput& t=*static_cast<TailInput*>(p);t.thread=GetCurrentThreadId();SetEvent(t.entered);assert(WaitForSingleObject(t.release,10000)==WAIT_OBJECT_0);}
void tailCancel(void* p){TailInput& t=*static_cast<TailInput*>(p);++t.canceled;SetEvent(t.release);}
int main(){
 ValueTask task,other;const DWORD mainThread=GetCurrentThreadId();Input in,a,b;
 _putenv("C2C_MULTITASK_PERSISTENT=1");DWORD stable=0;
 for(int i=0;i<10000;++i){in.value=i;assert(task.start(evaluate,&in));assert(!task.idle());task.wait();
  assert(in.output==i*7+11 && in.thread!=mainThread && task.idle() && task.complete());
  if(!i)stable=in.thread;else assert(in.thread==stable);assert(task.creations()==1);}
 assert(task.submissions()==10000);
 TailInput tail;tail.entered=CreateEvent(NULL,TRUE,FALSE,NULL);tail.release=CreateEvent(NULL,TRUE,FALSE,NULL);
 ValueTask::Continuation c;c.run=tailRun;c.cancel=tailCancel;c.context=&tail;c.accepted=&tail.accepted;
 ValueTask::armNextContinuation(c);assert(task.start(evaluate,&in));ValueTask::disarmNextContinuation();
 task.wait();assert(task.complete()&&task.idle()&&in.output==in.value*7+11);
 assert(WaitForSingleObject(tail.entered,10000)==WAIT_OBJECT_0&&tail.accepted==1&&tail.thread==stable);
 // Prefix result was usable while the tail was STILL blocked. New work
 // cancels/drains the tail before reusing its worker, retaining the same ID.
 assert(task.start(evaluate,&in));task.wait();assert(tail.canceled==1&&in.thread==stable);
 CloseHandle(tail.entered);CloseHandle(tail.release);
 task.shutdown();task.shutdown();assert(ValueTask::allIdle());
 // Two jobs, main-thread work and pending teardown: no early publication.
 a.release=CreateEvent(NULL,TRUE,FALSE,NULL);b.release=a.release;a.value=12;b.value=91;
 assert(task.start(evaluate,&a));assert(other.start(evaluate,&b));assert(!ValueTask::allIdle());
 assert(!task.complete() && !other.complete());a.value=12; // input unchanged; main independently computes.
 unsigned mainResult=0;for(unsigned j=0;j<10000;++j)mainResult+=j;
 assert(mainResult==49995000);SetEvent(a.release);ValueTask::shutdownAll();
 assert(a.output==95 && b.output==648 && ValueTask::allIdle());CloseHandle(a.release);
 in.release=NULL;
 // Explicit legacy scheduler remains available for fair comparisons.
 _putenv("C2C_MULTITASK_PERSISTENT=0");unsigned before=task.creations();
 for(int i=0;i<64;++i){in.value=i;assert(task.start(evaluate,&in));task.wait();assert(in.output==i*7+11);}
 assert(task.creations()==before+64);task.shutdown();
 // Event 1/event 2/thread creation failures all execute exactly once inline.
 _putenv("C2C_MULTITASK_PERSISTENT=1");
 for(int i=0;i<3;++i){task.shutdown();if(i<2)failEvent=i;else failThread=1;
  in.value=123;in.output=0;assert(!task.start(evaluate,&in));assert(in.output==872 && in.thread==mainThread && task.idle());
  assert(task.start(evaluate,&in));task.wait();assert(in.output==872 && in.thread!=mainThread);}
 task.shutdown();_putenv("C2C_MULTITASK_PERSISTENT=0");failThread=1;
 assert(!task.start(evaluate,&in));assert(in.thread==mainThread);ValueTask::shutdownAll();
 // World handoff must not execute inline while the caller has released Python.
 failThread=1;in.output=-1;assert(!task.start(evaluate,&in,false,true));assert(in.output==-1&&task.idle());
 assert(task.start(evaluate,&in,false,true));task.wait();assert(in.output==872&&in.thread!=mainThread);task.shutdown();
 puts("PASS 10000 persistent jobs with one stable worker, 64 per-task controls, two concurrent jobs, pending/idempotent shutdown, restart and four allocation/launch failures with inline fallback");
}
'''
out=ROOT/'Build/NativeAIRegression/persistent-worker';out.mkdir(parents=True,exist_ok=True)
(out/'fixture.cpp').write_text(code,encoding='ascii')
sdk=native_sdk();repo=sdk.parents[1];winsdk=repo/'deps/Microsoft SDKs/Windows/v6.0'
env=dict(os.environ);env['PATH']=str(sdk/'bin')+os.pathsep+env['PATH']
cmd=[str(sdk/'bin/cl.exe'),'/nologo','/O2','/MD','/EHsc','/Zc:forScope','/I'+str(sdk/'include'),'/I'+str(winsdk/'Include'),'/I'+str(source),'/Fefixture.exe','fixture.cpp','/link','/LIBPATH:'+str(sdk/'lib'),'/LIBPATH:'+str(winsdk/'Lib')]
with (out/'build.log').open('wb') as log:r=subprocess.run(cmd,cwd=out,env=env,stdout=log,stderr=subprocess.STDOUT)
if r.returncode:print((out/'build.log').read_text());r.check_returncode()
r=subprocess.run([str(out/'fixture.exe')],cwd=out,env=env,capture_output=True)
print((r.stdout+r.stderr).decode(errors='replace'))
(out/'result.log').write_bytes(r.stdout+r.stderr);r.check_returncode()
