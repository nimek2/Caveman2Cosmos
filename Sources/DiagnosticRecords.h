#pragma once
#include "DiagnosticArchive.h"
namespace Diagnostics {
enum { Capacity=16384 };
struct Record {
    volatile long sequence;
    unsigned time,thread;
    int turn,a,b,c,d;
    char label[64];
};
struct Data {
    DiagnosticArchive::Turns turns,previous;
    volatile long watching,paused,urgent,hangs;
    volatile unsigned heartbeat;
    char session[64],build[384];
    volatile long kind,owner,id,group,x,y;
    volatile long written,turn,extended;
    volatile long ready,stop,revision,archiveError,crash,dumped;
    unsigned process,exceptionAddress,exceptionCode,exceptionThread,exceptionPointers;
    unsigned layout;
    Record ring[Capacity];
};
#ifdef _WIN32
inline void writeEvent(Data* p,const char* name,int a,int b,int c,int d){
    const long ticket=InterlockedIncrement(&p->written);
    if(ticket<=0)return;
    Record& r=p->ring[(ticket-1)%Capacity];
    InterlockedExchange(&r.sequence,0);
    r.time=GetTickCount();r.thread=GetCurrentThreadId();r.turn=p->turn;
    r.a=a;r.b=b;r.c=c;r.d=d;
    unsigned n=0;
    for(;name[n] && n+1<sizeof(r.label);++n)r.label[n]=name[n]<' '?'_':name[n];
    r.label[n]=0;
    InterlockedExchange(&r.sequence,ticket);
}
#endif
inline void records(DiagnosticArchive::Zip& zip,Data& data){
    zip.text("build.txt",data.build);
    zip.begin("events.tsv");
    const char* header="seq\ttick_ms\tthread\tturn\tevent\ta\tb\tc\td\n";
    zip.append(header,(unsigned)strlen(header));
    const long last=data.written;
    const long first=last>Capacity?last-Capacity:0;
    for(long i=first;i<last;++i){
        const Record& src=data.ring[i%Capacity];
        if(src.sequence!=i+1)continue;
        Record r=src;
#ifdef _WIN32
        MemoryBarrier();
#endif
        if(src.sequence!=i+1)continue;
        r.label[sizeof(r.label)-1]=0;
        char row[256];
        int n=sprintf(row,"%ld\t%u\t%u\t%d\t%s\t%d\t%d\t%d\t%d\n",i+1,r.time,r.thread,r.turn,r.label,r.a,r.b,r.c,r.d);
        zip.append(row,n);
    }
    zip.end();
}
}
