#pragma once
namespace Diagnostics {
struct FreeSpace {
    unsigned long long bytes;
    unsigned largest,blocks;
    FreeSpace():bytes(0),largest(0),blocks(0){}
    void add(unsigned size){
        if(!size)return;
        ++blocks;bytes+=size;
        if(size>largest)largest=size;
    }
    unsigned fragmentedPercent() const{
        return bytes?unsigned((bytes-largest)*100/bytes):0;
    }
};
}
