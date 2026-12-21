#pragma once
#include "DiagnosticArchive.h"
#include <windows.h>
#include <io.h>

#include "DiagnosticRecords.h"
namespace Diagnostics {
static Data local;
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
inline bool publish(Data& data){
    WCHAR temp[MAX_PATH],target[MAX_PATH];
    path(temp,L"Diagnostic.tmp");path(target,L"Diagnostic.zip");
    FILE* f=_wfopen(temp,L"wb");if(!f)return false;
    DiagnosticArchive::Zip zip(f);
    zip.text("session.txt",data.session);
    records(zip,data);
    const DiagnosticArchive::Turns& turns=data.turns;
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
    sprintf(local.session,"C2C-%08lx%08lx-%lu",stamp.dwHighDateTime,stamp.dwLowDateTime,GetCurrentProcessId());
    swprintf(folder,L"%s\\%S",part,local.session);
    if(!CreateDirectoryW(folder,NULL))return false;
    state=&local;
    return true;
}
inline void stop(){state=NULL;checked=false;armed=only=failed=false;}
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
    state->turns.push(captureTurn);
    failed=!publish(*state);
    for(unsigned i=0;i<old.count;++i){
        int t=old.numbers[i];
        if(t>captureTurn || captureTurn-t>=DiagnosticArchive::History){slot(dest,t);DeleteFileW(dest);}
    }
}
}
