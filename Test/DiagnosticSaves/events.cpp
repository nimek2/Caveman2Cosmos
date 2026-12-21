#include <cassert>
#include "DiagnosticRecords.h"
using namespace Diagnostics;
static Data d;
int main(){
    for(int i=0;i<Capacity+15;++i){
        Record& r=d.ring[i%Capacity];
        r.sequence=i+1;
        r.turn=i/100;
        strcpy(r.label,"event");
        d.written=i+1;
    }
    d.ring[16].sequence=0; // interrupted write
    FILE* f=fopen("events.zip","wb");
    DiagnosticArchive::Zip z(f);
    records(z,d);assert(z.finish());assert(!fclose(f));
}
