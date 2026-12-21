#include "DiagnosticMemory.h"
#include <cassert>
#include <cstdio>
int main(){
    Diagnostics::FreeSpace f;
    assert(!f.fragmentedPercent());
    f.add(256*1024*1024);
    assert(!f.fragmentedPercent());
    f.add(0);
    f.add(128*1024*1024);
    f.add(128*1024*1024);
    assert(f.blocks==3 && f.largest==268435456 && f.fragmentedPercent()==50);
    Diagnostics::FreeSpace split;
    for(int i=0;i<64;++i)split.add(8*1024*1024);
    assert(split.bytes==f.bytes && split.largest<32*1024*1024 && split.fragmentedPercent()==98);
    split.add(0xf0000000U);
    assert(split.bytes==0x110000000ULL);
    puts("PASS address space holes, 512 MiB fragmented vs contiguous and 32-bit overflow");
}
