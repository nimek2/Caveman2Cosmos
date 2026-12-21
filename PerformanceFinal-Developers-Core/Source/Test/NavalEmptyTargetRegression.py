"""Current selectors vs immediate parent: preserve flood order and actual targets."""
import ast,subprocess
from NativeRegression import ROOT,function,compile_and_run
tree=ast.parse((ROOT/'Test/DefensiveAttackPreflightRegression.py').read_text())
fixture=next(ast.literal_eval(n.value)for n in tree.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='fixture'for t in n.targets)and isinstance(n.value,ast.Constant))
fixture=fixture.replace('#include <vector>','#include "TargetDecisionDiagnostics.h"\n#include "NavalDecisionDiagnostics.h"\n#include <vector>')
assert 'int getNumUnits()const' in fixture
fixture=fixture.replace('bool AI_hasLocalAttackCandidate(int,int,int,bool,AttackCandidateMemo* memo=NULL,AttackCandidatePlots* candidates=NULL);','bool beforeCandidate(int,int,int,bool,AttackCandidateMemo* memo=NULL);bool AI_hasLocalAttackCandidate(int,int,int,bool,AttackCandidateMemo* memo=NULL,AttackCandidatePlots* candidates=NULL);')
old=subprocess.check_output(['git','show','c609ad9d0:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1');new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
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
fixture+=clean(function(new,'bool CvUnitAI::AI_anyAttack(')).replace('CvUnitAI::AI_anyAttack','CvUnitAI::updated')+r'''
unsigned seed=1829;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int main(){for(int t=0;t<50000;++t){plots.assign(1+rnd(40),CvPlot());
 for(size_t i=0;i<plots.size();++i){CvPlot& p=plots[i];p.id=i;p.owner=rnd(3)-1;p.team=rnd(3)-1;p.region=rnd(2);p.improvement=-1;p.odds=rnd(101);p.threshold=1+rnd(99);p.turns=rnd(5);p.opaque=0;p.enemy=rnd(12)==0;p.city=rnd(6)==0;p.war=rnd(2)!=0;p.claim=false;p.allowed=rnd(2)!=0;p.reachable=rnd(2)!=0;p.danger=rnd(5)==0;p.avoid=rnd(8)==0;p.knownRoute=rnd(3)==0;}
 plots[0].enemy=false;CvUnitAI u;u.domain=rnd(2);u.defensive=rnd(2)!=0;u.ambush=rnd(20)==0;u.ranged=rnd(20)==0;
 int range=rnd(5),odds=rnd(100),stack=rnd(4)-1;bool cities=rnd(2)!=0,follow=rnd(2)!=0;
 std::vector<CvPlot> saved=plots;action=-1;floods=paths=0;bool a=u.legacy(range,odds,stack,cities,follow);int order=action,pathCount=paths,floodCount=floods;
 plots=saved;action=-1;floods=paths=0;bool b=u.updated(range,odds,stack,cities,follow);assert(a==b&&order==action&&pathCount==paths&&floodCount==floods);
 }printf("PASS 50000 actual old/current preflight and selectors: identical targets, paths/flood counts, cities/fort footprints, visibility predicates, land/naval, ambush/ranged, thresholds, ties\n");}
'''
compile_and_run(fixture,'naval_empty_targets')
