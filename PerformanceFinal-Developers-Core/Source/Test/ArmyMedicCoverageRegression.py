"""Army healer requests retain actual per-healing-type coverage, not self-heal status."""
from NativeRegression import ROOT,function,compile_and_run
import subprocess
s=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1');old=subprocess.check_output(['git','show','c6cecf947^:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
sig='void CvUnitAI::AI_attackCityMove(';a=function(old,sig);b=function(s,sig)
start='UnitCombatTypes eMostNeeded = NO_UNITCOMBAT;';end='\n\t\tif (m_contractsLastEstablishedTurn != GC.getGame().getGameTurn())'
block=lambda x:x[x.index(start):x.index(end,x.index(start))]
assert block(a)==block(b),'Keep typed coverage and thresholds unchanged'
assert 'iHealerCount'not in b and 'pLoopUnit->canHeal(pLoopUnit->plot())'not in b
assert b.count('HEALER_UNITCAPABILITIES')==1 and 'healerCriteria.m_eHealUnitCombat = eMostNeeded;'in b
src=r'''
#include <vector>
#include <cassert>
#include <cstdio>
#define foreach_(decl,values) for(size_t ix=0;ix<(values).size();++ix)for(bool once=true;once;)for(decl=(values)[ix];once;once=false)
typedef int UnitCombatTypes;enum{NO_UNITCOMBAT=-1};
struct CvUnit{bool as[4],heals[4];int capacity;bool isHasUnitCombat(int t)const{return as[t];}bool isHealsUnitCombat(int t)const{return heals[t];}int getNumHealSupportTotal()const{return capacity;}};
struct Group{std::vector<const CvUnit*> members;const std::vector<const CvUnit*>& units()const{return members;}};
struct Plot{int need[4];int getUnitCombatsUnsupportedByHealer(int,int t,int)const{return need[t];}};
struct Combat{bool active;bool isHealsAs()const{return active;}};
struct Globals{Combat types[4];int getNumUnitCombatInfos()const{return 4;}const Combat& getUnitCombatInfo(int i)const{return types[i];}}GC;
struct Unit{Group group;Plot tile;int getOwner()const{return 0;}int getDomainType()const{return 0;}const Group* getGroup()const{return &group;}const Plot* plot()const{return &tile;}int needed()const{BLOCK
return eMostNeeded;}};
unsigned seed=1741;int rnd(int n){seed=seed*1664525+1013904223;return(seed>>1)%n;}
int main(){Unit army;CvUnit u[80];for(int trial=0;trial<30000;++trial){army.group.members.clear();int n=1+rnd(80);for(int i=0;i<n;++i){army.group.members.push_back(&u[i]);u[i].capacity=rnd(8);for(int t=0;t<4;++t){u[i].as[t]=rnd(4)==0;u[i].heals[t]=rnd(10)==0;}}
 int expected=-1,most=0;for(int t=0;t<4;++t){GC.types[t].active=rnd(3)!=0;army.tile.need[t]=rnd(12);if(!GC.types[t].active||army.tile.need[t]<=4)continue;int count=-4;for(int i=0;i<n;++i){count+=u[i].as[t]?1:0;if(u[i].heals[t])count-=u[i].capacity+(u[i].capacity?1:0);}count/=4;if(count>most){most=count;expected=t;}}
 assert(army.needed()==expected);
 }
 // One healthy medic of the wrong class cannot cover human/vehicle demand;
 // wound status is not an input, so self-healing troops cannot become medics.
 puts("PASS 30000 actual typed army-support assessments; incompatible classes, promotions/capacity, ties and thresholds retained; removed redundant self-heal-based generic tender");}
'''.replace('BLOCK',block(b))
compile_and_run(src,'army_medic_coverage')
