#include <cassert>
#include <vector>
#include <ctime>
#include "DiagnosticArchive.h"
using namespace DiagnosticArchive;
int main(){
    Turns history={};
    for(int i=0;i<=30;++i)history.push(i);
    assert(history.count==8 && history.numbers[0]==23);
    history.push(30);assert(history.count==8);
    history.push(28);assert(history.count==6 && history.numbers[5]==28);
    history.push(40);assert(history.count==1);
    std::vector<unsigned char> bytes(1024*1024);
    FILE* inputs[8];
    for(int i=0;i<8;++i){
        char name[32];sprintf(name,"%d.bin",i);
        inputs[i]=fopen(name,"w+b");assert(inputs[i]);
        for(unsigned j=0;j<bytes.size();++j)bytes[j]=(unsigned char)((j*23)^(i==0 || j/Block==45?i+1:0));
        assert(fwrite(&bytes[0],1,bytes.size()-i,inputs[i])==bytes.size()-i);
        rewind(inputs[i]);
    }
    const clock_t start=clock();
    FILE* out=fopen("Diagnostic.zip","wb");
    Zip z(out);
    z.save(7,inputs[7],NULL,7);
    for(int i=0;i<7;++i)z.save(i,inputs[i],inputs[7],7);
    assert(z.finish() && !fclose(out));
    for(int i=0;i<8;++i)fclose(inputs[i]);
    printf("8 x 1 MiB ZIP, %u bytes, %.2f ms CPU\n",z.offset,1000.*(clock()-start)/CLOCKS_PER_SEC);
    Zip failed(NULL);failed.text("test","failed");assert(!failed.finish());
}
