"""Execute the actual wake condition, with the city's real damage semantics."""
from NativeRegression import ROOT, function, compile_and_run
body=function((ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1'),'bool CvUnitAI::AI_seaBombardRange(')
needle='if (pBombardCity == NULL || pBombardCity->getDefenseDamage()'
condition=function(body,needle)
fixture=r'''
#include <cassert>
#include <cstdio>
enum {MISSIONAI_BLOCKADE};
struct City {int damage;int getDefenseDamage()const{return damage;}};
struct Globals {int maximum;int getMAX_CITY_DEFENSE_DAMAGE()const{return maximum;}} GC;
struct Player {mutable int wakes;void AI_wakePlotTargetMissionAIs(void*,int,void*)const{++wakes;}} kPlayer;
struct Unit {void* getGroup(){return 0;}void run(City* pBombardCity){void* pBestBombardPlot=0;
'''+condition+r'''
}};
int main(){Unit u;City city;int cases=0;
 for(int max=6;max<=300;++max){GC.maximum=max;
  for(int d=0;d<=max;++d){city.damage=d;kPlayer.wakes=0;u.run(&city);assert(kPlayer.wakes==(d>=max*5/6?1:0));++cases;}
  kPlayer.wakes=0;u.run(0);assert(kPlayer.wakes==1);
 }
 printf("PASS %d actual naval wake decisions; no fleet wake before the near-complete damage threshold\n",cases);
}
'''
compile_and_run(fixture,'NavalBombardWakeRegression')
