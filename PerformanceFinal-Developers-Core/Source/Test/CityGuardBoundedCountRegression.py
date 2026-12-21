"""The actual center-guard decision needs bounds, not exact unused counts."""
from NativeRegression import compile_and_run
from CityGuardDefenseSnapshotRegression import fixture as original

fixture=original[:original.index('static unsigned seed=153')]+r'''
struct Danger{int value,calls;int get(){++calls;return value;}};
static unsigned seed=153;int rnd(int n){seed=seed*1664525U+1013904223U;return (seed>>8)%n;}
int main(){long cases=0,oldChecks=0,newChecks=0;
 for(int trial=0;trial<2000;++trial){CvPlot plots[25];CvUnit units[200];
  for(int i=0;i<200;++i){CvUnit& u=units[i];u.owner=rnd(3);u.team=rnd(3);u.dead=rnd(8)==0;u.defender=rnd(4)!=0;u.city=rnd(3)==0;
   plots[trial%4==0?0:rnd(25)].list.push_back(&u);}
  CvPlot& center=plots[0];for(int i=0;i<25;++i)center.nearby.push_back(&plots[i]);
  if(trial%3==0)center.nearby.push_back(&center);
  if(trial%7==0)center.nearby.erase(center.nearby.begin());
  for(int owner=-1;owner<3;++owner)for(int offset=0;offset<5;++offset)for(int d=0;d<5;++d){int danger=d==0?-3:d==1?0:d==2?1:d==3?10:50;
   predicateChecks=0;CityGuardDefenseSnapshot counts(&center,owner);long before=predicateChecks;oldChecks+=before;
   bool expected=counts.inCity<=(counts.all/2>danger?counts.all/2:danger)+offset;
   Danger observed={danger,0};predicateChecks=0;bool actual=cityAIGuardNeedsInCity(&center,owner,offset,observed);newChecks+=predicateChecks;
   assert(actual==expected);assert(predicateChecks<=before);assert(observed.calls<=1);if(counts.inCity<=offset)assert(observed.calls==0);++cases;
  }
 }
 printf("PASS %ld actual city-AI guard decisions; group offsets, danger, all-in-city stacks, dead/foreign units, wrapped/clipped areas; predicate checks %ld -> %ld, never more than fused snapshot\n",cases,oldChecks,newChecks);
}
'''
if __name__=='__main__':compile_and_run(fixture,'city_guard_bounded_count')
