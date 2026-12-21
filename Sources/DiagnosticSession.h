#pragma once
#include "DiagnosticArchive.h"
#include <windows.h>
#include <io.h>

#include "DiagnosticRecords.h"
namespace Diagnostics {
static Data local;
static HANDLE mapping=NULL,monitor=NULL;
static bool alive(){return monitor && WaitForSingleObject(monitor,0)==WAIT_TIMEOUT;}
static Data* state = NULL;
static WCHAR folder[MAX_PATH];
static bool checked=false;
static bool armed = false, only = false, failed = false;
static int captureTurn;

inline void path(WCHAR* output,const WCHAR* leaf){
    _snwprintf(output,MAX_PATH,L"%s\\%s",folder,leaf);
    output[MAX_PATH-1]=0;
}
inline void slot(WCHAR* output,int turn){
    WCHAR leaf[48];
    swprintf(leaf,L"Turn_%d.CivBeyondSwordSave",turn);
    path(output,leaf);
}
inline FILE* openTurn(int turn){
    WCHAR name[MAX_PATH];slot(name,turn);
    return _wfopen(name,L"rb");
}
inline void attachment(DiagnosticArchive::Zip& zip,const WCHAR* file,const char* name){
    WCHAR full[MAX_PATH];path(full,file);
    FILE* in=_wfopen(full,L"rb");
    if(in){zip.copy(name,in);fclose(in);}
}
inline bool publish(Data& data){
    WCHAR temp[MAX_PATH],target[MAX_PATH];
    path(temp,L"Diagnostic.tmp");path(target,L"Diagnostic.zip");
    FILE* f=_wfopen(temp,L"wb");if(!f)return false;
    DiagnosticArchive::Zip zip(f);
    zip.text("session.txt",data.session);
    records(zip,data);
    if(data.crash){
        char reason[192];
        sprintf(reason,"turn=%ld exception=0x%08x address=0x%08x thread=%u dump=%ld\n",
                data.turn,data.exceptionCode,data.exceptionAddress,data.exceptionThread,data.dumped);
        zip.text("crash.txt",reason);
        if(data.dumped==1)attachment(zip,L"Crash.dmp","Crash.dmp");
    }
    for(int i=1;i<=3;++i){
        if(!(data.hangs & (1<<(i-1))))continue;
        WCHAR file[24];char name[24];
        swprintf(file,L"Hang-%d.dmp",i);
        sprintf(name,"Hang-%d.dmp",i);
        attachment(zip,file,name);
    }
    const long revision=data.revision;
    // A crash can interrupt the game between the two revision increments.
    // The previous list is immutable for the duration of an odd revision.
    DiagnosticArchive::Turns turns=(revision&1)?data.previous:data.turns;
    MemoryBarrier();
    if(data.revision!=revision || turns.count>DiagnosticArchive::History){zip.ok=false;turns.count=0;}
    if(turns.count){
        const int latest=turns.numbers[turns.count-1];
        FILE* base=openTurn(latest);
        if(!base)zip.ok=false;
        else {
            zip.save(latest,base,NULL,latest);
            for(unsigned i=0;i+1<turns.count && zip.ok;++i){
                FILE* in=openTurn(turns.numbers[i]);
                if(!in){zip.ok=false;break;}
                zip.save(turns.numbers[i],in,base,latest);
                fclose(in);
            }
            fclose(base);
        }
    }
    bool ok=zip.finish() && !_commit(_fileno(f));
    if(fclose(f))ok=false;
    if(ok && MoveFileExW(temp,target,MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH))return true;
    DeleteFileW(temp);return false;
}

// Only the companion adjacent to this DLL is eligible. No PATH search.
inline bool launch(){
    WCHAR exe[MAX_PATH],args[2*MAX_PATH];
    HMODULE mod=GetModuleHandleW(L"CvGameCoreDLL.dll");
    if(!mod)return false;
    DWORD len=GetModuleFileNameW(mod,exe,MAX_PATH);
    if(!len || len>=MAX_PATH || !wcsrchr(exe,L'\\'))return false;
    wcsrchr(exe,L'\\')[1]=0;
    if(wcslen(exe)+20>=MAX_PATH)return false;
    wcscat(exe,L"C2CDiagnostics.exe");
    if(GetFileAttributesW(exe)==INVALID_FILE_ATTRIBUTES)return false;
    mapping=CreateFileMappingA(INVALID_HANDLE_VALUE,NULL,PAGE_READWRITE,0,sizeof(Data),local.session);
    if(!mapping)return false;
    if(GetLastError()!=ERROR_ALREADY_EXISTS){
        Data* p=(Data*)MapViewOfFile(mapping,FILE_MAP_WRITE,0,0,sizeof(Data));
        if(p){
            memcpy(p,&local,sizeof(Data));
            p->process=GetCurrentProcessId();p->layout=sizeof(Data);
            swprintf(args,L"\"%s\" %S",exe,p->session);
            STARTUPINFOW si={sizeof(si)};
            PROCESS_INFORMATION pi={};
            if(CreateProcessW(exe,args,NULL,NULL,FALSE,CREATE_NO_WINDOW,NULL,folder,&si,&pi)){
                CloseHandle(pi.hThread);
                monitor=pi.hProcess;state=p;return true;
            }
            UnmapViewOfFile(p);
        }
    }
    CloseHandle(mapping);mapping=NULL;return false;
}
inline bool start(const WCHAR* root){
    if(state)return true;
    if(wcslen(root)+128>=MAX_PATH)return false;
    WCHAR part[MAX_PATH];
    const WCHAR* dirs[]={L"Saves",L"single",L"Diagnostics"};
    wcscpy(part,root);
    for(unsigned i=0;i<3;++i){
        wcscat(part,L"\\");wcscat(part,dirs[i]);
        if(!CreateDirectoryW(part,NULL)&&GetLastError()!=ERROR_ALREADY_EXISTS)return false;
    }
    FILETIME stamp;GetSystemTimeAsFileTime(&stamp);
    memset(&local,0,sizeof(local));
    local.kind=-1;
    sprintf(local.session,"C2C-%08lx%08lx-%lu",stamp.dwHighDateTime,stamp.dwLowDateTime,GetCurrentProcessId());
    swprintf(folder,L"%s\\%S",part,local.session);
    if(!CreateDirectoryW(folder,NULL))return false;
    if(!launch())state=&local;
    return true;
}
inline void stop(){
    Data* p=state;state=NULL;
    if(monitor){
        InterlockedExchange(&p->stop,1);
        CloseHandle(monitor);monitor=NULL;
        UnmapViewOfFile(p);CloseHandle(mapping);mapping=NULL;
    }
    checked=false;armed=only=failed=false;
}
inline bool prepare(const WCHAR* root,bool skip,int turn,WCHAR* output){
    if(!start(root)||turn<0)return false;
    captureTurn=turn;armed=true;only=skip;
    if(skip)slot(output,turn);
    return true;
}
inline void complete(const WCHAR* source){
    if(!armed || !state)return;
    WCHAR dest[MAX_PATH],temp[MAX_PATH];slot(dest,captureTurn);
    if(!only){
        path(temp,L"Turn.tmp");
        if(!CopyFileW(source,temp,FALSE) || !MoveFileExW(temp,dest,MOVEFILE_REPLACE_EXISTING)){
            DeleteFileW(temp);failed=true;return;
        }
    }
    DiagnosticArchive::Turns old=state->turns;
    state->previous=old;
    InterlockedIncrement(&state->revision);
    state->turns.push(captureTurn);
    InterlockedIncrement(&state->revision);
    failed=alive()?state->archiveError!=0:!publish(*state);
    for(unsigned i=0;i<old.count;++i){
        int t=old.numbers[i];
        if(t>captureTurn || captureTurn-t>=DiagnosticArchive::History){slot(dest,t);DeleteFileW(dest);}
    }
}
}
