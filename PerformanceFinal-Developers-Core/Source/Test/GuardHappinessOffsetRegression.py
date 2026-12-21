"""Extract actual guardCity expression; prove no leave/recall happiness loop."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
old=subprocess.check_output(['git','show','1b2c46f2f:Sources/CvUnitAI.cpp'],cwd=ROOT).decode('latin1')
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
def statement(text):
 f=function(text,'bool CvUnitAI::AI_guardCity(')
 a=f.index('bool bGuardInCity = ');b=f.index(';',a)+1
 return f[a:b]
fixture=r'''
#include <cassert>
#include <algorithm>
#include <cstdio>
struct City {int garrison,needed;bool AI_isAdequateHappinessMilitary(int delta){return garrison+delta>=needed;}} city;
struct Plot {} center;
struct CvUnitAI {bool inside;bool atPlot(const Plot*)const{return inside;}bool before();bool after();};
'''
for name,text in [('before',old),('after',new)]:
 fixture+='bool CvUnitAI::%s(){City* pCity=&city;Plot* pPlot=&center;int happinessDeparture=inside?1:0;'%name+statement(text)+'return bGuardInCity;}\n'
fixture+=r'''
int main(){int cases=0,corrected=0;CvUnitAI u;
 for(int need=0;need<100;++need)for(int have=0;have<120;++have)for(int inside=0;inside<2;++inside){
  u.inside=inside!=0;city.needed=need;city.garrison=have;
  bool old=u.before(),now=u.after();
  assert(now==(have-(inside?1:0)<need));
  if(inside)assert(old==now);
  if(have<need)assert(now); // genuinely unhappy cities still recall.
  if(old!=now){assert(!inside&&have==need&&old&&!now);++corrected;}
  ++cases;
 }
 // Exactly enough happiness after one defender leaves: maintain the outpost.
 city.needed=2;city.garrison=3;u.inside=true;assert(!u.before()&&!u.after());
 city.garrison=2;u.inside=false;assert(u.before()&&!u.after());
 city.garrison=1;assert(u.after()); // another real loss recalls the defender.
 printf("PASS %d actual guardCity happiness decisions; %d false recalls corrected; city departures unchanged and real deficits still recall\n",cases,corrected);
}
'''
if __name__=='__main__':compile_and_run(fixture,'guard_happiness_offset')
