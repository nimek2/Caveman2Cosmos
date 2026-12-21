"""Verify the real timer header and cache lookup with a deterministic clock.

Developer Python 3; the generated translation units use VC71 and replace only
external game/Windows services with test doubles. Production code is copied
verbatim so instrumentation nesting and the cache key are actually executed.
"""
from pathlib import Path
import argparse
import os
import subprocess
import shutil

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--deps', type=Path, default=ROOT / 'Build/deps')
args = parser.parse_args()
out = ROOT / 'Build/AIPerfTimingTests'
out.mkdir(parents=True, exist_ok=True)
shutil.copyfile(ROOT / 'Sources/AIPerf.h', out / 'AIPerf.h')
(out / 'CvGameAI.h').write_text('#pragma once\n')
(out / 'CvGlobals.h').write_text('#pragma once\n')
(out / 'CvGameCoreDLL.h').write_text(r'''
#pragma once
#include <algorithm>
#include <climits>
#include <cstring>
#include <cstdio>
#include <cstdarg>
#include <string>
#include <vector>
#include <hash_map>
typedef unsigned long DWORD;
struct LARGE_INTEGER {__int64 QuadPart;};
static __int64 fakeTick;
static DWORD fakeThread=1;
inline DWORD GetCurrentThreadId() {return fakeThread;}
inline int QueryPerformanceFrequency(LARGE_INTEGER* result) {result->QuadPart=1000;return 1;}
inline int QueryPerformanceCounter(LARGE_INTEGER* result) {result->QuadPart=fakeTick;return 1;}
struct CvString : std::string {
 static CvString format(const char* format,...) {
  char buffer[2048]; va_list args;va_start(args,format);
  _vsnprintf(buffer,sizeof(buffer),format,args);va_end(args);
  CvString result;result.assign(buffer);return result;
 }
};
struct FakeGame {
 bool ready;int turn;
 FakeGame():ready(true),turn(10){}
 bool isFinalInitialized() const {return ready;}
 int getGameTurn() const {return turn;}
};
struct FakeGlobals {FakeGame game;FakeGame& getGame() {return game;}};
static FakeGlobals GC;
static int fakeMap;
#define CURRENT_MAP fakeMap
struct FakeDLL {
 std::vector<std::string> lines;
 void logMsg(const char*,const char* text) {lines.push_back(text);}
};
static FakeDLL dll;
static FakeDLL* gDLL=&dll;
''')

source = (ROOT / 'Sources/CvReachablePlotSet.cpp').read_text(encoding='latin1')
cache = source[source.index('typedef struct CvReachablePlotSetCacheEntry'):source.index('bool CvReachablePlotSet::containsWithinRange(')]
fixture = r'''
#define C2C_AI_PERF_ENABLE
#include "AIPerf.h"
#define MAX_INT INT_MAX
#define PROFILE_EXTRA_FUNC()
#define NAVAL_DIAG_BARRIER()
#define MOVE_THROUGH_ENEMY 4
#define SAFE_DELETE(p) {delete (p);(p)=NULL;}
struct CvSelectionGroup {};
#define foreach_(decl,range) \
 for(size_t index=0;index<(range).size();++index) \
 for(bool once=true;once;) \
 for(decl=(range)[index];once;once=false)
struct CvPlot {};
struct CvReachablePlotInfo {};
typedef stdext::hash_map<CvPlot*,CvReachablePlotInfo> ReachablePlotMap;
struct CvReachablePlotSet {
 const CvSelectionGroup* m_group;
 int m_iFlags,m_iOutsideOwnedRange;
 ReachablePlotMap* m_reachablePlots;
 CvReachablePlotSet(const CvSelectionGroup* group,int flags,int=-1,bool=true,int border=-1)
 :m_group(group),m_iFlags(flags|MOVE_THROUGH_ENEMY),m_iOutsideOwnedRange(border),m_reachablePlots(NULL){}
 ~CvReachablePlotSet() {delete m_reachablePlots;}
 static void ClearCache();
 static CvReachablePlotSet* findCachedPlotSet(const CvSelectionGroup*,int,int);
};
'''
fixture += cache
fixture += r'''
#define CHECK(condition) if(!(condition)) {printf("FAIL line %d\n",__LINE__);return 1;}
int main() {
 AIPerf::reset();fakeTick=0;
 {
  AIPerf::Timer parent(AIPerf::UPDATE_MOVES);
  fakeTick=10;
  {AIPerf::Timer child(AIPerf::PATH);fakeTick=30;}
  fakeTick=50;
 }
 AIPerf::Round& round=AIPerf::state().rounds[10];
 CHECK(round.measuredRootMs==50);
 CHECK(round.scopes[AIPerf::UPDATE_MOVES].totalMs==50);
 CHECK(round.scopes[AIPerf::UPDATE_MOVES].selfMs==30);
 CHECK(round.scopes[AIPerf::PATH].totalMs==20);
 CHECK(AIPerf::state().active==NULL);
 AIPerf::unitDecision(2,4);AIPerf::unitDecision(2,4);
 fakeMap=1;AIPerf::unitDecision(2,4);
 CHECK(round.counters[AIPerf::UNIT_DECISIONS]==3);
 CHECK(round.counters[AIPerf::REPEATED_UNIT_DECISIONS]==1);
 CHECK(round.unitDecisions.size()==2);
 fakeThread=2;AIPerf::count(AIPerf::PATH_REQUESTS,1);
 CHECK(round.counters[AIPerf::PATH_REQUESTS]==0);fakeThread=1;
 fakeTick=60;
 {
  AIPerf::Timer decision(AIPerf::UNIT_DECISION,3);
  fakeTick=70;
  {AIPerf::Timer path(AIPerf::PATH);AIPerf::count(AIPerf::PATH_NODES_COSTED,7);fakeTick=80;}
  fakeTick=90;
 }
 CHECK(round.roles[3].decisions.totalMs==30);
 CHECK(round.roles[3].paths.totalMs==10);
 CHECK(round.roles[3].nodesCosted==7);
 CHECK(AIPerf::activeRole()==-1);
 fakeTick=200;
 {
  AIPerf::Context context(2,4);
  AIPerf::Timer decision(AIPerf::UNIT_DECISION,3);
  AIPerf::unitDecision(2,4,10,11,2,5);AIPerf::unitDecision(2,4,10,11,2,5);
  fakeTick=210;
  {AIPerf::Timer worker(AIPerf::WORKER_BONUS);fakeTick=220;
   {AIPerf::Timer path(AIPerf::PATH);AIPerf::count(AIPerf::PATH_NODES_COSTED,12);fakeTick=230;}
   fakeTick=240;}
  fakeTick=250;
 }
 CHECK(AIPerf::state().owner==-1&&AIPerf::state().unit==-1);
 CHECK(round.actors[AIPerf::Round::ActorKey(1,2)].scopes[AIPerf::UNIT_DECISION].totalMs==50);
 CHECK(round.actors[AIPerf::Round::ActorKey(1,2)].callers[AIPerf::WORKER_BONUS].totalMs==10);
 CHECK(round.units[AIPerf::Round::UnitKey(1,std::make_pair(2,4))].unchanged==1);
 CHECK(round.units[AIPerf::Round::UnitKey(1,std::make_pair(2,4))].work.nodesCosted==12);
 int plotKey=0;
 {
  AIPerf::SafetyTrace trace;
  AIPerf::safetyQuery(&plotKey,0);AIPerf::safetyQuery(&plotKey,0);
  AIPerf::safetyQuery(&plotKey,1);
 }
 CHECK(AIPerf::state().activeSafety==NULL);
 {
  AIPerf::SafetyTrace trace;AIPerf::safetyQuery(&plotKey,0);
 }
 CHECK(round.counters[AIPerf::SAFETY_PATH_REQUESTS]==4);
 CHECK(round.counters[AIPerf::SAFETY_PATH_DUPLICATES]==1);
 CvSelectionGroup group;
 CvReachablePlotSet* a=CvReachablePlotSet::findCachedPlotSet(&group,MOVE_THROUGH_ENEMY,3);
 CHECK(a->m_iOutsideOwnedRange==3);
 CHECK(CvReachablePlotSet::findCachedPlotSet(&group,MOVE_THROUGH_ENEMY,3)==a);
 CvReachablePlotSet* b=CvReachablePlotSet::findCachedPlotSet(&group,MOVE_THROUGH_ENEMY,5);
 CHECK(a!=b);CHECK(b->m_iOutsideOwnedRange==5);
 CHECK(CvReachablePlotSet::findCachedPlotSet(&group,MOVE_THROUGH_ENEMY,3)==a);
 CHECK(round.counters[AIPerf::REACHABLE_HITS]==2);
 CHECK(round.counters[AIPerf::REACHABLE_MISSES]==2);
 CvReachablePlotSet::ClearCache();
 CHECK(CachedPlotSets->cacheEntries[0].plotSet==NULL);
 AIPerf::flush(10);
 CHECK(AIPerf::state().rounds.empty());CHECK(dll.lines.size()>=2+AIPerf::NUM_SCOPES+AIPerf::NUM_COUNTERS);
 CHECK(dll.lines[0].find("measuredRootMs=130.000")!=std::string::npos);
 bool unitRow=false,actorRow=false;
 for(size_t i=0;i<dll.lines.size();++i){if(dll.lines[i].find("AI_PERF_UNIT turn=")!=std::string::npos)unitRow=true;if(dll.lines[i].find("AI_PERF_ACTOR_SCOPE turn=")!=std::string::npos)actorRow=true;}
 CHECK(unitRow&&actorRow);
 AIPerf::count(AIPerf::PATH_REQUESTS,1);AIPerf::reset();
 CHECK(AIPerf::state().rounds.empty());
 dll.lines.clear();
 GC.game.turn=853;
 {
  AI_PERF_MISSION_SCOPE(MISSION_START,3,51,4,60);
  fakeTick+=99;
 }
 {
  AI_PERF_MISSION_SCOPE(MISSION_CONTINUE,4,52,5,61);
  fakeTick+=50;
  { AI_PERF_SCOPE(PATH); fakeTick+=40; }
  fakeTick+=30;
 }
 CHECK(dll.lines.size()==1);
 CHECK(dll.lines[0].find("AI_PERF_SLOW_MISSION turn=853 map=")==0);
 CHECK(dll.lines[0].find("player=4 group=52 mission=5 units=61 phase=continue totalMs=120.000 selfMs=80.000")!=std::string::npos);
 AIPerf::flush(853);
 CHECK(AIPerf::state().rounds.empty());
 GC.game.ready=false;AIPerf::count(AIPerf::PATH_REQUESTS,1);
 {AIPerf::Timer timer(AIPerf::PATH);}
 CHECK(AIPerf::state().rounds.empty());
 puts("PASS: nested timing, guards, per-map decisions, flush/reset, reachable border key");
 return 0;
}
'''
(out / 'timing.cpp').write_text(fixture)
(out / 'disabled.cpp').write_text(r'''
#include "AIPerf.h"
int main() {
 int sideEffects=0;
 AI_PERF_SCOPE(UNDEFINED_SCOPE);
 AI_PERF_MISSION_SCOPE(UNDEFINED_SCOPE,++sideEffects,++sideEffects,++sideEffects,++sideEffects);
 AI_PERF_UNIT_SCOPE(++sideEffects);
 AI_PERF_SAFETY_TRACE();
 AI_PERF_SAFETY_QUERY(++sideEffects,++sideEffects);
 AI_PERF_SAFETY_PREDICT(++sideEffects);
 AI_PERF_COUNT(UNDEFINED_COUNTER,++sideEffects);
 AI_PERF_UNIT_DECISION(++sideEffects,++sideEffects);
 AI_PERF_CONTEXT(++sideEffects,++sideEffects);
 AI_PERF_UNIT_STATE(++sideEffects,++sideEffects,++sideEffects,++sideEffects,++sideEffects,++sideEffects);
 AI_PERF_FLUSH(++sideEffects);AI_PERF_RESET();
 return sideEffects;
}
''')
toolkit = args.deps / 'Microsoft Visual C++ Toolkit 2003'
environment = dict(os.environ)
environment['PATH'] = str(toolkit / 'bin') + os.pathsep + environment['PATH']
for name in ('timing','disabled'):
    command = [str(toolkit / 'bin/cl.exe'), '/nologo','/O2','/MD','/EHsc',
               '/I'+str(toolkit / 'include'),'/Fe'+str(out / (name+'.exe')),
               '/Fo'+str(out / (name+'.obj')),str(out / (name+'.cpp')),
               '/link','/LIBPATH:'+str(toolkit / 'lib')]
    subprocess.run(command,cwd=out,env=environment,check=True)
    subprocess.run([str(out / (name+'.exe'))],cwd=out,env=environment,check=True)
print('PASS: normal builds compile instrumentation out, without evaluating arguments')
