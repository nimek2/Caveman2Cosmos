"""Execute actual garrison classifier and attack staging rejection gate."""
from NativeRegression import ROOT, function, compile_and_run

source = (ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
attack = function(source, 'bool CvUnitAI::AI_anyAttack(')
start = attack.index('const CvCity* defendedCity =')
end = attack.index(';', attack.index('&& getGroup()->AI_isCityGarrison(defendedCity)', start))+1
classifier = attack[start:end]
gate = 'if (immediateGarrisonAttack && !bFollow && endTurnPlot != plotX) continue;'
assert attack.count(gate) == 1
assert attack.index('if (AI_ambush(') < start
assert attack.index('if (AI_rangeAttack(') < start
assert attack.index(gate) > attack.index('CvPlot* endTurnPlot = getPathEndTurnPlot();')
assert attack.index(gate) < attack.index('if (endTurnPlot == plotX || !exposedToDanger(')
guard = function(source, 'bool CvUnitAI::AI_guardCity(')
assert guard.index('getGroup()->AI_setAsGarrison(pCity);') < guard.index('if (AI_anyAttack(2, 55))')

# The real AI_anyAttack is a large out-of-line function. Keep the small
# extracted runtime gate out of VC2003's inlining/constant-folding of mocks.
fixture = r'''
#include <cassert>
#include <cstdio>
#include <cstddef>
enum { DOMAIN_LAND, DOMAIN_SEA, DOMAIN_AIR, DOMAIN_IMMOBILE };
struct CvCity { int owner; int getOwner()const{return owner;} };
struct CvPlot {CvCity* city; CvCity* getPlotCity()const{return city;} };
struct Group {const CvCity* garrison; bool AI_isCityGarrison(const CvCity* c)const{return garrison==c;} };
struct Unit {int owner,domain;CvPlot current;Group group;
 const CvPlot* plot()const{return &current;}int getOwner()const{return owner;}
 int getDomainType()const{return domain;}const Group* getGroup()const{return &group;}
 __declspec(noinline) int select(bool bFollow,CvPlot* endTurnPlot,CvPlot* plotX){
'''+classifier+r'''
  int selected=0;
  for(int candidate=0;candidate<1;++candidate){
'''+gate+r'''
   ++selected;
  }
  return selected;
 }
};
int main(){int cases=0;CvCity home={7},foreign={3};CvPlot target={&home},stage={&foreign};
 for(int domain=0;domain<4;++domain)for(int city=0;city<3;++city)
 for(int assigned=0;assigned<3;++assigned)for(int follow=0;follow<2;++follow)
 for(int reaches=0;reaches<2;++reaches)for(int owner=0;owner<2;++owner){
  Unit u;u.owner=owner?7:3;u.domain=domain;
  u.current.city=city==0?NULL:(city==1?&home:&foreign);
  u.group.garrison=assigned==0?NULL:(assigned==1?&home:&foreign);
  bool isGarrison=domain==DOMAIN_LAND&&u.current.city!=NULL&&u.current.city->owner==u.owner&&u.group.garrison==u.current.city;
  int expected=isGarrison&&!follow&&!reaches?0:1;
  int actual=u.select(follow!=0,reaches?&target:&stage,&target);
  if(actual!=expected)fprintf(stderr,"MISMATCH domain=%d city=%d assigned=%d follow=%d reaches=%d owner=%d expected=%d actual=%d\n",domain,city,assigned,follow,reaches,owner,expected,actual);
  assert(actual==expected);
  ++cases;
 }
 // Reproduce the observed mechanism: a large garrison's two-turn target
 // leads only to a staging tile, then its defense role recalls it next turn.
 Unit g;g.owner=7;g.domain=DOMAIN_LAND;g.current.city=&home;g.group.garrison=&home;
 assert(g.select(false,&stage,&target)==0);assert(g.select(false,&target,&target)==1);
 g.group.garrison=NULL;assert(g.select(false,&stage,&target)==1);
 printf("PASS %d actual garrison/field attack gates: current-turn targets, staged targets, following, ownership and domains; ranged/ambush precedence retained\n",cases);
}
'''
compile_and_run(fixture, 'garrison_attack_staging')
