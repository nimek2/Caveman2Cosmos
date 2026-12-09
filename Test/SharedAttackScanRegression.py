"""Actual target ranges/pool across groups, live visibility and layout changes."""
import ast,subprocess
from NativeRegression import ROOT,function,compile_and_run
code=r'''
#include <cassert>
#include <cstdio>
#include <vector>
static int occupancyReads=0;
struct CvPlot {
 int id,units,improvement;bool city,visible[3],enemy[3];
 int getNumUnits()const{++occupancyReads;return units;}
 bool isCity(bool)const{return city;}
 int getImprovementType()const{return improvement;}
};
#include "AttackCandidateMemo.h"
struct Range {
 typedef std::vector<CvPlot*>::const_iterator iterator;
 std::vector<CvPlot*> values;
 iterator begin(){return values.begin();}iterator end(){return values.end();}
};
std::vector<int> select(Range& range,CvPlot* origin,int player,bool forts,bool shared){
 std::vector<int> answer;
 AttackCandidatePlots* cache=shared?AttackCandidatePlots::shared(origin,2,forts):NULL;
 AttackCandidateRange<Range> candidates(range,cache,origin,2,forts);
 for(auto it=candidates.begin();it!=candidates.end();++it){CvPlot* p=*it;
  if(p->visible[player]&&((p->enemy[player]&&(p->units||p->city))||(forts&&p->improvement!=-1)))answer.push_back(p->id);
 }
 return answer;
}
unsigned seed=187;int rnd(int n){seed=seed*1664525u+1013904223u;return(seed>>8)%n;}
int main(){CvPlot plots[81]={};Range range;for(int i=0;i<81;++i){plots[i].id=i;plots[i].improvement=-1;range.values.push_back(&plots[i]);}
 assert(!AttackCandidatePlots::shared(&plots[0],2,false));
 long cold=0,warm=0;int queries=0;
 for(int epoch=0;epoch<2000;++epoch){
  {
   AttackCandidatePlots::Change change;
   for(int i=0;i<81;++i){plots[i].units=rnd(5)==0?rnd(8):0;plots[i].city=rnd(11)==0;plots[i].improvement=rnd(7)==0?rnd(4):-1;}
  }
  for(int group=0;group<24;++group){
   // Joining/leaving a group and changes of its detection capabilities do
   // not change raw occupancy. Native sight and target eligibility stay live.
   int player=group%3;bool forts=group%2;
   for(int i=0;i<81;++i){plots[i].visible[player]=rnd(2);plots[i].enemy[player]=rnd(3)==0;}
   AttackCandidatePlots::ScanScope decision;
   auto expected=select(range,&plots[0],player,forts,false);
   occupancyReads=0;auto actual=select(range,&plots[0],player,forts,true);
   assert(expected==actual);++queries;
   if(group<2)cold+=occupancyReads;else{warm+=occupancyReads;assert(occupancyReads==0);}
  }
 }
 assert(warm==0&&cold==2000L*2*81);
 // Queries inside a callback between before/after layout notifications must
 // not leave a snapshot valid after the mutation completes.
 {AttackCandidatePlots::ScanScope decision;
  {AttackCandidatePlots::Change change;select(range,&plots[0],0,false,true);plots[7].units=3;}
  assert(select(range,&plots[0],0,false,true)==select(range,&plots[0],0,false,false));
  assert(!AttackCandidatePlots::shared(&plots[0],9,false));
  // Collisions/other origins only evict a performance hint, never a target.
  for(int i=0;i<81;++i)assert(select(range,&plots[i],0,false,true)==select(range,&plots[i],0,false,false));
 }
 assert(!AttackCandidatePlots::shared(&plots[0],2,false));
 printf("PASS %d shared group scans: exact candidate order, live visibility/hostility, joining/leaving groups, layout callbacks, origins, eviction and bounded ranges; warm occupancy reads %ld\n",queries,warm);
}
'''
plot=(ROOT/'Sources/CvPlot.cpp').read_text(encoding='latin1')
for sig in ('void CvPlot::reset(', 'void CvPlot::addUnit(', 'void CvPlot::removeUnit(',
            'void CvPlot::setOwner(', 'void CvPlot::setImprovementType(', 'void CvPlot::setPlotCity('):
    assert 'AttackCandidatePlots::Change' in function(plot,sig)
unit=(ROOT/'Sources/CvUnit.cpp').read_text(encoding='latin1')
assert 'AttackCandidatePlots::Change' not in function(unit,'void CvUnit::joinGroup(')
compile_and_run(code,'shared_attack_scan')

# Execute the complete existing preflight, rather than only a range model.
tree=ast.parse((ROOT/'Test/DefensiveAttackPreflightRegression.py').read_text())
fixture=next(ast.literal_eval(n.value)for n in tree.body if isinstance(n,ast.Assign)
             and any(isinstance(t,ast.Name)and t.id=='fixture'for t in n.targets)
             and isinstance(n.value,ast.Constant))
fixture=fixture.replace('int id,owner,team,region,improvement,odds,threshold,turns,opaque;',
                        'int id,owner,team,region,improvement,odds,threshold,turns,opaque,occupancy;')
fixture=fixture.replace('int getNumUnits()const{return enemy?1:0;}', 'int getNumUnits()const{return occupancy;}')
fixture=fixture.replace('bool AI_hasLocalAttackCandidate(int,int,int,bool,AttackCandidateMemo* memo=NULL,AttackCandidatePlots* candidates=NULL);',
 'bool before(int,int,int,bool,AttackCandidateMemo* memo=NULL,AttackCandidatePlots* candidates=NULL);bool after(int,int,int,bool,AttackCandidateMemo* memo=NULL,AttackCandidatePlots* candidates=NULL);')
fixture='#include "AttackCandidateMemo.h"\n'+fixture
fixture=fixture.replace('struct CvUnitAI {','struct CvUnitAI : CvUnit {')
# This fixture compares the live legacy path. The published-position experiment
# is exercised separately with its actual index and production adapters.
fixture+=r'''
AttackCandidatePlots* AttackCandidatePlots::sharedPositions(const CvPlot*,int,bool){return NULL;}
bool AttackCandidatePlots::visibleEnemy(const CvPlot* p,const CvUnit* u)const{return p->isVisibleEnemyUnit(static_cast<const CvUnitAI*>(u));}
'''
before=subprocess.check_output(['git','show','21bac13c8:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
after=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
for source,name in ((before,'before'),(after,'after')):
    fixture+=function(source,'bool CvUnitAI::AI_hasLocalAttackCandidate(').replace('CvUnitAI::AI_hasLocalAttackCandidate','CvUnitAI::'+name)+'\n'
fixture+=r'''
unsigned randomState=711;int rnd(int n){randomState=randomState*1664525u+1013904223u;return(randomState>>8)%n;}
int main(){CvUnit members[5];int cases=0;GC.infos[0].culture=0;GC.infos[1].culture=1;GC.infos[2].culture=5;
 for(int world=0;world<2000;++world){
  {AttackCandidatePlots::Change change;plots.assign(81,CvPlot());
   for(int i=0;i<81;++i){CvPlot& p=plots[i];p.id=i;p.owner=rnd(3)-1;p.team=rnd(3)-1;p.region=rnd(2);p.improvement=rnd(4)-1;p.odds=rnd(101);p.threshold=1+rnd(100);p.turns=rnd(5);p.occupancy=rnd(5)==0;p.city=rnd(12)==0;p.war=rnd(2);p.claim=rnd(2);p.allowed=rnd(2);p.avoid=rnd(7)==0;}
  }
  for(int group=0;group<24;++group){CvUnitAI u;u.domain=rnd(2);u.claimCapable=rnd(2);
   attackers.clear();for(int m=0;m<5;++m){members[m].mobile=rnd(2);members[m].attack=rnd(2);members[m].legal=rnd(2);if(m<=group%5)attackers.push_back(&members[m]);}
   for(int i=0;i<81;++i)plots[i].enemy=plots[i].occupancy&&rnd(2);
   int range=1+rnd(3),threshold=rnd(100),stack=rnd(4)-1;bool cities=rnd(2);
   bool expected=u.before(range,threshold,stack,cities);
   AttackCandidatePlots::ScanScope decision;
   assert(expected==u.after(range,threshold,stack,cities));++cases;
  }
 }
 printf("PASS %d complete shared/native preflights: live group membership, mobile attackers, target visibility, cities, forts, naval odds and thresholds\n",cases);
}
'''
compile_and_run(fixture,'shared_attack_preflight')
