import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','b64f9ad96013cc3900d16a88c1116a95566924dc:Sources/CvGame.cpp'],cwd=ROOT).decode('utf-8');new=(ROOT/'Sources/CvGame.cpp').read_text(encoding='utf-8')
def inner(source):
 f=function(source,'void CvGame::doSpawns(');a=f.index('foreach_(const CvUnit* pLoopUnit,');b=f.index('{',a)+1;depth=1;c=b
 while depth:depth+=(f[c]=='{')-(f[c]=='}');c+=1
 return f[b:c-1]
fixture=r'''
#include <map>
#include <cassert>
#include <cstdio>
static long lookups=0;
template<class K,class V>struct CountMap: std::map<K,V>{V& operator[](const K& k){++lookups;return std::map<K,V>::operator[](k);}};
typedef CountMap<int,CountMap<int,int> > Counts;
struct Plot {int area;int getArea()const{return area;}};
struct Unit {int type;int getUnitType()const{return type;}};
'''
fixture+='void legacy(Counts& areaPopulationMap,const Plot* pPlot,const Unit* pLoopUnit){'+inner(old)+'}\n'
fixture+='void updated(Counts& areaPopulationMap,const Plot* pPlot,const Unit* pLoopUnit){'+inner(new)+'}\n'
fixture+=r'''
int main(){Counts a,b;long before=0,after=0;unsigned seed=357;
 for(int i=0;i<200000;++i){seed=1664525U*seed+1013904223U;Plot p;p.area=(seed>>8)%64;Unit u;u.type=(seed>>16)%300;lookups=0;legacy(a,&p,&u);before+=lookups;lookups=0;updated(b,&p,&u);after+=lookups;if(i%100==0)assert(a==b);}
 assert(a==b&&after<before);printf("PASS 200000 actual population increments: identical nested maps and counts; map-index operations %ld -> %ld.\n",before,after);
}
'''
compile_and_run(fixture,'spawn_population_increment')
