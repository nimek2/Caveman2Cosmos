"""Differential test of actual city selection plus retreat score bounds."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

current=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
old=subprocess.check_output(['git','show','3b2c54516:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
helper=(ROOT/'Sources/NavalRefugePathLimit.h').read_text()
fixture=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#include <climits>
#define PROFILE_FUNC()
#define FAssert(x) assert(x)
#define foreach_(decl,vec) for(size_t ix=0;ix<(vec).size();++ix) for(bool once=true;once;) for(decl=(vec)[ix];once;once=false)
enum {DOMAIN_LAND,DOMAIN_SEA,DOMAIN_AIR,MISSION_MOVE_TO};
struct City {int pop;int getPopulation()const{return pop;}};
struct CvPlot {int id,team,turns;bool city,npc,valid,enter,reachable;City town;std::vector<const CvPlot*> plots;
 bool isCity(bool=true)const{return city;}int getTeam()const{return team;}bool isNPC()const{return npc;}
 const City* getPlotCity()const{return city&&town.pop>=0?&town:NULL;}int getX()const{return id;}int getY()const{return 0;}
 const std::vector<const CvPlot*>& rect(int,int)const{return plots;}
};
struct Team {int AI_getAttitudeWeight(int team)const{return team*7-10;}} team;
#define GET_TEAM(x) team
struct Group {int selected;Group():selected(-1){}bool pushMissionInternal(int,int x,int){selected=x;return true;}};
namespace NavalCommitment {enum {REPAIR};}
struct Base {CvPlot origin;Group group;const CvPlot* end;bool human;int domain,calls,work;
 Base():end(NULL),human(false),domain(DOMAIN_SEA),calls(0),work(0){origin.city=false;}
 bool canMove()const{return true;}const CvPlot* plot()const{return &origin;}int getTeam()const{return 0;}
 void AI_rememberNavalCommitment(int,const CvPlot*){}
 bool AI_plotValid(const CvPlot* p)const{return p->valid;}bool canEnterPlot(const CvPlot* p)const{return p->enter;}
 bool isHuman()const{return human;}int getDomainType()const{return domain;}int AI_searchRange(int r)const{return r;}
 bool generatePath(const CvPlot* p,int,bool,int* turns,int limit){++calls;work+=std::min(p->turns,limit+1);if(!p->reachable||p->turns>limit)return false;*turns=p->turns;end=p;return true;}
 const CvPlot* getPathEndTurnPlot()const{return end;}bool atPlot(const CvPlot* p)const{return p==&origin;}Group* getGroup(){return &group;}
};
struct OldUnit:Base {bool AI_moveIntoCity(int,bool);};
struct NewUnit:Base {bool AI_moveIntoCity(int,bool);};
namespace UnitTravelConnectivity {
 template<class Unit>bool landUnitCanReach(const Unit*u,const CvPlot*p,bool=false){return u->human||u->domain!=DOMAIN_LAND||p->reachable;}
 template<class Unit>bool seaUnitCanReach(const Unit*u,const CvPlot*p,bool=false){return u->human||u->domain!=DOMAIN_SEA||p->reachable;}
}
static unsigned seed=177;int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
'''+helper+function(old,'bool CvUnitAI::AI_moveIntoCity(').replace('CvUnitAI::','OldUnit::')+function(current,'bool CvUnitAI::AI_moveIntoCity(').replace('CvUnitAI::','NewUnit::')+r'''
int main(){int cases=0;long oldCalls=0,newCalls=0,oldWork=0,newWork=0;
 for(int sample=0;sample<16000;++sample){std::vector<CvPlot> plots(32);OldUnit a;NewUnit b;
  a.domain=b.domain=rnd(3);a.human=b.human=rnd(2)!=0;
  for(int i=0;i<32;++i){CvPlot& p=plots[i];p.id=i;p.team=rnd(4);p.turns=rnd(14);p.city=rnd(3)!=0;p.npc=rnd(2)!=0;p.valid=rnd(6)!=0;p.enter=rnd(5)!=0;p.reachable=rnd(4)!=0;p.town.pop=rnd(70)-1;a.origin.plots.push_back(&p);b.origin.plots.push_back(&p);}
  int range=rnd(10);bool opponent=rnd(2)!=0;
  assert(a.AI_moveIntoCity(range,opponent)==b.AI_moveIntoCity(range,opponent));assert(a.group.selected==b.group.selected);
  if(a.human)assert(a.calls==b.calls);
  oldCalls+=a.calls;newCalls+=b.calls;oldWork+=a.work;newWork+=b.work;++cases;
 }
 long bounds=0;
 for(int range=0;range<20;++range)for(int pass=0;pass<4;++pass)for(int best=0;best<60;++best)
 for(int turns=0;turns<24;++turns)for(int multiplier=1;multiplier<6;++multiplier){
  bool winner=turns<=(pass==2?1:range)&&turns*multiplier<best;
  if(winner)assert(turns<=navalRetreatPathLimit(range,pass,best));++bounds;
 }
 assert(navalRetreatPathLimit(INT_MAX,0,INT_MAX)==INT_MAX-1);
 assert(navalCityPathLimit(INT_MAX,INT_MAX,INT_MAX)==-1);
 printf("PASS %d actual city selectors in all domains, %ld retreat bounds; cities/forts, attitudes, zero-turn routes, ties, blocked targets and human parity\n",cases,bounds);
 printf("CONTROLLED calls %ld -> %ld, bounded search-work proxy %ld -> %ld (not game timings)\n",oldCalls,newCalls,oldWork,newWork);
}
'''

if __name__=='__main__':
    retreat=function(current,'bool CvUnitAI::AI_retreatToCity(')
    original=function(old,'bool CvUnitAI::AI_retreatToCity(')
    block='''			// Ships must satisfy this existing turn limit anyway. Bound the
			// search itself instead of discovering an arbitrarily long route.
			const int pathLimit = !isHuman() && getDomainType() == DOMAIN_SEA
				? navalRetreatPathLimit(iMaxPath, iPass, iBestValue) : MAX_INT;
'''
    # Later retreat work reuses the two reachable views and fixes issued flags.
    # Those contracts have their own actual-function tests; retain this test's
    # independent bound check rather than requiring the entire old function.
    assert '? navalRetreatPathLimit(iMaxPath, iPass, iBestValue) : MAX_INT' in retreat
    assert 'pathLimit >= 0 && generatePath(cityX->plot(), ((iPass > 1) ? MOVE_IGNORE_DANGER : 0), true, &iPathTurns, pathLimit)' in retreat
    compile_and_run(fixture,'naval_refuge_bounds')
