// Execute the session publisher against local files with simulated OS failures.
#include <cassert>
#include <cwchar>
#include <cstdlib>
#include <string>
#include "DiagnosticRecords.h"
using namespace Diagnostics;
using WCHAR=wchar_t;
enum { MAX_PATH=260,MOVEFILE_REPLACE_EXISTING=1,MOVEFILE_WRITE_THROUGH=2 };
static bool failMove=false;
static std::string ascii(const WCHAR* path){
    std::string result;
    while(*path)result+=(char)*path++;
    return result;
}
static int _commit(int){return 0;}
static void MemoryBarrier(){__sync_synchronize();}
static FILE* _wfopen(const WCHAR* filename,const WCHAR* mode){return fopen(ascii(filename).c_str(),ascii(mode).c_str());}
static bool MoveFileExW(const WCHAR* from,const WCHAR* to,int){
    return !failMove && !rename(ascii(from).c_str(),ascii(to).c_str());
}
static void DeleteFileW(const WCHAR* name){remove(ascii(name).c_str());}
static void path(WCHAR* out,const WCHAR* name){
    if(!wcscmp(name,L"Diagnostic.zip"))name=L"Publication.zip";
    wcscpy(out,name);
}
#define _fileno fileno
#define swprintf(buffer,...) std::swprintf(buffer,sizeof(buffer)/sizeof(WCHAR),__VA_ARGS__)
#include "publication.inc"
static Data data;
int main(){
    const char* filenames[]={"Crash.dmp","Hang-1.dmp","Hang-3.dmp","Turn_37.CivBeyondSwordSave"};
    for(int i=0;i<4;++i){
        FILE* f=fopen(filenames[i],"wb");assert(f);
        fputs(filenames[i],f);assert(!fclose(f));
    }
    strcpy(data.session,"synthetic");
    data.previous.push(37);data.turns.push(38);data.revision=3;
    data.crash=1;data.exceptionCode=0xc0000005u;data.dumped=1;data.hangs=5;
    assert(publish(data));
    data.revision=4;
    assert(!publish(data)); // Turn 38 does not exist.
    data.turns=data.previous;
    failMove=true;
    data.dumped=0;
    assert(!publish(data)); // Never replace the previous archive on failure.
    assert(!rename("Publication.zip","incident.zip"));
}
