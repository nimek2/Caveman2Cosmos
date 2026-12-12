"""Compare the changed production functions with the pre-change algorithms."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run
import TradeMovementCostRegression as movement_fixture

source = (ROOT/'Sources/CvPlot.cpp').read_text(encoding='utf-8-sig')
before = subprocess.check_output(['git','show','92d894b43:Sources/CvPlot.cpp'], cwd=ROOT).decode('utf-8-sig')
reference = function(before, 'int CvPlot::movementCost(').replace(
    'CvPlot::movementCost(', 'CvPlot::uncachedMovementCost(').replace(
    'm_movementCostCache->get(resultKey)', '-1').replace(
    'm_movementCostCache->set(resultKey, iResult)', '(void)0')
fixture = movement_fixture.fixture.replace(movement_fixture.uncached, reference)
marker = 'int main(){CvPlot from,to;CvUnit unit;defaults(from,to,unit);'
assert marker in fixture
fixture = fixture.replace(marker, marker+r'''
 cache.clear();from.road=to.road=0;
 assert(to.movementCost(&unit,&from)==to.uncachedMovementCost(&unit,&from));
 assert(cache.size()==0);
 from.location=false;unit.moves=0;
 assert(to.movementCost(&unit,&from)==1 && cache.size()==0);
 from.location=true;to.action=false;
 assert(to.movementCost(&unit,&from)==100 && cache.size()==0);
 defaults(from,to,unit);
''', 1)
compile_and_run(fixture, 'KnownMovementCostRegression')

fixture = r'''
#include <cassert>
#include <cstdio>
#include <vector>
#define PROFILE_FUNC()
#define foreach_(decl,range) for(decl : range)
typedef int PlayerTypes;typedef int TeamTypes;typedef int UnitValueFlags;
enum {NO_PLAYER=-1,NO_TEAM=-1,UNITVALUE_FLAGS_OFFENSIVE=1,UNITVALUE_FLAGS_DEFENSIVE=2};
struct Player {int team;int getTeam()const{return team;}} players[3];
#define GET_PLAYER(p) players[p]
struct CvUnit {int owner,team,value;bool enemy,nonAlly,visible;
 int getOwner()const{return owner;}int getTeam()const{return team;}
 int AI_genericUnitValueTimes100(int)const{return value;}};
typedef bool (*ConstPlotUnitFunc)(const CvUnit*,int,int,const CvUnit*);
bool PUF_isEnemy(const CvUnit* u,int,int,const CvUnit*){return u->enemy;}
bool PUF_isNonAlly(const CvUnit* u,int,int,const CvUnit*){return u->nonAlly;}
bool PUF_isVisible(const CvUnit* u,int,int,const CvUnit*){return u->visible;}
struct CvPlot {int team;std::vector<const CvUnit*> list;
 int getTeam()const{return team;}
 const std::vector<const CvUnit*>& units()const{return list;}
 std::vector<const CvPlot*> rect(int,int)const{return std::vector<const CvPlot*>(1,this);}
 int plotStrength(int,ConstPlotUnitFunc,int=-1,int=-1,int=NO_PLAYER,int=NO_TEAM,ConstPlotUnitFunc=NULL,int=-1,int=-1,int=0)const;
 int plotStrengthTimes100(int,ConstPlotUnitFunc,int=-1,int=-1,int=NO_PLAYER,int=NO_TEAM,ConstPlotUnitFunc=NULL,int=-1,int=-1,int=0)const;
 int getVisibleEnemyStrength(int,int=0)const;int getVisibleNonAllyStrength(int)const;
 int getVisibleDangerStrength(int)const;
};
FUNCTIONS
unsigned seed=12092026;unsigned rnd(){seed=seed*1664525U+1013904223U;return seed>>8;}
int main(){
 for(int p=0;p<3;++p)players[p].team=p;
 CvPlot plot;plot.team=1;CvUnit fractional={1,1,50,true,true,true};plot.list.push_back(&fractional);
 assert(plot.getVisibleDangerStrength(0)==0); // Separate truncation matters.
 std::vector<CvUnit> units(128);
 for(int trial=0;trial<30000;++trial){
  plot.team=int(rnd()%4)-1;plot.list.clear();int n=rnd()%129;
  for(int j=0;j<n;++j){CvUnit& u=units[j];u.owner=rnd()%3;u.team=u.owner;u.value=rnd()%10000;
   u.enemy=rnd()%2;u.nonAlly=rnd()%2;u.visible=rnd()%2;plot.list.push_back(&u);}
  for(int player=0;player<3;++player){
   int expected=2*plot.getVisibleEnemyStrength(player);
   if(plot.team!=players[player].team)expected+=plot.getVisibleNonAllyStrength(player);
   assert(expected==plot.getVisibleDangerStrength(player));
  }
 }
 puts("PASS 90000 combined-danger comparisons with the original two scans: overlapping/independent predicates, invisible units, own/allied/foreign/unowned plots, empty stacks and fractional strengths.");
}
'''.replace('FUNCTIONS', '\n'.join(function(source, sig) for sig in (
    'int CvPlot::plotStrength(', 'int CvPlot::plotStrengthTimes100(',
    'int CvPlot::getVisibleEnemyStrength(', 'int CvPlot::getVisibleNonAllyStrength(',
    'int CvPlot::getVisibleDangerStrength(')))
compile_and_run(fixture, 'CombinedDangerStrengthRegression')
