// Run the actual End Turn scope and event writer on deterministic synthetic work.
// Linux clock and atomic primitives stand in for Win32. No EXE or serializer.
#include <cassert>
#include <chrono>
#include <cstdio>
#include <ctime>
#include <algorithm>
#include "DiagnosticProfile.h"
#include "DiagnosticTrend.h"
#include "Diagnostics.h"
struct LARGE_INTEGER { long long QuadPart; };
static bool QueryPerformanceFrequency(LARGE_INTEGER* f){f->QuadPart=1000000000LL;return true;}
static void QueryPerformanceCounter(LARGE_INTEGER* t){
    t->QuadPart=std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
}
static unsigned GetTickCount(){LARGE_INTEGER t;QueryPerformanceCounter(&t);return unsigned(t.QuadPart/1000000);}
static unsigned GetCurrentThreadId(){return 1;}
static long InterlockedIncrement(volatile long* n){return __sync_add_and_fetch(n,1);}
static void InterlockedExchange(volatile long* n,long value){__atomic_store_n(n,value,__ATOMIC_SEQ_CST);}
static void MemoryBarrier(){__sync_synchronize();}
#define _WIN32
#include "DiagnosticRecords.h"
namespace WorldTurn {
    bool worker=false,publishing=false;
    bool pending(){return publishing;}
    bool onWorker(){return worker;}
}
namespace Diagnostics {
    static Data shared;
    static Data* state;
    void event(const char* name,int a,int b,int c,int d){if(state)writeEvent(state,name,a,b,c,d);}
}
#include "profile.inc"
using namespace Diagnostics;
static unsigned run(bool on){
    state=on?&shared:NULL;
    begin();
    unsigned seed=0x123abc;
    for(int owner=0;owner<40;owner++){
        Scope player(PlayerTurn,owner);
        for(int unit=0;unit<100;++unit){
            Scope decision(UnitDecision,owner,unit,unit/3,4);
            count(3,unit%4==0);
            for(int call=0;call<3;++call){
                Scope path(PathSearch,owner,-1,unit/3,-1,0,call);
                if(on)assert(state->kind==PathSearch && state->id==unit);
                for(int i=0;i<2048;++i)seed=seed*1664525u+1013904223u;
                path.item.iterations=seed%100;
                path.item.failed=seed%3==0;
            }
        }
    }
    if(on){
        WorldTurn::publishing=true;
        {Scope ui(PathSearch,4);assert(state->kind==-1);}
        WorldTurn::worker=true;
        {Scope sim(CityTurn,3);assert(state->kind==CityTurn);}
        WorldTurn::publishing=WorldTurn::worker=false;
        assert(profile.owners[4].paths==300 && counters[3][1]==1000);
    }
    finish(1000);
    if(on)assert(!state->watching && state->written && state->kind==-1);
    return seed;
}
int main(){
    double times[2][9];
    unsigned ref=run(false);
    for(int i=0;i<9;i++)
        for(int j=0;j<2;j++){
            const int on=(i+j)%2;
            clock_t start=clock();
            unsigned result=run(on!=0);
            times[on][i]=1000.*(clock()-start)/CLOCKS_PER_SEC;
            assert(result==ref);
        }
    for(auto& series:times)std::sort(series,series+9);
    printf("PASS 40 players, 4000 decisions, 12000 searches, digest=%u, shared=%u B, median CPU off/on %.3f/%.3f ms\n",
           ref,unsigned(sizeof(Data)),times[0][4],times[1][4]);
}
