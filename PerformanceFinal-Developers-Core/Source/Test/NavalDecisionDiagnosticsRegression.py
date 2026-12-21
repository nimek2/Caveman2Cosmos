"""Passive observer contracts; no DLL or game launched by this test."""
import re
from NativeRegression import compile_and_run

fixture = r'''
#include <cassert>
#include <cstdio>
struct LARGE_INTEGER { __int64 QuadPart; };
__int64 clockTicks=0;
int QueryPerformanceCounter(LARGE_INTEGER* p){p->QuadPart=++clockTicks;return 1;}
int QueryPerformanceFrequency(LARGE_INTEGER* p){p->QuadPart=1000;return 1;}
#define C2C_NAVAL_DECISION_DIAGNOSTICS
#include "NavalDecisionDiagnostics.h"
using namespace NavalDecisionDiagnostics;
int evaluations=0;
int conditionalVisits=0;
bool phaseReturn(){NAVAL_DIAG_PHASE(ATTACK,1,35,0,0);NAVAL_DIAG_PHASE_RETURN((++evaluations==1));}
void conditionalReturn(bool leave){NAVAL_DIAG_QUERY(FLOOD,0,0,0,0,0,0,0,0,0,0,0);if(leave)NAVAL_DIAG_VOID_RETURN(3,4);else ++conditionalVisits;}
int main(){
 assert(!active());
 {NAVAL_DIAG_QUERY(PATH,undefinedIdentifier,0,0,0,0,0,0,0,0,0,0);}
 return 0;
}
'''
# An inactive diagnostic query must not evaluate getters/arguments. A valid
# expression with an observable side effect tests runtime short-circuiting.
fixture=fixture.replace('undefinedIdentifier','++evaluations')
fixture=fixture.replace(' return 0;\n}',r'''
 assert(evaluations==0);
 {Decision d(0,2,0,3,10,20);conditionalReturn(false);assert(conditionalVisits==1);conditionalReturn(true);assert(conditionalVisits==1);}
 for(int run=0;run<12000;++run){
  const int turn=run+1;Decision d(turn,2,run,3,10,20);
  assert(active());const bool phaseResult=phaseReturn();assert(phaseResult==(run==0));
  const Key key(PATH,2,3,10,20,11,20,0,1,6,0,1);
  {Frame phase(Key(ATTACK,1));Frame q(key);q.finish(1,2);}
  {Frame phase(Key(BOMBARD,6));Frame q(key);q.finish(1,2);}
  Row& r=state().row(turn);assert(r.stats[PATH].calls==2&&r.stats[PATH].repeated==1&&r.stats[PATH].crossPhase==1&&!r.stats[PATH].different);
  barrier();{Frame q(key);q.finish(0,9);}
  assert(r.stats[PATH].repeated==1&&r.stats[PATH].rawRepeats==2&&r.stats[PATH].rawDifferent==1);
  {Frame q(key);q.finish(0,9);}assert(r.stats[PATH].repeated==2&&!r.stats[PATH].different);
  {Frame q(Key(TARGET_FLOOD));q.finish(1);}{Frame q(Key(TARGET_FLOOD));q.finish(2);}
  assert(r.stats[TARGET_FLOOD].repeated==0&&r.stats[TARGET_FLOOD].rawRepeats==0);
  int processed=3,costed=4;
  {Frame q(Key(ASTAR));NodeWork work(processed,costed);processed+=17;costed+=23;q.storeValue(1);}
  assert(r.stats[ASTAR].processed==17&&r.stats[ASTAR].costed==23);
  {Frame q(Key(ASTAR,1));q.storeValue(1);}assert(r.stats[ASTAR].noWork==1);
  {Frame q(Key(FLOOD));NAVAL_DIAG_FLOOD_BEGIN();for(int i=0;i<13;++i){NAVAL_DIAG_FLOOD_NODE();NAVAL_DIAG_FLOOD_EDGE();NAVAL_DIAG_FLOOD_EDGE();}NAVAL_DIAG_FLOOD_END();q.finish(4);}
  assert(r.stats[FLOOD].processed==13&&r.stats[FLOOD].costed==26);
  Decision* outer=state().decision;
  {Decision nested(turn,2,run+1,4,10,20);Frame q(key);q.finish(0);}
  assert(state().decision==outer&&d.epoch==2);
  assert(state().frame==NULL);assert(r.bookkeeping>=0);
 }
 assert(!active());
 {Decision d(20000,0,1,1,0,0);for(int i=0;i<MAX_KEYS+10;++i){Frame q(Key(PATH,i));q.finish(i);}assert(state().row(20000).stats[PATH].droppedKeys==10);}
 puts("PASS 12000 actual observer contexts: same/cross-phase repeats, result differences, epoch barriers, nested decisions, node deltas, cache/no-work separation, target-list exclusion, single evaluation and bounded memory");
 return 0;
}''')
fixture=re.sub(r'(Frame \w+)\(Key\(([^)]*)\)\)',r'\1((Key(\2)))',fixture)
compile_and_run(fixture,'naval_decision_diagnostics')
compile_and_run(r'''
#include <cassert>
#include <cstdio>
#include "NavalDecisionDiagnostics.h"
int n=0;
int phase(){NAVAL_DIAG_PHASE(ATTACK,++n,undefinedName,0,0);NAVAL_DIAG_PHASE_RETURN((++n));}
int query(){NAVAL_DIAG_QUERY(PATH,++n,undefinedName,0,0,0,0,0,0,0,0,0);NAVAL_DIAG_NODE_RETURN((++n));}
void conditionalReturn(bool leave){NAVAL_DIAG_QUERY(FLOOD,missing,0,0,0,0,0,0,0,0,0,0);if(leave)NAVAL_DIAG_VOID_RETURN(++n,missing);else ++n;}
int main(){
 conditionalReturn(false);assert(n==1);conditionalReturn(true);assert(n==1);n=0;
 NAVAL_DIAG_ROOT(++n,missing,missing,missing,missing,missing);
 NAVAL_DIAG_TURN(++n);NAVAL_DIAG_BARRIER();NAVAL_DIAG_FINISH(++n,missing);NAVAL_DIAG_NODES(missing,missing);
 NAVAL_DIAG_FLOOD_BEGIN();NAVAL_DIAG_FLOOD_NODE();NAVAL_DIAG_FLOOD_EDGE();NAVAL_DIAG_FLOOD_END();
 assert(n==0);assert(phase()==1&&n==1);assert(query()==2&&n==2);
 puts("PASS default Release: no observer types, argument evaluations, clocks, allocations or file writes; return expressions evaluated once");
}''','naval_decision_diagnostics_off')
