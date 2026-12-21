// Deterministic synthetic V5-sized byte stream. The serializer and engine are outside this fixture.
#include <cstdio>
#include <ctime>
#include <cassert>
#include <vector>
#include <cstdlib>
static unsigned seed=123;
static unsigned nextValue(){seed=seed*1664525u+1013904223u;return seed;}
int main(){
    std::vector<unsigned char> bytes(4*1024*1024);
    for (auto& b: bytes) b=nextValue()>>24;
    unsigned digest=0;
    const clock_t t=clock();
    for(int turn=0;turn<16;++turn){
        for(int j=0;j<1024;++j) bytes[nextValue()%bytes.size()]^=turn+1;
        FILE* file=fopen("base.bin","wb");assert(file);
        assert(fwrite(&bytes[0],1,bytes.size(),file)==bytes.size());assert(!fclose(file));
        for(unsigned j=0;j<bytes.size();j+=128)digest=digest*31+bytes[j];
    }
    printf("16 x 4 MiB staged writes, checksum %u, %.3f ms CPU\n",digest,1000.*(clock()-t)/CLOCKS_PER_SEC);
}
