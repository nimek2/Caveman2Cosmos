#pragma once
// Diagnostic export only. Never included by the production DLL.
#ifndef CITY_GUARD_RETRY_FIXTURE
#include "CvUnitAI.h"
#include "CvCity.h"
#include "CvPlot.h"
#include "CvPlayerAI.h"
#include "CvSelectionGroupAI.h"
#include "CvGameAI.h"
#include "CvRandom.h"
#endif
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <float.h>

namespace CityGuardRetry {
inline int mode() { static const int value = getenv("C2C_GUARD_RETRY_MODE") ? atoi(getenv("C2C_GUARD_RETRY_MODE")) : 0; return value; }
inline __int64 clock() { LARGE_INTEGER t; QueryPerformanceCounter(&t); return t.QuadPart; }
inline __int64 cpu() {
 FILETIME created, exited, kernel, user;
 if (!GetThreadTimes(GetCurrentThread(), &created, &exited, &kernel, &user)) return 0;
 return ((__int64)kernel.dwHighDateTime << 32) + kernel.dwLowDateTime + ((__int64)user.dwHighDateTime << 32) + user.dwLowDateTime;
}
inline void mix(unsigned long& h, int v) { h ^= (unsigned long)v; h *= 16777619UL; }
inline int index(const CvPlot* p) { return p ? (p->getX() + 65536 * p->getY()) : -1; }
struct Call;
struct State {
 int turn; unsigned long calls, updates, positions, plots, candidates, paths, successes, safety, selected;
 unsigned long inputHash, updateHash, decisionHash, rngChanged, cpuSamples;
 __int64 guardTicks, positionTicks, pathTicks, cpuTicks, sampledWallTicks;
 __int64 frequency; FILE* trace; FILE* totals; Call* active;
 State():turn(-1),trace(NULL),totals(NULL),active(NULL) { LARGE_INTEGER f;QueryPerformanceFrequency(&f);frequency=f.QuadPart;clear(); }
 void clear() { calls=updates=positions=plots=candidates=paths=successes=safety=selected=rngChanged=cpuSamples=0;inputHash=updateHash=decisionHash=2166136261UL;guardTicks=positionTicks=pathTicks=cpuTicks=sampledWallTicks=0; }
 void open() {
  const char* dir=getenv("C2C_AI_BENCH_OUTPUT");if(!dir||trace)return;
  char p[4096];_snprintf(p,sizeof(p),"%s/CityGuardRetryCalls.log",dir);p[4095]=0;trace=fopen(p,"w");
  if(trace)setvbuf(trace,NULL,_IOFBF,65536);
  _snprintf(p,sizeof(p),"%s/CityGuardRetry.log",dir);p[4095]=0;totals=fopen(p,"w");
 }
 void flush() {
  if(totals && turn>=0) {
   const unsigned int fp=_controlfp(0,0);
   fprintf(totals,"GUARD_RETRY turn=%d mode=%d calls=%lu updates=%lu positions=%lu plots=%lu candidates=%lu paths=%lu successes=%lu safety=%lu selected=%lu rngChanged=%lu inputHash=%08lx updateHash=%08lx decisionHash=%08lx guardMs=%.6f positionMs=%.6f pathMs=%.6f cpuSamples=%lu sampledCpuMs=%.6f sampledWallMs=%.6f\n",turn,mode(),calls,updates,positions,plots,candidates,paths,successes,safety,selected,rngChanged,inputHash,updateHash,decisionHash,1000.0*guardTicks/frequency,1000.0*positionTicks/frequency,1000.0*pathTicks/frequency,cpuSamples,cpuTicks/10000.0,1000.0*sampledWallTicks/frequency);
   fflush(totals);_controlfp(fp,_MCW_PC|_MCW_RC|_MCW_EM|_MCW_IC);
  }
  if(trace)fflush(trace);
 }
 void round(int t) { if(turn!=t){flush();clear();turn=t;open();} }
};
inline State& state() { static State s;return s; }
struct Call {
 Call* parent; int owner,id,start,leave,search,maxPath,result,choice,end,score;
 unsigned long serial,pathCount,safetyCount,candidateHash,pathHash,mapSeed,sorenSeed;
 __int64 begin,cpuBegin,positionTicks,pathTicks; bool sample;
 Call(const CvUnitAI* unit,bool l,bool s,int limit):owner(unit->getOwner()),id(unit->getID()),start(index(unit->plot())),leave(l),search(s),maxPath(limit),result(-1),choice(-1),end(-1),score(0),pathCount(0),safetyCount(0),candidateHash(2166136261UL),pathHash(2166136261UL),positionTicks(0),pathTicks(0) {
  State& st=state();st.round(GC.getGame().getGameTurn());parent=st.active;st.active=this;serial=++st.calls;
  mix(st.inputHash,owner);mix(st.inputHash,id);mix(st.inputHash,start);mix(st.inputHash,l);mix(st.inputHash,s);mix(st.inputHash,limit);
  mapSeed=GC.getGame().getMapRand().getSeed();sorenSeed=GC.getGame().getSorenRand().getSeed();
  sample=(serial&63)==1;cpuBegin=sample?cpu():0;begin=clock();
 }
 ~Call() {
  const __int64 elapsed=clock()-begin;const __int64 consumed=sample?cpu()-cpuBegin:0;
  State& st=state();st.guardTicks+=elapsed;if(sample){++st.cpuSamples;st.cpuTicks+=consumed;st.sampledWallTicks+=elapsed;}
  const unsigned long mapAfter=GC.getGame().getMapRand().getSeed(),sorenAfter=GC.getGame().getSorenRand().getSeed();
  if(mapAfter!=mapSeed||sorenAfter!=sorenSeed)++st.rngChanged;
  // Re-resolve identity: do not retain/dereference a unit or group after orders.
  const CvUnit* unit=GET_PLAYER((PlayerTypes)owner).getUnit(id);
  const CvSelectionGroup* group=unit&&!unit->isDead()?unit->getGroup():NULL;
  const CLLNode<MissionData>* head=group?group->headMissionQueueNode():NULL;
  const int mission=head?(int)head->m_data.eMissionType:-1,data1=head?head->m_data.iData1:-1,data2=head?head->m_data.iData2:-1;
  mix(st.decisionHash,owner);mix(st.decisionHash,id);mix(st.decisionHash,result);mix(st.decisionHash,choice);mix(st.decisionHash,end);mix(st.decisionHash,mission);mix(st.decisionHash,data1);mix(st.decisionHash,data2);
  if(st.trace)fprintf(st.trace,"CALL turn=%d serial=%lu owner=%d unit=%d start=%d leave=%d search=%d maxPath=%d result=%d choice=%d end=%d score=%d paths=%lu safety=%lu candidateHash=%08lx pathHash=%08lx mission=%d data1=%d data2=%d mapIn=%lu mapOut=%lu sorenIn=%lu sorenOut=%lu guardTicks=%I64d positionTicks=%I64d pathTicks=%I64d frequency=%I64d\n",st.turn,serial,owner,id,start,leave,search,maxPath,result,choice,end,score,pathCount,safetyCount,candidateHash,pathHash,mission,data1,data2,mapSeed,mapAfter,sorenSeed,sorenAfter,elapsed,positionTicks,pathTicks,st.frequency);
  st.active=parent;
 }
};
struct Position {
 __int64 begin; Call* owner;
 Position():begin(clock()),owner(state().active){++state().positions;}
 ~Position(){const __int64 elapsed=clock()-begin;state().positionTicks+=elapsed;if(owner)owner->positionTicks+=elapsed;}
};
inline bool answer(bool v){if(state().active)state().active->result=v;return v;}
inline void update(int owner,int id,int plot,int role,int group,int moves){State& s=state();s.round(GC.getGame().getGameTurn());++s.updates;mix(s.updateHash,owner);mix(s.updateHash,id);mix(s.updateHash,plot);mix(s.updateHash,role);mix(s.updateHash,group);mix(s.updateHash,moves);}
inline void plot(){++state().plots;}
inline void candidate(const CvPlot* p,int value){State& s=state();++s.candidates;if(s.active){mix(s.active->candidateHash,index(p));mix(s.active->candidateHash,value);}}
inline void winner(const CvPlot* p,const CvPlot* end,int score){State& s=state();++s.selected;if(s.active){s.active->choice=index(p);s.active->end=index(end);s.active->score=score;}}
inline bool path(const CvUnitAI* unit,const CvPlot* target,int flags,bool reuse,int* turns,int limit){
 State& s=state();++s.paths;if(s.active)++s.active->pathCount;const __int64 begin=clock();
 const bool ok=unit->generatePath(target,flags,reuse,turns,limit);const __int64 elapsed=clock()-begin;s.pathTicks+=elapsed;if(s.active)s.active->pathTicks+=elapsed;if(ok)++s.successes;
 if(s.active){mix(s.active->pathHash,index(target));mix(s.active->pathHash,limit);mix(s.active->pathHash,ok);if(ok){mix(s.active->pathHash,*turns);mix(s.active->pathHash,index(unit->getPathEndTurnPlot()));}}
 return ok;
}
inline bool exposed(const CvUnitAI* unit,const CvPlot* target,int odds,bool worst){++state().safety;if(state().active)++state().active->safetyCount;return unit->exposedToDanger(target,odds,worst);}
}
