"""Actual complete preflight/selector before and after common eligibility gates."""
import ast
import subprocess
from NativeRegression import ROOT, function, compile_and_run

tree = ast.parse((ROOT/'Test/DefensiveAttackPreflightRegression.py').read_text())
fixture = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id == 'fixture' for t in n.targets)
               and isinstance(n.value, ast.Constant))
fixture = fixture.replace('static int floods=0,paths=0,action=-1;',
                          'static int floods=0,paths=0,action=-1,targetCounts=0;')
# Count only the full enemy-target count; visibility and defender tests keep
# their original fixture semantics. Forward declaration precedes CvPlot.
fixture = fixture.replace('struct CvPlot {', 'extern int targetCounts;\nstruct CvPlot {')
fixture = fixture.replace('static int floods=0,paths=0,action=-1,targetCounts=0;',
                          'static int floods=0,paths=0,action=-1;int targetCounts=0;')
fixture = fixture.replace('return enemy?1:0;}\n int getNumVisiblePotentialEnemyDefenders',
                          '++targetCounts;return enemy?1:0;}\n int getNumVisiblePotentialEnemyDefenders')
fixture = fixture.replace('bool legacy(int,int,int,bool,bool);',
    'bool beforeCandidate(int,int,int,bool,AttackCandidateMemo*);bool legacy(int,int,int,bool,bool);')
old = subprocess.check_output(['git','show','8ff77094e:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
def clean(s):
    while 'LOG_UNIT_BLOCK(' in s:
        a=s.index('LOG_UNIT_BLOCK(');b=s.index('(',a)+1;depth=1
        while depth:depth+=(s[b]=='(')-(s[b]==')');b+=1
        if s[b:b+1]==';':b+=1
        s=s[:a]+s[b:]
    return s
fixture=(ROOT/'Sources/AttackCandidateMemo.h').read_text().replace('#pragma once','')+fixture
fixture+=function(new,'CvPlot* CvUnitAI::AI_anyAttackDirectEndTurn(')+'\n'
fixture+=function(old,'bool CvUnitAI::AI_hasLocalAttackCandidate(').replace('CvUnitAI::AI_hasLocalAttackCandidate','CvUnitAI::beforeCandidate')+'\n'
fixture+=function(new,'bool CvUnitAI::AI_hasLocalAttackCandidate(')+'\n'
fixture+=clean(function(old,'bool CvUnitAI::AI_anyAttack(')).replace('CvUnitAI::AI_anyAttack','CvUnitAI::legacy').replace('AI_hasLocalAttackCandidate(','beforeCandidate(')+'\n'
fixture+=clean(function(new,'bool CvUnitAI::AI_anyAttack(')).replace('CvUnitAI::AI_anyAttack','CvUnitAI::updated')+'\n'
fixture+=r'''
static unsigned rng=431;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
int main(){
 GC.infos[0].culture=0;GC.infos[1].culture=1;GC.infos[2].culture=5;
 long oldFlood=0,newFlood=0,oldCounts=0,newCounts=0;
 for(int trial=0;trial<60000;++trial){
  plots.assign(1+rnd(30),CvPlot());
  for(size_t i=0;i<plots.size();++i){CvPlot& p=plots[i];p.id=i;p.owner=rnd(3)-1;p.team=rnd(3)-1;p.region=rnd(2);p.improvement=rnd(4)-1;p.odds=rnd(101);p.threshold=1+rnd(100);p.turns=rnd(5);p.opaque=rnd(10)==0?-1:0;p.enemy=rnd(8)==0;p.city=rnd(5)==0;p.war=rnd(2)!=0;p.claim=rnd(2)!=0;p.allowed=rnd(2)!=0;p.reachable=rnd(2)!=0;p.danger=rnd(5)==0;p.avoid=rnd(7)==0;p.knownRoute=rnd(3)==0;}
  plots[0].claim=plots[0].enemy=false;
  CvUnitAI u;u.defensive=rnd(2)!=0;u.domain=rnd(2);u.ambush=rnd(20)==0;u.ranged=rnd(20)==0;
  defaultAttacker.attack=rnd(3)!=0;defaultAttacker.mobile=rnd(3)!=0;
  int range=rnd(4),threshold=rnd(100),stack=rnd(5)-1;bool cities=rnd(2)!=0,follow=rnd(2)!=0;
  std::vector<CvPlot> saved=plots;action=-1;floods=paths=targetCounts=0;
  bool a=u.legacy(range,threshold,stack,cities,follow);int order=action;oldFlood+=floods;oldCounts+=targetCounts;
  plots=saved;action=-1;floods=paths=targetCounts=0;
  bool b=u.updated(range,threshold,stack,cities,follow);newFlood+=floods;newCounts+=targetCounts;
  assert(a==b&&order==action);
 }
 assert(newFlood<oldFlood&&newCounts<oldCounts);
 // Forbidden city / undersized stack must not cause a flood on land.
 plots.assign(2,CvPlot());plots[0].id=0;plots[1].id=1;
 plots[0].improvement=plots[1].improvement=-1;
 plots[1].city=plots[1].enemy=plots[1].allowed=plots[1].reachable=true;
 plots[1].team=1;plots[1].turns=1;plots[1].odds=80;plots[1].threshold=55;
 CvUnitAI u;u.domain=DOMAIN_LAND;u.defensive=false;u.ambush=u.ranged=false;
 defaultAttacker.attack=defaultAttacker.mobile=true;floods=0;
 assert(!u.updated(2,55,0,false,false)&&floods==0);
 plots[1].city=false;assert(!u.updated(2,55,2,true,false)&&floods==0);
 targetCounts=0;assert(u.updated(2,55,0,true,false)&&targetCounts==0);
 // A non-combat fort claim remains independent of both combat filters.
 plots[1].enemy=false;plots[1].improvement=1;plots[1].war=plots[1].claim=true;
 plots[1].region=plots[0].region;defaultAttacker.attack=false;action=-1;
 assert(u.updated(2,55,99,false,false)&&action==101);
 printf("PASS 60000 complete selectors: identical actions, ambush/ranged/forts preserved; floods %ld -> %ld, complete target counts %ld -> %ld\n",oldFlood,newFlood,oldCounts,newCounts);
}
'''
compile_and_run(fixture,'attack_preflight_eligibility')
