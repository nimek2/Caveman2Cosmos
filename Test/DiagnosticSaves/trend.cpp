#include "DiagnosticTrend.h"
#include <cassert>
#include <cstdio>
int main(){
    Diagnostics::Trend t={};
    for(int i=0;i<4;++i)assert(!t.observe(1000+i*100));
    assert(!t.observe(2300) && t.median==1150);
    assert(t.observe(3000) && t.median==1200 && t.remaining==3);
    for(int i=2;i>=0;--i){assert(!t.observe(1000));assert(t.remaining==i);}
    for(int i=0;i<64;++i)assert(!t.observe(100));
    assert(t.count==32 && !t.observe(600) && t.median==100);
    assert(t.observe(601));
    puts("PASS 32-turn baseline, warm-up, absolute floor and three detailed turns");
}
