#include <cassert>
#include <vector>
#include <ctime>
#include "DiagnosticArchive.h"
int main(){
    // No identical 4 KiB blocks. Exercise the full-file fallback for every older turn.
    FILE* save[8];
    std::vector<unsigned char> bytes(4*1024*1024);
    for(unsigned i=0;i<8;++i){
        char name[32];sprintf(name,"full-%u.bin",i);
        save[i]=fopen(name,"w+b");assert(save[i]);
        for(unsigned j=0;j<bytes.size();j+=4096)bytes[j]=(unsigned char)i;
        assert(fwrite(&bytes[0],1,bytes.size(),save[i])==bytes.size());
        rewind(save[i]);
    }
    clock_t start=clock();
    FILE* out=fopen("full.zip","wb");
    DiagnosticArchive::Zip z(out);
    for(int i=7;i>=0;--i)z.save(i,save[i],i==7?NULL:save[7],7);
    assert(z.finish() && !fclose(out));
    for(int i=0;i<8;++i)fclose(save[i]);
    printf("8 x 4 MiB ZIP, %u bytes, %.3f ms CPU\n",z.offset,1000.*(clock()-start)/CLOCKS_PER_SEC);
}
