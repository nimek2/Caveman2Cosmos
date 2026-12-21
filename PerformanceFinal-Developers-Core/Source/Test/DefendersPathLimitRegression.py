"""Check native bounds after ported candidate ordering; selection is tested separately."""
from pathlib import Path
import os
import subprocess
ROOT=Path(__file__).resolve().parents[1]
new=(ROOT/'Sources/CvUnitAI.cpp').read_text(encoding='latin1')
assert new.count('defenderCityPathLimit(10)')==0
assert new.count('defenderCityPathLimit(iMaxPath)')==1
assert 'if (iPathTurns <= 10)' in new
assert 'iPathTurns <= iMaxPath' in new
assert new.count('defenderFortPathLimit(iBestValue - (bWinsTie ? 1 : 0))')==1
out = ROOT/'Build/DefendersPathLimitRegression'
out.mkdir(parents=True, exist_ok=True)
sdk = ROOT/'Build/deps/Microsoft Visual C++ Toolkit 2003'
if not sdk.exists():
    sdk = ROOT.parents[1]/'Build/deps/Microsoft Visual C++ Toolkit 2003'
env = dict(os.environ)
env['PATH'] = str(sdk/'bin')+os.pathsep+env['PATH']
source = r'''
#include <cassert>
#include <cstdio>
#define C2C_PATH_OPPORTUNITY_PERF
#include "DefenderPathLimit.h"
namespace PathOpportunityPerf {int stage=0;int defenderOptimizationStage(){return stage;}}
int main(){
 using namespace PathOpportunityPerf;
 stage=0;assert(defenderCityPathLimit(10)==INT_MAX);assert(defenderFortPathLimit(500)==INT_MAX);
 stage=1;assert(defenderCityPathLimit(10)==10);assert(defenderFortPathLimit(500)==INT_MAX);
 stage=2;
 assert(defenderCityPathLimit(0)==0);
 assert(defenderCityPathLimit(1)==1);
 assert(defenderCityPathLimit(INT_MAX)==INT_MAX);
 assert(defenderFortPathLimit(0)==INT_MAX);
 assert(defenderFortPathLimit(333)==0);
 assert(defenderFortPathLimit(500)==-1);
 assert(defenderFortPathLimit(INT_MAX)==-2);
 int checks=0;
 for(int best=0;best<=1001;++best){
  int limit=defenderFortPathLimit(best);
  for(int turns=0;turns<=2000;++turns){
   bool before=1000/(turns+2)>best;
   bool after=turns<=limit && 1000/(turns+2)>best;
   assert(before==after);if(best>0)assert(before==(turns<=limit));++checks;
  }
 }
 printf("PASS: %d score comparisons, strict ties, zero and overflow bounds\n",checks);
}
'''
release = r'''
#include <cassert>
#include "DefenderPathLimit.h"
int main(){
 assert(defenderCityPathLimit(10)==10);
 assert(defenderCityPathLimit(INT_MAX)==INT_MAX);
 assert(defenderFortPathLimit(0)==INT_MAX);
 assert(defenderFortPathLimit(333)==0);
 assert(defenderFortPathLimit(500)==-1);
}
'''
for name, text in (('bounds', source), ('release', release)):
    (out/(name+'.cpp')).write_text(text, encoding='ascii')
    subprocess.run([str(sdk/'bin/cl.exe'), '/nologo', '/O2', '/MD', '/EHsc',
        '/I'+str(sdk/'include'), '/I'+str(ROOT/'Sources'), '/Fe'+name+'.exe', name+'.cpp',
        '/link', '/LIBPATH:'+str(sdk/'lib')], cwd=out, env=env, check=True)
    subprocess.run([str(out/(name+'.exe'))], cwd=out, env=env, check=True)
print('PASS: strict score limits, overflow bounds and diagnostic stages retained')
