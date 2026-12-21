"""Actual mission reservation cache: count/volume query order must not lose data."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
BASE='22c9108d0'
BEFORE='626ed9dd4'
old=subprocess.check_output(['git','show',BASE+':Sources/CvPlayerAI.cpp'],cwd=ROOT).decode('latin1')
before=subprocess.check_output(['git','show',BEFORE+':Sources/CvPlayerAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvPlayerAI.cpp').read_text(encoding='latin1')
oldh=subprocess.check_output(['git','show',BASE+':Sources/CvPlayerAI.h'],cwd=ROOT).decode('latin1')
beforeh=subprocess.check_output(['git','show',BEFORE+':Sources/CvPlayerAI.h'],cwd=ROOT).decode('latin1')
newh=(ROOT/'Sources/CvPlayerAI.h').read_text(encoding='latin1')
signatures=['int CvPlayerAI::AI_plotTargetMissionAIsInternal(', 'int CvPlayerAI::AI_plotTargetMissionAIsInternalinCargoVolume(', 'int CvPlayerAI::AI_plotTargetMissionAIs(', 'int CvPlayerAI::AI_plotTargetMissionAIsinCargoVolume(', 'void CvPlayerAI::AI_noteMissionAITargetCountChange(']
for sig in [signatures[0],signatures[1]]:
 assert function(old,sig).replace('if (iDistance <= iRange)','if (iRange == 0 ? pMissionPlot == pPlot : iDistance <= iRange)',1)==function(new,sig)
def implementation(s,h,ns):
 info=function(h,'struct MissionTargetInfo')+';'
 methods='\n'.join(function(s,sig)for sig in signatures)
 if ns!='Old':methods=function(s,'const CvPlayerAI::PlotMissionTargetMap& CvPlayerAI::getMissionTargetMap(')+'\n'+methods
 note=methods[methods.index(signatures[4]):].split('\n',1)[0].replace('CvPlayerAI::','',1)
 return 'namespace '+ns+' {\n'+info+r'''
struct CvPlayerAI{
 typedef stdext::hash_map<const CvPlot*,MissionTargetInfo> PlotMissionTargetMap;
 typedef stdext::hash_map<MissionAITypes,PlotMissionTargetMap> MissionPlotTargetMap;
 mutable MissionPlotTargetMap m_missionTargetCache;std::vector<const CvSelectionGroup*> gs;
 const std::vector<const CvSelectionGroup*>&groups()const{return gs;}
 const PlotMissionTargetMap&getMissionTargetMap(int)const;
 int AI_plotTargetMissionAIsInternal(const CvPlot*,int,int,int*)const;
 int AI_plotTargetMissionAIsInternalinCargoVolume(const CvPlot*,int,int,int*)const;
 int AI_plotTargetMissionAIs(const CvPlot*,int,const CvSelectionGroup*,int,int*)const;
 int AI_plotTargetMissionAIsinCargoVolume(const CvPlot*,int,const CvSelectionGroup*,int,int*)const;
 NOTE_DECLARATION;
};
'''.replace('NOTE_DECLARATION',note)+methods+'\n}\n'
fixture=r'''
#include <hash_map>
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <climits>
#include <ctime>
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define FASSERT_NOT_NEGATIVE(x) assert((x)>=0)
#define foreach_(decl,vec) for(size_t idx=0;idx<(vec).size();++idx)for(bool once=true;once;)for(decl=(vec)[idx];once;once=false)
typedef int MissionAITypes;const int NO_MISSIONAI=-1;
int distanceCalls=0;
int stepDistance(int x,int y,int a,int b){++distanceCalls;return std::max(abs(x-a),abs(y-b));}
struct CvPlot{int x,y;int getX()const{return x;}int getY()const{return y;}};
struct CvSelectionGroup{int mission,n,volume,x,y;const CvPlot*target;
 int AI_getMissionAIType()const{return mission;}const CvPlot*AI_getMissionAIPlot()const{return target;}
 int getNumUnits()const{return n;}int getNumUnitCargoVolumeTotal()const{return volume;}
 int getX()const{return x;}int getY()const{return y;}};
IMPL
unsigned seed=231;unsigned next(){seed=seed*1664525+1013904223;return seed>>8;}
int main(){CvPlot plots[40];for(int i=0;i<40;++i){plots[i].x=i%8;plots[i].y=i/8;}int cases=0,oldFailures=0;
 for(int order=0;order<2;++order){CvSelectionGroup group={2,4,17,0,0,&plots[13]};Old::CvPlayerAI a;New::CvPlayerAI b;a.gs.push_back(&group);b.gs=a.gs;
  int ac,av,bc,bv,nearest;
  if(order==0){ac=a.AI_plotTargetMissionAIs(group.target,2,NULL,0,NULL);av=a.AI_plotTargetMissionAIsinCargoVolume(group.target,2,NULL,0,NULL);bc=b.AI_plotTargetMissionAIs(group.target,2,NULL,0,NULL);bv=b.AI_plotTargetMissionAIsinCargoVolume(group.target,2,NULL,0,NULL);}
  else {av=a.AI_plotTargetMissionAIsinCargoVolume(group.target,2,NULL,0,NULL);ac=a.AI_plotTargetMissionAIs(group.target,2,NULL,0,NULL);bv=b.AI_plotTargetMissionAIsinCargoVolume(group.target,2,NULL,0,NULL);bc=b.AI_plotTargetMissionAIs(group.target,2,NULL,0,NULL);}
  assert(ac!=4||av!=17);assert(bc==4&&bv==17);++oldFailures;
  b.AI_plotTargetMissionAIsinCargoVolume(group.target,2,NULL,0,&nearest);assert(nearest==5);
 }
 // A skipped group's neighbouring destination is inside the radius too.
 {CvSelectionGroup g={2,4,17,0,0,&plots[1]};Old::CvPlayerAI a;New::CvPlayerAI b;a.gs.push_back(&g);b.gs=a.gs;
  assert(a.AI_plotTargetMissionAIs(&plots[0],2,&g,1,NULL)==4);
  assert(b.AI_plotTargetMissionAIs(&plots[0],2,&g,1,NULL)==0);
  assert(b.AI_plotTargetMissionAIsinCargoVolume(&plots[0],2,&g,1,NULL)==0);
  assert(b.AI_plotTargetMissionAIs(g.target,2,&g,-1,NULL)==0);
  CvPlot otherMap=plots[1];assert(b.AI_plotTargetMissionAIs(&otherMap,2,&g,0,NULL)==0);
  int closest;assert(b.AI_plotTargetMissionAIs(&otherMap,2,NULL,0,&closest)==0&&closest==MAX_INT);
 }
 // The nearest group can move or disappear while its destination is unchanged.
 {CvSelectionGroup g={2,4,17,0,0,&plots[13]};Old::CvPlayerAI a;New::CvPlayerAI b;a.gs.push_back(&g);b.gs=a.gs;
  int closest;a.AI_plotTargetMissionAIs(g.target,2,NULL,0,&closest);b.AI_plotTargetMissionAIs(g.target,2,NULL,0,&closest);assert(closest==5);
  g.x=g.target->x;g.y=g.target->y;
  a.AI_plotTargetMissionAIs(g.target,2,NULL,0,&closest);assert(closest!=0);
  assert(b.AI_plotTargetMissionAIs(g.target,2,NULL,0,&closest)==4&&closest==0);
  assert(b.AI_plotTargetMissionAIsinCargoVolume(g.target,2,&g,0,&closest)==0&&closest==0);
  b.gs.clear();b.AI_noteMissionAITargetCountChange(2,g.target,-4,-17);
  assert(b.AI_plotTargetMissionAIs(g.target,2,NULL,0,&closest)==0&&closest==MAX_INT);
 }
 for(int world=0;world<1600;++world){New::CvPlayerAI player;Before::CvPlayerAI before;std::vector<CvSelectionGroup>groups(1+next()%70);
  for(size_t i=0;i<groups.size();++i){CvSelectionGroup&g=groups[i];g.mission=int(next()%6)-1;g.n=1+next()%25;g.volume=1+next()%101;g.x=next()%8;g.y=next()%5;g.target=next()%8?&plots[next()%40]:NULL;player.gs.push_back(&g);}
  before.gs=player.gs;
  for(int q=0;q<60;++q){int mission=int(next()%6)-1,range=q%4==0?int(next()%4):0;const CvPlot*p=&plots[next()%40];bool volume=next()%2!=0;const CvSelectionGroup*skip=next()%3?NULL:&groups[next()%groups.size()];
   int expected=0,closest=MAX_INT;for(size_t i=0;i<groups.size();++i){const CvSelectionGroup&g=groups[i];if((mission==-1||g.mission==mission)&&g.target&&stepDistance(p->x,p->y,g.target->x,g.target->y)<=range){expected+=volume?g.volume:g.n;closest=std::min(closest,stepDistance(g.x,g.y,g.target->x,g.target->y));}}
   if(skip&&(mission==-1||skip->mission==mission)&&skip->target&&(range==0?skip->target==p:range>0&&stepDistance(p->x,p->y,skip->target->x,skip->target->y)<=range))expected-=volume?skip->volume:skip->n;
   int actualClosest=-1;int*nearest=q%2?NULL:&actualClosest;
   int actual=volume?player.AI_plotTargetMissionAIsinCargoVolume(p,mission,skip,range,nearest):player.AI_plotTargetMissionAIs(p,mission,skip,range,nearest);assert(actual==expected);if(nearest)assert(actualClosest==closest);
   int beforeClosest=-1;int* beforeNearest=nearest?&beforeClosest:NULL;
   int previous=volume?before.AI_plotTargetMissionAIsinCargoVolume(p,mission,skip,range,beforeNearest):before.AI_plotTargetMissionAIs(p,mission,skip,range,beforeNearest);
   assert(actual==previous&&actualClosest==beforeClosest);++cases;
  }
  // Incremental changes maintain BOTH aggregate quantities after either query.
  const CvSelectionGroup&g=groups[0];if(g.target&&g.mission>=0){player.m_missionTargetCache.clear();player.AI_plotTargetMissionAIs(g.target,g.mission,NULL,0,NULL);int n=player.AI_plotTargetMissionAIs(g.target,g.mission,NULL,0,NULL),v=player.AI_plotTargetMissionAIsinCargoVolume(g.target,g.mission,NULL,0,NULL);
   player.AI_noteMissionAITargetCountChange(g.mission,g.target,3,9);assert(player.AI_plotTargetMissionAIs(g.target,g.mission,NULL,0,NULL)==n+3);assert(player.AI_plotTargetMissionAIsinCargoVolume(g.target,g.mission,NULL,0,NULL)==v+9);
  }
 }
 // Retargeting, departures and additions must update radius aggregates too.
 {New::CvPlayerAI p;CvSelectionGroup g={2,4,17,0,0,&plots[1]};p.gs.push_back(&g);
  assert(p.AI_plotTargetMissionAIs(&plots[0],2,NULL,2,NULL)==4);
  p.AI_noteMissionAITargetCountChange(2,g.target,-g.n,-g.volume);
  g.target=&plots[31];p.AI_noteMissionAITargetCountChange(2,g.target,g.n,g.volume);
  assert(p.AI_plotTargetMissionAIs(&plots[0],2,NULL,2,NULL)==0);
  assert(p.AI_plotTargetMissionAIsinCargoVolume(&plots[31],2,NULL,1,NULL)==17);
  int nearest;g.x=7;g.y=3;
  assert(p.AI_plotTargetMissionAIs(&plots[30],2,NULL,1,&nearest)==4&&nearest==0);
  // Nearest queries use the direct scan even with a warm aggregate cache.
  p.gs.clear();p.AI_noteMissionAITargetCountChange(2,g.target,-g.n,-g.volume);
  assert(p.AI_plotTargetMissionAIsinCargoVolume(&plots[31],2,NULL,3,NULL)==0);
 }
 // Exact-plot aggregate build and update have no use for group distance.
 {CvSelectionGroup group={2,4,17,0,0,&plots[13]};Before::CvPlayerAI a;New::CvPlayerAI b;
  a.gs.push_back(&group);b.gs=a.gs;distanceCalls=0;
  assert(a.AI_plotTargetMissionAIs(group.target,2,NULL,0,NULL)==4);
  a.AI_noteMissionAITargetCountChange(2,group.target,3,&plots[0],9);
  assert(a.AI_plotTargetMissionAIsinCargoVolume(group.target,2,NULL,0,NULL)==26);
  assert(distanceCalls==2);distanceCalls=0;
  assert(b.AI_plotTargetMissionAIs(group.target,2,NULL,0,NULL)==4);
  b.AI_noteMissionAITargetCountChange(2,group.target,3,9);
  assert(b.AI_plotTargetMissionAIsinCargoVolume(group.target,2,NULL,0,NULL)==26);
  assert(distanceCalls==0);
  assert(sizeof(Before::MissionTargetInfo)-sizeof(New::MissionTargetInfo)==sizeof(int));
  printf("Exact aggregate build/update: 2 -> 0 distance calls; %u -> %u bytes per target payload\n",
         unsigned(sizeof(Before::MissionTargetInfo)),unsigned(sizeof(New::MissionTargetInfo)));
 }
 // Isolated repeated-query cost; same existing map, no per-city/unit fields.
 {New::CvPlayerAI p;std::vector<CvSelectionGroup>gs(4000);for(int i=0;i<4000;++i){CvSelectionGroup&g=gs[i];g.mission=2;g.n=1;g.volume=100;g.x=g.y=0;g.target=&plots[i%40];p.gs.push_back(&g);}
  volatile int sum=0;clock_t a=clock();for(int q=0;q<16000;++q)sum+=p.AI_plotTargetMissionAIsInternal(&plots[q%40],2,2,NULL);clock_t b=clock();
  for(int q=0;q<16000;++q)sum+=p.AI_plotTargetMissionAIs(&plots[q%40],2,NULL,2,NULL);clock_t c=clock();
  printf("Radius fixture 4000 groups/40 targets/16000 queries: direct %.3f s, cached %.3f s; player struct %u bytes; checksum %d\n",double(b-a)/CLOCKS_PER_SEC,double(c-b)/CLOCKS_PER_SEC,unsigned(sizeof(p)),int(sum));
 }
 printf("PASS %d actual mixed count/volume queries and incremental changes; %d reproduced legacy query-order failures; nearest initial distance correct; no new cache fields\n",cases,oldFailures);
}
'''.replace('IMPL',implementation(old,oldh,'Old')+implementation(before,beforeh,'Before')+implementation(new,newh,'New'))
compile_and_run(fixture,'mission_target_cache')
