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
    DiagnosticArchive::Turns turns;
    char session[64],build[384];
    volatile long written,turn,extended;
    volatile long ready,stop,revision,archiveError,crash,dumped;
    unsigned process,exceptionAddress,exceptionCode,exceptionThread,exceptionPointers;
    unsigned layout;
    Record ring[Capacity];
};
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
