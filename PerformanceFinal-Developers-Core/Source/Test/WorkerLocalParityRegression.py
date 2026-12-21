"""Execute actual local worker candidate loops; isolate the working-city fix."""
import re
import subprocess
from NativeRegression import ROOT, function, compile_and_run

before = subprocess.check_output(['git', 'show', 'acad531a8:Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
after = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
signature = 'bool CvUnitAI::AI_improveLocalPlot('
assert function(before, 'bool CvUnitAI::AI_fortTerritory(') == function(after, 'bool CvUnitAI::AI_fortTerritory(')
resource = function(after, 'bool CvUnitAI::AI_improveBonus(')
assert 'generatePath(pLoopPlot, iBasePathFlags, true, &iPathTurns,maxWinningTurns)' in resource
assert resource.index('int maxWinningTurns=MAX_INT;') < resource.index('true, &iPathTurns,maxWinningTurns)')

def prefix(text, name, correct_city=False):
    body = function(text, signature)
    body = body[:body.index('\n\tif (pBestPlot != NULL)')]
    if correct_city:
        body = body.replace('pLoopPlot->getPlotCity()', 'pLoopPlot->getWorkingCity()')
    body = body.replace('CvUnitAI::AI_improveLocalPlot', 'CvUnitAI::'+name)
    body = body.replace('foreach_(const CvPlot * pLoopPlot, plot()->rect(iRange, iRange))',
                        'for(size_t ix=0;ix<fields.size();++ix) for(const CvPlot* pLoopPlot=&fields[ix];pLoopPlot;pLoopPlot=NULL)')
    return body+'\nresult=pBestPlot;build=eBestBuild;return result!=NULL;\n}\n'

fixture = r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#include "HEADER"
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define AI_PERF_SCOPE(x)
#define GET_PLAYER(x) player
typedef int BuildTypes;typedef int ImprovementTypes;
enum{NO_BUILD=-1,NO_IMPROVEMENT=-1,CITY_HOME_PLOT=0,PLAYEROPTION_SAFE_AUTOMATION=1,MOVE_WITH_CAUTION=4,MISSIONAI_BUILD=1};
struct CvCity;
struct CvPlot{CvCity* working;CvCity* center;int id,improvement,turns,movement,occupants;bool radius,valid,legal,reachable;
 bool isCityRadius()const{return radius;}int getImprovementType()const{return improvement;}
 CvCity* getWorkingCity()const{return working;}CvCity* getPlotCity()const{return center;}};
static std::vector<CvPlot> fields;
struct CvCity{int owner,need,have;std::vector<int> values,builds;
 int getOwner()const{return owner;}int getCityPlotIndex(const CvPlot* p)const{return p->id;}
 int AI_getBestBuild(int n)const{return builds[n];}int AI_getBestBuildValue(int n)const{return values[n];}
 int AI_getWorkersNeeded()const{return need;}int getNumWorkers()const{return have;}};
struct Player{bool safe;bool isOption(int)const{return safe;}
 int AI_plotTargetMissionAIs(const CvPlot* p,int,const void*)const{return p->occupants;}}player;
typedef Player CvPlayerAI;
struct BuildInfo{int getImprovement()const{return 1;}};
struct Globals{int getIMPROVEMENT_CITY_RUINS()const{return 99;}BuildInfo getBuildInfo(int)const{return BuildInfo();}}GC;
static int paths=0,legality=0;
struct CvUnitAI{int current;bool human;mutable int movement;const CvPlot* result;int build;
 int getOwner()const{return 0;}bool isHuman()const{return human;}bool atPlot(const CvPlot* p)const{return current==p->id;}
 CvPlot* plot()const{return &fields[0];}bool AI_plotValid(const CvPlot* p)const{return p->valid;}
 bool canBuild(const CvPlot* p,int)const{++legality;return p->legal;}void* getGroup()const{return NULL;}
 int AI_calculatePlotWorkersNeeded(const CvPlot*,int)const{return 2;}int getPathMovementRemaining()const{return movement;}
 bool generatePath(const CvPlot* p,int flags,bool reuse,int* turns,int maxTurns=INT_MAX)const{
  assert(flags==(human?0:MOVE_WITH_CAUTION)&&reuse&&maxTurns>=0);++paths;*turns=p->turns;movement=p->movement;
  return p->reachable&&p->turns<=maxTurns;}
 bool legacy(int,const CvCity*);bool reference(int,const CvCity*);bool optimized(int,const CvCity*);
};
FUNCTIONS
static unsigned seed=91234;
int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
int main(){long oldPaths=0,newPaths=0,oldLegal=0,newLegal=0;int repaired=0;
 for(int test=0;test<40000;++test){CvCity city;city.owner=rnd(5)?0:1;city.need=rnd(10);city.have=rnd(10);
  const int n=2+rnd(45);fields.resize(n);city.values.resize(n);city.builds.resize(n);
  for(int i=0;i<n;++i){CvPlot& p=fields[i];p.id=i;p.working=rnd(4)?&city:NULL;p.center=i==0?&city:NULL;
   p.radius=rnd(5)!=0;p.improvement=rnd(4)?-1:99;p.turns=rnd(40);p.movement=rnd(3);p.occupants=rnd(5);
   p.valid=rnd(5)!=0;p.legal=rnd(5)!=0;p.reachable=rnd(4)!=0;city.values[i]=rnd(1000);city.builds[i]=rnd(5)?i:-1;}
  CvUnitAI a,b,c;a.current=b.current=c.current=rnd(n);a.human=b.human=c.human=rnd(2)!=0;player.safe=rnd(2)!=0;
  const CvCity* ignore=rnd(5)?NULL:&city;paths=legality=0;bool x=a.reference(3,ignore);oldPaths+=paths;oldLegal+=legality;
  paths=legality=0;bool y=b.optimized(3,ignore);newPaths+=paths;newLegal+=legality;
  assert(x==y&&a.result==b.result&&a.build==b.build);if(c.legacy(3,ignore)!=y)++repaired;
 }
 assert(newPaths<=oldPaths&&newLegal<=oldLegal&&repaired>0);
 printf("PASS: 40000 actual local worker loops; corrected working-city oracle, ties, automation, occupancy and movement. Paths %ld -> %ld, canBuild %ld -> %ld; legacy missed-job cases %d\n",oldPaths,newPaths,oldLegal,newLegal,repaired);
}
'''
fixture = fixture.replace('HEADER', (ROOT/'Sources/WorkerImprovementPathLimit.h').as_posix())
fixture = fixture.replace('FUNCTIONS', prefix(before, 'legacy')+'\n'+prefix(before, 'reference', True)+'\n'+prefix(after, 'optimized'))
compile_and_run(fixture, 'worker_local_parity')
