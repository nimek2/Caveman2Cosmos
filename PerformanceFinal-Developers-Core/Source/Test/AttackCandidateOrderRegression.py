"""Actual attack selectors: reject empty/ineligible plots before movement checks."""
import ast
import subprocess
from NativeRegression import ROOT, function, compile_and_run

BASE = '60fa5faf72772307f8da4490bb90ae029208e186'
old = subprocess.check_output(['git', 'show', BASE+':Sources/CvUnitAI.cpp'], cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
tree = ast.parse((ROOT/'Test/DefensiveAttackPreflightRegression.py').read_text())
fixture = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id == 'fixture' for t in n.targets))
fixture = fixture.replace('floods=0,paths=0,action=-1', 'floods=0,paths=0,action=-1,entries=0,routes=0')
fixture = fixture.replace('t=p->turns;return p->knownRoute;', '++routes;t=p->turns;return p->knownRoute;')
fixture = fixture.replace('const CvPlot* p,bool){return p->allowed;', 'const CvPlot* p,bool){++entries;return p->allowed;')
fixture = fixture.replace('bool AI_hasLocalAttackCandidate(int,int,int,bool,AttackCandidateMemo* memo=NULL,AttackCandidatePlots* candidates=NULL);',
                          'bool beforeCandidate(int,int,int,bool);bool afterCandidate(int,int,int,bool,AttackCandidateMemo* memo=NULL,AttackCandidatePlots* candidates=NULL);')

def clean(body):
    while 'LOG_UNIT_BLOCK(' in body:
        begin = body.index('LOG_UNIT_BLOCK(')
        end = body.index('(', begin)+1
        depth = 1
        while depth:
            depth += (body[end] == '(')-(body[end] == ')')
            end += 1
        if body[end:end+1] == ';':
            end += 1
        body = body[:begin]+body[end:]
    return body

fixture=(ROOT/'Sources/AttackCandidateMemo.h').read_text().replace('#pragma once','')+fixture
fixture += function(new, 'CvPlot* CvUnitAI::AI_anyAttackDirectEndTurn(')+'\n'

for source, candidate, selector in ((old, 'beforeCandidate', 'legacy'), (new, 'afterCandidate', 'updated')):
    fixture += function(source, 'bool CvUnitAI::AI_hasLocalAttackCandidate(').replace('AI_hasLocalAttackCandidate', candidate)+'\n'
    fixture += clean(function(source, 'bool CvUnitAI::AI_anyAttack(')).replace(
        'CvUnitAI::AI_anyAttack', 'CvUnitAI::'+selector).replace('AI_hasLocalAttackCandidate', candidate)+'\n'

fixture += r'''
static unsigned rng=123456;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){
 GC.infos[0].culture=0;GC.infos[1].culture=1;GC.infos[2].culture=5;
 long oldEntries=0,newEntries=0,oldRoutes=0,newRoutes=0;int cases=0;
 for(int trial=0;trial<60000;++trial){
  plots.assign(1+rnd(81),CvPlot());
  for(size_t i=0;i<plots.size();++i){CvPlot& p=plots[i];p.id=i;p.owner=rnd(3)-1;p.team=rnd(3)-1;p.region=rnd(2);
   p.improvement=rnd(4)-1;p.odds=rnd(101);p.threshold=rnd(100)+1;p.turns=rnd(5);p.opaque=rnd(10)==0?-1:0;
   p.enemy=rnd(12)==0;p.city=rnd(7)==0;p.war=rnd(2)!=0;p.claim=rnd(2)!=0;p.allowed=rnd(2)!=0;
   p.reachable=rnd(2)!=0;p.danger=rnd(5)==0;p.avoid=rnd(7)==0;p.knownRoute=rnd(3)==0;}
  plots[0].claim=false;plots[0].enemy=false;
  CvUnitAI unit;unit.defensive=rnd(2)!=0;unit.domain=rnd(2);unit.ambush=rnd(20)==0;unit.ranged=rnd(20)==0;
  int range=rnd(4),threshold=rnd(100),stack=rnd(3);bool cities=rnd(2)!=0,follow=rnd(2)!=0;
  std::vector<CvPlot> saved=plots;action=-1;floods=paths=entries=routes=0;
  bool before=unit.legacy(range,threshold,stack,cities,follow);int order=action,beforePaths=paths,beforeFloods=floods;
  oldEntries+=entries;oldRoutes+=routes;std::vector<CvPlot> expected=plots;
  plots=saved;action=-1;floods=paths=entries=routes=0;
  bool after=unit.updated(range,threshold,stack,cities,follow);newEntries+=entries;newRoutes+=routes;
  assert(before==after&&order==action&&beforePaths==paths&&floods<=beforeFloods);
  for(size_t i=0;i<plots.size();++i)assert(expected[i].opaque==plots[i].opaque);
  ++cases;
 }
 assert(newEntries<oldEntries&&newRoutes<oldRoutes);
 printf("PASS: %d actual selector/preflight comparisons; identical orders, paths and opaque metadata; fewer empty floods; domains, forts, visibility, cities, stacks, odds and safety\n",cases);
 printf("Movement eligibility calls %ld -> %ld; route metadata lookups %ld -> %ld\n",oldEntries,newEntries,oldRoutes,newRoutes);
}
'''
compile_and_run(fixture, 'attack_candidate_order')
