"""Execute current AI_group path admission and scoring against the original selector."""
from NativeRegression import ROOT, function, compile_and_run
import subprocess

source = 'Sources/CvUnitAI.cpp'
signature = 'bool CvUnitAI::AI_group('
def original(commit):
    text = subprocess.check_output(['git', 'show', commit + ':' + source], cwd=ROOT).decode('latin1')
    return function(text, signature)

previous = original('f4621fdc2^')
assert previous.replace('&iPathTurns))', '&iPathTurns, params.iMaxPath))', 1) == original('f4621fdc2')
before = function(previous, 'if (generatePath(unit->plot(),')
current = function((ROOT/source).read_text(encoding='latin1'), signature)
limit = current[current.index('const int maxPath ='):current.index('const int searchRange =')]
score = function(current, 'if (iPathTurns <= maxPath)')
after = current[current.index('const CvPlot* target = unit->plot();'):current.index(score)] + score

code = r'''
#include <vector>
#include <map>
#include <cassert>
#include <cstdio>
#include <climits>
enum{MAX_INT=INT_MAX,MOVE_OUR_TERRITORY=1,NO_MISSIONAI=-1,
     UNITAI_GENERAL,UNITAI_CITY_DEFENSE,UNITAI_ESCORT_SEA,OTHER_ROLE};
typedef int UnitAITypes;
struct Params {int iMaxPath;};
struct CvSelectionGroup {
 int n,cargo,mission;
 int getCargo()const{return cargo;}int getNumUnits()const{return n;}
 int AI_getMissionAIType()const{return mission;}
};
struct CvPlot {int turns;bool reachable;};
struct CvUnit {
 CvSelectionGroup group;CvPlot* target;
 CvSelectionGroup* getGroup(){return &group;}CvPlot* plot(){return target;}
};
struct Selector {
 int queries,role,expectedLimit,expectedFlags;
 bool human;
 CvSelectionGroup ownGroup;
 bool isHuman()const{return human;}int AI_getUnitAIType()const{return role;}
 CvSelectionGroup* getGroup(){return &ownGroup;}
 bool generatePath(const CvPlot* plot,int flags,bool reuse,int* turns,int limit=MAX_INT){
  assert(flags==expectedFlags&&reuse&&limit==expectedLimit);++queries;
  *turns=plot->turns;return plot->reachable&&(limit<0||plot->turns<=limit);
 }
 CvUnit* before(std::vector<CvUnit>& units,const Params& params,bool bCanDefend){
  int iBestValue=MAX_INT;CvUnit* pBestUnit=NULL;
  for(size_t i=0;i<units.size();++i){
   CvUnit* unit=&units[i];CvSelectionGroup* group=unit->getGroup();int iPathTurns;
   BEFORE_SCORE
  }
  return pBestUnit;
 }
 CvUnit* after(std::vector<CvUnit>& units,const Params& params,bool bCanDefend){
  int iBestValue=MAX_INT;CvUnit* pBestUnit=NULL;const UnitAITypes role=AI_getUnitAIType();
  ACTUAL_LIMIT
  std::map<const CvPlot*,int> pathTurns;
  for(size_t i=0;i<units.size();++i){
   CvUnit* unit=&units[i];CvSelectionGroup* group=unit->getGroup();
   AFTER_SCORE
  }
  return pBestUnit;
 }
};
unsigned seed=923;int rnd(int n){seed=seed*1664525+1013904223;return(seed>>1)%n;}
int main(){
 Selector x,y;long previousCalls=0,currentCalls=0;
 for(int trial=0;trial<50000;++trial){
  std::vector<CvPlot> plots(1+rnd(30));
  for(size_t i=0;i<plots.size();++i){plots[i].turns=rnd(150);plots[i].reachable=rnd(4)!=0;}
  std::vector<CvUnit> units(1+rnd(60));
  for(size_t i=0;i<units.size();++i){
   units[i].group.n=1+rnd(180);units[i].group.cargo=rnd(20);units[i].target=&plots[rnd(plots.size())];
  }
  Params request={trial%13==0?MAX_INT:rnd(13)-1};
  bool defend=rnd(2)!=0;y.human=rnd(2)!=0;y.role=rnd(4);
  y.ownGroup.mission=rnd(2)?NO_MISSIONAI:0;
  Params effective={request.iMaxPath==MAX_INT&&!y.human&&y.role!=OTHER_ROLE
                     &&y.ownGroup.mission==NO_MISSIONAI?6:request.iMaxPath};
  x.queries=y.queries=0;x.expectedFlags=y.expectedFlags=defend?0:MOVE_OUR_TERRITORY;
  x.expectedLimit=MAX_INT;y.expectedLimit=effective.iMaxPath;
  assert(x.before(units,effective,defend)==y.after(units,request,defend));
  assert(x.queries==(int)units.size()&&y.queries<=x.queries);
  previousCalls+=x.queries;currentCalls+=y.queries;
 }
 assert(currentCalls<previousCalls);
 printf("PASS 50000 actual grouping path/score selections: same goals/ties; finite and role-dependent limits, flags and co-located targets; queries %ld -> %ld\n",previousCalls,currentCalls);
}
'''
code = code.replace('BEFORE_SCORE', before).replace('ACTUAL_LIMIT', limit).replace('AFTER_SCORE', after)
compile_and_run(code, 'group_path_turn_limit')
