#pragma once
// Disposable benchmark overlay only. Never included by a production DLL.
#include "CvGameCoreDLL.h"
#include "CvGameAI.h"
namespace PortTiming {
enum Kind { GAME, PLAYER, UNITS, MOVES, PATH, HEURISTIC, COUNT };
struct Stat {
 unsigned __int64 calls, samples; __int64 ticks;
 Stat():calls(0),samples(0),ticks(0){}
};
struct Round {
 int turn; bool flushed; __int64 rootTicks; Stat stats[COUNT];
 Round():turn(-1),flushed(false),rootTicks(0){}
};
struct State {
 int depth; __int64 frequency; Round rounds[8];
 State():depth(0){LARGE_INTEGER f;QueryPerformanceFrequency(&f);frequency=f.QuadPart;}
 void flushCompleted(int turn){
  const char* dir=getenv("C2C_AI_BENCH_OUTPUT");if(!dir)return;
  for(int n=0;n<8;++n){
   Round& r=rounds[n];if(r.turn<0 || r.turn>=turn || r.flushed)continue;
   char path[MAX_PATH];_snprintf(path,MAX_PATH,"%s/PathPortTiming.log",dir);path[MAX_PATH-1]=0;
   FILE* file=fopen(path,"a");if(!file)return;
   fprintf(file,"TURN turn=%d rootMs=%.6f\n",r.turn,1000.0*r.rootTicks/frequency);
   const char* names[]={"GAME","PLAYER","UNITS","MOVES","PATH","HEURISTIC"};
   for(int i=0;i<COUNT;++i)fprintf(file,"SCOPE turn=%d scope=%s calls=%I64u samples=%I64u totalMs=%.6f\n",r.turn,names[i],r.stats[i].calls,r.stats[i].samples,1000.0*r.stats[i].ticks/frequency);
   fclose(file);r.flushed=true;
  }
 }
};
inline State& state(){static State s;return s;}
class Timer {
 State* s;Round* r;Kind kind;__int64 begin;bool root,run,outer;
 public:Timer(Kind k):s(0),r(0),kind(k),root(k<=MOVES),run(false),outer(false){
  if(!GC.getGame().isFinalInitialized())return;
  const int turn=GC.getGame().getGameTurn();if(turn<0)return;
  s=&state();if(root && !s->depth)s->flushCompleted(turn);
  r=&s->rounds[turn&7];if(r->turn!=turn){*r=Round();r->turn=turn;}
  Stat& st=r->stats[k];++st.calls;
  run=k!=HEURISTIC || (st.calls&255)==1;
  if(root)outer=s->depth++==0;
  if(run){++st.samples;LARGE_INTEGER c;QueryPerformanceCounter(&c);begin=c.QuadPart;}
 }
 ~Timer(){
  if(!s)return;if(root)--s->depth;if(!run)return;
  LARGE_INTEGER c;QueryPerformanceCounter(&c);const __int64 delta=c.QuadPart-begin;
  r->stats[kind].ticks+=delta;if(outer)r->rootTicks+=delta;
 }
};
}

// Round slots retain parent timers when doTurn advances the game turn.
