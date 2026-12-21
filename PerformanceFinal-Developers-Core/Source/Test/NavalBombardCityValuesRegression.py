"""Execute both real city-value blocks; memo lifetime ends with each decision."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
from NavalBombardSupportRegression import fixture,loop,old
implementation=subprocess.check_output(['git','log','-1','--format=%H','-S','supportValues.push_back','--','Sources/CvUnitAI.cpp'],cwd=ROOT,text=True).strip()
BASE=implementation+'^' if implementation else 'HEAD'
before=subprocess.check_output(['git','show',BASE+':Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
after=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
a=function(before,'bool CvUnitAI::AI_seaBombardRange(');b=function(after,'bool CvUnitAI::AI_seaBombardRange(')
# The only memoized calculations are integer/read-only city scores; real paths,
# visibility, city choice, movement bonuses, ties and all issued missions remain.
oldSupport='''const int supportValue = kPlayer.AI_plotTargetMissionAIs(pBombardCity->plot(), MISSIONAI_ASSAULT, NULL, 2) * 3
\t\t\t\t    + kPlayer.AI_adjacentPotentialAttackers(pBombardCity->plot(), true);'''
newSupport='int supportValue;\n\t\t\t\t'+function(b,'if (!findDecisionCityValue(supportValues')
proof=b.replace('\tstd::vector<std::pair<const CvCity*, int> > supportValues;\n','',1)
proof=proof.replace(newSupport,oldSupport,1)
proof=proof.replace('\n\t\t\tstd::vector<std::pair<const CvCity*, int> > blockadeValues;','',1)
oldStart=a.index('int iValue = std::min(20, pBombardCity->getDefenseModifier(false) / 2);')
oldEnd=a.index('\n\n\t\t\t\t\t\t\t\tif (iValue > 0)',oldStart)
oldScore=a[oldStart:oldEnd]
newScore='int iValue;\n'+'\t'*8+function(b,'if (!findDecisionCityValue(blockadeValues')
proof=proof.replace(newScore,oldScore,1)
# Normalize only the independently tested arrival cap: it changes search work,
# while this test continues to prove the decision-local score memo itself.
proof=proof.replace('\t// Both passes already reject arrivals beyond this horizon.\n\tconst int bombardMaxTurns = 1 + iMaxRange / std::max(1, baseMoves());\n','',1)
proof=proof.replace('generatePath(pLoopPlot, 0, true, &iPathTurns, bombardMaxTurns)','generatePath(pLoopPlot, 0, true, &iPathTurns)')
proof=proof.replace('iPathTurns <= bombardMaxTurns','iPathTurns <= (1 + iMaxRange / std::max(1, baseMoves()))',1)
proof=proof.replace('iPathTurns <= bombardMaxTurns','iPathTurns <= 1 + iMaxRange / std::max(1, baseMoves())',1)
assert proof==a,'Other naval choice, legality, paths and orders must stay unchanged'
# Use the actual immediate pre-change support pass, with the same tie rule.
fixture=fixture.replace(loop(old),loop(before),1)
fixture=fixture[:fixture.index('int main(){')]+r'''
int main(){long beforeQueries=0,afterQueries=0;CvPlot plots[48];CvCity cities[6];CvUnitAI u;
 for(int trial=0;trial<30000;++trial){plotSet.tiles.clear();
  for(int i=0;i<6;++i){cities[i].p=&plots[i];cities[i].damage=next()%120;cities[i].missions=next()%5;cities[i].attackers=next()%6;}
  for(int i=0;i<48;++i){plots[i].id=i;plots[i].city=&cities[i%6];plots[i].enemy=next()%5!=0;plots[i].reachable=next()%4!=0;plots[i].exposed=next()%3==0;plots[i].turns=next()%9;plots[i].remaining=next()%501;plotSet.tiles.push_back(&plots[i]);}
  u.group.mission=MISSIONAI_BLOCKADE;u.group.previous=&plots[next()%48];
  Result x=u.oldPass(),y=u.newPass();assert(x.target==y.target&&x.score==y.score&&x.paths==y.paths);assert(y.support<=x.support);beforeQueries+=x.support;afterQueries+=y.support;
 }
 assert(afterQueries<beforeQueries);printf("PASS 30000 actual repeated-city support decisions; exact goals/scores/ties/paths, queries %ld -> %ld; cache rebuilt after world changes\n",beforeQueries,afterQueries);
}
'''
compile_and_run(fixture,'bombard_city_support_values')

# Execute the actual secondary-pass base-score block independently of paths.
base=r'''
#include "DecisionCityValues.h"
#include <algorithm>
#include <cassert>
#include <cstdio>
enum{MISSIONAI_BLOCKADE};
struct City;struct Plot{City*city;};
struct Area{City*target;City*getTargetCity(int)const{return target;}};
struct City{Plot p;Area ar;int defense,pop,owner,danger,reserved;
 City(){p.city=this;}int getDefenseModifier(bool)const{return defense;}int getPopulation()const{return pop;}int getOwner()const{return owner;}
 Plot*plot(){return &p;}Area*area(){return &ar;}};
struct Player{int calls;bool AI_getAnyPlotDanger(Plot*p,int,bool){++calls;return p->city->danger!=0;}int AI_plotTargetMissionAIs(Plot*p,int,void*,int){++calls;return p->city->reserved;}}players[2];
#define GET_PLAYER(x) players[x]
struct Unit{std::vector<std::pair<const City*,int> >blockadeValues;int getOwner()const{return 0;}void*getGroup()const{return 0;}
 int oldValue(City*pBombardCity){OLD return iValue;}
 int newValue(City*pBombardCity){NEW return iValue;}
};
unsigned seed=23;unsigned next(){seed=seed*1664525+1013904223;return seed>>8;}
int main(){long a=0,b=0;City cities[7];Unit u;
 for(int world=0;world<10000;++world){u.blockadeValues.clear();for(int i=0;i<7;++i){City&c=cities[i];c.defense=int(next()%240)-40;c.pop=next()%70;c.owner=next()%2;c.danger=next()%2;c.reserved=next()%4;c.ar.target=&cities[next()%7];}
  for(int q=0;q<45;++q){City*c=&cities[next()%7];players[0].calls=players[1].calls=0;int x=u.oldValue(c);a+=players[0].calls+players[1].calls;players[0].calls=players[1].calls=0;int y=u.newValue(c);b+=players[0].calls+players[1].calls;assert(x==y);}
 }assert(b<a);printf("PASS 450000 actual secondary city scores, signed defense, danger, own reservations, population, area goals; queries %ld -> %ld; decision-local storage only\n",a,b);
}
'''.replace('OLD',oldScore).replace('NEW',newScore)
compile_and_run(base,'bombard_city_blockade_values')
