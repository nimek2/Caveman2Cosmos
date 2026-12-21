"""Read-only danger reuse and exact defensive-position score limits."""
from PerformancePortTestSupport import ROOT, compile_and_run
helper=(ROOT/'Sources/CityGuardDanger.h').read_text()
limits=(ROOT/'Sources/DefenderPathLimit.h').read_text()
fixture=r'''
#include <cassert>
#include <cstdio>
#include <algorithm>
struct Plot {int value;};
struct Player {mutable int queries;int AI_getPlotDanger(const Plot* p,int range)const{assert(range==2);++queries;return p->value;}};
'''+helper+limits+r'''
unsigned seed=93;int rnd(int n){seed=seed*1664525U+1013904223U;return(seed>>8)%n;}
int main(){long evaluations=0,oldReads=0,newReads=0;
 for(int danger=-10;danger<40;++danger)for(int cityDanger=0;cityDanger<2;++cityDanger)
 for(int defend=0;defend<2;++defend)for(int happiness=0;happiness<2;++happiness)for(int canDefend=0;canDefend<2;++canDefend){
  Player player;player.queries=0;Plot plot;plot.value=danger;CityGuardDanger<Player,Plot> cache(player,&plot);
  int extra=0;if(cityDanger)extra-=cache.get();
  int required=-1;if(defend&&!happiness&&canDefend)required=std::max(cache.get(),7);
  assert(extra==(cityDanger?-danger:0));assert(required==(defend&&!happiness&&canDefend?std::max(danger,7):-1));
  assert(player.queries==int(cityDanger||(defend&&!happiness&&canDefend)));++oldReads;newReads+=player.queries;++evaluations;
 }
 long bounded=0;
 for(int trial=0;trial<24000;++trial){int oldBest=0,newBest=0,oldTarget=-1,newTarget=-1;
  for(int p=0;p<48;++p){int value=1+rnd(300),turns=rnd(200);bool legal=rnd(4)!=0,safe=rnd(3)!=0;
   if(legal&&safe&&value*1000/3>oldBest&&value*1000/(turns+2)>oldBest){oldBest=value*1000/(turns+2);oldTarget=p;}
   if(value*1000/3<=newBest)continue;int limit=defenderPositionPathLimit(value,newBest);
   if(legal&&safe&&turns<=limit&&value*1000/(turns+2)>newBest){newBest=value*1000/(turns+2);newTarget=p;}++bounded;
  }assert(oldBest==newBest&&oldTarget==newTarget);
 }
 printf("PASS %ld danger decisions (%ld -> %ld reads); negative/zero danger, happiness, no-defense and one-evaluation lifetime\n",evaluations,oldReads,newReads);
 printf("PASS %ld bounded position candidates in 24000 sequences: same winner/ties, safety and zero-turn routes\n",bounded);
}
'''
if __name__=='__main__':compile_and_run(fixture,'city_guard_evaluation')
