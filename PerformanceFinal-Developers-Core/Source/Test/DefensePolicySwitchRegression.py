"""Runtime comparison controls work without compiling per-function observers."""
from NativeRegression import compile_and_run
source=r'''
#define C2C_DEFENSE_POLICY_COMPARISON
#include "DefenseDemandPerf.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
int main(){
 _putenv("C2C_DEFENSE_DEMAND=1");_putenv("C2C_DEFENSE_FORT_RETRIES=1");
 _putenv("C2C_DEFENSE_NEED_CACHE=MODE");_putenv("C2C_DEFENSE_NEED_AUDIT=1");
 assert(DefenseDemandPerf::enabled()&&DefenseDemandPerf::fortRetriesEnabled());
 assert(DefenseDemandPerf::cacheEnabled()==(VALUE!=0));
 assert(DefenseDemandPerf::cacheFieldsEnabled()==(VALUE==2));
 assert(!DefenseDemandPerf::cacheAudit());
 DefenseDemandPerf::count(DefenseDemandPerf::CACHE_HITS); // no GC/logging dependency
 printf("PASS minimal-observer policy mode VALUE, no verification or counter observer\n");
}
'''
for mode in (0,1,2):compile_and_run(source.replace('MODE',str(mode)).replace('VALUE',str(mode)),'defense_policy_'+str(mode))

# Ordinary DLLs use the retained compile-time mode and ignore benchmark flags.
ordinary=source.replace('#define C2C_DEFENSE_POLICY_COMPARISON','')
ordinary=ordinary.replace('MODE','0').replace('VALUE','2')
compile_and_run(ordinary,'defense_policy_ordinary_default')
