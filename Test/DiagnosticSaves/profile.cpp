#include <cassert>
#include <cstdio>
#include <ctime>
#include "DiagnosticProfile.h"
using namespace Diagnostics;
static unsigned simulate(bool enabled) {
    Profile p={};
    unsigned hash=0,seed=417;
    clock_t t=clock();
    for(unsigned i=0;i<100000;++i) {
        for(int j=0;j<128;++j)seed=seed*1664525u+1013904223u;
        Work w={int(i%50),int(i),4,5,10,20,i%1000,seed%10, i%2};
        if(enabled)p.add(PathSearch,w);
        hash=hash*31+seed;
    }
    printf("100k synthetic searches, aggregate=%d checksum=%u CPU %.3f ms\n",enabled,hash,1000.*(clock()-t)/CLOCKS_PER_SEC);
    if(enabled){
        assert(p.owners[1].paths==2000 && p.owners[1].failures==2000);
        assert(p.owners[0].failures==0 && p.owners[0].us[PathSearch]==950000);
        assert(p.top[PathSearch].count==20);
        for(unsigned i=0;i<20;++i)assert(p.top[PathSearch].items[i].us==999);
    }
    return hash;
}
int main(){
    unsigned before=simulate(false);
    assert(before==simulate(true));
    puts("PASS top 20 and unchanged search digest");
}
