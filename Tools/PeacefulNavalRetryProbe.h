#pragma once
// Diagnostic export only: the production patrol policy has no switch or trace.
#include <cstdio>
#include <cstdlib>
namespace PeacefulNavalRetry {
inline int mode() { static const int v=getenv("C2C_NAVAL_PEACE_MODE")?atoi(getenv("C2C_NAVAL_PEACE_MODE")):0;return v; }
struct State {
 int turn;unsigned long fallback,eligible,skipped,port,sea,retreat,atCityReturn;FILE* totals;FILE* calls;
 State():turn(-1),totals(NULL),calls(NULL){clear();}
 void clear(){fallback=eligible=skipped=port=sea=retreat=atCityReturn=0;}
 void open(){
  const char* dir=getenv("C2C_AI_BENCH_OUTPUT");if(!dir||totals)return;
  char path[4096];_snprintf(path,sizeof(path),"%s/PeacefulNavalRetry.log",dir);path[4095]=0;totals=fopen(path,"w");
  _snprintf(path,sizeof(path),"%s/PeacefulNavalRetryCalls.log",dir);path[4095]=0;calls=fopen(path,"w");if(calls)setvbuf(calls,NULL,_IOFBF,65536);
 }
 void flush(){
  if(totals&&turn>=0){fprintf(totals,"NAVAL_PEACE turn=%d mode=%d fallback=%lu eligible=%lu skipped=%lu port=%lu sea=%lu retreat=%lu atCityReturn=%lu\n",turn,mode(),fallback,eligible,skipped,port,sea,retreat,atCityReturn);fflush(totals);}
  if(calls)fflush(calls);
 }
 void round(int t){if(turn!=t){flush();clear();turn=t;open();}}
};
inline State& state(){static State s;return s;}
inline void round(){state().round(GC.getGame().getGameTurn());}
inline bool skip(const CvUnitAI* unit,UnitAITypes role,bool eligible){
 const bool result=mode()!=0&&eligible;
 if(unit->getDomainType()!=DOMAIN_SEA||(role!=UNITAI_ATTACK_SEA&&role!=UNITAI_RESERVE_SEA))return result;
 round();State& s=state();++s.fallback;if(eligible)++s.eligible;if(result)++s.skipped;
 const bool port=unit->plot()->getPlotCity()!=NULL;if(result){if(port)++s.port;else ++s.sea;}
 if(s.calls)fprintf(s.calls,"PATROL turn=%d owner=%d unit=%d role=%d x=%d y=%d eligible=%d skip=%d city=%d map=%lu soren=%lu\n",s.turn,unit->getOwner(),unit->getID(),role,unit->plot()->getX(),unit->plot()->getY(),eligible,result,port,GC.getGame().getMapRand().getSeed(),GC.getGame().getSorenRand().getSeed());
 return result;
}
inline void returned(const CvUnitAI* unit,UnitAITypes role){
 round();State& s=state();++s.retreat;const CvPlot* p=unit->plot();const bool atCity=p->getPlotCity()!=NULL;if(atCity)++s.atCityReturn;
 if(s.calls)fprintf(s.calls,"RETREAT turn=%d owner=%d unit=%d role=%d x=%d y=%d city=%d\n",s.turn,unit->getOwner(),unit->getID(),role,p->getX(),p->getY(),atCity);
}
}
