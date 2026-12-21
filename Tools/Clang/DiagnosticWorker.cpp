// Standalone Windows x86 monitor. Only the launching Civ4 process can be sampled.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <tlhelp32.h>
#include <dbghelp.h>
#include <process.h>
#include <psapi.h>
#include "DiagnosticMemory.h"
#include "DiagnosticWatch.h"
#pragma comment(lib,"psapi.lib")
#include <wchar.h>
#include "DiagnosticSession.h"

using namespace Diagnostics;
typedef char RequireX86[sizeof(void*)==4 ? 1 : -1];

static bool parentIsGame(DWORD pid){
    HANDLE list=CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS,0);
    if(list==INVALID_HANDLE_VALUE)return false;
    PROCESSENTRY32W e={sizeof(e)};
    bool parent=false,game=false;
    for(BOOL ok=Process32FirstW(list,&e);ok;ok=Process32NextW(list,&e)){
        if(e.th32ProcessID==GetCurrentProcessId())parent=e.th32ParentProcessID==pid;
        if(e.th32ProcessID==pid)game=!_wcsicmp(e.szExeFile,L"Civ4BeyondSword.exe");
    }
    CloseHandle(list);
    return parent && game;
}
static bool dump(HANDLE game,const WCHAR* name,bool fault){
    HANDLE output=CreateFileW(name,GENERIC_WRITE,0,NULL,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL,NULL);
    if(output==INVALID_HANDLE_VALUE)return false;
    MINIDUMP_EXCEPTION_INFORMATION context;
    context.ThreadId=state->exceptionThread;
    context.ExceptionPointers=(EXCEPTION_POINTERS*)state->exceptionPointers;
    context.ClientPointers=TRUE;
    BOOL result=MiniDumpWriteDump(game,state->process,output,MiniDumpNormal,
        fault && context.ExceptionPointers?&context:NULL,NULL,NULL);
    CloseHandle(output);
    if(!result)DeleteFileW(name);
    return result!=0;
}
// Probe the parent from the monitor, never from a game callback.
static void memorySample(HANDLE game){
    PROCESS_MEMORY_COUNTERS_EX counters={};
    counters.cb=sizeof(counters);
    if(GetProcessMemoryInfo(game,(PROCESS_MEMORY_COUNTERS*)&counters,sizeof(counters)))
        writeEvent(state,"memory.KiB",counters.PrivateUsage/1024,counters.WorkingSetSize/1024,
            counters.PeakWorkingSetSize/1024,counters.PageFaultCount);
    FreeSpace freeSpace;
    unsigned address=0;
    MEMORY_BASIC_INFORMATION region;
    while(VirtualQueryEx(game,(void*)address,&region,sizeof(region))==sizeof(region)){
        if(region.State==MEM_FREE)freeSpace.add(region.RegionSize);
        const unsigned next=(unsigned)region.BaseAddress+region.RegionSize;
        if(next<=address || state->crash)break;
        address=next;
    }
    if(!state->crash)
        writeEvent(state,"address.KiB",int(freeSpace.bytes/1024),freeSpace.largest/1024,
            freeSpace.blocks,freeSpace.fragmentedPercent());
}
static volatile long finishing=0;
static unsigned __stdcall writer(void*){
    SetThreadPriority(GetCurrentThread(),THREAD_PRIORITY_BELOW_NORMAL);
    long done=0;
    for(;;){
        const long next=state->revision;
        const bool final=finishing!=0;
        // Let the turn publish its last timings. A dump always takes priority.
        if(final || InterlockedExchange(&state->urgent,0) ||
            (next!=done && !(next&1) && !state->watching)){
            bool ok=publish(*state);
            InterlockedExchange(&state->archiveError,!ok);
            done=next;
            if(final)return 0;
        }
        Sleep(100);
    }
}
int main(int argc,char** argv){
    if(argc!=2 || strncmp(argv[1],"C2C-",4) || strlen(argv[1])>=64)return 1;
    DWORD n=GetCurrentDirectoryW(MAX_PATH,folder);
    if(!n || n+52>=MAX_PATH)return 2;
    mapping=OpenFileMappingA(FILE_MAP_WRITE,FALSE,argv[1]);
    if(!mapping)return 3;
    state=(Data*)MapViewOfFile(mapping,FILE_MAP_WRITE,0,0,sizeof(Data));
    if(!state || state->layout!=sizeof(Data) || strncmp(state->session,argv[1],64)
        || !parentIsGame(state->process))return 4;
    HANDLE game=OpenProcess(SYNCHRONIZE|PROCESS_QUERY_INFORMATION|PROCESS_VM_READ,FALSE,state->process);
    if(!game)return 5;
    HANDLE thread=(HANDLE)_beginthreadex(NULL,0,writer,NULL,0,NULL);
    if(!thread)return 6;
    InterlockedExchange(&state->ready,1);
    DWORD last=0;
    long lastTurn=-1;
    Watch watch={};
    while(!state->stop){
        DWORD tick=GetTickCount();
        if(!state->crash && (lastTurn!=state->turn || tick-last>=10000)){
            lastTurn=state->turn;last=tick;
            memorySample(game);
        }
        tick=GetTickCount();
        const unsigned progress=state->heartbeat;
        bool crash=state->crash==1 && !state->dumped;
        if(crash || (!state->crash && watch.due(tick,state->watching && !state->paused,progress))){
            writeEvent(state,"current",state->kind,state->owner,state->id,state->group);
            writeEvent(state,"current.xy",state->x,state->y,state->turn,0);
            if(crash){
                InterlockedExchange(&state->dumped,dump(game,L"Crash.dmp",true)?1:-1);
            } else {
                WCHAR file[32];
                swprintf(file,L"Hang-%u.dmp",watch.attempts);
                bool success=dump(game,file,false);
                if(success)state->hangs|=1<<(watch.attempts-1);
                writeEvent(state,"hang",watch.attempts,tick-progress,success,state->kind);
            }
            InterlockedExchange(&state->urgent,1);
        }
        if(WaitForSingleObject(game,40)!=WAIT_TIMEOUT){
            writeEvent(state,"exit",state->crash,state->watching,state->dumped,0);
            InterlockedExchange(&state->stop,1);
            break;
        }
    }
    InterlockedExchange(&finishing,1);
    WaitForSingleObject(thread,INFINITE);
    CloseHandle(thread);CloseHandle(game);
    UnmapViewOfFile(state);CloseHandle(mapping);
    return 0;
}
