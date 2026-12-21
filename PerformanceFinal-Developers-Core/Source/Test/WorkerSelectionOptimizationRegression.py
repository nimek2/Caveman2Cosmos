"""Execute worker selection functions with VC71; paths/legality are controlled inputs."""
import re
import subprocess
from PerformancePortTestSupport import ROOT, function, compile_and_run

BASE = '129e4ea4ab0c018ab3c76da24be4b926d5a43708'
cpp = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old = subprocess.check_output(['git','show',BASE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')

fixture = r'''
#include <algorithm>
#include <vector>
#include <cassert>
#include <cstdio>
#include <climits>
#include "WORKER_HEADER"
#define AI_PERF_SCOPE(x)
#define MAX_INT INT_MAX
#define PROFILE_FUNC()
#define PROFILE(x)
#define FAssert(x) assert(x)
typedef int BuildTypes; typedef int ImprovementTypes;
enum { NO_BUILD=-1, NO_IMPROVEMENT=-1, PLAYEROPTION_SAFE_AUTOMATION=1, MOVE_WITH_CAUTION=4, MISSIONAI_BUILD=3 };
struct CvCity;
struct CvUnit;
static int legalityCalls=0, buildCalls=0, pathCalls=0;
static bool firstAccepted=false;
struct CvPlot {
 int id,improvement,turns,movement,workers,needed;bool valid,legal,reachable,enemy,city;
 CvCity* working;
 CvCity* getWorkingCity()const{return working;}int getImprovementType()const{return improvement;}
 bool isVisibleEnemyUnit(const CvUnit*)const{return enemy;}bool isCity()const{return city;}
};
struct CvCity {
 std::vector<CvPlot> plots;std::vector<int> values,builds;
 int getX()const{return 0;}int getY()const{return 0;}int getNumCityPlots()const{return plots.size();}
 CvPlot* getCityIndexPlot(int i)const{return const_cast<CvPlot*>(&plots[i]);}
 int AI_getBestBuildValue(int i)const{return values[i];}int AI_getBestBuild(int i)const{return builds[i];}
};
static CvCity* currentCity;
CvPlot* plotCity(int,int,int i){return &currentCity->plots[i];}
struct CvPlayerAI {
 bool safe;bool isOption(int)const{return safe;}
 int AI_plotTargetMissionAIs(const CvPlot* p,int,const void*)const{return p->workers;}
} player;
#define GET_PLAYER(x) ::player
struct Globals {int getIMPROVEMENT_CITY_RUINS()const{return 99;}}GC;
struct CvUnit {
 CvPlot origin;CvPlot* plot()const{return const_cast<CvPlot*>(&origin);}
};
struct CvUnitAI:CvUnit {
 bool human;mutable int remaining;
 int getOwner()const{return 0;}bool isHuman()const{return human;}
 bool AI_plotValid(const CvPlot* p)const{++legalityCalls;return p->valid;}
 bool canBuild(const CvPlot* p,int)const{++buildCalls;return p->legal;}
 void* getGroup()const{return NULL;}
 int AI_calculatePlotWorkersNeeded(const CvPlot* p,int)const{return p->needed;}
 int getPathMovementRemaining()const{return remaining;}
 bool generatePath(const CvPlot* p,int flags,bool reuse,int* turns,int maxTurns=INT_MAX)const{
  assert(flags==(human?0:MOVE_WITH_CAUTION)&&reuse&&maxTurns>=0);
  ++pathCalls;
  remaining=p->movement;*turns=p->turns;return p->reachable&&p->turns<=maxTurns;
 }
 bool before(const CvCity*,CvPlot**,BuildTypes*,const CvPlot*,const CvUnit*);
 bool corrected(const CvCity*,CvPlot**,BuildTypes*,const CvPlot*,const CvUnit*);
 bool after(const CvCity*,CvPlot**,BuildTypes*,const CvPlot*,const CvUnit*);
};
FUNCTIONS
static unsigned seed=20261016;
int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
struct Result {bool ok;CvPlot* plot;int build;bool operator==(const Result& r)const{return ok==r.ok&&(!ok||(plot==r.plot&&build==r.build));}};
typedef bool(CvUnitAI::*Select)(const CvCity*,CvPlot**,BuildTypes*,const CvPlot*,const CvUnit*);
Result run(CvUnitAI& unit,Select f,CvCity& city,const CvPlot* ignored){Result r;r.plot=NULL;r.build=-1;r.ok=(unit.*f)(&city,&r.plot,&r.build,ignored,&unit);return r;}
int main(){
 long oldLegal=0,newLegal=0,oldBuild=0,newBuild=0,oldPath=0,newPath=0;int changed=0;
 for(int trial=0;trial<40000;++trial){
  CvCity city;currentCity=&city;int n=1+rnd(37);city.plots.resize(n);city.values.resize(n);city.builds.resize(n);
  CvUnitAI unit;unit.human=rnd(2)!=0;unit.origin.city=rnd(2)!=0;player.safe=rnd(2)!=0;
  for(int i=0;i<n;++i){CvPlot& p=city.plots[i];p.id=i;p.working=rnd(6)?&city:NULL;p.improvement=rnd(4)?-1:1;
   p.turns=rnd(25);p.movement=rnd(3);p.needed=1+rnd(4);p.workers=rnd(15);p.valid=rnd(5)!=0;p.legal=rnd(5)!=0;p.reachable=rnd(4)!=0;p.enemy=rnd(12)==0;
   city.values[i]=rnd(3)?rnd(10000):0;city.builds[i]=rnd(5)?i:-1;}
  const CvPlot* ignore=rnd(3)?NULL:&city.plots[rnd(n)];
  firstAccepted=false;Result legacy=run(unit,&CvUnitAI::before,city,ignore);bool legacyFirst=firstAccepted;
  legalityCalls=buildCalls=pathCalls=0;
  Result ref=run(unit,&CvUnitAI::corrected,city,ignore);
  oldLegal+=legalityCalls;oldBuild+=buildCalls;oldPath+=pathCalls;
  legalityCalls=buildCalls=pathCalls=0;
  Result got=run(unit,&CvUnitAI::after,city,ignore);
  newLegal+=legalityCalls;newBuild+=buildCalls;newPath+=pathCalls;
  assert(got==ref);
  if(legacyFirst)assert(got==legacy);
  if(!(legacy==got))++changed;
 }
 // Highest proposal unreachable or occupied, but a lower-valued field is usable.
 for(int occupancy=0;occupancy<2;++occupancy){
  CvCity city;currentCity=&city;city.plots.resize(2);city.values.resize(2);city.builds.resize(2);
  CvUnitAI unit;unit.human=false;unit.origin.city=false;player.safe=false;
  for(int i=0;i<2;++i){CvPlot& p=city.plots[i];p.id=i;p.working=&city;p.improvement=-1;p.turns=1;p.movement=1;p.needed=1;p.workers=0;p.valid=p.legal=p.reachable=true;p.enemy=false;city.values[i]=100-i*10;city.builds[i]=i;}
  city.plots[0].reachable=occupancy!=0;city.plots[0].workers=occupancy?5:0;
  Result got=run(unit,&CvUnitAI::after,city,NULL);assert(got.ok&&got.plot==&city.plots[1]);
  city.plots[1].enemy=true;assert(!run(unit,&CvUnitAI::after,city,NULL).ok);
 }
 int stackChecks=0;
 for(int origin=0;origin<2;++origin)for(int need=1;need<=64;need+=7)
 for(int target=0;target<=80;target+=5)for(int turns=0;turns<=3;++turns)for(int moves=0;moves<=2;++moves){
  CvCity city;currentCity=&city;city.plots.resize(1);city.values.push_back(100);city.builds.push_back(1);
  CvUnitAI unit;unit.human=false;unit.origin.city=origin!=0;player.safe=false;
  CvPlot& p=city.plots[0];p.id=0;p.working=&city;p.improvement=-1;p.turns=turns;p.movement=moves;p.needed=need;p.workers=target;p.valid=p.legal=p.reachable=true;p.enemy=false;
  Result ref=run(unit,&CvUnitAI::corrected,city,NULL),got=run(unit,&CvUnitAI::after,city,NULL);assert(got==ref);++stackChecks;
 }
 printf("PASS step 1: 40000 real-function comparisons against candidate-correct reference; unreachable/occupied best, visible enemy, safe automation, ties, human flags; legacy selection differences=%d\n",changed);
 printf("PASS stacking limits: %d exact comparisons, city-origin +10 allowance, turns 0-3, exhausted movement, targets 0-80, needed workers 1-64\n",stackChecks);
 printf("Native operations: plot legality %ld -> %ld; canBuild %ld -> %ld; paths %ld -> %ld\n",oldLegal,newLegal,oldBuild,newBuild,oldPath,newPath);
}
'''
sig='bool CvUnitAI::AI_bestCityBuild('
baseline=function(old,sig)
reference=baseline
# The only reference correction is the destination in fallback, not ranking or eligibility.
start=reference.index('// Second pass')
reference=reference[:start]+reference[start:].replace('!pBestPlot->isVisibleEnemyUnit(this) && generatePath(pBestPlot,','!pLoopPlot->isVisibleEnemyUnit(this) && generatePath(pLoopPlot,',1)
functions='\n'.join((baseline.replace('break; // Good to go.','firstAccepted=true; break; // Good to go.').replace('CvUnitAI::AI_bestCityBuild','CvUnitAI::before'),
 reference.replace('CvUnitAI::AI_bestCityBuild','CvUnitAI::corrected'),
 function(cpp,sig).replace('CvUnitAI::AI_bestCityBuild','CvUnitAI::after')))
fixture=fixture.replace('WORKER_HEADER',str(ROOT/'Sources/WorkerImprovementPathLimit.h').replace('\\','/')).replace('FUNCTIONS',functions)
compile_and_run(fixture,'worker_selection_optimization')

def relocation_prefix(text,name):
    f=function(text,'bool CvUnitAI::AI_nextCityToImprove(')
    f=f[:f.index('\n\tif (pBestPlot != NULL && pBestCity != NULL)')]
    f=f.replace('CvUnitAI::AI_nextCityToImprove','CvUnitAI::'+name)
    f=re.sub(r'foreach_\(const CvCity \* pLoopCity, GET_PLAYER\(getOwner\(\)\).cities\(\)\)\s*\{',
             'for(size_t ci=0;ci<player.cities().size();++ci){\n const CvCity* pLoopCity=player.cities()[ci];',f)
    return f+'\n resultPlot=pBestPlot;resultCity=pBestCity;resultBuild=eBestBuild;return pBestPlot!=NULL||pBestCity!=NULL;\n}\n'

relocation=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#include "WORKER_HEADER"
#define AI_PERF_SCOPE(x)
#define PROFILE_FUNC()
#define PROFILE(x)
#define FAssert(x) ((void)0)
enum {MOVE_SAFE_TERRITORY=1,MOVE_AVOID_ENEMY_UNITS=2,MOVE_OUR_TERRITORY=4,MOVE_WITH_CAUTION=8,MOVE_RECONSIDER_ON_LEAVING_OWNED=16,NO_BUILD=-1};
typedef int BuildTypes;
struct CvPlot {int turns;bool valid,reachable;};
struct CvCity {int area,needed,have,build;bool capital,proposal;CvPlot field,town;
 int getArea()const{return area;}int AI_getWorkersNeeded()const{return needed;}int getNumWorkers()const{return have;}
 bool isCapital()const{return capital;}CvPlot* plot()const{return const_cast<CvPlot*>(&town);}};
struct Player {std::vector<const CvCity*> towns;const std::vector<const CvCity*>& cities()const{return towns;}}player;
#define GET_PLAYER(x) ::player
static int active=0,evals=0,paths=0;static __int64 work=0;
struct PlotDangerCacheScope {PlotDangerCacheScope(int){++active;}~PlotDangerCacheScope(){--active;}};
struct CvUnitAI {
 bool human;int area;const CvPlot* resultPlot;const CvCity* resultCity;int resultBuild;
 int getOwner()const{return 0;}bool isHuman()const{return human;}int getArea()const{return area;}
 bool AI_plotValid(const CvPlot* p)const{return p->valid;}bool atPlot(const CvPlot*)const{return false;}
 bool AI_bestCityBuild(const CvCity* c,CvPlot** p,int* b,void*,const CvUnitAI*)const {assert(active);++evals;*p=const_cast<CvPlot*>(&c->field);*b=c->build;return c->proposal;}
 bool generatePath(const CvPlot* p,int flags,bool reuse,int* turns,int limit=INT_MAX)const {
  assert(active&&reuse);assert(flags==(1|2|(human?4:8|16)));++paths;
  work+=std::min(p->turns+1,limit==INT_MAX?INT_MAX:limit+1);*turns=p->turns;return p->reachable&&p->turns<=limit;
 }
 bool before(CvCity*);bool after(CvCity*);
};
FUNCTIONS
static unsigned seed=103;
int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
int main(){
 long oldEval=0,newEval=0,oldPath=0,newPath=0;__int64 oldWork=0,newWork=0;
 for(int trial=0;trial<30000;++trial){
  std::vector<CvCity> towns(1+rnd(120));player.towns.clear();
  for(size_t i=0;i<towns.size();++i){CvCity& c=towns[i];c.area=rnd(3);c.needed=rnd(20);c.have=rnd(20);c.capital=rnd(20)==0;c.proposal=rnd(3)!=0;c.build=i;
   c.field.turns=rnd(100);c.field.valid=rnd(5)!=0;c.field.reachable=rnd(4)!=0;
   c.town.turns=rnd(100);c.town.valid=rnd(5)!=0;c.town.reachable=rnd(4)!=0;player.towns.push_back(&c);}
  CvUnitAI a,b;a.human=b.human=rnd(2)!=0;a.area=b.area=rnd(3);
  CvCity* ignore=rnd(2)?NULL:&towns[rnd(towns.size())];
  evals=paths=0;work=0;bool x=a.before(ignore);oldEval+=evals;oldPath+=paths;oldWork+=work;assert(active==0);
  evals=paths=0;work=0;bool y=b.after(ignore);newEval+=evals;newPath+=paths;newWork+=work;assert(active==0);
  assert(a.resultPlot==b.resultPlot&&a.resultBuild==b.resultBuild);
  if(a.human||a.resultPlot)assert(x==y);else assert(!y&&b.resultCity==NULL);
  // With real work selected the city-only fallback is unused; its metadata
  // may differ after pruning inferior cities. With no work it must match.
  if(a.human&&a.resultPlot==NULL)assert(a.resultCity==b.resultCity);
 }
 assert(newEval<=oldEval&&newPath<=oldPath&&newWork<=oldWork);
 printf("PASS step 2: 30000 actual relocation candidate scans; same concrete plot/build and human fallback; AI no-work fallback rejected, independent fallback scores, ties, flags and read-only danger lifetime\n");
 printf("Native relocation operations: city evaluations %ld -> %ld; paths %ld -> %ld; synthetic expansion bound %I64d -> %I64d\n",oldEval,newEval,oldPath,newPath,oldWork,newWork);
}
'''
relocation=relocation.replace('WORKER_HEADER',str(ROOT/'Sources/WorkerImprovementPathLimit.h').replace('\\','/'))
relocation=relocation.replace('FUNCTIONS',relocation_prefix(old,'before')+'\n'+relocation_prefix(cpp,'after'))
compile_and_run(relocation,'worker_relocation_optimization')

# Performance already merged layer-aware local selection before this campaign.
# Pin its actual baseline; the older 6678 guard predates that accepted merge.
stable_local=subprocess.check_output(['git','show','b260d5d8e:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
assert function(stable_local,'bool CvUnitAI::AI_improveLocalPlot(')==function(cpp,'bool CvUnitAI::AI_improveLocalPlot(')
print('PASS: baseline layer-aware local improvement rules unchanged')
