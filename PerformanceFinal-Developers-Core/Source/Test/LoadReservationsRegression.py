"""Compare per-evaluation reservations with the actual legacy mission query."""
from NativeRegression import ROOT, function, compile_and_run

header=(ROOT/'Sources/LoadTransportCandidate.h').read_text()
helper=header[:header.index('// canLoadOntoUnit')].replace('#pragma once','')
old=function((ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1'),
 'int CvPlayerAI::AI_unitTargetMissionAIs(const CvUnit* pUnit, MissionAITypes* aeMissionAI, int iMissionAICount, const CvSelectionGroup* pSkipSelectionGroup, int iMaxPathTurns, bool bCargo)')
fixture=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <climits>
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define AI_PERF_SCOPE(x)
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
typedef int MissionAITypes;enum{NO_MISSIONAI=-1};
struct CvPlot{};
struct CvUnit{int id;const CvPlot* plot()const{return NULL;}};
static long visits=0;
struct CvSelectionGroup{CvUnit* target;int mission,number,volume;
 const CvUnit* AI_getMissionAIUnit()const{++visits;return target;}int AI_getMissionAIType()const{return mission;}
 int getNumUnits()const{return number;}int getNumUnitCargoVolumeTotal()const{return volume;}
 const CvPlot* plot()const{return NULL;}bool canAllMove()const{return true;}
 bool generatePath(const CvPlot*,const CvPlot*,int,bool,int*){assert(false);return false;}
};
struct CvPlayer{std::vector<CvSelectionGroup*> list;const std::vector<CvSelectionGroup*>& groups()const{return list;}};
struct CvPlayerAI:CvPlayer{int AI_unitTargetMissionAIs(const CvUnit*,MissionAITypes*,int,const CvSelectionGroup*,int,bool)const;};
'''+helper+old+r'''
static unsigned seed=91;int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
int main(){long comparisons=0,oldVisits=0,newVisits=0;
 for(int trial=0;trial<2400;++trial){
  CvPlayerAI player;CvUnit targets[32];CvSelectionGroup groups[48];
  for(int i=0;i<32;++i)targets[i].id=i;
  for(int i=0;i<48;++i){groups[i].target=rnd(7)?&targets[rnd(32)]:NULL;groups[i].mission=rnd(8)-1;groups[i].number=rnd(20);groups[i].volume=rnd(500);player.list.push_back(&groups[i]);}
  MissionAITypes missions[6];int count=trial%7;for(int i=0;i<count;++i)missions[i]=rnd(8)-1;
  const CvSelectionGroup* skip=trial%3?&groups[rnd(48)]:NULL;
  for(int volume=0;volume<2;++volume){int expected[32];
   visits=0;for(int i=0;i<32;++i)expected[i]=player.AI_unitTargetMissionAIs(&targets[i],missions,count,skip,-1,volume!=0);oldVisits+=visits;
   visits=0;LoadReservationCounts counts(player,skip,missions,count,volume!=0);
   assert(visits==0); // Do not build when every transport is rejected earlier.
   for(int i=0;i<32;++i){assert(counts.reservedSpace(&targets[i])==expected[i]);++comparisons;}
   for(int i=31;i>=0;--i){assert(counts.reservedSpace(&targets[i])==expected[i]);++comparisons;}
   assert(visits<=48);newVisits+=visits;
  }
  // A later evaluation observes a changed mission; no answer survives it.
  groups[0].mission=missions[0]=3;groups[0].target=&targets[0];groups[0].number=8;
  LoadReservationCounts fresh(player,NULL,missions,1,false);
  assert(fresh.reservedSpace(&targets[0])==player.AI_unitTargetMissionAIs(&targets[0],missions,1,NULL,-1,false));
 }
 printf("PASS %ld reservation comparisons with actual AI_unitTargetMissionAIs; wildcards, duplicates, volumes, skipped/empty groups, fresh evaluations\n",comparisons);
 printf("Group target inspections: %ld -> %ld; zero persistent state\n",oldVisits,newVisits);
}
'''
if __name__=='__main__':compile_and_run(fixture,'load_reservations')
