"""Retry actual current guard positions; isolate zero-turn correction from ranking."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
OLD='1ac243c1a427a802b8e5cf2a5b00085d4de6c413'
old=subprocess.check_output(['git','show',OLD+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
def position_block(text):
 body=function(text,'bool CvUnitAI::AI_guardCity(')
 start=body.index('if (!bGuardInCity)\n')
 a=body.index('{',start);b=a+1;depth=1
 while depth:depth+=(body[b]=='{')-(body[b]=='}');b+=1
 return body[a:b]
def normalize_happiness_offset(text):
 """Happiness offset has its own actual-expression regression test."""
 block=('\t\t\t\t\t// Only subtract a prospective departure while we are in this city.\n'
        '\t\t\t\t\t// An outpost guard has already left its happiness garrison;\n'
        '\t\t\t\t\t// subtracting it again causes an immediate recall and repeat.\n'
        '\t\t\t\t\tbool bGuardInCity = !pCity->AI_isAdequateHappinessMilitary(atPlot(pPlot) ? -1 : 0);')
 if 'AI_isAdequateHappinessMilitary(atPlot(pPlot) ? -1 : 0)' in text:
  assert block in text
  return text.replace(block,'\t\t\t\t\tbool bGuardInCity = !pCity->AI_isAdequateHappinessMilitary(-1);',1)
 return text

def normalize_position_order(text):
 """Isolate the separately tested position order for older guard audits."""
 text=normalize_happiness_offset(text)
 if 'std::vector<CityGuardPositionCandidate> positions;' in text:
  return text.replace(position_block(text),position_block(old),1)
 return text
# Everything outside position selection, including city obligations and unit
# ejection/mission execution, must stay unchanged from series2.
stable='\t\t\t\t\t// Do not reconsider every city tile for an already useful outpost.\n\t\t\t\t\tif (!bGuardInCity && AI_keepCityGuardPost(pCity)) return true;\n\n'
def without_optional_probes(body):
    # routeRev's historical oracle also contains disabled diagnostic macros.
    import re
    body=re.sub(r'^\s*PATH_OPP_(?:DEFENDER_REASON|DEFENSE|ELEMENT|DEFENDER_OUTCOME)\([^\n]*\);\n','',body,flags=re.M)
    body=body.replace('PATH_OPP_DEFENDER_CHECK(TOO_FAR,iPathTurns <= iMaxPath)','iPathTurns <= iMaxPath')
    body=body.replace('PATH_OPP_DEFENDER_CHECK(SCORE_TOO_LOW,iPathTurns < iBestValue)','iPathTurns < iBestValue')
    return body

assert without_optional_probes(normalize_happiness_offset(function(new,'bool CvUnitAI::AI_guardCity(')).replace(position_block(new),'POSITION').replace(stable,'',1)) == without_optional_probes(function(old,'bool CvUnitAI::AI_guardCity(').replace(position_block(old),'POSITION').replace(stable,'',1))
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#define MAX_INT INT_MAX
#define NUM_CITY_PLOTS_2 21
#define NULL 0
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
#define PATH_OPP_DEFENDER_CHECK(tag,condition) (condition)
#define FAssert(x) assert(x)
#define MISSIONAI_GUARD_CITY 0
struct PlotDangerCacheScope{PlotDangerCacheScope(int){}};
struct Group{};
struct CvPlot{int id,owner,region,enemy,defense,danger,damage,feature,reservations,turns;bool valid,reachable,unsafe;
 int area(){return region;}int getOwner(){return owner;}int getNumVisibleEnemyUnits(int){return enemy;}
 int defenseModifier(int,bool){return defense;}int getDangerCount(int){return danger;}int getTotalTurnDamage(Group*){return damage;}int getFeatureTurnDamage(){return feature;}};
static std::vector<CvPlot> all;
struct CvCity{std::vector<CvPlot*> plots(int count){std::vector<CvPlot*> v;for(size_t n=0;n<all.size()&&n<(size_t)count;++n)v.push_back(&all[n]);return v;}std::vector<CvPlot*> plots(){return plots(all.size());}int getNumCityPlots(){return all.size();}};
struct Player{int AI_plotTargetMissionAIs(CvPlot* p,int,Group*,int){return p->reservations;}} player;
#define GET_PLAYER(x) player
struct CvUnitAI{Group group;CvPlot* end;int paths,exposures;bool AI_plotValid(CvPlot* p){return p->valid;}
 int getOwner(){return 0;}int getTeam(){return 0;}int area(){return 0;}Group* getGroup(){return &group;}
 bool atPlot(CvPlot* p){return p==&all[0];}bool generatePath(CvPlot* p,int,bool,int* turns,int limit){++paths;*turns=p->turns;end=p;return p->reachable&&p->turns<=limit;}
 CvPlot* getPathEndTurnPlot(){return end;}bool exposedToDanger(CvPlot* p,int,bool){++exposures;return p->unsafe;}
 int control(CvCity* pCity,CvPlot* pPlot);int before(CvCity* pCity,CvPlot* pPlot);int after(CvCity* pCity,CvPlot* pPlot);int oracle(CvCity* pCity,CvPlot* pPlot);
};
'''
fixture+=function((ROOT/'Sources/DefenderPathLimit.h').read_text(),'inline int defenderPositionPathLimit(')+'\n'
start=new.index('struct CityGuardPositionCandidate');end=new.index('\n\t};',start)+len('\n\t};');fixture+=new[start:end]+'\n'
for source,name in ((old,'before'),(new,'after')):
 fixture+='int CvUnitAI::'+name+'(CvCity* pCity,CvPlot* pPlot){CvPlot* pBestPlot=NULL;CvPlot* pBestGuardPlot=NULL;'+position_block(source)+'return pBestGuardPlot?pBestGuardPlot->id:-1;}\n'
fixture+='int CvUnitAI::control(CvCity* pCity,CvPlot* pPlot){CvPlot* pBestPlot=NULL;CvPlot* pBestGuardPlot=NULL;'+position_block(old).replace('iValue * 1000 / 3 > iBestValue','iValue * 1000 / 2 > iBestValue')+'return pBestGuardPlot?pBestGuardPlot->id:-1;}\n'
oracle=position_block(old).replace('if (iValue * 1000 / 3 > iBestValue)', 'if (iValue > 0)').replace('defenderPositionPathLimit(iValue, iBestValue)', 'INT_MAX')
fixture+='int CvUnitAI::oracle(CvCity* pCity,CvPlot* pPlot){CvPlot* pBestPlot=NULL;CvPlot* pBestGuardPlot=NULL;'+oracle+'return pBestGuardPlot?pBestGuardPlot->id:-1;}\n'
fixture+=r'''
static unsigned rng=817;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){assert(sizeof(CityGuardPositionCandidate)==12);long oldPaths=0,newPaths=0,oraclePaths=0,oldExposure=0,newExposure=0;long controlPaths=0;int corrected=0;
 for(int trial=0;trial<90000;++trial){
  // Hold the domain local when isolating ranking/zero-turn behavior. Expanded
  // and detached domains are covered by CityGuardPostFootprintRegression.
  all.assign(1+rnd(21),CvPlot());for(size_t n=0;n<all.size();++n){CvPlot& p=all[n];p.id=n;p.owner=rnd(8)==0?1:0;p.region=rnd(8)==0?1:0;p.enemy=rnd(9)==0;
   p.defense=rnd(101);p.danger=rnd(100);p.damage=rnd(15)==0;p.feature=rnd(15)==0;p.reservations=rnd(4);p.turns=rnd(19);p.valid=rnd(10)!=0;p.reachable=rnd(5)!=0;p.unsafe=rnd(5)==0;}
  // Include zero-turn arrivals (live path root starts at turn zero),
  // plus zero final scores far outside a useful bound.
  if(trial%7==0)all[rnd(all.size())].turns=2500;
  CvCity city;CvUnitAI u;u.paths=u.exposures=0;
  int before=u.before(&city,&all[0]);oldPaths+=u.paths;oldExposure+=u.exposures;u.paths=u.exposures=0;
  int after=u.after(&city,&all[0]);newPaths+=u.paths;newExposure+=u.exposures;
  u.paths=u.exposures=0;int control=u.control(&city,&all[0]);controlPaths+=u.paths;assert(control==after);u.paths=u.exposures=0;int expected=u.oracle(&city,&all[0]);oraclePaths+=u.paths;assert(after==expected);corrected+=(before!=expected);
 }
 assert(newPaths<oraclePaths);printf("Zero-turn-only control paths=%ld; ranking paths=%ld\n",controlPaths,newPaths);assert(corrected>0);
 printf("PASS 90000 actual city-position blocks: identical exhaustive-oracle winners, live filters/terrain damage/reservations/safety, original ties and zero-score cases; rest of guard unchanged\n");
 printf("Exact path queries legacy=%ld reordered=%ld exhaustive=%ld; zero-turn corrections=%d; exposure queries %ld -> %ld; candidate bytes=12, temporary vector reserved to city plot count, no persistent fields/cache\n",oldPaths,newPaths,oraclePaths,corrected,oldExposure,newExposure);
}
'''
if __name__=='__main__':compile_and_run(fixture,'city_guard_position_retry')
