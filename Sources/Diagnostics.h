#pragma once
namespace Diagnostics {
    bool active();
    bool detailed();
    // a..d are numeric IDs, counters or durations in microseconds. No game
    // references, player names, popup text or arbitrary input enter the ring.
    void event(const char* name,int a=0,int b=0,int c=0,int d=0);
    void configure();
    void begin();
    void count(int option,bool reused);
    void finish(int ms);
    void cancel();
    void graphicsMemory();
}
