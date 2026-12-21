# Compare complete actual selectors across repeated barbarian attack attempts.
import ast
import subprocess
from NativeRegression import ROOT, function, compile_and_run

tree=ast.parse((ROOT/'Test/DefensiveAttackPreflightRegression.py').read_text())
fixture=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
    and any(isinstance(t,ast.Name) and t.id=='fixture' for t in n.targets)
    and isinstance(n.value,ast.Constant))
fixture=fixture.replace('#include <vector>', '#include <vector>\n#include <ctime>\n#include <boost155/foreach.hpp>')
a=fixture.index('#define foreach_');b=fixture.index('\n',a)
fixture=fixture[:a]+'#define foreach_ BOOST_155_FOREACH'+fixture[b:]
fixture=fixture.replace('struct CvPlot {', 'static long visibleReads=0, occupancyReads=0;\nstruct CvPlot {')
fixture=fixture.replace('return enemy;}bool isCity', '++visibleReads;return enemy;}bool isCity')
fixture=fixture.replace('int getNumUnits()const{return enemy?1:0;}', 'int getNumUnits()const{++occupancyReads;return enemy?1:0;}')
fixture=fixture.replace('int AI_finalOddsThreshold(CvPlot* p,int)const{return p->threshold;}', 'int AI_finalOddsThreshold(CvPlot* p,int odds)const{return p->threshold>odds?p->threshold:odds;}')
fixture=fixture.replace('bool AI_hasLocalAttackCandidate(int,int,int,bool,AttackCandidateMemo* memo=NULL,AttackCandidatePlots* candidates=NULL);bool legacy(int,int,int,bool,bool);bool updated(int,int,int,bool,bool,AssaultAttackPaths* = NULL,AttackCandidatePlots* candidates=NULL);',
'''bool beforeCandidate(int,int,int,bool,AttackCandidateMemo* memo=NULL);
 bool AI_hasLocalAttackCandidate(int,int,int,bool,AttackCandidateMemo* memo=NULL,AttackCandidatePlots* candidates=NULL);
 bool legacy(int,int,int,bool,bool,AssaultAttackPaths* paths=NULL);
 bool updated(int,int,int,bool,bool,AssaultAttackPaths* paths=NULL,AttackCandidatePlots* candidates=NULL);''')
old=subprocess.check_output(['git','show','b64f9ad96013cc3900d16a88c1116a95566924dc:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('utf-8')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='utf-8')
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
static unsigned rng=4711;int rnd(int n){rng=rng*1664525U+1013904223U;return (rng>>8)%n;}
void setup(int count,bool random){
 plots.assign(count,CvPlot());
 for(int i=0;i<count;++i){CvPlot& p=plots[i];p.id=i;p.owner=random?rnd(3)-1:0;p.team=random?rnd(3)-1:0;p.region=0;p.improvement=random?rnd(4)-1:-1;p.odds=random?rnd(101):0;p.threshold=random?1+rnd(100):100;p.turns=random?rnd(5):0;p.opaque=0;p.enemy=random&&rnd(20)==0;p.city=random&&rnd(8)==0;p.war=random&&rnd(2);p.claim=random&&rnd(2);p.allowed=random&&rnd(2);p.reachable=random&&rnd(2);p.danger=random&&rnd(5)==0;p.avoid=random&&rnd(7)==0;p.knownRoute=random&&rnd(3)==0;}
 plots[0].claim=plots[0].enemy=false;
}
int main(){
 GC.infos[0].culture=0;GC.infos[1].culture=1;GC.infos[2].culture=5;
 long beforeReads=0,afterReads=0;
 for(int trial=0;trial<60000;++trial){
  setup(1+rnd(100),true);std::vector<CvPlot> saved=plots;
  CvUnitAI u;u.defensive=rnd(2);u.domain=rnd(2);u.ambush=rnd(25)==0;u.ranged=rnd(25)==0;u.claimCapable=rnd(2);
  defaultAttacker.mobile=rnd(3)!=0;defaultAttacker.attack=rnd(3)!=0;
  int thresholds[3]={70,80,rnd(2)?20:30};bool cities=rnd(2);int stack=rnd(3);
  int oldActions[3],oldPaths[3],oldFloods[3];bool oldResults[3];
  visibleReads=occupancyReads=0;
  for(int i=0;i<3;++i){action=-1;paths=floods=0;oldResults[i]=u.legacy(1,thresholds[i],stack,cities,false);oldActions[i]=action;oldPaths[i]=paths;oldFloods[i]=floods;if(oldResults[i])break;}
  beforeReads+=visibleReads+occupancyReads;
  plots=saved;visibleReads=occupancyReads=0;AttackCandidatePlots cache;
  for(int i=0;i<3;++i){action=-1;paths=floods=0;bool result=u.updated(1,thresholds[i],stack,cities,false,NULL,&cache);assert(result==oldResults[i]&&action==oldActions[i]&&paths==oldPaths[i]&&floods==oldFloods[i]);if(result)break;}
  afterReads+=visibleReads+occupancyReads;
 }
 // Empty cities and empty forts must survive the occupancy shortlist.
 setup(9,false);CvUnitAI u;u.domain=DOMAIN_LAND;u.defensive=false;u.ambush=u.ranged=false;defaultAttacker.mobile=defaultAttacker.attack=true;
 plots[1].city=plots[1].allowed=plots[1].reachable=true;plots[1].team=1;plots[1].threshold=1;plots[1].turns=1;
 {AttackCandidatePlots c;assert(u.updated(1,70,0,true,false,NULL,&c));assert(c.plots.size()==1);}
 setup(9,false);u.claimCapable=true;plots[1].improvement=1;plots[1].claim=plots[1].war=plots[1].reachable=true;plots[1].turns=1;
 {AttackCandidatePlots c;action=-1;assert(u.updated(1,70,0,true,false,NULL,&c)&&action==101);}
 // A failed high-odds attempt must not hide a later low-odds attack.
 setup(9,false);u.claimCapable=false;plots[1].enemy=plots[1].allowed=plots[1].reachable=true;plots[1].odds=50;plots[1].threshold=1;plots[1].turns=1;
 {AttackCandidatePlots c;assert(!u.updated(1,70,0,true,false,NULL,&c));assert(u.updated(1,20,0,true,false,NULL,&c));}
 // The empty-list negative does not bypass ambush/ranged attempts.
 setup(9,false);
 {AttackCandidatePlots c;assert(!u.updated(1,70,0,true,false,NULL,&c));u.ambush=true;action=-1;assert(u.updated(1,20,0,true,false,NULL,&c)&&action==90);u.ambush=false;u.ranged=true;assert(u.updated(1,20,0,true,false,NULL,&c)&&action==91);u.ranged=false;}
 // Group capability is not inferred from a single immobile leader.
 setup(9,false);plots[1].enemy=plots[1].allowed=plots[1].reachable=true;plots[1].odds=90;plots[1].threshold=1;
 {AttackCandidatePlots c;defaultAttacker.mobile=false;assert(!u.updated(1,20,0,true,false,NULL,&c));CvUnit second;attackers.push_back(&second);assert(u.updated(1,20,0,true,false,NULL,&c));attackers.pop_back();defaultAttacker.mobile=true;}
 // Changing the fort capability/radius rebuilds the relevant membership.
 setup(9,false);plots[1].improvement=1;plots[1].claim=plots[1].war=plots[1].reachable=true;plots[1].turns=1;
 {AttackCandidatePlots c;u.claimCapable=false;assert(!u.updated(1,70,0,true,false,NULL,&c));u.claimCapable=true;assert(u.updated(1,70,0,true,false,NULL,&c));AttackCandidateRange<CvPlot::rect_range> changed(plots[0].rect(2,2),&c,&plots[0],2,true);assert(c.range==2);}
 // No mobile attacker, mixed groups, lower odds, origin/range/claim keys,
 // and new decisions are covered by complete-selector comparisons above.
 setup(169,false);u.claimCapable=false;
 long oldVisits=0,newVisits=0;const int repeats=20000;
 clock_t start=clock();visibleReads=occupancyReads=0;
 for(int k=0;k<repeats;++k){assert(!u.legacy(1,70,0,true,false));assert(!u.legacy(1,80,0,true,false));assert(!u.legacy(1,20,0,true,false));}
 double oldSeconds=double(clock()-start)/CLOCKS_PER_SEC;oldVisits=visibleReads+occupancyReads;
 start=clock();visibleReads=occupancyReads=0;
 for(int k=0;k<repeats;++k){AttackCandidatePlots c;assert(!u.updated(1,70,0,true,false,NULL,&c));assert(!u.updated(1,80,0,true,false,NULL,&c));assert(!u.updated(1,20,0,true,false,NULL,&c));assert(c.plots.empty());}
 double newSeconds=double(clock()-start)/CLOCKS_PER_SEC;newVisits=visibleReads+occupancyReads;
 assert(newVisits*3==oldVisits);
 // Negative membership is local, never hides a target on the next decision.
 plots[1].enemy=plots[1].allowed=plots[1].reachable=true;plots[1].odds=99;plots[1].threshold=10;
 {AttackCandidatePlots c;assert(u.updated(1,20,0,true,false,NULL,&c));}
 printf("PASS 60000 repeated actual-selector comparisons: identical results, missions, paths and floods; no RNG introduced.\n");
 printf("Empty-area benchmark: %d decisions x 3 attempts x 169 plots; reads %ld -> %ld; %.6fs -> %.6fs (fixture only).\n",repeats,oldVisits,newVisits,oldSeconds,newSeconds);
}
'''
compile_and_run(fixture,'barbarian_attack_cache')
