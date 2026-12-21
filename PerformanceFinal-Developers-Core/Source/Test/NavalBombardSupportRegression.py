"""Run the actual first bombard pass before/after the support preflight."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run

old=subprocess.check_output(['git','show','eb09d79d7:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
def loop(s):
    f=function(s,'bool CvUnitAI::AI_seaBombardRange(')
    start=f.index('const int bombardMaxTurns =') if 'const int bombardMaxTurns =' in f else f.index('std::vector<std::pair<const CvCity*, int> > supportValues;') if 'supportValues;' in f else f.index('for (CvReachablePlotSet::const_iterator')
    return f[start:f.index('// If no troops of ours to support')]
assert loop(new).index('if (supportValue <= 0) continue;')<loop(new).index('generatePath(')
fixture=r'''
#include <vector>
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <climits>
#include "DecisionCityValues.h"
#define MISSIONAI_ASSAULT 1
#define MISSIONAI_BLOCKADE 16
struct CvCity;
struct CvPlot {int id;CvCity* city;bool enemy,reachable,exposed;int turns,remaining;};
struct CvCity {CvPlot* p;int missions,attackers,damage;int getTeam(){return 0;}int getDefenseDamage(){return damage;}CvPlot* plot(){return p;}};
struct Player {int queries;int AI_plotTargetMissionAIs(CvPlot* p,int,void*,int){++queries;return p->city->missions;}
 int AI_adjacentPotentialAttackers(CvPlot* p,bool){++queries;return p->city->attackers;}} kPlayer;
struct Globals {int getMAX_CITY_DEFENSE_DAMAGE(){return 100;}int getMOVE_DENOMINATOR(){return 100;}} GC;
struct CvReachablePlotSet {
 std::vector<CvPlot*> tiles;
 struct const_iterator {const CvReachablePlotSet* s;int i;const_iterator(const CvReachablePlotSet* a,int b):s(a),i(b){}
 const_iterator& operator++(){++i;return *this;}bool operator!=(const const_iterator& a)const{return i!=a.i;}CvPlot* plot()const{return s->tiles[i];}};
 const_iterator begin()const{return const_iterator(this,0);}const_iterator end()const{return const_iterator(this,(int)tiles.size());}
} plotSet;
struct Result {int target,score,paths,support;};
struct Group {int mission;const CvPlot* previous;int AI_getMissionAIType()const{return mission;}const CvPlot* AI_getMissionAIPlot()const{return previous;}};
struct CvUnitAI {
 int queries;const CvPlot* last;CvPlot endpoint;Group group;
 bool isEnemy(int,const CvPlot* p){return p->enemy;}
 CvCity* bombardTarget(const CvPlot* p){return p->city;}
 int baseMoves(){return 3;}
 bool generatePath(const CvPlot* p,int,bool,int* turns,int bound=INT_MAX){++queries;last=p;*turns=p->turns;return p->reachable&&p->turns<=bound;}
 int getPathMovementRemaining(){return last->remaining;}
 const CvPlot* getPathEndTurnPlot(){endpoint.exposed=true;return last->exposed?&endpoint:last;}
 bool exposedToDanger(const CvPlot* p,int){return p->exposed;}
 Result oldPass();Result newPass();
};
'''
for name,body in [('oldPass',loop(old)),('newPass',loop(new))]:
    fixture+='Result CvUnitAI::'+name+'(){int iMaxRange=8,iBestValue=0;const CvPlot *pBestPlot=0,*pBestBombardPlot=0,*endTurnPlot=0;const CvPlot* pPreviousBombardPlot=group.mission==MISSIONAI_BLOCKADE?group.previous:0;queries=0;kPlayer.queries=0;\n'+body+'\nResult r={pBestBombardPlot?pBestBombardPlot->id:-1,iBestValue,queries,kPlayer.queries};return r;}\n'
fixture+=r'''
unsigned state=17;unsigned next(){state=state*1664525+1013904223;return state;}
int main(){long before=0,after=0;
 CvPlot plots[24];CvCity cities[24];CvUnitAI unit;unit.group.mission=-1;unit.group.previous=0;
 for(int trial=0;trial<40000;++trial){plotSet.tiles.clear();
  for(int i=0;i<24;++i){plots[i].id=i;plots[i].city=&cities[i];plots[i].enemy=next()%5!=0;
   plots[i].reachable=next()%4!=0;plots[i].exposed=next()%3==0;plots[i].turns=next()%9;plots[i].remaining=next()%501;
   cities[i].p=&plots[i];cities[i].damage=next()%120;
   cities[i].missions=next()%4==0?int(next()%6):0;cities[i].attackers=next()%5==0?int(next()%5):0;
   plotSet.tiles.push_back(&plots[i]);}
  Result a=unit.oldPass(),b=unit.newPass();assert(a.target==b.target&&a.score==b.score&&b.paths<=a.paths);
  before+=a.paths;after+=b.paths;
 }
 assert(after<before);printf("PASS 40000 actual bombard support passes, exact target/score/ties; path queries %ld -> %ld\n",before,after);
}
'''
if __name__=='__main__':compile_and_run(fixture,'naval_bombard_support')
