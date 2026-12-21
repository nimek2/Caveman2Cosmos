"""Compare actual patrol functions: group entry, border exceptions and RNG."""
from pathlib import Path
import ast,subprocess
from NativeRegression import ROOT,function,compile_and_run

current=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='utf-8')
after=function(current,'bool CvUnitAI::AI_patrol(')
# Reference is the same production function with only the early rejection
# removed; all legality still passes through group ANY-entry as before.
start=after.index('\t// Group entry accepts ANY member.')
end=after.index('\tforeach_(const CvPlot * pAdjacentPlot',start)
before=after[:start]+after[end:]
before=before.replace('\t\t// Live ownership is already an O(1) field lookup; no new cache or scan.\n\t\t// This precedes visibility/entry/danger work and all patrol RNG draws.\n\t\tif (rejectOwnedAnimalPlots && pAdjacentPlot->isOwned()) continue;\n','')
baseline=subprocess.check_output(['git','show','b64f9ad96013cc3900d16a88c1116a95566924dc:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('utf-8').replace('\r\n','\n')
original=function(baseline,'bool CvUnitAI::AI_patrol(')
assert before==original,'Only the conservative early animal filter may change'
before=original
# Reuse the existing patrol fixture's declarations, not its unrelated tests.
tree=ast.parse((ROOT/'Test/NavalPatrolOrderRegression.py').read_text(encoding='utf-8'))
assignment=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='fixture' for t in n.targets))
fixture=ast.literal_eval(assignment.value.left)
fixture=fixture.replace('static int order,exposures;','static int order,exposures,entryChecks,validChecks;')
fixture=fixture.replace('bool canEnterPlot(const CvPlot* p,bool){','bool canEnterPlot(const CvPlot* p,bool){++entryChecks;')
fixture=fixture.replace('bool AI_plotValid(const CvPlot* p)const{return p->valid;}','bool AI_plotValid(const CvPlot* p)const{++validChecks;return p->valid;}')
fixture+=(ROOT/'Sources/PatrolCandidate.h').read_text().replace('#pragma once','')
fixture+=before.replace('CvUnitAI::AI_patrol','CvUnitAI::before')+'\n'+after.replace('CvUnitAI::AI_patrol','CvUnitAI::after')
fixture+=r'''
#include <ctime>
static unsigned state=77;
int rnd(int n){state=1664525U*state+1013904223U;return (state>>8)%n;}
int main(){int cases=0;long oldEntries=0,newEntries=0,oldValid=0,newValid=0;
 for(int trial=0;trial<100000;++trial){
  CvUnitAI u;CvUnit others[3];CvPlot tiles[8];
  u.animal=(trial%5)!=0;u.borders=(trial%7)==0;u.hominid=false;u.peace=false;
  u.domain=(trial%2)?DOMAIN_LAND:DOMAIN_SEA;u.m_eUnitAIType=UNITAI_UNRELATED;
  int members=1+(trial%4);
  for(int i=1;i<members;++i){others[i-1].animal=(trial%11)!=0;others[i-1].borders=(trial%13)==0;u.group.members.push_back(&others[i-1]);}
  for(int i=0;i<8;++i){CvPlot& p=tiles[i];p.id=i;p.owner=rnd(3)-1;p.region=0;p.valid=rnd(5)!=0;
   p.enemy=rnd(4)==0;p.entry=rnd(4)!=0;p.unsafe=rnd(3)==0;p.goody=false;p.adjOwned=rnd(2)!=0;
   u.center.near.push_back(&p);}
  const unsigned seed=state;const bool ignore=(trial%2)==0;GC.game.dangerous=(trial%3)==0;
  GC.game.seed=seed;GC.game.rolls=0;order=-1;exposures=entryChecks=validChecks=0;
  bool a=u.before(ignore);int target=order,rolls=GC.game.rolls,checks=exposures;unsigned finalSeed=GC.game.seed;
  oldEntries+=entryChecks;oldValid+=validChecks;
  GC.game.seed=seed;GC.game.rolls=0;order=-1;exposures=entryChecks=validChecks=0;
  bool b=u.after(ignore);newEntries+=entryChecks;newValid+=validChecks;
  assert(a==b&&target==order&&rolls==GC.game.rolls&&finalSeed==GC.game.seed&&checks==exposures);
  // Read ownership live: claim/release every tile between decisions.
  for(int i=0;i<8;++i)tiles[i].owner=trial%2 ? -1 : 1;
  GC.game.seed=seed;GC.game.rolls=0;order=-1;bool c=u.before(ignore);target=order;rolls=GC.game.rolls;finalSeed=GC.game.seed;
  GC.game.seed=seed;GC.game.rolls=0;order=-1;bool d=u.after(ignore);
  assert(c==d&&target==order&&rolls==GC.game.rolls&&finalSeed==GC.game.seed);cases+=2;
 }
 assert(newEntries<oldEntries&&newValid<oldValid);
 printf("PASS %d actual-patrol comparisons: same mission, target, RNG and danger checks; single/mixed groups, land/sea, border exceptions, ownership changes\n",cases);
 printf("Candidate validity calls: %ld -> %ld; group entry calls: %ld -> %ld\n",oldValid,newValid,oldEntries,newEntries);
}
'''
compile_and_run(fixture,'animal_border_patrol')
