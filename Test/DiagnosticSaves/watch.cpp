#include "DiagnosticWatch.h"
#include <cassert>
#include <cstdio>
int main(){
    Diagnostics::Watch w={};
    assert(!w.due(80000,false,0));
    assert(!w.due(80000,true,80001));
    assert(!w.due(80000,true,79000));
    assert(!w.due(108999,true,79000));
    assert(w.due(109000,true,79000));
    assert(!w.due(113999,true,79000));
    assert(w.due(114000,true,79000));
    assert(!w.due(119000,true,118000));
    assert(!w.due(200000,false,118000));
    assert(w.due(200000,true,118000));
    assert(!w.due(250000,true,118000));
    Diagnostics::Watch rollover={};
    assert(!rollover.due(4999,true,0u-25000));
    assert(rollover.due(5000,true,0u-25000));
    puts("PASS active-turn watchdog, waiting, resumed progress, rollover, dump spacing and cap");
}
